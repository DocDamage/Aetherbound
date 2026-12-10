#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ABFieldAppearance.generated.h"

class UAnimSequence;
struct FABAcrobaticPose;
struct FABFuriousFiveMember;

/** Selects how the shared field pawn looks without assigning party or combat abilities. */
UCLASS()
class AETHERBOUND_API UABFieldAppearance : public UActorComponent
{
    GENERATED_BODY()

public:
    bool Apply(const FABFuriousFiveMember& Member);
    FABAcrobaticPose UpdatePose(float DeltaSeconds);
    FName GetMemberId() const { return MemberId; }

private:
    UPROPERTY(Transient)
    TObjectPtr<UAnimSequence> Stance;

    UPROPERTY(Transient)
    TObjectPtr<UAnimSequence> Walk;

    UPROPERTY(Transient)
    TObjectPtr<UAnimSequence> Run;

    FName MemberId;
    TOptional<FVector> PreviousLocation;
    float WalkSpeed = 0.0f;
    float RunSpeed = 0.0f;
    float WalkPhaseOffset = 0.0f;
    float RunPhaseOffset = 0.0f;
    float Phase = 0.0f;
    float RunAlpha = 0.0f;
    float LocomotionWeight = 0.0f;
};
