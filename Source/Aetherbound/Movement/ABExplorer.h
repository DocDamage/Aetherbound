#pragma once

#include "CoreMinimal.h"
#include "ABTraversalPose.h"
#include "GameFramework/Character.h"
#include "ABExplorer.generated.h"

struct FInputActionValue;
class AABTraversalLadder;
class AABClimbableLedge;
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
    virtual void FellOutOfWorld(const UDamageType& DamageType) override;
    virtual bool CheckStillInWorld() override;

    UFUNCTION(BlueprintPure, Category="Traversal")
    bool IsOnLadder() const { return ActiveLadder.IsValid(); }

    UFUNCTION(BlueprintPure, Category="Traversal")
    bool IsMantling() const { return bMantling; }

    UFUNCTION(BlueprintPure, Category="Traversal")
    bool IsOnLedge() const { return ActiveLedge.IsValid(); }

    bool IsTraversing() const { return IsOnLadder() || IsOnLedge() || IsMantling(); }
    FABTraversalPose GetTraversalPose() const;

    UFUNCTION(BlueprintPure, Category="Traversal")
    FText GetTraversalPrompt() const;

    bool InteractWithTraversal();

    void MoveFromView(const FVector2D& Axis);
    void ReleaseMove();
    UABFieldAppearance* GetFieldAppearance() const { return FieldAppearance; }

protected:
    virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void OnJumped_Implementation() override;

private:
    void UpdateFallRecovery();
    bool RecoverFromFall();
    bool TryRecoveryLocation(const FVector& Location, const FRotator& Rotation);
    bool CanSteerJumpToward(const FVector& Direction) const;
    void BuildInputMapping();
    void OnMove(const FInputActionValue& Value);
    void StartPrecisionWalk();
    void StopPrecisionWalk();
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
    const AABClimbableLedge* FindLedge(double& Side, bool& bUpper) const;
    FVector LedgeHangAt(const AABClimbableLedge& Ledge, double Side) const;
    bool TryLedge();
    bool FindMantleLanding(const AABClimbableLedge& Ledge, FVector& Corner, FVector& End) const;
    void ClimbOverLedge();
    void ReleaseLedge();
    void TickLedge();
    void TickTraversalStep(float DeltaSeconds);
    void StartTraversalStep(EABTraversalTake Take, const FVector& End, double Seconds);
    void StartTraversalStep(EABTraversalTake Take, const FVector& Corner, const FVector& End, double Seconds);
    void TickLadder(float DeltaSeconds);
    void PlayTraversalSound(bool bGrab) const;

    UPROPERTY(Transient)
    TObjectPtr<UInputMappingContext> Mapping;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> MoveAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> JumpAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> InteractAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> PrecisionWalkAction;

    UPROPERTY(VisibleAnywhere, Category="Party")
    TObjectPtr<UABFieldAppearance> FieldAppearance;

    TWeakObjectPtr<UEnhancedInputLocalPlayerSubsystem> AppliedSubsystem;
    TOptional<double> HeldMoveYaw;
    TWeakObjectPtr<AABTraversalLadder> ActiveLadder;
    TWeakObjectPtr<const AABClimbableLedge> ActiveLedge;
    FVector2D TraversalInput = FVector2D::ZeroVector;
    double LedgeSide = 0.0;
    double LedgeStepStart = 0.0;
    double LastClimbDirection = 0.0;
    double TraversalClock = 0.0;
    double ReleasedTime = 0.0;
    struct FTraversalStep
    {
        EABTraversalTake Take = EABTraversalTake::None;
        FVector Start = FVector::ZeroVector;
        FVector Corner = FVector::ZeroVector;
        FVector End = FVector::ZeroVector;
        double Junction = 0.0;
        double Seconds = 1.0;
        double Elapsed = 0.0;
    } TraversalStep;
    FVector MantlePeak = FVector::ZeroVector;
    FVector MantleTarget = FVector::ZeroVector;
    bool bMantling = false;
    bool bPrecisionWalking = false;
    TOptional<FTransform> SafeGround;
    TOptional<double> FallStartHeight;
    TOptional<double> JumpStartHeight;
};
