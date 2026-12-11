#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "InteractableInterface.h"
#include "ABBuildingDoor.generated.h"

class UBoxComponent;
class USceneComponent;
class UWorld;

UCLASS(Blueprintable)
class AETHERBOUND_API AABBuildingDoor : public AActor, public IInteractableInterface
{
    GENERATED_BODY()

public:
    AABBuildingDoor();

    FTransform GetArrivalTransform() const;

    virtual bool CanInteract_Implementation(APawn* InteractorPawn) const override;
    virtual void OnInteract_Implementation(APawn* InteractorPawn) override;
    virtual void GetInteractionWidgetInfo_Implementation(APawn* InteractorPawn, FText& OutActionText) const override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Door")
    TObjectPtr<UBoxComponent> InteractionBounds;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Door")
    TObjectPtr<USceneComponent> ArrivalPoint;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door")
    FName BuildingId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door")
    FText BuildingName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door")
    bool bInteriorExit = false;

    // A reciprocal door in the same map, for interiors built inside their exterior.
    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category = "Door")
    TObjectPtr<AABBuildingDoor> LinkedDoor;

    // Exterior-only shells can load a separate furnished room with one interior exit.
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Door")
    TSoftObjectPtr<UWorld> InteriorLevel;
};
