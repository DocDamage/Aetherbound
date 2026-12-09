#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "ABExplorer.generated.h"

struct FInputActionValue;
class UEnhancedInputLocalPlayerSubsystem;
class UInputAction;
class UInputMappingContext;

UCLASS(Blueprintable)
class AETHERBOUND_API AABExplorer : public ACharacter
{
    GENERATED_BODY()

public:
    AABExplorer();

    void MoveFromView(const FVector2D& Axis);
    void ReleaseMove();

protected:
    virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    void BuildInputMapping();
    void OnMove(const FInputActionValue& Value);
    void OnInteract();

    UPROPERTY(Transient)
    TObjectPtr<UInputMappingContext> Mapping;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> MoveAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> JumpAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> InteractAction;

    TWeakObjectPtr<UEnhancedInputLocalPlayerSubsystem> AppliedSubsystem;
    TOptional<double> HeldMoveYaw;
};
