#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ABFieldAppearance.generated.h"

class UAnimSequence;
class USkeletalMeshComponent;
class UStaticMeshComponent;
struct FABAcrobaticPose;
struct FABFuriousFiveMember;
struct FABGearLoadout;

/** Selects how the shared field pawn looks without assigning party or combat abilities. */
UCLASS()
class AETHERBOUND_API UABFieldAppearance : public UActorComponent
{
    GENERATED_BODY()

public:
    bool Apply(const FABFuriousFiveMember& Member);
    void ApplyGear(const FABGearLoadout& Loadout);
    FABAcrobaticPose UpdatePose(float DeltaSeconds);
    FName GetMemberId() const { return MemberId; }
    float GetRunBlend() const { return RunAlpha; }
    float GetLocomotionWeight() const { return LocomotionWeight; }

private:
    void EndPlay(const EEndPlayReason::Type Reason) override;
    void ConfigureFootsteps(USkeletalMeshComponent& Visual);
    void DispatchFootsteps();

    UPROPERTY(Transient)
    TObjectPtr<UAnimSequence> Stance;

    UPROPERTY(Transient)
    TObjectPtr<UAnimSequence> Walk;

    UPROPERTY(Transient)
    TObjectPtr<UAnimSequence> Run;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UAnimSequence>> TraversalTakes;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> PrimaryWeapon;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> OffHand;

    UPROPERTY(Transient)
    TObjectPtr<UActorComponent> HyperFootsteps;

    FName MemberId;
    FDelegateHandle FootstepPoseHandle;
    TOptional<FVector> PreviousLocation;
    float WalkSpeed = 0.0f;
    float RunSpeed = 0.0f;
    float WalkPhaseOffset = 0.0f;
    float RunPhaseOffset = 0.0f;
    float Phase = 0.0f;
    float RunAlpha = 0.0f;
    float LocomotionWeight = 0.0f;
    uint8 PendingFootsteps = 0;
    bool bUsesHyperFootsteps = false;
};
