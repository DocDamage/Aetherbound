#include "ABPlayerController.h"

#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "../Movement/ABExplorer.h"
#include "../Party/ABPartyGear.h"
#include "../Party/ABPartyShop.h"
#include "../World/ABBuildingSaveGame.h"

#define LOCTEXT_NAMESPACE "ABEquipment"

namespace
{
const TArray<FABFuriousFiveMember>& GearRoster()
{
    return GetDefault<AABFuriousFiveExplorer>()->Roster;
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
    return BuildingSave && BuildingSave->OwnedGear.Contains(Item);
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
    return Item && Item->IsWeapon() == bWeapon && Item->CanEquip(Warrior) && OwnsGear(Id) ? Id : NAME_None;
}

FABGearStats AABPlayerController::GetBattleGear(FName Warrior) const
{
    const int32 RankBonus = GetPartyRank() - 1;
    FABGearStats Result{RankBonus / 2, RankBonus / 3, RankBonus * 3};
    for (bool bWeapon : {true, false})
    {
        if (const FABGearItem* Item = ABPartyGear::Find(GetEquippedGear(Warrior, bWeapon)))
        {
            Result.Power += Item->Stats.Power;
            Result.Armor += Item->Stats.Armor;
            Result.Health += Item->Stats.Health;
        }
    }
    return Result;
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

TArray<const FABGearItem*> AABPlayerController::GetGearMenuItems() const
{
    TArray<const FABGearItem*> Items;
    const AABPartyShop* Shop = bShopping ? FindPartyShop() : nullptr;
    for (const FABGearItem& Item : ABPartyGear::Catalog())
    {
        const bool bInStock = Shop && Item.Price > 0 && (Shop->StockIds.IsEmpty()
            ? Item.Id.ToString().StartsWith(TEXT("ironreach."))
            : Shop->StockIds.Contains(Item.Id));
        if (bShopping ? bInStock : OwnsGear(Item.Id))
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
        Explorer && (Explorer->IsOnLadder() || Explorer->IsMantling()))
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
    GearCursor = 0;
    GearWarrior = 0;
    SetPartyMenuMovementLock(true);
    SetWaystationNotice(FText::GetEmpty());
}

void AABPlayerController::CloseEquipment()
{
    if (bEquipmentOpen)
    {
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
    }
}

void AABPlayerController::NextGearWarrior()
{
    if (bEquipmentOpen)
    {
        GearWarrior = (GearWarrior + 1) % GearRoster().Num();
    }
}

void AABPlayerController::ConfirmEquipment()
{
    const auto Items = GetGearMenuItems();
    if (!Items.IsValidIndex(GearCursor) || !GearRoster().IsValidIndex(GearWarrior) || !BuildingSave)
    {
        return;
    }
    const FABGearItem& Item = *Items[GearCursor];
    const FName Warrior = GearRoster()[GearWarrior].MemberId;
    if (!Item.CanEquip(Warrior))
    {
        SetWaystationNotice(FText::Format(LOCTEXT("WrongWeapon", "{0} trains with {1}."),
            GearRoster()[GearWarrior].DisplayName, ABPartyGear::WeaponFamily(Warrior).ToLower()));
        return;
    }
    const bool bBuy = !OwnsGear(Item.Id);
    if (bBuy && GetPartyRank() < Item.MinimumRank)
    {
        SetWaystationNotice(FText::Format(LOCTEXT("InsufficientRank", "{0} requires party rank {1}."), Item.Name, Item.MinimumRank));
        return;
    }
    if (bBuy && (!bShopping || GetPartyGold() < Item.Price))
    {
        SetWaystationNotice(LOCTEXT("InsufficientGold", "The party needs more gold."));
        return;
    }

    const int32 PriorGold = BuildingSave->PartyGold;
    const double PriorHours = BuildingSave->WorldHours;
    const bool bWasDirty = bExplorationSaveDirty;
    const auto PriorLoadouts = BuildingSave->GearLoadouts;
    const bool bRemove = GetEquippedGear(Warrior, Item.IsWeapon()) == Item.Id;
    if (bBuy)
    {
        BuildingSave->PartyGold -= Item.Price;
        BuildingSave->OwnedGear.Add(Item.Id);
    }
    for (auto& [Member, Loadout] : BuildingSave->GearLoadouts)
    {
        FName& Slot = Item.IsWeapon() ? Loadout.Weapon : Loadout.Armor;
        if (Slot == Item.Id)
        {
            Slot = NAME_None;
        }
    }
    if (!bRemove)
    {
        FABGearLoadout& Loadout = BuildingSave->GearLoadouts.FindOrAdd(Warrior);
        (Item.IsWeapon() ? Loadout.Weapon : Loadout.Armor) = Item.Id;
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
            BuildingSave->OwnedGear.Remove(Item.Id);
        }
        bExplorationSaveDirty = bWasDirty;
        SetWaystationNotice(LOCTEXT("GearSaveFailed", "The equipment change could not be saved. Try again."));
        return;
    }
    SetWaystationNotice(bRemove ? LOCTEXT("GearRemoved", "Equipment returned to the shared inventory.")
                                : FText::Format(LOCTEXT("GearEquipped", "{0} equipped {1}."),
                                    GearRoster()[GearWarrior].DisplayName, Item.Name));
}

#undef LOCTEXT_NAMESPACE
