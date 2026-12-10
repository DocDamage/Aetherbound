#include "ABFuriousFiveAnimInstance.h"

#include "ABFuriousFiveExplorer.h"
#include "ABFuriousSoleData.h"
#include "../Party/ABFieldAppearance.h"
#include "AnimationRuntime.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "BonePose.h"
#include "Engine/SkeletalMesh.h"
#include "HAL/IConsoleManager.h"

namespace
{
constexpr uint8 FuriousContactRole = 1 << 0;
constexpr uint8 FuriousFootRole = 1 << 1;
/** Asks LowestJoint to count the sole points too. */
constexpr uint8 FuriousSoleRole = 1 << 2;
/** How far the stance's lowest foot joint is kept above the reference pose's, in centimetres. */
constexpr float FuriousStanceClearance = 0.3f;

TAutoConsoleVariable<int32> CVarFuriousHandClearance(
    TEXT("ab.FuriousFive.HandClearance"), 1,
    TEXT("1 keeps the Furious Five's hands out of their bodies; 0 shows the clips' hands as they are."));
}

void FABFuriousFiveAnimProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
    FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);

    // The pose is read here, on the game thread, after the movement component has moved the capsule for this
    // frame (the take's root motion or a walk). The pose and the capsule therefore stay on the same time.
    FABAcrobaticPose Pose;
    if (AABFuriousFiveExplorer* Member = Cast<AABFuriousFiveExplorer>(InAnimInstance->GetOwningActor()))
    {
        Member->AdvanceLocomotionPhase();
        Pose = Member->GetAcrobaticPose();
    }
    else if (AABExplorer* Explorer = Cast<AABExplorer>(InAnimInstance->GetOwningActor()))
    {
        Pose = Explorer->GetFieldAppearance()->UpdatePose(DeltaSeconds);
    }
    Stance = Pose.Stance;
    Walk = Pose.Walk;
    Run = Pose.Run;
    WalkTime = Pose.WalkTime;
    RunTime = Pose.RunTime;
    RunAlpha = Pose.RunAlpha;
    LocomotionWeight = Pose.LocomotionWeight;
    Move = Pose.Move;
    MoveTime = Pose.MoveTime;
    MoveWeight = Pose.MoveWeight;
    Anchor = Pose.Anchor;
}

void FABFuriousFiveAnimProxy::CacheBoneRoles(const FBoneContainer& Bones)
{
    const int32 Count = Bones.GetCompactPoseNumBones();
    if (BoneRolesMesh.Get() == Bones.GetSkeletalMeshAsset() && BoneRolesCount == Count
        && BoneRolesSerial == Bones.GetSerialNumber())
    {
        return;
    }
    BoneRolesMesh = Bones.GetSkeletalMeshAsset();
    BoneRolesCount = Count;
    BoneRolesSerial = Bones.GetSerialNumber();

    const FReferenceSkeleton& RefSkeleton = Bones.GetReferenceSkeleton();
    BoneRoles.SetNumZeroed(Count);
    for (int32 Index = 0; Index < Count; ++Index)
    {
        const FString Name = RefSkeleton.GetBoneName(Bones.MakeMeshPoseIndex(FCompactPoseBoneIndex(Index)).GetInt()).ToString();
        // *_Floor and *_CuffFloor are helpers baked per take to lift skin off the floor; they follow their parents.
        if (Name.Contains(TEXT("Floor")))
        {
            continue;
        }
        BoneRoles[Index] = FuriousContactRole;
        if (Name.Contains(TEXT("Foot")) || Name.Contains(TEXT("Toe")))
        {
            BoneRoles[Index] |= FuriousFootRole;
        }
    }

    SolePoints.Reset();
    const USkeleton* SkeletonAsset = Bones.GetSkeletonAsset();
    const TArray<UAssetUserData*>* UserData = SkeletonAsset ? SkeletonAsset->GetAssetUserDataArray() : nullptr;
    for (const UAssetUserData* Entry : UserData ? *UserData : TArray<UAssetUserData*>())
    {
        const UABFuriousSoleData* Soles = Cast<UABFuriousSoleData>(Entry);
        for (const FABFuriousSolePoint& Source : Soles ? Soles->Points : TArray<FABFuriousSolePoint>())
        {
            FSolePoint Point;
            float Total = 0.0f;
            for (const FABFuriousSoleInfluence& Influence : Source.Influences)
            {
                const int32 MeshBone = Bones.GetPoseBoneIndexForBoneName(Influence.Bone);
                const FCompactPoseBoneIndex Bone = MeshBone == INDEX_NONE
                    ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshBone));
                if (Bone.IsValid() && Influence.Weight > 0.0f)
                {
                    Point.Add({Bone, Influence.Offset, Influence.Weight});
                    Total += Influence.Weight;
                }
            }
            for (FSoleInfluence& Influence : Point)
            {
                Influence.Weight /= Total;
            }
            if (!Point.IsEmpty())
            {
                SolePoints.Add(MoveTemp(Point));
            }
        }
    }

    FCompactPose Reference;
    Reference.SetBoneContainer(&Bones);
    Reference.ResetToRefPose();
    ReferenceFeet = LowestJoint(Reference, FuriousFootRole);

    HandClearance.Init(Bones);
}

TOptional<float> FABFuriousFiveAnimProxy::LowestJoint(const FCompactPose& Pose, uint8 Roles) const
{
    FCSPose<FCompactPose> Space;
    Space.InitPose(Pose);
    TOptional<float> Lowest;
    for (const FCompactPoseBoneIndex Index : Pose.ForEachBoneIndex())
    {
        if (BoneRoles.IsValidIndex(Index.GetInt()) && (BoneRoles[Index.GetInt()] & Roles) != 0)
        {
            const float Height = static_cast<float>(Space.GetComponentSpaceTransform(Index).GetTranslation().Z);
            Lowest = Lowest.IsSet() ? FMath::Min(Lowest.GetValue(), Height) : Height;
        }
    }
    if (Roles & FuriousSoleRole)
    {
        for (const FSolePoint& Point : SolePoints)
        {
            // Skinned as the mesh skins it: each bone carries the point by its weight.
            double Height = 0.0;
            for (const FSoleInfluence& Influence : Point)
            {
                Height += Space.GetComponentSpaceTransform(Influence.Bone).TransformPosition(Influence.Offset).Z * Influence.Weight;
            }
            Lowest = Lowest.IsSet() ? FMath::Min(Lowest.GetValue(), static_cast<float>(Height)) : static_cast<float>(Height);
        }
    }
    return Lowest;
}

bool FABFuriousFiveAnimProxy::Evaluate(FPoseContext& Output)
{
    CacheBoneRoles(Output.Pose.GetBoneContainer());
    EvaluateMember(Output);
    if (CVarFuriousHandClearance.GetValueOnAnyThread() != 0)
    {
        HandClearance.Apply(Output.Pose);
    }
    return true;
}

void FABFuriousFiveAnimProxy::EvaluateMember(FPoseContext& Output)
{
    const bool bShowMove = Move && MoveWeight > UE_KINDA_SMALL_NUMBER;
    const bool bShowBase = !bShowMove || MoveWeight < 1.0f - UE_KINDA_SMALL_NUMBER;
    if (bShowBase)
    {
        EvaluateBase(Output);
    }
    if (!bShowMove)
    {
        return;
    }

    FPoseContext MovePose(this);
    FAnimationPoseData MoveData(MovePose);
    Move->GetAnimationPose(MoveData, FAnimExtractContext(static_cast<double>(MoveTime)));

    // The hips are the root bone of these rigs, so their local translation is in component space.
    FTransform& MoveHips = MovePose.Pose[FCompactPoseBoneIndex(0)];
    const FVector Translation = MoveHips.GetTranslation();
    MoveHips.SetTranslation(FVector(Anchor.X, Anchor.Y, Translation.Z));

    if (bShowBase)
    {
        BlendOnFloor(Output, MovePose, MoveWeight);
    }
    else
    {
        Output.Pose.CopyBonesFrom(MovePose.Pose);
        Output.Curve.CopyFrom(MovePose.Curve);
        Output.CustomAttributes.CopyFrom(MovePose.CustomAttributes);
    }
}

void FABFuriousFiveAnimProxy::EvaluateBase(FPoseContext& Output)
{
    const bool bShowCycles = Walk && Run && LocomotionWeight > UE_KINDA_SMALL_NUMBER;
    const bool bShowStance = !bShowCycles || LocomotionWeight < 1.0f - UE_KINDA_SMALL_NUMBER;
    if (bShowStance)
    {
        EvaluateStance(Output);
    }
    if (!bShowCycles)
    {
        return;
    }
    if (!bShowStance)
    {
        EvaluateCycles(Output);
        return;
    }
    FPoseContext Cycles(this);
    EvaluateCycles(Cycles);
    BlendOnFloor(Output, Cycles, LocomotionWeight);
}

void FABFuriousFiveAnimProxy::EvaluateStance(FPoseContext& Output)
{
    if (!Stance)
    {
        Output.ResetToRefPose();
        return;
    }
    FAnimationPoseData Result(Output);
    Stance->GetAnimationPose(Result, FAnimExtractContext(0.0));
    // The stance is the first frame of a take that was lifted to clear the floor over its whole length,
    // so its feet can hover. Rest them on the floor instead.
    const TOptional<float> StanceFeet = LowestJoint(Output.Pose, FuriousFootRole);
    if (StanceFeet.IsSet() && ReferenceFeet.IsSet())
    {
        const float Drop = StanceFeet.GetValue() - ReferenceFeet.GetValue() - FuriousStanceClearance;
        Output.Pose[FCompactPoseBoneIndex(0)].AddToTranslation(FVector(0.0, 0.0, -Drop));
    }
}

void FABFuriousFiveAnimProxy::EvaluateCycles(FPoseContext& Output)
{
    FAnimationPoseData Result(Output);
    if (RunAlpha < 1.0f - UE_KINDA_SMALL_NUMBER)
    {
        Walk->GetAnimationPose(Result, FAnimExtractContext(static_cast<double>(WalkTime)));
        if (RunAlpha <= UE_KINDA_SMALL_NUMBER)
        {
            return;
        }
        FPoseContext RunPose(this);
        FAnimationPoseData RunData(RunPose);
        Run->GetAnimationPose(RunData, FAnimExtractContext(static_cast<double>(RunTime)));
        BlendOnFloor(Output, RunPose, RunAlpha);
        return;
    }
    Run->GetAnimationPose(Result, FAnimExtractContext(static_cast<double>(RunTime)));
}

void FABFuriousFiveAnimProxy::BlendOnFloor(FPoseContext& Into, FPoseContext& Other, float Weight) const
{
    const TOptional<float> IntoLowest = LowestJoint(Into.Pose, FuriousContactRole | FuriousSoleRole);
    const TOptional<float> OtherLowest = LowestJoint(Other.Pose, FuriousContactRole | FuriousSoleRole);
    FAnimationPoseData IntoData(Into);
    FAnimationPoseData OtherData(Other);
    FAnimationRuntime::BlendTwoPosesTogetherInPlace(IntoData, OtherData, 1.0f - Weight);
    const TOptional<float> BlendLowest = LowestJoint(Into.Pose, FuriousContactRole | FuriousSoleRole);
    if (IntoLowest.IsSet() && OtherLowest.IsSet() && BlendLowest.IsSet())
    {
        // Rotations blend along arcs while the hips blend in a straight line, so a standing pose blended into a
        // crouch pushes its feet through the floor. Keep the lowest joint where the two poses put it on average.
        const float Lift = FMath::Lerp(IntoLowest.GetValue(), OtherLowest.GetValue(), Weight) - BlendLowest.GetValue();
        if (Lift > 0.0f)
        {
            Into.Pose[FCompactPoseBoneIndex(0)].AddToTranslation(FVector(0.0, 0.0, Lift));
        }
    }
}

FAnimInstanceProxy* UABFuriousFiveAnimInstance::CreateAnimInstanceProxy()
{
    return new FABFuriousFiveAnimProxy(this);
}

void UABFuriousFiveAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
    delete static_cast<FABFuriousFiveAnimProxy*>(InProxy);
}
