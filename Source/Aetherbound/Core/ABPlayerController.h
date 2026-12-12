#pragma once

#include "CoreMinimal.h"
#include "../Combat/ABCatacombsQuest.h"
#include "../World/ABWaystation.h"
#include "GameFramework/PlayerController.h"
#include "ABPlayerController.generated.h"

class UPrimitiveComponent;
class USceneComponent;
class UUserWidget;
class AABBuildingDoor;
class AABDiscoveryMarker;
class ULevelStreamingDynamic;
class UABBuildingSaveGame;
class AABRoomLamp;
class AABTravelExit;
class AABTownResident;
class AABOpeningGathering;
class AABPartyBattleEncounter;
class UABPartyInventory;
class AABPartyShop;
class UABPartyBattleComponent;
enum class EABPartyBattleOutcome : uint8;
struct FABDiscoveryEntry;
struct FABGearLoadout;
struct FABGearStats;
struct FABGearItem;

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
    bool InteractWithBuilding();

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Buildings")
    FText GetBuildingInteractionPrompt() const;

    bool CanUseBuildingInteraction(const AActor& Target) const;
    void PerformBuildingInteraction(AActor& Target);

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Residents")
    AABTownResident* FindTownResident() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Residents")
    AABTownResident* GetActiveResident() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Residents")
    FText GetResidentReply() const { return ResidentReply; }

    int32 GetResidentTopic() const { return ResidentTopic; }
    bool CanTalkToResident(const AABTownResident& Resident) const;
    void OpenResidentConversation(AABTownResident& Resident);

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Travel")
    AABTravelExit* FindTravelExit() const;

    UFUNCTION(Exec)
    void ToggleRoutePing();

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Compass")
    bool IsCompassVisible() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Compass")
    FName GetRoutePingId() const;
    TArray<AABTravelExit*> GetMapRoutes() const;
    bool SelectMapRoute(FName ExitId);


    UFUNCTION(BlueprintPure, Category = "Aetherbound|Waystation")
    AABWaystation* FindWaystation() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Waystation")
    FName GetCheckpointArrival() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Waystation")
    EABCourierProgress GetCourierProgress() const;

    bool CanUseTravelExit(const AABTravelExit& Exit) const;
    FText GetWaystationNotice() const;

    UFUNCTION(BlueprintPure, Category="Aetherbound|Party")
    bool IsFieldSelectionOpen() const { return bFieldSelectionOpen; }

    UFUNCTION(BlueprintPure, Category="Aetherbound|Party")
    FName GetFieldRepresentative() const;
    TArray<FName> GetBattlePositionOrder() const;
    bool SetBattlePositionOrder(const TArray<FName>& Order);

    UFUNCTION(BlueprintPure, Category="Aetherbound|Party")
    bool HasCompletedOpening() const;

    UFUNCTION(BlueprintPure, Category="Aetherbound|Party")
    AABOpeningGathering* FindOpeningGathering() const;

    UFUNCTION(BlueprintPure, Category="Aetherbound|Party")
    AABPartyBattleEncounter* FindPartyEncounter() const;
    FText DescribePartyEncounter(const AABPartyBattleEncounter& Encounter) const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Party")
    bool HasClearedPartyEncounter(FName EncounterId) const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Gear")
    int32 GetPartyGold() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Party")
    int32 GetPartyExperience() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Party")
    int32 GetPartyRank() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Gear")
    FName GetEquippedGear(FName Warrior, bool bWeapon) const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Gear")
    FName GetEquippedOffHand(FName Warrior) const;
    FABGearLoadout GetGearLoadout(FName Warrior) const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Gear")
    bool IsEquipmentOpen() const { return bEquipmentOpen; }

    FABGearStats GetBattleGear(FName Warrior) const;
    AABPartyShop* FindPartyShop() const;
    FText DescribePartyShop(const AABPartyShop& Shop) const;
    TArray<FName> GetShopBuybackItems() const;
    int32 GetShopBuybackPrice(FName ItemId) const;
    bool IsGearEquippedByParty(FName ItemId) const;
    FText SellShopGear(FName ItemId);
    FText BuyBackShopGear(FName ItemId);
    FText GetEquipmentTitle() const;
    bool IsShopping() const { return bShopping; }
    bool IsSelectingOffHand() const { return bGearOffHand; }
    int32 GetGearCursor() const { return GearCursor; }
    int32 GetGearWarrior() const { return GearWarrior; }
    bool OwnsGear(FName Item) const;
    bool PreviewEquipment(FName Warrior, FName ItemId, bool bOffHand, FABGearStats& Projected, bool& bRemoving) const;
    void ChangeEquipment(FName Warrior, FName Item, bool bOffHand, bool bAllowPurchase = false);
    TArray<const FABGearItem*> GetGearMenuItems() const;

    UFUNCTION(BlueprintPure, Category="Aetherbound|Party")
    UABPartyBattleComponent* GetPartyBattle() const { return PartyBattle; }

    int32 GetFieldSelectionIndex() const { return FieldSelectionIndex; }
    const AABOpeningGathering* GetActiveOpeningGathering() const;
    bool IsPartyInputModal() const;
    bool ConfirmPartyFromJump();

    UFUNCTION(BlueprintPure, Category="Aetherbound|Catacombs")
    EABCatacombsProgress GetCatacombsProgress() const;

    UFUNCTION(BlueprintPure, Category="Aetherbound|Catacombs")
    AABCatacombsArchive* FindCatacombsArchive() const;

    bool IsCatacombsJournalPage() const { return GetJournalSelection() == CatacombsPageId; }

    void Interact();
    void OpenCampaignMenu();
    void OpenDialogueHistory();
    void RecordDialogueLine(const FText& Speaker, const FText& Line);
    const TArray<TPair<FText, FText>>& GetDialogueHistory() const { return DialogueHistory; }
    bool IsAtTitleScreen() const { return bAtTitleScreen; }
    bool CanContinueCampaign() const;
    bool HasCampaignSaveFile() const;
    bool StartCampaignFromTitle(bool bNewCampaign);
    FText DescribeManualSaveAvailability() const;
    FText DescribeManualSlot() const;
    bool CanWriteManualSave() const;
    bool ManualSlotExists() const;
    FText WriteManualSave();
    FText LoadManualSave();
    bool UsesLargeCampaignMenuText() const { return bLargeCampaignMenuText; }
    bool UsesHighContrastCampaignMenu() const { return bHighContrastCampaignMenu; }
    void SetCampaignAccessibility(bool bLargeText, bool bHighContrast);
    virtual void PreClientTravel(const FString& PendingURL, ETravelType TravelType, bool bIsSeamlessTravel) override;
    void ToggleEquipment();
    bool IsInBuildingInterior() const { return Interior != nullptr && ExteriorDoor.IsValid(); }

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Buildings")
    bool HasVisitedBuilding(FName BuildingId) const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    AABDiscoveryMarker* FindDiscovery() const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    bool HasDiscovered(FName DiscoveryId) const;

    UFUNCTION(BlueprintPure, Category = "Aetherbound|Discoveries")
    int32 GetDiscoveryCount() const;
    int32 GetVisitedBuildingCount() const;
    int32 GetClearedEncounterCount() const;
    int32 GetOwnedGearCount() const;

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
    bool IsIronreachJournalPage() const { return GetJournalSelection() == IronreachPageId; }
    bool IsTidebreakJournalPage() const { return GetJournalSelection() == TidebreakPageId; }
    bool IsNerathisJournalPage() const { return GetJournalSelection() == NerathisPageId; }
    int32 GetJournalPageIndex() const { return JournalPageIndex; }
    int32 GetJournalPageCount() const { return JournalPages.Num(); }
    const FABDiscoveryEntry* GetJournalEntry() const;
    const FABDiscoveryEntry* FindJournalEntry(FName Selection) const;
    void CollectJournalPages(TArray<FName>& Pages, FName& Selection) const;
    bool HasPendingExplorationSave() const { return bExplorationSaveDirty; }

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void OnPossess(APawn* InPawn) override;
    virtual void SetupInputComponent() override;
    virtual void PlayerTick(float DeltaSeconds) override;

private:
    AActor* FindBuildingInteractionTarget() const;
    bool TryTalkToResident();
    void SelectResidentTopic();
    void CloseResidentConversation();
    void SaveResidentMemory();

    UFUNCTION()
    void ReceiveResidentReply(const FString& Reply);

    void UpdateCompass();
    void ClearRoutePing();
    AABTravelExit* FindReachableCompassRoute() const;
    bool TrackCompassRoute(AABTravelExit& Exit);

    UFUNCTION()
    void EnterLoadedInterior();

    bool ArriveAtDoor(const AABBuildingDoor& Door);
    void ReleaseInterior();
    FString GetBuildingSaveSlot() const;
    void RecordBuildingVisit(FName BuildingId);
    void FlushExplorationSave();
    void ReadDiscovery(const AABDiscoveryMarker& Marker);
    void RefreshDiscoveryPresentations();
    void OpenJournal(FName Selection);
    void ToggleJournal();
    void PreviousJournalPage();
    void NextJournalPage();
    void UseWaystation(const AABWaystation& Station, bool bRest);
    void RestAtWaystation();
    void RestoreExplorationTimeAndCheckpoint();
    bool RestoreManualArrival();
    mutable TOptional<FText> CachedManualSlotDescription;
    const FABDiscoveryEntry* GetCourierPage() const;
    const FABDiscoveryEntry* GetIronreachPage() const;
    const FABDiscoveryEntry* GetTidebreakPage() const;
    const FABDiscoveryEntry* GetNerathisPage() const;
    const FABDiscoveryEntry* GetCalamityPage() const;
    void SetWaystationNotice(const FText& Text);
    static const FName CourierPageId;
    static const FName CatacombsPageId;
    static const FName IronreachPageId;
    static const FName TidebreakPageId;
    static const FName NerathisPageId;
    static const FName CalamityPageId;
    const FABDiscoveryEntry* GetCatacombsPage() const;
    bool SaveCatacombsProgress(EABCatacombsProgress Progress);
    void InteractWithCatacombsArchive();
    void RetryCatacombsEncounter();
    void FinishCatacombsEncounter(EABPartyBattleOutcome Outcome, AABPartyBattleEncounter& Encounter);

    bool IsCoastalHometown() const;
    void RestoreOpeningState();
    bool ApplyFieldAppearance(FName Member);
    void ToggleFieldSelection();
    void CancelFieldSelection();
    void AnalyzeBattleTarget();
    void PreviousPartyOption();
    void NextPartyOption();
    void MovePartySelection(int32 Direction);
    void ConfirmPartyOption();
    void CloseFieldSelection();
    bool HandlePartyInteraction();
    void FinishPartyBattle(EABPartyBattleOutcome Outcome, AABPartyBattleEncounter* Encounter);
    void SetPartyMenuMovementLock(bool bLock);
    void UpdateRandomEncounters();
    void CloseEquipment();
    void OpenEquipment(bool bAtShop);
    void ToggleGearHand();
    void PreviousGearWarrior();
    void NextGearWarrior();
    void ConfirmEquipment();
    FName GetCurrentShopKey() const;
    FText TradeShopGear(FName ItemId, bool bBuyback);

    UPROPERTY(VisibleAnywhere, Category="Party")
    TObjectPtr<UABPartyBattleComponent> PartyBattle;

    UPROPERTY(Transient)
    TObjectPtr<UActorComponent> CompassComponent;

    UPROPERTY(Transient)
    TObjectPtr<UUserWidget> CompassWidget;

    UPROPERTY(Transient)
    TObjectPtr<USceneComponent> RoutePingComponent;

    UPROPERTY(Transient)
    TObjectPtr<ULevelStreamingDynamic> Interior;

    UPROPERTY(Transient)
    TObjectPtr<UABBuildingSaveGame> BuildingSave;

    UPROPERTY(VisibleAnywhere, Category="Aetherbound|Party")
    TObjectPtr<UABPartyInventory> PartyInventory;

    TWeakObjectPtr<AABBuildingDoor> ExteriorDoor;
    TWeakObjectPtr<AABTravelExit> CompassRoute;
    TWeakObjectPtr<AABOpeningGathering> OpeningGathering;
    TWeakObjectPtr<AABPartyBattleEncounter> RandomEncounterZone;
    TWeakObjectPtr<AABTownResident> ActiveResident;
    TWeakObjectPtr<AABTownResident> RespondingResident;
    FVector PreviousEncounterPosition = FVector::ZeroVector;
    FTimerHandle InteriorLoadTimeout;
    TArray<FName> JournalPages;
    FText WaystationNotice;
    FText ResidentReply;
    double WaystationNoticeUntil = 0.0;
    int32 JournalPageIndex = 0;
    int32 FieldSelectionIndex = 0;
    int32 GearCursor = 0;
    int32 GearWarrior = 0;
    int32 ResidentTopic = 0;
    double RemainingEncounterDistance = 0.0;
    bool bExplorationSaveDirty = false;
    bool bJournalOpen = false;
    bool bFieldSelectionOpen = false;
    bool bEquipmentOpen = false;
    bool bShopping = false;
    bool bGearOffHand = false;
    bool QueueBootTitleScreen();
    bool bAtTitleScreen = false;
    TArray<TPair<FText, FText>> DialogueHistory;
    void LoadCampaignAccessibility();
    bool bLargeCampaignMenuText = false;
    bool bHighContrastCampaignMenu = false;
    bool bCompassSetupAttempted = false;
    bool bResidentReplyPending = false;
};
