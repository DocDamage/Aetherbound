#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "ABExplorer.generated.h"

struct FInputActionValue;
class AABTraversalLadder;
class UABFieldAppearance;
class UEnhancedInputLocalPlayerSubsystem;
class UInputAction;
class UInputMappingContext;

UCLASS(Blueprintable)
class AETHERBOUND_API AABExplorer : public ACharacter
{
    GENERATED_BODY()

public:
    AABExplorer();
    virtual void Tick(float DeltaSeconds) override;

    UFUNCTION(BlueprintPure, Category="Traversal")
    bool IsOnLadder() const { return ActiveLadder.IsValid(); }

    UFUNCTION(BlueprintPure, Category="Traversal")
    bool IsMantling() const { return bMantling; }

    UFUNCTION(BlueprintPure, Category="Traversal")
    FText GetTraversalPrompt() const;

    bool InteractWithTraversal();

    void MoveFromView(const FVector2D& Axis);
    void ReleaseMove();
    UABFieldAppearance* GetFieldAppearance() const { return FieldAppearance; }

protected:
    virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    void BuildInputMapping();
    void OnMove(const FInputActionValue& Value);
    void OnInteract();
    void OnJumpStarted();
    bool TryMantle();
    void BeginTraversal();
    void EndTraversal(bool bGrounded);
    FVector CapsuleAt(const FVector& Feet) const;
    bool SweepCapsule(const FVector& Start, const FVector& End, FHitResult& Hit) const;
    bool HasLanding(const FVector& Center) const;
    AABTraversalLadder* FindLadder(bool& bUpper) const;
    void Dismount(const AABTraversalLadder& Ladder, bool bUpper);

    UPROPERTY(Transient)
    TObjectPtr<UInputMappingContext> Mapping;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> MoveAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> JumpAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> InteractAction;

    UPROPERTY(VisibleAnywhere, Category="Party")
    TObjectPtr<UABFieldAppearance> FieldAppearance;

    TWeakObjectPtr<UEnhancedInputLocalPlayerSubsystem> AppliedSubsystem;
    TOptional<double> HeldMoveYaw;
    TWeakObjectPtr<AABTraversalLadder> ActiveLadder;
    double ClimbInput = 0.0;
    FVector MantlePeak = FVector::ZeroVector;
    FVector MantleTarget = FVector::ZeroVector;
    bool bMantling = false;
};
