#pragma once

#include "Components/ActorComponent.h"
#include "ABPartyInventory.generated.h"

/** Shared equipment inventory. Campaign saves store stable catalogue IDs. */
UCLASS()
class UABPartyInventory : public UActorComponent
{
    GENERATED_BODY()

public:
    void RestoreFromSave(const TSet<FName>& SavedIds);
    TSet<FName> GetSavedIds() const;
    bool Contains(FName Id) const;
    bool Add(FName Id);
    void Remove(FName Id);

private:
    UPROPERTY(Transient)
    TObjectPtr<UActorComponent> AdvancedInventory;

    UPROPERTY(Transient)
    TMap<FName, TObjectPtr<UObject>> ItemDefinitions;

    // Includes preserved IDs from saves made with catalogue entries unavailable in this build.
    TSet<FName> PortableIds;
};
