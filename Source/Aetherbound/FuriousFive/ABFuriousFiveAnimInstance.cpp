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
#include "TwoBoneIK.h"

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
    Traversal = Pose.Traversal;
    TraversalTime = Pose.TraversalTime;
    Contacts = Pose.Contacts;
    MeshToWorld = Pose.MeshToWorld;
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
    const TCHAR* const LimbNames[][3] = {{TEXT("LeftArm"), TEXT("LeftForeArm"), TEXT("LeftHand")},
        {TEXT("RightArm"), TEXT("RightForeArm"), TEXT("RightHand")},
        {TEXT("LeftUpLeg"), TEXT("LeftLeg"), TEXT("LeftFoot")},
        {TEXT("RightUpLeg"), TEXT("RightLeg"), TEXT("RightFoot")}};
    for (FTraversalLimb& Limb : TraversalLimbs)
    {
        Limb = FTraversalLimb();
    }
    BoneRoles.SetNumZeroed(Count);
    for (int32 Index = 0; Index < Count; ++Index)
    {
        const FString Name = RefSkeleton.GetBoneName(Bones.MakeMeshPoseIndex(FCompactPoseBoneIndex(Index)).GetInt()).ToString();
        for (int32 Limb = 0; Limb < UE_ARRAY_COUNT(LimbNames); ++Limb)
        {
            FTraversalLimb& Chain = TraversalLimbs[Limb];
            FCompactPoseBoneIndex* Indices[] = {&Chain.Upper, &Chain.Lower, &Chain.End};
            for (int32 Joint = 0; Joint < UE_ARRAY_COUNT(Indices); ++Joint)
            {
                if (Name.EndsWith(LimbNames[Limb][Joint], ESearchCase::IgnoreCase))
                {
                    *Indices[Joint] = FCompactPoseBoneIndex(Index);
                }
            }
        }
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
    if (Traversal)
    {
        FAnimationPoseData Data(Output);
        Traversal->GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(TraversalTime)));
        ApplyTraversalContacts(Output.Pose);
        return true;
    }
    EvaluateMember(Output);
    if (CVarFuriousHandClearance.GetValueOnAnyThread() != 0)
    {
        HandClearance.Apply(Output.Pose);
    }
    return true;
}

void FABFuriousFiveAnimProxy::ApplyTraversalContacts(FCompactPose& Pose) const
{
    if (Contacts.ContactWeight <= 0.0f)
    {
        return;
    }
    FCSPose<FCompactPose> Space;
    Space.InitPose(Pose);
    const FVector Right = FVector::CrossProduct(FVector::UpVector, Contacts.Toward);
    const bool bLadder = Contacts.RungSpacing > 0.0;
    const bool bLadderIdle = Contacts.Take == EABTraversalTake::LadderIdle;
    const bool bLeftLeads = Contacts.Take == EABTraversalTake::LadderUpLeft ||
        Contacts.Take == EABTraversalTake::LadderDownLeft;
    const int32 LimbCount = bLadder ? UE_ARRAY_COUNT(TraversalLimbs) : 2;
    for (int32 Index = 0; Index < LimbCount; ++Index)
    {
        const FTraversalLimb& Limb = TraversalLimbs[Index];
        if (!Limb.Upper.IsValid() || !Limb.Lower.IsValid() || !Limb.End.IsValid())
        {
            continue;
        }
        FTransform Upper = Space.GetComponentSpaceTransform(Limb.Upper);
        FTransform Lower = Space.GetComponentSpaceTransform(Limb.Lower);
        FTransform End = Space.GetComponentSpaceTransform(Limb.End);
        const FVector World = MeshToWorld.TransformPosition(End.GetLocation());
        const bool bHand = Index < 2;
        FVector Goal;
        if (bLadder)
        {
            const double Width = Contacts.HalfGripWidth - 6.0;
            const double Side = FMath::Clamp((World - Contacts.Plane) | Right, -Width, Width);
            const double Raised = World.Z - Contacts.Plane.Z;
            const double Rung = FMath::Clamp(Contacts.Plane.Z + FMath::RoundToDouble(Raised / Contacts.RungSpacing) *
                Contacts.RungSpacing, Contacts.Plane.Z, Contacts.LastRungZ);
            // Keep the climbing side free through the middle of its reach. The other side bears the rig's weight.
            const bool bLead = (Index % 2 == 0) == bLeftLeads;
            const float Start = bLead ? 0.03f : 0.44f;
            const float Swing = bLadderIdle ? 0.0f : FMath::Sin(PI * FMath::Clamp((Contacts.Phase - Start) / 0.51f, 0.0f, 1.0f));
            Goal = Contacts.Plane + Right * Side - Contacts.Toward * (bHand ? 7.0 : 13.0);
            Goal.Z = Rung + (bHand ? 1.0 : 6.0);
            // Near the landing the same stiles give the hands somewhere to hold above the last rung.
            if (bHand && Contacts.UpperHandrailEndZ > Contacts.LastRungZ && World.Z > Contacts.LastRungZ)
            {
                const double RailSide = Index == 0 ? -Contacts.HalfGripWidth : Contacts.HalfGripWidth;
                FVector Rail = Contacts.Plane + Right * RailSide - Contacts.Toward * 7.0;
                Rail.Z = FMath::Min(World.Z, Contacts.UpperHandrailEndZ - 5.0);
                Goal = FMath::Lerp(Goal, Rail, FMath::SmoothStep(Contacts.LastRungZ, Contacts.LastRungZ + 12.0, World.Z));
            }
            Goal.Z = FMath::Lerp(Goal.Z, World.Z, Swing);
            Goal -= Contacts.Toward * (Swing * 8.0f);
        }
        else
        {
            Goal = Contacts.LedgeHands[Index] - Contacts.Toward * 6.0 + FVector::UpVector * 3.0;
        }
        const FVector Target = MeshToWorld.InverseTransformPosition(Goal);
        AnimationCore::SolveTwoBoneIK(Upper, Lower, End, Lower.GetLocation(),
            FMath::Lerp(End.GetLocation(), Target, Contacts.ContactWeight), false, 1.0, 1.0);
        TArray<FBoneTransform> Transforms;
        Transforms.Emplace(Limb.Upper, Upper);
        Transforms.Emplace(Limb.Lower, Lower);
        Transforms.Emplace(Limb.End, End);
        Space.SafeSetCSBoneTransforms(Transforms);
    }
    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(Space), Pose);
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
