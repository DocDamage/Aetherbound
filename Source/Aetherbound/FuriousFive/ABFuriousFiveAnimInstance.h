#pragma once

#include "CoreMinimal.h"
#include "ABFuriousBodyData.h"
#include "../Movement/ABTraversalPose.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "ABFuriousFiveAnimInstance.generated.h"

class UAnimSequence;
class USkeletalMesh;

/** What a party member's anim instance shows on a given frame. */
struct FABAcrobaticPose
{
    /** Held at its first frame while the member stands. */
    const UAnimSequence* Stance = nullptr;
    /** Walk and run cycles, played in place at WalkTime and RunTime and mixed by RunAlpha. */
    const UAnimSequence* Walk = nullptr;
    const UAnimSequence* Run = nullptr;
    float WalkTime = 0.0f;
    float RunTime = 0.0f;
    float RunAlpha = 0.0f;
    /** How much of the cycles shows over the stance: 0 standing, 1 moving. */
    float LocomotionWeight = 0.0f;
    /** The acrobatic take, played in place and blended over the stance by MoveWeight. */
    const UAnimSequence* Move = nullptr;
    float MoveTime = 0.0f;
    float MoveWeight = 0.0f;
    /** Horizontal position the take's hips are held at, in component space. */
    FVector2f Anchor = FVector2f::ZeroVector;
    const UAnimSequence* Traversal = nullptr;
    float TraversalTime = 0.0f;
    FABTraversalPose Contacts;
    FTransform MeshToWorld = FTransform::Identity;
};

USTRUCT()
struct AETHERBOUND_API FABFuriousFiveAnimProxy : public FAnimInstanceProxy
{
    GENERATED_BODY()

    FABFuriousFiveAnimProxy() = default;
    explicit FABFuriousFiveAnimProxy(UAnimInstance* Instance)
        : FAnimInstanceProxy(Instance)
    {
    }

protected:
    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
    virtual bool Evaluate(FPoseContext& Output) override;

private:
    /** Marks which bones count as floor contacts (all but the skin-clearance helpers) and which are feet, finds the
        skeleton's sole sockets and loads its body for FABFuriousHandClearance. */
    void CacheBoneRoles(const FBoneContainer& Bones);
    /** Lowest component-space height of the bones with any of the given roles, or nothing if none qualify. With
        the sole role it also counts the sole points. */
    TOptional<float> LowestJoint(const FCompactPose& Pose, uint8 Roles) const;
    /** The stance, cycles and take blended as the member's speed and take call for, before the hands are cleared. */
    void EvaluateMember(FPoseContext& Output);
    /** The stance or the cycles, whichever the member's speed calls for, without the take. */
    void EvaluateBase(FPoseContext& Output);
    /** The stance, rested on the floor. */
    void EvaluateStance(FPoseContext& Output);
    /** The walk and run cycles mixed by RunAlpha. */
    void EvaluateCycles(FPoseContext& Output);
    /** Blends Other into Into by Weight and lifts the hips by however far the blend sinks the lowest joint below
        the same blend of the two poses' lowest joints. */
    void BlendOnFloor(FPoseContext& Into, FPoseContext& Other, float Weight) const;
    void ApplyTraversalContacts(FCompactPose& Pose) const;

    TObjectPtr<const UAnimSequence> Stance;
    TObjectPtr<const UAnimSequence> Walk;
    TObjectPtr<const UAnimSequence> Run;
    float WalkTime = 0.0f;
    float RunTime = 0.0f;
    float RunAlpha = 0.0f;
    float LocomotionWeight = 0.0f;
    TObjectPtr<const UAnimSequence> Move;
    float MoveTime = 0.0f;
    float MoveWeight = 0.0f;
    FVector2f Anchor = FVector2f::ZeroVector;
    TObjectPtr<const UAnimSequence> Traversal;
    float TraversalTime = 0.0f;
    FABTraversalPose Contacts;
    FTransform MeshToWorld = FTransform::Identity;
    struct FTraversalLimb
    {
        FCompactPoseBoneIndex Upper = FCompactPoseBoneIndex(INDEX_NONE);
        FCompactPoseBoneIndex Lower = FCompactPoseBoneIndex(INDEX_NONE);
        FCompactPoseBoneIndex End = FCompactPoseBoneIndex(INDEX_NONE);
    };
    FTraversalLimb TraversalLimbs[4];

    TArray<uint8> BoneRoles;
    TWeakObjectPtr<const USkeletalMesh> BoneRolesMesh;
    int32 BoneRolesCount = INDEX_NONE;
    uint16 BoneRolesSerial = 0;
    /** Height of the lowest foot joint in the mesh's reference pose, whose soles sit on the floor. */
    TOptional<float> ReferenceFeet;

    /** A point on the skin of a sole, from the skeleton's UABFuriousSoleData, skinned by the bones it follows. Joints
        alone miss a heel that reaches back behind the ankle or skin that sinks under a bending toe. */
    struct FSoleInfluence
    {
        FCompactPoseBoneIndex Bone = FCompactPoseBoneIndex(INDEX_NONE);
        FVector Offset = FVector::ZeroVector;
        float Weight = 1.0f;
    };
    using FSolePoint = TArray<FSoleInfluence, TInlineAllocator<4>>;
    TArray<FSolePoint> SolePoints;

    /** Keeps the hands out of the body once the pose is final. */
    FABFuriousHandClearance HandClearance;
};

/**
 * Native anim instance for the playable Furious Five.
 *
 * It needs no Animation Blueprint. Each frame it asks the owning AABFuriousFiveExplorer for its stance, its
 * walk and run cycles and its current acrobatic take. The cycles play in place, phase-matched, and blend
 * over the stance as the member speeds up. The take's hips are held at their starting position horizontally
 * (the capsule travels instead, see FABAcrobaticRootMotion) and the take blends over the rest.
 *
 * Two corrections keep the member on the floor. The stance is lowered or raised until its lowest foot joint
 * matches the reference pose, whose soles rest on the floor. During every blend (stance and cycles, walk and
 * run, a take in or out) the hips are lifted by however far the blend carries the lowest joint below the same
 * blend of the two poses' lowest joints, because blending a standing pose into a crouch lowers the hips faster
 * than it folds the legs. The cycles were baked with their planted soles on the floor.
 *
 * Last, FABFuriousHandClearance moves any hand that the clips or their blends put inside the hips, spine or thighs
 * back out to the skin. Set ab.FuriousFive.HandClearance to 0 to compare without it.
 */
UCLASS(Transient, NotBlueprintable)
class AETHERBOUND_API UABFuriousFiveAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;
};
