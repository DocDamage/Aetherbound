#pragma once

#include "CoreMinimal.h"
#include "../World/ABWaystation.h"
#include "GameFramework/PlayerController.h"
#include "ABPlayerController.generated.h"

class UPrimitiveComponent;
class AABBuildingDoor;
class AABDiscoveryMarker;
class ULevelStreamingDynamic;
class UABBuildingSaveGame;
class AABRoomLamp;
class AABTravelExit;
struct FABDiscoveryEntry;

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

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Waystation")
    AABWaystation* FindWaystation() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Waystation")
    FName GetCheckpointArrival() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Waystation")
    EABCourierProgress GetCourierProgress() const;

    bool CanUseTravelExit(const AABTravelExit& Exit) const;
    FText GetWaystationNotice() const;

    void Interact();
    bool IsInBuildingInterior() const { return Interior != nullptr && ExteriorDoor.IsValid(); }

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Buildings")
    bool HasVisitedBuilding(FName BuildingId) const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    AABDiscoveryMarker* FindDiscovery() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    bool HasDiscovered(FName DiscoveryId) const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    int32 GetDiscoveryCount() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    int32 GetEldervaleTrailCount() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    int32 GetEldervaleTrailTotal() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    bool IsJournalOpen() const { return bJournalOpen; }

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    FName GetJournalSelection() const;

    bool IsJournalAvailable() const;
    bool IsCourierJournalPage() const { return GetJournalSelection() == CourierPageId; }
    int32 GetJournalPageIndex() const { return JournalPageIndex; }
    int32 GetJournalPageCount() const { return JournalPages.Num(); }
    const FABDiscoveryEntry* GetJournalEntry() const;
    bool HasPendingExplorationSave() const { return bExplorationSaveDirty; }

protected:
    virtual void BeginPlay() override;
    virtual void SetupInputComponent() override;

private:
    UFUNCTION()
    void EnterLoadedInterior();

    bool ArriveAtDoor(const AABBuildingDoor& Door);
    void ReleaseInterior();
    FString GetBuildingSaveSlot() const;
    void RecordBuildingVisit(FName BuildingId);
    void FlushExplorationSave();
    void ReadDiscovery(const AABDiscoveryMarker& Marker);
    void OpenJournal(FName Selection);
    void ToggleJournal();
    void PreviousJournalPage();
    void NextJournalPage();
    void UseWaystation(const AABWaystation& Station, bool bRest);
    void RestAtWaystation();
    void RestoreExplorationTimeAndCheckpoint();
    const FABDiscoveryEntry* GetCourierPage() const;
    void SetWaystationNotice(const FText& Text);
    static const FName CourierPageId;

    UPROPERTY(Transient)
    TObjectPtr<ULevelStreamingDynamic> Interior;

    UPROPERTY(Transient)
    TObjectPtr<UABBuildingSaveGame> BuildingSave;

    TWeakObjectPtr<AABBuildingDoor> ExteriorDoor;
    FTimerHandle InteriorLoadTimeout;
    TArray<FName> JournalPages;
    FText WaystationNotice;
    double WaystationNoticeUntil = 0.0;
    int32 JournalPageIndex = 0;
    bool bExplorationSaveDirty = false;
    bool bJournalOpen = false;
};
