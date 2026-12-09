#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "ABCameraProfile.h"
#include "ABCameraManager.generated.h"

class AABCameraZone;

UCLASS(Blueprintable)
class AETHERBOUND_API AABCameraManager : public APlayerCameraManager
{
    GENERATED_BODY()

public:
    AABCameraManager();
    void ResetFraming();

protected:
    virtual void UpdateViewTargetInternal(FTViewTarget& OutVT, float DeltaTime) override;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Camera")
    FABCameraSettings DefaultSettings;

private:
    const AABCameraZone* FindCameraZone(const APawn& Pawn) const;
    FVector ResolveCollision(const APawn& Pawn, const FVector& Focus, const FVector& Desired) const;

    TWeakObjectPtr<APawn> FramedPawn;
    FVector SmoothedLocation = FVector::ZeroVector;
    FQuat SmoothedRotation = FQuat::Identity;
    float SmoothedFOV = 30.0f;
};
