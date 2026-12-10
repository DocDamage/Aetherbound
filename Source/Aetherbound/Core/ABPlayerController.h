#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "ABPlayerController.generated.h"

class UPrimitiveComponent;
class AABBuildingDoor;
class ULevelStreamingDynamic;
class UABBuildingSaveGame;
class AABRoomLamp;
class AABTravelExit;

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

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Buildings")
    AABBuildingDoor* FindBuildingDoor() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Buildings")
    AABRoomLamp* FindInteriorLamp() const;

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Buildings")
    void InteractWithBuilding();

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Travel")
    AABTravelExit* FindTravelExit() const;

    void Interact();
    bool IsInBuildingInterior() const { return Interior != nullptr && ExteriorDoor.IsValid(); }

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Buildings")
    bool HasVisitedBuilding(FName BuildingId) const;

protected:
    virtual void BeginPlay() override;

private:
    UFUNCTION()
    void EnterLoadedInterior();

    bool ArriveAtDoor(const AABBuildingDoor& Door);
    void ReleaseInterior();
    FString GetBuildingSaveSlot() const;
    void RecordBuildingVisit(FName BuildingId);
    void SaveBuildingChanges();

    UPROPERTY(Transient)
    TObjectPtr<ULevelStreamingDynamic> Interior;

    UPROPERTY(Transient)
    TObjectPtr<UABBuildingSaveGame> BuildingSave;

    TWeakObjectPtr<AABBuildingDoor> ExteriorDoor;
    FTimerHandle InteriorLoadTimeout;
    bool bBuildingSaveDirty = false;
};
