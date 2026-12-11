#include "ABPartyGear.h"

#define LOCTEXT_NAMESPACE "ABPartyGear"

const TArray<FABGearItem>& ABPartyGear::Catalog()
{
    static const TArray<FABGearItem> Items = {
        {TEXT("ironreach.rail-spear"), LOCTEXT("RailSpear", "Rail spear"), TEXT("DragonMaster"), 34, {4, 0, 0}},
        {TEXT("ironreach.riveter-axe"), LOCTEXT("RiveterAxe", "Riveter's axe"), TEXT("ArmedTurtle"), 34, {4, 0, 0}},
        {TEXT("ironreach.foundry-hammer"), LOCTEXT("FoundryHammer", "Foundry hammer"), TEXT("GalanMonster"), 38, {5, 0, 0}},
        {TEXT("ironreach.wayfarer-sword"), LOCTEXT("WayfarerSword", "Wayfarer's sword"), TEXT("Panda"), 32, {4, 0, 0}},
        {TEXT("ironreach.conductor-staff"), LOCTEXT("ConductorStaff", "Conductor's staff"), TEXT("GodBeing"), 30, {3, 0, 3}},
        {TEXT("ironreach.work-leather"), LOCTEXT("WorkLeather", "Worker's leather"), NAME_None, 24, {0, 1, 5}},
        {TEXT("ironreach.rail-mail"), LOCTEXT("RailMail", "Rail mail"), NAME_None, 36, {0, 2, 3}},
        {TEXT("ironreach.inspector-vest"), LOCTEXT("InspectorVest", "Inspector's vest"), NAME_None, 0, {0, 1, 7}},
        {TEXT("frostheim.glacier-mail"), LOCTEXT("GlacierMail", "Glacier mail"), NAME_None, 85, {0, 3, 9}, 2},
        {TEXT("frostheim.snowline-cloak"), LOCTEXT("SnowlineCloak", "Snowline cloak"), NAME_None, 0, {0, 2, 10}},
        {TEXT("frostheim.oathguard"), LOCTEXT("Oathguard", "Oathguard coat"), NAME_None, 0, {0, 4, 12}},
        {TEXT("ashlands.oathkeeper-mail"), LOCTEXT("OathkeeperMail", "Oathkeeper Mail"), NAME_None, 0, {0, 5, 18}},
    };
    return Items;
}

const FABGearItem* ABPartyGear::Find(FName Id)
{
    return Catalog().FindByPredicate([Id](const FABGearItem& Item) { return Item.Id == Id; });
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
