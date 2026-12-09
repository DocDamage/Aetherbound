#pragma once

#include "CoreMinimal.h"
#include "Engine/PointLight.h"
#include "ABRoomLamp.generated.h"

class UBoxComponent;

UCLASS()
class AETHERBOUND_API AABRoomLamp : public APointLight
{
    GENERATED_BODY()

public:
    AABRoomLamp();

    UFUNCTION(BlueprintPure, Category = "Room Lamp")
    bool IsLit() const;

    void SetLit(bool bLit);

private:
    UPROPERTY(VisibleAnywhere, Category = "Room Lamp")
    TObjectPtr<UBoxComponent> InteractionBounds;
};
