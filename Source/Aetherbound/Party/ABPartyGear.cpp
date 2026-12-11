#include "ABPartyGear.h"

#define LOCTEXT_NAMESPACE "ABPartyGear"

namespace
{
enum class EGearKind : uint8 { Sword, Axe, Spear, Hammer, Staff, Shield, LightArmor, HeavyArmor, EnemyWeapon };
enum class EGearProfile : uint8 { Force, Technique, Vitality, Brace, Mend, BreakGuard, SpellWard, SurgeWard, Jump };

struct FImportedGearRow
{
    const TCHAR* Mesh;
    const TCHAR* Name;
    EGearKind Kind;
    EABGearGrip Grip;
    int32 Rank;
    EGearProfile Profile = EGearProfile::Force;
};

const FImportedGearRow ImportedGear[] = {
#include "ABImportedGear.inl"
};

bool UsesOffHand(FName Warrior)
{
    return Warrior == TEXT("ArmedTurtle") || Warrior == TEXT("Panda");
}

FABGearItem MakeGear(const FImportedGearRow& Source)
{
    using Kind = EGearKind;
    const int32 Rank = Source.Rank;
    const int32 Focus = 1 + Rank / 3;
    FABGearItem Item;
    Item.Id = FName(FString::Printf(TEXT("gear.%s"), Source.Mesh).ToLower());
    Item.SourceMesh = FName(Source.Mesh);
    Item.Name = FText::AsCultureInvariant(Source.Name);
    Item.Price = 19 + Rank * 9 + Rank * Rank * 2;
    Item.MinimumRank = Rank;
    Item.Grip = Source.Grip;
    switch (Source.Kind)
    {
        case Kind::Sword:
            Item.WeaponWielder = TEXT("Panda");
            Item.Stats = Source.Grip == EABGearGrip::TwoHanded ?
                FABGearStats{4 + Rank / 2, 0, FMath::Max(0, Rank - 3), Focus + 1} :
                FABGearStats{2 + Rank / 2, Source.Grip == EABGearGrip::OneHanded ? 1 : 0, Rank / 2, Focus};
            break;
        case Kind::Axe:
            Item.WeaponWielder = TEXT("ArmedTurtle");
            Item.Stats = Source.Grip == EABGearGrip::TwoHanded ?
                FABGearStats{4 + Rank / 2, 0, Rank, Focus} :
                FABGearStats{2 + Rank / 2, 0, Rank / 2, 0, Focus};
            break;
        case Kind::Spear:
            Item.WeaponWielder = TEXT("DragonMaster");
            Item.Stats = {3 + Rank / 2, 0, Rank / 2, Focus + 1};
            break;
        case Kind::Hammer:
            Item.WeaponWielder = TEXT("GalanMonster");
            Item.Stats = {4 + Rank / 2, 0, Rank / 2, Focus};
            break;
        case Kind::Staff:
            Item.WeaponWielder = TEXT("GodBeing");
            Item.Stats = {2 + Rank / 2, 0, 2 + Rank, 0, 0, Focus};
            break;
        case Kind::Shield:
            Item.Stats = {0, 1 + Rank / 3, 2 + Rank, 0, Focus + 1};
            break;
        case Kind::LightArmor:
            Item.Stats = {0, 1 + Rank / 4, 3 + Rank, 0, 0, Focus};
            break;
        case Kind::HeavyArmor:
            Item.Stats = {0, 1 + Rank / 2, 2 + 2 * Rank, 0, Focus};
            break;
        case Kind::EnemyWeapon:
            Item.bEnemyOnly = true;
            Item.Price = 0;
            Item.Stats = {2 + Rank, 0, 0, Focus};
            Item.Stats.GuardPiercing = Source.Profile == EGearProfile::BreakGuard ? Focus : 0;
            return Item;
    }
    FABGearStats& Stats = Item.Stats;
    switch (Source.Profile)
    {
        case EGearProfile::Force:
            Stats.Power += 1 + Rank / 5;
            Stats.TechniquePower = FMath::Max(0, Stats.TechniquePower - 1);
            Stats.FollowUpDamage = Focus;
            break;
        case EGearProfile::Technique:
            Stats.Power = FMath::Max(0, Stats.Power - 1);
            Stats.TechniquePower += Focus;
            break;
        case EGearProfile::Vitality:
            Stats.Armor = FMath::Max(0, Stats.Armor - 1);
            Stats.Health += 2 + Rank / 2;
            Stats.HealingReceived = 1 + Rank / 5;
            break;
        case EGearProfile::Brace:
            Stats.Health = FMath::Max(0, Stats.Health - 2);
            Stats.GuardArmor += Focus;
            break;
        case EGearProfile::Mend:
            Stats.Power = FMath::Max(0, Stats.Power - 1);
            Stats.Health = FMath::Max(0, Stats.Health - 1);
            Stats.Healing += Focus;
            break;
        case EGearProfile::BreakGuard:
            Stats.Power = FMath::Max(1, Stats.Power - 1);
            Stats.GuardPiercing = Focus + (Source.Grip == EABGearGrip::TwoHanded ? 1 : 0);
            break;
        case EGearProfile::SpellWard:
            Stats.Armor = FMath::Max(0, Stats.Armor - 1);
            Stats.Healing = FMath::Max(0, Stats.Healing - 1);
            Stats.SpellArmor = 1 + Focus;
            break;
        case EGearProfile::SurgeWard:
            Stats.GuardArmor = FMath::Max(0, Stats.GuardArmor - 1);
            Stats.Health = FMath::Max(0, Stats.Health - 1);
            Stats.SurgeArmor = 1 + Focus;
            break;
        case EGearProfile::Jump:
            Stats.TechniquePower = FMath::Max(0, Stats.TechniquePower - 1);
            Stats.JumpPower = 2 + Rank / 2;
            break;
    }
    return Item;
}
}

void FABGearStats::Add(const FABGearStats& Item, bool bOffHandWeapon)
{
    const int32 OffensiveDivisor = bOffHandWeapon ? 2 : 1;
    Power += Item.Power / OffensiveDivisor;
    TechniquePower += Item.TechniquePower / OffensiveDivisor;
    GuardPiercing += Item.GuardPiercing / OffensiveDivisor;
    JumpPower += Item.JumpPower / OffensiveDivisor;
    FollowUpDamage += Item.FollowUpDamage / OffensiveDivisor;
    Armor += Item.Armor;
    Health += Item.Health;
    GuardArmor += Item.GuardArmor;
    Healing += Item.Healing;
    SpellArmor += Item.SpellArmor;
    SurgeArmor += Item.SurgeArmor;
    HealingReceived += Item.HealingReceived;
}

int32 FABGearStats::AgainstEnemyGuard(int32 Damage) const
{
    const int32 GuardedDamage = FMath::Max(1, Damage * 2 / 3);
    return FMath::Min(Damage, GuardedDamage + GuardPiercing);
}

int32 FABGearStats::AgainstIncomingHit(int32 AttackPower, bool bGuarding, bool bSpell, bool bSurge,
    int32 GuardPenetration) const
{
    const int32 Ward = (bSpell ? SpellArmor : 0) + (bSurge ? SurgeArmor : 0);
    const int32 Damage = AttackPower - Armor - Ward;
    return FMath::Max(1, bGuarding ? FMath::Min(Damage, (Damage - GuardArmor) / 2 + GuardPenetration) : Damage);
}

bool FABGearItem::CanEquip(FName Warrior) const
{
    return !bEnemyOnly && (IsShield() ? UsesOffHand(Warrior) : !IsWeapon() || WeaponWielder == Warrior);
}

const TArray<FABGearItem>& ABPartyGear::Catalog()
{
    static const TArray<FABGearItem> Items = []
    {
        TArray<FABGearItem> Result = {
            {TEXT("ironreach.rail-spear"), LOCTEXT("RailSpear", "Rail spear"), TEXT("DragonMaster"), 34, {.Power = 4, .JumpPower = 1}, 1,
                EABGearGrip::TwoHanded, TEXT("Wreath_Of_Triumph_Spear")},
            {TEXT("ironreach.riveter-axe"), LOCTEXT("RiveterAxe", "Riveter's axe"), TEXT("ArmedTurtle"), 34, {.Power = 4, .GuardPiercing = 1}, 1,
                EABGearGrip::Paired, TEXT("Clockwork_Battle_Axe")},
            {TEXT("ironreach.foundry-hammer"), LOCTEXT("FoundryHammer", "Foundry hammer"), TEXT("GalanMonster"), 38, {.Power = 5, .GuardPiercing = 2}, 1,
                EABGearGrip::TwoHanded, TEXT("Clockwork_War_Hammer")},
            {TEXT("ironreach.wayfarer-sword"), LOCTEXT("WayfarerSword", "Wayfarer's sword"), TEXT("Panda"), 32, {.Power = 4, .TechniquePower = 1}, 1,
                EABGearGrip::Paired, TEXT("Goldenleaf_Longsword")},
            {TEXT("ironreach.conductor-staff"), LOCTEXT("ConductorStaff", "Conductor's staff"), TEXT("GodBeing"), 30, {.Power = 3, .Health = 3, .Healing = 1}, 1,
                EABGearGrip::TwoHanded, TEXT("Crimson_Dragon_Scepter")},
            {TEXT("ironreach.work-leather"), LOCTEXT("WorkLeather", "Worker's leather"), NAME_None, 24,
                {.Armor = 1, .Health = 5, .HealingReceived = 1}, 1,
                EABGearGrip::Standard, TEXT("Black_Leather_Armor")},
            {TEXT("ironreach.rail-mail"), LOCTEXT("RailMail", "Rail mail"), NAME_None, 36, {.Armor = 2, .Health = 3, .GuardArmor = 1}, 1,
                EABGearGrip::Standard, TEXT("Chrome_Armor_Vest")},
            {TEXT("ironreach.inspector-vest"), LOCTEXT("InspectorVest", "Inspector's vest"), NAME_None, 0, {.Armor = 1, .Health = 7, .GuardArmor = 1}},
            {TEXT("frostheim.glacier-mail"), LOCTEXT("GlacierMail", "Glacier mail"), NAME_None, 85, {.Armor = 3, .Health = 9, .SurgeArmor = 1}, 2},
            {TEXT("frostheim.snowline-cloak"), LOCTEXT("SnowlineCloak", "Snowline cloak"), NAME_None, 0, {.Armor = 2, .Health = 10, .SpellArmor = 2}},
            {TEXT("frostheim.oathguard"), LOCTEXT("Oathguard", "Oathguard coat"), NAME_None, 0, {.Armor = 4, .Health = 12, .SurgeArmor = 2}},
            {TEXT("ashlands.oathkeeper-mail"), LOCTEXT("OathkeeperMail", "Oathkeeper Mail"), NAME_None, 0,
                {.Armor = 5, .Health = 18, .SpellArmor = 2, .SurgeArmor = 2}},
            {TEXT("eldervale.crimson-sword"), LOCTEXT("CrimsonSword", "Crimson sword"), TEXT("Panda"), 31, {3, 0, 3, 1}, 1,
                EABGearGrip::Paired, TEXT("Crimson_Sword")},
            {TEXT("frostheim.frozen-dragonblade"), LOCTEXT("FrozenDragonblade", "Frozen dragonblade"), TEXT("Panda"), 96,
                {.Power = 8, .Health = 2, .TechniquePower = 2, .SurgeArmor = 1}, 2,
                EABGearGrip::TwoHanded, TEXT("Frozen_Dragonblade")},
            {TEXT("eldervale.stone-war-axe"), LOCTEXT("StoneWarAxe", "Stone war axe"), TEXT("ArmedTurtle"), 31, {3, 1, 0, 0, 1}, 1,
                EABGearGrip::Paired, TEXT("Stone_War_Axe")},
            {TEXT("frostheim.ancient-battleaxe"), LOCTEXT("AncientBattleaxe", "Ancient battleaxe"), TEXT("ArmedTurtle"), 99,
                {.Power = 8, .Health = 3, .TechniquePower = 2, .GuardPiercing = 2}, 2,
                EABGearGrip::TwoHanded, TEXT("Ancient_Battleaxe")},
            {TEXT("eldervale.watch-shield"), LOCTEXT("WatchShield", "Watch shield"), NAME_None, 28, {0, 2, 4, 0, 2}, 1,
                EABGearGrip::Shield, TEXT("KnightShield")},
            {TEXT("frostheim.oath-shield"), LOCTEXT("OathShield", "Oath shield"), NAME_None, 76,
                {.Armor = 3, .Health = 6, .GuardArmor = 3, .SurgeArmor = 2}, 2,
                EABGearGrip::Shield, TEXT("RoyalShield")},
        };
        Result.Reserve(Result.Num() + UE_ARRAY_COUNT(ImportedGear));
        for (const FImportedGearRow& Import : ImportedGear)
        {
            Result.Add(MakeGear(Import));
        }
        return Result;
    }();
    return Items;
}

const FABGearItem* ABPartyGear::Find(FName Id)
{
    return Catalog().FindByPredicate([Id](const FABGearItem& Item) { return Item.Id == Id; });
}

bool ABPartyGear::CanEquipOffHand(FName Warrior, const FABGearItem& Secondary, const FABGearItem* Primary)
{
    if (!UsesOffHand(Warrior) || !Secondary.CanEquip(Warrior) || (Primary && Primary->Grip == EABGearGrip::TwoHanded))
    {
        return false;
    }
    return Secondary.IsShield() || (Secondary.Grip == EABGearGrip::Paired && Primary &&
        Primary->Grip == EABGearGrip::Paired && Primary->Id != Secondary.Id);
}

FText ABPartyGear::GripName(EABGearGrip Grip)
{
    switch (Grip)
    {
        case EABGearGrip::OneHanded: return LOCTEXT("OneHanded", "One-handed");
        case EABGearGrip::Paired: return LOCTEXT("Paired", "Pairable");
        case EABGearGrip::TwoHanded: return LOCTEXT("TwoHanded", "Two-handed");
        case EABGearGrip::Shield: return LOCTEXT("Shield", "Shield");
        default: return FText::GetEmpty();
    }
}

FText ABPartyGear::DescribeEffects(const FABGearStats& Stats)
{
    TArray<FText> Effects;
    if (Stats.TechniquePower > 0)
    {
        Effects.Add(FText::Format(LOCTEXT("TechniquePower", "Technique damage +{0}"), Stats.TechniquePower));
    }
    if (Stats.GuardArmor > 0)
    {
        Effects.Add(FText::Format(LOCTEXT("GuardArmor", "Armor while guarding +{0}"), Stats.GuardArmor));
    }
    if (Stats.Healing > 0)
    {
        Effects.Add(FText::Format(LOCTEXT("Healing", "Healing done +{0}"), Stats.Healing));
    }
    if (Stats.GuardPiercing > 0)
    {
        Effects.Add(FText::Format(LOCTEXT("GuardPiercing", "Damage through enemy guard +{0}"), Stats.GuardPiercing));
    }
    if (Stats.SpellArmor > 0)
    {
        Effects.Add(FText::Format(LOCTEXT("SpellArmor", "Armor against spells +{0}"), Stats.SpellArmor));
    }
    if (Stats.SurgeArmor > 0)
    {
        Effects.Add(FText::Format(LOCTEXT("SurgeArmor", "Armor against surges +{0}"), Stats.SurgeArmor));
    }
    if (Stats.JumpPower > 0)
    {
        Effects.Add(FText::Format(LOCTEXT("JumpPower", "Jump landing damage +{0}"), Stats.JumpPower));
    }
    if (Stats.FollowUpDamage > 0)
    {
        Effects.Add(FText::Format(LOCTEXT("FollowUpDamage", "Damage to staggered or recovering foes +{0}"), Stats.FollowUpDamage));
    }
    if (Stats.HealingReceived > 0)
    {
        Effects.Add(FText::Format(LOCTEXT("HealingReceived", "Healing received +{0}"), Stats.HealingReceived));
    }
    return FText::Join(LOCTEXT("EffectSeparator", "   •   "), Effects);
}
FText ABPartyGear::WeaponFamily(FName Warrior)
{
    if (Warrior == TEXT("DragonMaster")) { return LOCTEXT("Spears", "Spears"); }
    if (Warrior == TEXT("ArmedTurtle")) { return LOCTEXT("Axes", "Axes"); }
    if (Warrior == TEXT("GalanMonster")) { return LOCTEXT("Hammers", "Hammers"); }
    if (Warrior == TEXT("Panda")) { return LOCTEXT("Swords", "Swords"); }
    return LOCTEXT("Staves", "Staves");
}

#undef LOCTEXT_NAMESPACE
