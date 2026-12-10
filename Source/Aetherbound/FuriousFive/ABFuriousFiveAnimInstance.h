#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "ABFuriousFiveAnimInstance.generated.h"

class UAnimSequence;
class USkeletalMesh;

/** What a party member's anim instance shows on a given frame. */
struct FABAcrobaticPose
{
    /** Held at its first frame while the member stands or walks. */
    const UAnimSequence* Stance = nullptr;
    /** The acrobatic take, played in place and blended over the stance by MoveWeight. */
    const UAnimSequence* Move = nullptr;
    float MoveTime = 0.0f;
    float MoveWeight = 0.0f;
    /** Horizontal position the take's hips are held at, in component space. */
    FVector2f Anchor = FVector2f::ZeroVector;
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
    /** Marks which bones count as floor contacts (all but the skin-clearance helpers) and which are feet. */
    void CacheBoneRoles(const FBoneContainer& Bones);
    /** Lowest component-space height of the bones with any of the given roles, or nothing if none qualify. */
    TOptional<float> LowestJoint(const FCompactPose& Pose, uint8 Roles) const;

    TObjectPtr<const UAnimSequence> Stance;
    TObjectPtr<const UAnimSequence> Move;
    float MoveTime = 0.0f;
    float MoveWeight = 0.0f;
    FVector2f Anchor = FVector2f::ZeroVector;

    TArray<uint8> BoneRoles;
    TWeakObjectPtr<const USkeletalMesh> BoneRolesMesh;
    int32 BoneRolesCount = INDEX_NONE;
    uint16 BoneRolesSerial = 0;
    /** Height of the lowest foot joint in the mesh's reference pose, whose soles sit on the floor. */
    TOptional<float> ReferenceFeet;
};

/**
 * Native anim instance for the playable Furious Five.
 *
 * It needs no Animation Blueprint. Each frame it asks the owning AABFuriousFiveExplorer for its stance
 * and current acrobatic take, holds the take's hips at their starting position horizontally (the capsule
 * travels instead, see FABAcrobaticRootMotion) and blends the take over the stance.
 *
 * Two corrections keep the member on the floor. The stance is lowered or raised until its lowest foot joint
 * matches the reference pose, whose soles rest on the floor. While a take blends in or out, the hips are lifted
 * by however far the blend carries the lowest joint below the same blend of the two poses' lowest joints,
 * because blending a standing pose into a crouch lowers the hips faster than it folds the legs.
 */
UCLASS(Transient, NotBlueprintable)
class AETHERBOUND_API UABFuriousFiveAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;
};
