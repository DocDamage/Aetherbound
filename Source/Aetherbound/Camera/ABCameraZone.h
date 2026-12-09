#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABCameraProfile.h"
#include "ABCameraZone.generated.h"

class UBoxComponent;
class UCameraComponent;

UCLASS(Blueprintable)
class AETHERBOUND_API AABCameraZone : public AActor
{
    GENERATED_BODY()

public:
    AABCameraZone();

    const FABCameraSettings& GetSettings() const;
    const UCameraComponent& GetFixedCamera() const { return *FixedCamera; }

    UFUNCTION(BlueprintCallable, Category = "Camera")
    void ConfigurePawnOverlap();

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Camera")
    FName ZoneId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Camera")
    int32 Priority = 0;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
    TObjectPtr<UBoxComponent> Bounds;

protected:
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
    TObjectPtr<UCameraComponent> FixedCamera;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Camera")
    TObjectPtr<UABCameraProfile> Profile;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Camera", meta = (EditCondition = "Profile == nullptr"))
    FABCameraSettings LocalSettings;
};
