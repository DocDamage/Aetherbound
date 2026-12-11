#pragma once

#include "CoreMinimal.h"
#include "Engine/PointLight.h"
#include "InteractableInterface.h"
#include "ABRoomLamp.generated.h"

class UBoxComponent;

UCLASS()
class AETHERBOUND_API AABRoomLamp : public APointLight, public IInteractableInterface
{
    GENERATED_BODY()

public:
    AABRoomLamp();

    UFUNCTION(BlueprintPure, Category = "Room Lamp")
    bool IsLit() const;

    void SetLit(bool bLit);

    virtual bool CanInteract_Implementation(APawn* InteractorPawn) const override;
    virtual void OnInteract_Implementation(APawn* InteractorPawn) override;
    virtual void GetInteractionWidgetInfo_Implementation(APawn* InteractorPawn, FText& OutActionText) const override;

private:
    UPROPERTY(VisibleAnywhere, Category = "Room Lamp")
    TObjectPtr<UBoxComponent> InteractionBounds;
};
