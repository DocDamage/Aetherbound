#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "ABPlayerController.generated.h"

class UPrimitiveComponent;

UCLASS()
class AETHERBOUND_API AABPlayerController : public APlayerController
{
    GENERATED_BODY()

public:
    AABPlayerController();

    virtual void UpdateHiddenComponents(const FVector& ViewLocation,
        TSet<FPrimitiveComponentId>& HiddenComponents) override;

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Camera")
    bool IsComponentHiddenFromCamera(const UPrimitiveComponent* Component);
};
