#pragma once

#include "CoreMinimal.h"
#include "ABPartyGear.generated.h"

USTRUCT()
struct FABGearLoadout
{
    GENERATED_BODY()

    UPROPERTY(SaveGame)
    FName Weapon;

    UPROPERTY(SaveGame)
    FName Armor;
};

struct FABGearStats
{
    int32 Power = 0;
    int32 Armor = 0;
    int32 Health = 0;
};

struct FABGearItem
{
    FName Id;
    FText Name;
    FName WeaponWielder;
    int32 Price;
    FABGearStats Stats;
    int32 MinimumRank = 1;

    bool IsWeapon() const { return !WeaponWielder.IsNone(); }
    bool CanEquip(FName Warrior) const { return !IsWeapon() || WeaponWielder == Warrior; }
};

namespace ABPartyGear
{
const TArray<FABGearItem>& Catalog();
const FABGearItem* Find(FName Id);
FText WeaponFamily(FName Warrior);
}
