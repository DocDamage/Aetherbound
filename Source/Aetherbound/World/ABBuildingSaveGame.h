#pragma once

#include "CoreMinimal.h"
#include "../Combat/ABCatacombsQuest.h"
#include "../Party/ABPartyGear.h"
#include "ABDiscoveryMarker.h"
#include "ABWaystation.h"
#include "CometforgeMemorySaveGame.h"
#include "GameFramework/SaveGame.h"
#include "ABBuildingSaveGame.generated.h"

USTRUCT()
struct FABShopBuybackEntry
{
    GENERATED_BODY()

    UPROPERTY(SaveGame)
    FName Merchant;

    UPROPERTY(SaveGame)
    int32 Price = 0;
};

UCLASS()
class AETHERBOUND_API UABBuildingSaveGame : public USaveGame
{
    GENERATED_BODY()

public:
    UPROPERTY(SaveGame)
    TSet<FName> VisitedBuildings;

    UPROPERTY(SaveGame)
    TSet<FName> UnlitBuildingLamps;

    UPROPERTY(SaveGame)
    TMap<FName, FABDiscoveryEntry> Discoveries;

    UPROPERTY(SaveGame)
    double WorldHours = -1.0;

    UPROPERTY(SaveGame)
    FString CheckpointMap;

    UPROPERTY(SaveGame)
    FName CheckpointArrival;

    UPROPERTY(SaveGame)
    FString ManualMap;

    UPROPERTY(SaveGame)
    FTransform ManualPosition;

    UPROPERTY(SaveGame)
    EABCourierProgress CourierProgress = EABCourierProgress::Unstarted;

    UPROPERTY(SaveGame)
    EABCatacombsProgress CatacombsProgress = EABCatacombsProgress::NotStarted;

    UPROPERTY(SaveGame)
    FName FieldRepresentative;

    UPROPERTY(SaveGame)
    TArray<FName> BattlePositionOrder;

    UPROPERTY(SaveGame)
    bool bOpeningGathered = false;

    UPROPERTY(SaveGame)
    TSet<FName> ClearedPartyEncounters;

    UPROPERTY(SaveGame)
    int32 PartyGold = 0;

    UPROPERTY(SaveGame)
    int32 PartyExperience = 0;

    UPROPERTY(SaveGame)
    TSet<FName> OwnedGear;

    UPROPERTY(SaveGame)
    TMap<FName, FABGearLoadout> GearLoadouts;

    UPROPERTY(SaveGame)
    TMap<FName, FABShopBuybackEntry> ShopBuybacks;

    UPROPERTY(SaveGame)
    FCometforgeMemorySnapshot ResidentMemory;
};
