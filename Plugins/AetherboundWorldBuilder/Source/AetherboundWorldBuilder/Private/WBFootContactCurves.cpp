#include "WBLevelTools.h"

#include "AnimPose.h"
#include "Animation/AnimData/IAnimationDataController.h"
#include "Animation/AnimData/IAnimationDataModel.h"
#include "Animation/AnimSequence.h"
#include "Curves/RichCurve.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"

namespace
{
FName FindFoot(const TArray<FName>& Bones, bool bLeft)
{
    const TArray<FString> Suffixes = bLeft
        ? TArray<FString>{TEXT("lefttoebase"), TEXT("ball_l"), TEXT("toe.l"), TEXT("leftfoot"), TEXT("foot_l"), TEXT("foot.l")}
        : TArray<FString>{TEXT("righttoebase"), TEXT("ball_r"), TEXT("toe.r"), TEXT("rightfoot"), TEXT("foot_r"), TEXT("foot.r")};
    for (const FString& Suffix : Suffixes)
    {
        for (FName Bone : Bones)
        {
            if (Bone.ToString().EndsWith(Suffix, ESearchCase::IgnoreCase))
            {
                return Bone;
            }
        }
    }
    return NAME_None;
}

double Percentile(TArray<double> Values, double Fraction)
{
    Values.Sort();
    return Values[FMath::RoundToInt((Values.Num() - 1) * Fraction)];
}
}

bool UWBLevelTools::EnsureFootstepSockets(USkeletalMesh* Mesh)
{
    if (!Mesh)
    {
        return false;
    }
    TArray<FName> Bones;
    const FReferenceSkeleton& Skeleton = Mesh->GetRefSkeleton();
    for (int32 Index = 0; Index < Skeleton.GetNum(); ++Index)
    {
        Bones.Add(Skeleton.GetBoneName(Index));
    }
    const FName Names[] = {TEXT("foot_l"), TEXT("foot_r")};
    const FName Attachments[] = {FindFoot(Bones, true), FindFoot(Bones, false)};
    if (Attachments[0].IsNone() || Attachments[1].IsNone())
    {
        return false;
    }
    for (int32 Foot = 0; Foot < 2; ++Foot)
    {
        if (Bones.Contains(Names[Foot]) || Mesh->FindSocket(Names[Foot]))
        {
            continue;
        }
        Mesh->Modify();
        USkeletalMeshSocket* Socket = NewObject<USkeletalMeshSocket>(Mesh, NAME_None, RF_Transactional);
        Socket->SocketName = Names[Foot];
        Socket->BoneName = Attachments[Foot];
        Mesh->AddSocket(Socket);
        Mesh->MarkPackageDirty();
    }
    return true;
}

bool UWBLevelTools::BakeFootContacts(UAnimSequence* Sequence, bool bInPlaceLocomotion,
    float HeightTolerance, float SpeedTolerance, int32& LeftContactFrames, int32& RightContactFrames)
{
    LeftContactFrames = RightContactFrames = 0;
    if (!IsValid(Sequence) || !Sequence->GetDataModel() || Sequence->GetPlayLength() <= 0.01f ||
        HeightTolerance <= 0.0f || SpeedTolerance <= 0.0f)
    {
        return false;
    }

    const double Length = Sequence->GetPlayLength();
    const int32 Steps = FMath::Clamp(FMath::CeilToInt(Length * 60.0), 2, 4800);
    const double Interval = Length / Steps;
    FAnimPoseEvaluationOptions Options;
    Options.bEvaluateCurves = false;
    FAnimPose Pose;
    UAnimPoseExtensions::GetAnimPoseAtTime(Sequence, 0.0, Options, Pose);
    TArray<FName> Bones;
    UAnimPoseExtensions::GetBoneNames(Pose, Bones);
    const FName Feet[] = {FindFoot(Bones, true), FindFoot(Bones, false)};
    if (Feet[0].IsNone() || Feet[1].IsNone())
    {
        return false;
    }

    TArray<FVector> Tracks[2];
    TArray<double> Heights[2];
    for (int32 Index = 0; Index <= Steps; ++Index)
    {
        UAnimPoseExtensions::GetAnimPoseAtTime(Sequence, Index * Interval, Options, Pose);
        if (!Pose.IsValid())
        {
            return false;
        }
        for (int32 Foot = 0; Foot < 2; ++Foot)
        {
            const FVector Point = UAnimPoseExtensions::GetBonePose(Pose, Feet[Foot], EAnimPoseSpaces::World).GetLocation();
            Tracks[Foot].Add(Point);
            Heights[Foot].Add(Point.Z);
        }
    }

    FVector Compensation = FVector::ZeroVector;
    if (bInPlaceLocomotion)
    {
        TArray<double> X, Y;
        for (int32 Foot = 0; Foot < 2; ++Foot)
        {
            const double LowerBand = Percentile(Heights[Foot], 0.33);
            for (int32 Index = 1; Index < Steps; ++Index)
            {
                if (Tracks[Foot][Index].Z <= LowerBand)
                {
                    const FVector Velocity = (Tracks[Foot][Index + 1] - Tracks[Foot][Index - 1]) / (2 * Interval);
                    X.Add(Velocity.X);
                    Y.Add(Velocity.Y);
                }
            }
        }
        if (!X.IsEmpty())
        {
            Compensation = FVector(Percentile(X, 0.5), Percentile(Y, 0.5), 0);
        }
    }

    IAnimationDataController& Controller = Sequence->GetController();
    const IAnimationDataController::FScopedBracket Change(Controller, FText::FromString(TEXT("Bake foot contact curves")));
    const FName CurveNames[] = {TEXT("contact_l"), TEXT("contact_r")};
    int32* Counts[] = {&LeftContactFrames, &RightContactFrames};
    for (int32 Foot = 0; Foot < 2; ++Foot)
    {
        const double Floor = Percentile(Heights[Foot], 0.08);
        TArray<FRichCurveKey> Keys;
        for (int32 Index = 0; Index <= Steps; ++Index)
        {
            const int32 Before = FMath::Max(Index - 1, 0);
            const int32 After = FMath::Min(Index + 1, Steps);
            const FVector Velocity = (Tracks[Foot][After] - Tracks[Foot][Before]) / ((After - Before) * Interval);
            const bool bPlanted = Tracks[Foot][Index].Z - Floor <= HeightTolerance &&
                (Velocity - Compensation).Size() <= SpeedTolerance;
            *Counts[Foot] += static_cast<int32>(bPlanted);
            const float Value = bPlanted ? 1.0f : 0.0f;
            if (Keys.IsEmpty() || Keys.Last().Value != Value || Index == Steps)
            {
                FRichCurveKey& Key = Keys.Emplace_GetRef(Index * Interval, Value);
                Key.InterpMode = RCIM_Constant;
            }
        }
        const FAnimationCurveIdentifier Id(CurveNames[Foot], ERawCurveTrackTypes::RCT_Float);
        if ((!Sequence->GetDataModel()->FindFloatCurve(Id) && !Controller.AddCurve(Id)) ||
            !Controller.SetCurveKeys(Id, Keys))
        {
            return false;
        }
    }
    Sequence->MarkPackageDirty();
    return true;
}
