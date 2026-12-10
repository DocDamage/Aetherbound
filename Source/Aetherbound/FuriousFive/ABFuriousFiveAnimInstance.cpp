#include "ABFuriousFiveAnimInstance.h"

#include "ABFuriousFiveExplorer.h"
#include "AnimationRuntime.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AnimSequence.h"
#include "BonePose.h"
#include "Engine/SkeletalMesh.h"

namespace
{
constexpr uint8 FuriousContactRole = 1 << 0;
constexpr uint8 FuriousFootRole = 1 << 1;
/** How far the stance's lowest foot joint is kept above the reference pose's, in centimetres. */
constexpr float FuriousStanceClearance = 0.3f;
}

void FABFuriousFiveAnimProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
    FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);

    // The pose is read here, on the game thread, after the movement component has advanced the take's
    // root motion for this frame. The pose and the capsule therefore stay on the same time.
    FABAcrobaticPose Pose;
    if (const AABFuriousFiveExplorer* Member = Cast<AABFuriousFiveExplorer>(InAnimInstance->GetOwningActor()))
    {
        Pose = Member->GetAcrobaticPose();
    }
    Stance = Pose.Stance;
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

    FCompactPose Reference;
    Reference.SetBoneContainer(&Bones);
    Reference.ResetToRefPose();
    ReferenceFeet = LowestJoint(Reference, FuriousFootRole);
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
    return Lowest;
}

bool FABFuriousFiveAnimProxy::Evaluate(FPoseContext& Output)
{
    CacheBoneRoles(Output.Pose.GetBoneContainer());

    // The hips are the root bone of these rigs, so their local translation is in component space.
    const FCompactPoseBoneIndex Hips(0);
    FAnimationPoseData Result(Output);
    const bool bShowMove = Move && MoveWeight > UE_KINDA_SMALL_NUMBER;
    const bool bShowStance = !bShowMove || MoveWeight < 1.0f - UE_KINDA_SMALL_NUMBER;

    if (bShowStance)
    {
        if (Stance)
        {
            Stance->GetAnimationPose(Result, FAnimExtractContext(0.0));
            // The stance is the first frame of a take that was lifted to clear the floor over its whole length,
            // so its feet can hover. Rest them on the floor instead.
            const TOptional<float> StanceFeet = LowestJoint(Output.Pose, FuriousFootRole);
            if (StanceFeet.IsSet() && ReferenceFeet.IsSet())
            {
                const float Drop = StanceFeet.GetValue() - ReferenceFeet.GetValue() - FuriousStanceClearance;
                Output.Pose[Hips].AddToTranslation(FVector(0.0, 0.0, -Drop));
            }
        }
        else
        {
            Output.ResetToRefPose();
        }
    }
    if (!bShowMove)
    {
        return true;
    }

    FPoseContext MovePose(this);
    FAnimationPoseData MoveData(MovePose);
    Move->GetAnimationPose(MoveData, FAnimExtractContext(static_cast<double>(MoveTime)));

    FTransform& MoveHips = MovePose.Pose[Hips];
    const FVector Translation = MoveHips.GetTranslation();
    MoveHips.SetTranslation(FVector(Anchor.X, Anchor.Y, Translation.Z));

    if (!bShowStance)
    {
        Output.Pose.CopyBonesFrom(MovePose.Pose);
        Output.Curve.CopyFrom(MovePose.Curve);
        Output.CustomAttributes.CopyFrom(MovePose.CustomAttributes);
        return true;
    }

    const TOptional<float> StanceLowest = LowestJoint(Output.Pose, FuriousContactRole);
    const TOptional<float> MoveLowest = LowestJoint(MovePose.Pose, FuriousContactRole);
    FAnimationRuntime::BlendTwoPosesTogetherInPlace(Result, MoveData, 1.0f - MoveWeight);
    const TOptional<float> BlendLowest = LowestJoint(Output.Pose, FuriousContactRole);
    if (StanceLowest.IsSet() && MoveLowest.IsSet() && BlendLowest.IsSet())
    {
        // Rotations blend along arcs while the hips blend in a straight line, so a standing pose blended into a
        // crouch pushes its feet through the floor. Keep the lowest joint where the two poses put it on average.
        const float Lift = FMath::Lerp(StanceLowest.GetValue(), MoveLowest.GetValue(), MoveWeight) - BlendLowest.GetValue();
        if (Lift > 0.0f)
        {
            Output.Pose[Hips].AddToTranslation(FVector(0.0, 0.0, Lift));
        }
    }
    return true;
}

FAnimInstanceProxy* UABFuriousFiveAnimInstance::CreateAnimInstanceProxy()
{
    return new FABFuriousFiveAnimProxy(this);
}

void UABFuriousFiveAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
    delete static_cast<FABFuriousFiveAnimProxy*>(InProxy);
}
