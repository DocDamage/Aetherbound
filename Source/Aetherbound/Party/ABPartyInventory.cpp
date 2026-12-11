#include "ABPartyInventory.h"

#include "ABPartyGear.h"
#include "GameFramework/Actor.h"

#if AB_WITH_ADVANCED_INVENTORY
#include "InventoryComponent.h"
#include "ItemData.h"
#include "ItemInstance.h"

DEFINE_LOG_CATEGORY_STATIC(LogABPartyInventory, Log, All);
#endif

void UABPartyInventory::RestoreFromSave(const TSet<FName>& SavedIds)
{
    check(!AdvancedInventory && ItemDefinitions.IsEmpty());
    PortableIds = SavedIds;
#if AB_WITH_ADVANCED_INVENTORY
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority())
    {
        return;
    }
    UInventoryComponent* Backend = NewObject<UInventoryComponent>(Owner, TEXT("AdvancedPartyInventory"), RF_Transient);
    // One catalogue item occupies one slot in the shared inventory. Only the host owns this collection.
    Backend->GridRows = FMath::Max(1, FMath::DivideAndRoundUp(ABPartyGear::Catalog().Num(), Backend->GridColumns));
    Backend->SetIsReplicated(false);
    Owner->AddInstanceComponent(Backend);
    Backend->RegisterComponent();
    AdvancedInventory = Backend;

    TArray<FName> OrderedIds = SavedIds.Array();
    OrderedIds.Sort(FNameLexicalLess());
    for (const FName Id : OrderedIds)
    {
        if (!ABPartyGear::Find(Id))
        {
            continue;
        }
        PortableIds.Remove(Id);
        if (!Add(Id))
        {
            UE_LOG(LogABPartyInventory, Warning, TEXT("Could not restore %s into Advanced Inventory; using the portable save"),
                *Id.ToString());
            AdvancedInventory = nullptr;
            Backend->DestroyComponent();
            ItemDefinitions.Reset();
            PortableIds = SavedIds;
            return;
        }
    }
    UE_LOG(LogABPartyInventory, Verbose, TEXT("Restored Advanced Inventory with %d catalogue items"), Backend->GetAllItems().Num());
#endif
}

TSet<FName> UABPartyInventory::GetSavedIds() const
{
    TSet<FName> Saved = PortableIds;
#if AB_WITH_ADVANCED_INVENTORY
    if (const UInventoryComponent* Backend = Cast<UInventoryComponent>(AdvancedInventory))
    {
        for (const auto& [Id, Definition] : ItemDefinitions)
        {
            if (Backend->FindFirstInstanceByData(CastChecked<UItemData>(Definition)))
            {
                Saved.Add(Id);
            }
        }
    }
#endif
    return Saved;
}

bool UABPartyInventory::Contains(FName Id) const
{
#if AB_WITH_ADVANCED_INVENTORY
    if (const UInventoryComponent* Backend = Cast<UInventoryComponent>(AdvancedInventory))
    {
        if (const TObjectPtr<UObject>* Definition = ItemDefinitions.Find(Id))
        {
            return Backend->FindFirstInstanceByData(CastChecked<UItemData>(*Definition)) != nullptr;
        }
    }
#endif
    return PortableIds.Contains(Id);
}

bool UABPartyInventory::Add(FName Id)
{
    const FABGearItem* Item = ABPartyGear::Find(Id);
    if (!Item || Contains(Id))
    {
        return false;
    }
#if AB_WITH_ADVANCED_INVENTORY
    if (UInventoryComponent* Backend = Cast<UInventoryComponent>(AdvancedInventory))
    {
        TObjectPtr<UObject>& Definition = ItemDefinitions.FindOrAdd(Id);
        if (!Definition)
        {
            UItemData* Data = NewObject<UItemData>(Backend, NAME_None, RF_Transient);
            Data->ItemName = Item->Name;
            Definition = Data;
        }
        UItemData* Data = CastChecked<UItemData>(Definition);
        int32 Column = 0;
        int32 Row = 0;
        bool bRotated = false;
        // The plugin's general AddItem assigns a slot index that clears the grid position.
        return Backend->FindFirstEmptySpace(Data, Column, Row, bRotated) &&
            Backend->AddItemAtGrid(Data, Column, Row, bRotated);
    }
#endif
    PortableIds.Add(Id);
    return true;
}

void UABPartyInventory::Remove(FName Id)
{
#if AB_WITH_ADVANCED_INVENTORY
    if (UInventoryComponent* Backend = Cast<UInventoryComponent>(AdvancedInventory))
    {
        if (const TObjectPtr<UObject>* Definition = ItemDefinitions.Find(Id))
        {
            if (UItemInstance* Instance = Backend->FindFirstInstanceByData(CastChecked<UItemData>(*Definition)))
            {
                ensure(Backend->RemoveItem(Instance, 1));
            }
        }
    }
#endif
    PortableIds.Remove(Id);
}
