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

    UPROPERTY(SaveGame)
    FName OffHand;
};

struct FABGearStats
{
    int32 Power = 0;
    int32 Armor = 0;
    int32 Health = 0;
    int32 TechniquePower = 0;
    int32 GuardArmor = 0;
    int32 Healing = 0;
    int32 GuardPiercing = 0;
    int32 SpellArmor = 0;
    int32 SurgeArmor = 0;
    int32 JumpPower = 0;
    int32 FollowUpDamage = 0;
    int32 HealingReceived = 0;

    void Add(const FABGearStats& Item, bool bOffHandWeapon = false);
    int32 AgainstEnemyGuard(int32 Damage) const;
    int32 AgainstIncomingHit(int32 AttackPower, bool bGuarding, bool bSpell, bool bSurge, int32 GuardPenetration = 0) const;
};

enum class EABGearGrip : uint8
{
    Standard,
    OneHanded,
    Paired,
    TwoHanded,
    Shield
};

struct FABGearItem
{
    FName Id;
    FText Name;
    FName WeaponWielder;
    int32 Price;
    FABGearStats Stats;
    int32 MinimumRank = 1;
    EABGearGrip Grip = EABGearGrip::Standard;
    FName SourceMesh;
    bool bEnemyOnly = false;

    bool IsWeapon() const { return !WeaponWielder.IsNone() || bEnemyOnly; }
    bool IsShield() const { return Grip == EABGearGrip::Shield; }
    bool CanEquip(FName Warrior) const;
};

namespace ABPartyGear
{
const TArray<FABGearItem>& Catalog();
const FABGearItem* Find(FName Id);
bool CanEquipOffHand(FName Warrior, const FABGearItem& Secondary, const FABGearItem* Primary);
FText GripName(EABGearGrip Grip);
FText DescribeEffects(const FABGearStats& Stats);
FText WeaponFamily(FName Warrior);
}
