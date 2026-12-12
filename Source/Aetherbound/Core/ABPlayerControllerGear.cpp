#include "ABPlayerController.h"

#include "ABShopStock.h"

#include "../Audio/ABAudioSubsystem.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "../Movement/ABExplorer.h"
#include "../Party/ABFieldAppearance.h"
#include "../Party/ABPartyGear.h"
#include "../Party/ABPartyInventory.h"
#include "../Party/ABPartyShop.h"
#include "../World/ABBuildingSaveGame.h"

#define LOCTEXT_NAMESPACE "ABEquipment"

namespace
{
const TArray<FABFuriousFiveMember>& GearRoster()
{
    return GetDefault<AABFuriousFiveExplorer>()->Roster;
}
bool UsesOffHand(const FABGearItem& Item, bool bOffHand)
{
    return Item.IsShield() || (Item.IsWeapon() && bOffHand);
}

FName& EquipmentSlot(FABGearLoadout& Loadout, const FABGearItem& Item, bool bOffHand)
{
    return UsesOffHand(Item, bOffHand) ? Loadout.OffHand : Item.IsWeapon() ? Loadout.Weapon : Loadout.Armor;
}

void RemoveGearId(FABGearLoadout& Loadout, FName Id)
{
    for (FName* Slot : {&Loadout.Weapon, &Loadout.OffHand, &Loadout.Armor})
    {
        if (*Slot == Id)
        {
            *Slot = NAME_None;
        }
    }
}

FABGearStats CalculateGearStats(const FABGearLoadout& Loadout, int32 Rank)
{
    const int32 RankBonus = Rank - 1;
    FABGearStats Result{RankBonus / 2, RankBonus / 3, RankBonus * 3};
    for (const FName Id : {Loadout.Weapon, Loadout.Armor})
    {
        if (const FABGearItem* Item = ABPartyGear::Find(Id))
        {
            Result.Add(Item->Stats);
        }
    }
    if (const FABGearItem* Secondary = ABPartyGear::Find(Loadout.OffHand))
    {
        Result.Add(Secondary->Stats, Secondary->IsWeapon());
    }
    return Result;
}

}

int32 AABPlayerController::GetPartyGold() const
{
    return BuildingSave ? BuildingSave->PartyGold : 0;
}

int32 AABPlayerController::GetPartyExperience() const
{
    return BuildingSave ? BuildingSave->PartyExperience : 0;
}

int32 AABPlayerController::GetPartyRank() const
{
    constexpr int32 RankThresholds[] = {160, 360, 650, 1030, 1500, 2110, 2850};
    int32 Rank = 1;
    for (const int32 Threshold : RankThresholds)
    {
        if (GetPartyExperience() < Threshold)
        {
            break;
        }
        ++Rank;
    }
    return Rank;
}

bool AABPlayerController::OwnsGear(FName Item) const
{
    return BuildingSave && PartyInventory->Contains(Item);
}

FName AABPlayerController::GetEquippedGear(FName Warrior, bool bWeapon) const
{
    const FABGearLoadout* Loadout = BuildingSave ? BuildingSave->GearLoadouts.Find(Warrior) : nullptr;
    if (!Loadout)
    {
        return NAME_None;
    }
    const FName Id = bWeapon ? Loadout->Weapon : Loadout->Armor;
    const FABGearItem* Item = ABPartyGear::Find(Id);
    return Item && !Item->IsShield() && Item->IsWeapon() == bWeapon &&
        Item->CanEquip(Warrior) && OwnsGear(Id) ? Id : NAME_None;
}

FName AABPlayerController::GetEquippedOffHand(FName Warrior) const
{
    const FABGearLoadout* Loadout = BuildingSave ? BuildingSave->GearLoadouts.Find(Warrior) : nullptr;
    const FABGearItem* Secondary = Loadout ? ABPartyGear::Find(Loadout->OffHand) : nullptr;
    return Secondary && OwnsGear(Secondary->Id) &&
        ABPartyGear::CanEquipOffHand(Warrior, *Secondary, ABPartyGear::Find(GetEquippedGear(Warrior, true)))
        ? Secondary->Id : NAME_None;
}

FABGearLoadout AABPlayerController::GetGearLoadout(FName Warrior) const
{
    return {GetEquippedGear(Warrior, true), GetEquippedGear(Warrior, false), GetEquippedOffHand(Warrior)};
}

FABGearStats AABPlayerController::GetBattleGear(FName Warrior) const
{
    return CalculateGearStats(GetGearLoadout(Warrior), GetPartyRank());
}

bool AABPlayerController::PreviewEquipment(FName Warrior, FName ItemId, bool bOffHand,
    FABGearStats& Projected, bool& bRemoving) const
{
    const FABGearItem* Item = ABPartyGear::Find(ItemId);
    if (!Item || !Item->CanEquip(Warrior))
    {
        return false;
    }

    FABGearLoadout Loadout = GetGearLoadout(Warrior);
    FName& Slot = EquipmentSlot(Loadout, *Item, bOffHand);
    bRemoving = Slot == ItemId;
    if (!bRemoving && UsesOffHand(*Item, bOffHand) &&
        !ABPartyGear::CanEquipOffHand(Warrior, *Item, ABPartyGear::Find(Loadout.Weapon)))
    {
        return false;
    }
    RemoveGearId(Loadout, ItemId);
    if (!bRemoving)
    {
        Slot = ItemId;
    }
    if (const FABGearItem* Secondary = ABPartyGear::Find(Loadout.OffHand);
        Secondary && !ABPartyGear::CanEquipOffHand(Warrior, *Secondary, ABPartyGear::Find(Loadout.Weapon)))
    {
        Loadout.OffHand = NAME_None;
    }
    Projected = CalculateGearStats(Loadout, GetPartyRank());
    return true;
}

AABPartyShop* AABPlayerController::FindPartyShop() const
{
    TArray<AActor*> ShopActors;
    if (const APawn* Explorer = GetPawn())
    {
        Explorer->GetOverlappingActors(ShopActors, AABPartyShop::StaticClass());
    }
    return ShopActors.IsEmpty() ? nullptr : CastChecked<AABPartyShop>(ShopActors[0]);
}

FName AABPlayerController::GetCurrentShopKey() const
{
    const AABPartyShop* Shop = FindPartyShop();
    if (!Shop || (!Shop->RequiredDiscovery.IsNone() && !HasDiscovered(Shop->RequiredDiscovery)))
    {
        return NAME_None;
    }
    const FString Map = UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName());
    return FName(*(Map + TEXT(":") + Shop->GetName()));
}

TArray<FName> AABPlayerController::GetShopBuybackItems() const
{
    TArray<FName> Items;
    const FName Merchant = GetCurrentShopKey();
    if (BuildingSave && !Merchant.IsNone())
    {
        for (const auto& [Id, Entry] : BuildingSave->ShopBuybacks)
        {
            if (Entry.Merchant == Merchant && Entry.Price > 0 && !OwnsGear(Id) && ABPartyGear::Find(Id))
            {
                Items.Add(Id);
            }
        }
        Items.Sort(FNameLexicalLess());
    }
    return Items;
}

int32 AABPlayerController::GetShopBuybackPrice(FName ItemId) const
{
    const FName Merchant = GetCurrentShopKey();
    const FABShopBuybackEntry* Entry = BuildingSave ? BuildingSave->ShopBuybacks.Find(ItemId) : nullptr;
    return Entry && !Merchant.IsNone() && Entry->Merchant == Merchant && Entry->Price > 0 ? Entry->Price : 0;
}

bool AABPlayerController::IsGearEquippedByParty(FName ItemId) const
{
    for (const auto& Member : GearRoster())
    {
        const FABGearLoadout Loadout = GetGearLoadout(Member.MemberId);
        if (ItemId == Loadout.Weapon || ItemId == Loadout.Armor || ItemId == Loadout.OffHand)
        {
            return true;
        }
    }
    return false;
}

FText AABPlayerController::SellShopGear(FName ItemId)
{
    return TradeShopGear(ItemId, false);
}

FText AABPlayerController::BuyBackShopGear(FName ItemId)
{
    return TradeShopGear(ItemId, true);
}

FText AABPlayerController::TradeShopGear(FName ItemId, bool bBuyback)
{
    const FName Merchant = GetCurrentShopKey();
    const FABGearItem* Item = ABPartyGear::Find(ItemId);
    if (!BuildingSave || Merchant.IsNone() || !Item || IsPartyInputModal())
    {
        return LOCTEXT("TradeUnavailable", "Trade is unavailable here.");
    }
    if (bBuyback ? OwnsGear(ItemId) : !OwnsGear(ItemId) || Item->Price <= 0)
    {
        return LOCTEXT("TradeUnavailableItem", "This item is unavailable for trade.");
    }
    if (!bBuyback && IsGearEquippedByParty(ItemId))
    {
        return LOCTEXT("UnequipBeforeSale", "Unequip this item before selling it.");
    }
    const int32 Price = bBuyback ? GetShopBuybackPrice(ItemId) : FMath::Max(1, Item->Price / 2);
    if (Price <= 0)
    {
        return LOCTEXT("BuybackUnavailable", "This merchant has no record of that sale.");
    }
    if (bBuyback && GetPartyGold() < Price)
    {
        return LOCTEXT("BuybackNoGold", "The party needs more gold.");
    }
    if (!bBuyback && GetPartyGold() > 999999 - Price)
    {
        return LOCTEXT("TradeGoldLimit", "The party cannot carry the sale proceeds.");
    }

    TOptional<FABShopBuybackEntry> PriorEntry;
    if (const auto* Entry = BuildingSave->ShopBuybacks.Find(ItemId))
    {
        PriorEntry = *Entry;
    }
    const int32 PriorGold = BuildingSave->PartyGold;
    const double PriorHours = BuildingSave->WorldHours;
    const bool bWasDirty = bExplorationSaveDirty;
    if (bBuyback)
    {
        if (!PartyInventory->Add(ItemId))
        {
            return LOCTEXT("TradeInventoryFailed", "The inventory could not be updated.");
        }
    }
    else
    {
        PartyInventory->Remove(ItemId);
        if (OwnsGear(ItemId))
        {
            return LOCTEXT("TradeInventoryFailed", "The inventory could not be updated.");
        }
    }
    BuildingSave->PartyGold += bBuyback ? -Price : Price;
    if (bBuyback)
    {
        BuildingSave->ShopBuybacks.Remove(ItemId);
    }
    else
    {
        BuildingSave->ShopBuybacks.Add(ItemId, {Merchant, Price});
    }

    bExplorationSaveDirty = true;
    FlushExplorationSave();
    if (bExplorationSaveDirty)
    {
        if (bBuyback)
        {
            PartyInventory->Remove(ItemId);
        }
        else
        {
            PartyInventory->Add(ItemId);
        }
        if (PriorEntry.IsSet())
        {
            BuildingSave->ShopBuybacks.Add(ItemId, PriorEntry.GetValue());
        }
        else
        {
            BuildingSave->ShopBuybacks.Remove(ItemId);
        }
        BuildingSave->PartyGold = PriorGold;
        BuildingSave->WorldHours = PriorHours;
        bExplorationSaveDirty = bWasDirty;
        return LOCTEXT("TradeSaveFailed", "The trade could not be saved. Try again.");
    }

    return FText::Format(bBuyback ? LOCTEXT("BoughtBackItem", "Bought back {0} for {1} gold.")
        : LOCTEXT("SoldItem", "Sold {0} for {1} gold."), Item->Name, Price);
}

FText AABPlayerController::DescribePartyShop(const AABPartyShop& Shop) const
{
    if (Shop.RequiredDiscovery.IsNone() || HasDiscovered(Shop.RequiredDiscovery))
    {
        return Shop.ShopName.IsEmpty()
            ? LOCTEXT("ShopPrompt", "E / West   Browse railway supplies")
            : FText::Format(LOCTEXT("NamedShopPrompt", "E / West   Browse {0}"), Shop.ShopName);
    }
    return Shop.ShopName.IsEmpty()
        ? LOCTEXT("ShopClosed", "The supply shop reopens when the railway is running.")
        : FText::Format(LOCTEXT("NamedShopClosed", "{0} is closed for now."), Shop.ShopName);
}

FText AABPlayerController::GetEquipmentTitle() const
{
    if (!bShopping)
    {
        return LOCTEXT("PartyEquipment", "Party equipment");
    }
    const AABPartyShop* Shop = FindPartyShop();
    return Shop && !Shop->ShopName.IsEmpty() ? Shop->ShopName : LOCTEXT("RailwaySupplies", "Railway supplies");
}

TArray<const FABGearItem*> GetPartyShopStock(const AABPartyShop& Shop, FName Warrior)
{
    TArray<const FABGearItem*> Items;
    for (const FName Id : Shop.StockIds)
    {
        if (const FABGearItem* Item = ABPartyGear::Find(Id); Item && Item->Price > 0)
        {
            Items.AddUnique(Item);
        }
    }
    for (const FABGearItem& Item : ABPartyGear::Catalog())
    {
        const bool bRailwayStock = Shop.StockIds.IsEmpty() && Item.Id.ToString().StartsWith(TEXT("ironreach."));
        const bool bImportedStock = Item.MinimumRank >= Shop.ImportedMinRank &&
            Item.MinimumRank <= Shop.ImportedMaxRank && Item.Id.ToString().StartsWith(TEXT("gear.")) &&
            (Warrior.IsNone() || Item.CanEquip(Warrior));
        if (Item.Price > 0 && (bRailwayStock || bImportedStock))
        {
            Items.AddUnique(&Item);
        }
    }
    return Items;
}

TArray<const FABGearItem*> AABPlayerController::GetGearMenuItems() const
{
    if (bShopping)
    {
        const AABPartyShop* Shop = FindPartyShop();
        const FName Warrior = GearRoster().IsValidIndex(GearWarrior) ? GearRoster()[GearWarrior].MemberId : NAME_None;
        return Shop ? GetPartyShopStock(*Shop, Warrior) : TArray<const FABGearItem*>{};
    }
    TArray<const FABGearItem*> Items;
    for (const FABGearItem& Item : ABPartyGear::Catalog())
    {
        if (OwnsGear(Item.Id))
        {
            Items.Add(&Item);
        }
    }
    return Items;
}

void AABPlayerController::ToggleEquipment()
{
    if (bEquipmentOpen)
    {
        CloseEquipment();
        return;
    }
    if (!IsJournalAvailable() || IsJournalOpen() || IsPartyInputModal() ||
        (IsCoastalHometown() && !HasCompletedOpening()))
    {
        return;
    }
    if (const AABExplorer* Explorer = Cast<AABExplorer>(GetPawn());
        Explorer && Explorer->IsTraversing())
    {
        return;
    }
    OpenEquipment(false);
}

void AABPlayerController::OpenEquipment(bool bAtShop)
{
    if (!BuildingSave || GearRoster().IsEmpty())
    {
        return;
    }
    bEquipmentOpen = true;
    bShopping = bAtShop;
    bGearOffHand = false;
    GearCursor = 0;
    GearWarrior = 0;
    SetPartyMenuMovementLock(true);
    SetWaystationNotice(FText::GetEmpty());
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->PlayEffect(TEXT("UI"), TEXT("basic_confirm"), {}, 0.35f);
        if (bAtShop)
        {
            Audio->SetMusic(EABMusic::Shop);
        }
    }
}

void AABPlayerController::ToggleGearHand()
{
    if (bEquipmentOpen)
    {
        bGearOffHand = !bGearOffHand;
    }
}

void AABPlayerController::CloseEquipment()
{
    if (bEquipmentOpen)
    {
        if (bShopping)
        {
            if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
            {
                Audio->SetMusic(EABMusic::Explore);
            }
        }
        bEquipmentOpen = false;
        bShopping = false;
        SetPartyMenuMovementLock(false);
    }
}

void AABPlayerController::PreviousGearWarrior()
{
    if (bEquipmentOpen)
    {
        GearWarrior = (GearWarrior + GearRoster().Num() - 1) % GearRoster().Num();
        GearCursor = FMath::Clamp(GearCursor, 0, FMath::Max(0, GetGearMenuItems().Num() - 1));
    }
}

void AABPlayerController::NextGearWarrior()
{
    if (bEquipmentOpen)
    {
        GearWarrior = (GearWarrior + 1) % GearRoster().Num();
        GearCursor = FMath::Clamp(GearCursor, 0, FMath::Max(0, GetGearMenuItems().Num() - 1));
    }
}

void AABPlayerController::ConfirmEquipment()
{
    const auto Items = GetGearMenuItems();
    if (Items.IsValidIndex(GearCursor) && GearRoster().IsValidIndex(GearWarrior))
    {
        ChangeEquipment(GearRoster()[GearWarrior].MemberId, Items[GearCursor]->Id, bGearOffHand, bShopping);
    }
}

void AABPlayerController::ChangeEquipment(FName Warrior, FName ItemId, bool bOffHand, bool bAllowPurchase)
{
    const FABGearItem* Selection = ABPartyGear::Find(ItemId);
    const FABFuriousFiveMember* SelectedMember = GearRoster().FindByPredicate(
        [Warrior](const FABFuriousFiveMember& Entry) { return Entry.MemberId == Warrior; });
    if (!Selection || !SelectedMember || !BuildingSave)
    {
        return;
    }
    const FABGearItem& Item = *Selection;
    if (!Item.CanEquip(Warrior))
    {
        SetWaystationNotice(Item.IsShield()
            ? LOCTEXT("ShieldUsers", "Tamsin and Brask can equip shields.")
            : FText::Format(LOCTEXT("WrongWeapon", "{0} trains with {1}."),
                SelectedMember->DisplayName, ABPartyGear::WeaponFamily(Warrior).ToLower()));
        return;
    }
    const bool bUseOffHand = UsesOffHand(Item, bOffHand);
    const FName Equipped = bUseOffHand ? GetEquippedOffHand(Warrior) : GetEquippedGear(Warrior, Item.IsWeapon());
    const bool bRemove = Equipped == Item.Id;
    if (bUseOffHand && !bRemove &&
        !ABPartyGear::CanEquipOffHand(Warrior, Item, ABPartyGear::Find(GetEquippedGear(Warrior, true))))
    {
        SetWaystationNotice(Item.IsShield()
            ? LOCTEXT("ShieldRequiresOneHand", "Equip a one-handed weapon before using a shield.")
            : LOCTEXT("PairRequiresTwoWeapons", "Equip two different pairable weapons to dual wield."));
        return;
    }
    const bool bBuy = !OwnsGear(Item.Id);
    if (bBuy && bAllowPurchase)
    {
        const AABPartyShop* Shop = FindPartyShop();
        if (!Shop || (!Shop->RequiredDiscovery.IsNone() && !HasDiscovered(Shop->RequiredDiscovery)) ||
            !GetPartyShopStock(*Shop, Warrior).Contains(&Item))
        {
            SetWaystationNotice(LOCTEXT("ShopStockUnavailable", "This item is unavailable at the current shop."));
            return;
        }
    }
    if (bBuy && GetPartyRank() < Item.MinimumRank)
    {
        SetWaystationNotice(FText::Format(LOCTEXT("InsufficientRank", "{0} requires party rank {1}."), Item.Name, Item.MinimumRank));
        return;
    }
    if (bBuy && (!bAllowPurchase || GetPartyGold() < Item.Price))
    {
        SetWaystationNotice(LOCTEXT("InsufficientGold", "The party needs more gold."));
        return;
    }
    if (bBuy && !PartyInventory->Add(Item.Id))
    {
        SetWaystationNotice(LOCTEXT("InventoryPurchaseFailed", "The equipment could not be added to the party inventory."));
        return;
    }

    const int32 PriorGold = BuildingSave->PartyGold;
    const double PriorHours = BuildingSave->WorldHours;
    const bool bWasDirty = bExplorationSaveDirty;
    const auto PriorLoadouts = BuildingSave->GearLoadouts;
    if (bBuy)
    {
        BuildingSave->PartyGold -= Item.Price;
    }
    for (auto& [Member, Loadout] : BuildingSave->GearLoadouts)
    {
        RemoveGearId(Loadout, Item.Id);
    }
    FABGearLoadout& Loadout = BuildingSave->GearLoadouts.FindOrAdd(Warrior);
    if (!bRemove)
    {
        EquipmentSlot(Loadout, Item, bOffHand) = Item.Id;
    }
    for (auto& [Member, MemberLoadout] : BuildingSave->GearLoadouts)
    {
        // Moving the primary weapon to another slot can invalidate its previous pairing.
        MemberLoadout.OffHand = GetEquippedOffHand(Member);
    }
    bExplorationSaveDirty = true;
    FlushExplorationSave();
    if (bExplorationSaveDirty)
    {
        BuildingSave->PartyGold = PriorGold;
        BuildingSave->WorldHours = PriorHours;
        BuildingSave->GearLoadouts = PriorLoadouts;
        if (bBuy)
        {
            PartyInventory->Remove(Item.Id);
        }
        bExplorationSaveDirty = bWasDirty;
        SetWaystationNotice(LOCTEXT("GearSaveFailed", "The equipment change could not be saved. Try again."));
        return;
    }
    SetWaystationNotice(bRemove ? LOCTEXT("GearRemoved", "Equipment returned to the shared inventory.")
                                : FText::Format(LOCTEXT("GearEquipped", "{0} equipped {1}."),
                                    SelectedMember->DisplayName, Item.Name));
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->PlayEffect(bBuy ? TEXT("Item") : TEXT("UI"), bBuy ? TEXT("_coin_") : TEXT("_gear_select_"), {}, 0.48f);
    }
    if (AABExplorer* Explorer = Cast<AABExplorer>(GetPawn()))
    {
        UABFieldAppearance* Appearance = Explorer->GetFieldAppearance();
        Appearance->ApplyGear(GetGearLoadout(Appearance->GetMemberId()));
    }
}

#undef LOCTEXT_NAMESPACE
