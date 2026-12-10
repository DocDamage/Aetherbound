#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABTraversalLift.generated.h"

class ACharacter;
class UStaticMeshComponent;

UCLASS(Blueprintable)
class AETHERBOUND_API AABTraversalLift : public AActor
{
    GENERATED_BODY()

public:
    AABTraversalLift();
    virtual void Tick(float DeltaSeconds) override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Lift")
    TObjectPtr<UStaticMeshComponent> Platform;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Lift")
    TObjectPtr<UStaticMeshComponent> UpperGate;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Lift", meta=(ClampMin="120"))
    double Rise = 1100.0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Lift", meta=(ClampMin="1"))
    double Speed = 240.0;

    // Locations of the side call stations, relative to the fixed lift origin.
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Lift")
    FVector LowerCall = FVector(-200, 0, 0);

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Lift")
    FVector UpperCall = FVector(200, 0, 1100);

    FText Prompt(const ACharacter& Character) const;
    bool TryUse(const ACharacter& Character);

    UFUNCTION(BlueprintPure, Category="Lift")
    bool IsMoving() const { return bMoving; }

protected:
    virtual void BeginPlay() override;

private:
    bool IsRider(const ACharacter& Character) const;
    bool FindCall(const ACharacter& Character, bool& bUpperCall) const;
    void UpdateGate();

    double LowerPlatformHeight = 0.0;
    bool bAtUpperStop = false;
    bool bTargetUpper = false;
    bool bMoving = false;
};
