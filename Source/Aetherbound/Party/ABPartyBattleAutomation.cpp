#include "ABPartyBattleComponent.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "ABPartyBattleEncounter.h"
#include "ABPartyInventory.h"
#include "../World/ABBuildingSaveGame.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "Misc/ScopeExit.h"

#if AB_WITH_ADVANCED_INVENTORY
#include "InventoryComponent.h"
#include "ItemInstance.h"
#endif

namespace
{
void SaveGearFixture(const TArray<FString>& Arguments)
{
    if (Arguments.Num() != 1)
    {
        return;
    }
    const FString& Profile = Arguments[0];
    const FString Slot = FPlatformMisc::GetEnvironmentVariable(TEXT("AB_BUILDING_PIE_SAVE_SLOT"));
    const bool bRegionalRanged = Profile == TEXT("regional-ranged");
    const bool bLateGuardians = Profile == TEXT("late-guardians");
    const TCHAR* ExpectedSlot = bRegionalRanged ? TEXT("AetherboundRegionalRangedPIE")
        : bLateGuardians ? TEXT("AetherboundLateGuardianVaultsPIE") : TEXT("AetherboundGearAppearancePIE");
    if (Slot != ExpectedSlot)
    {
        return;
    }
    UABBuildingSaveGame* Save = NewObject<UABBuildingSaveGame>();
    Save->FieldRepresentative = Profile == TEXT("axes") || Profile.StartsWith(TEXT("turtle-")) ?
        TEXT("ArmedTurtle") : TEXT("Panda");
    Save->bOpeningGathered = true;
    if (bRegionalRanged)
    {
        ensure(UGameplayStatics::SaveGameToSlot(Save, Slot, 0));
        return;
    }
    Save->PartyGold = 800;
    auto Add = [Save](FName Warrior, FName Weapon, FName OffHand)
    {
        Save->GearLoadouts.Add(Warrior, {Weapon, NAME_None, OffHand});
        Save->OwnedGear.Add(Weapon);
        if (!OffHand.IsNone())
        {
            Save->OwnedGear.Add(OffHand);
        }
    };
    if (bLateGuardians)
    {
        Save->PartyExperience = 2110;
        const auto Equip = [Save, &Add](FName Warrior, FName Weapon, FName Armor)
        {
            Add(Warrior, Weapon, NAME_None);
            Save->OwnedGear.Add(Armor);
            Save->GearLoadouts.FindChecked(Warrior).Armor = Armor;
        };
        Equip(TEXT("Panda"), TEXT("gear.iron_briar"), TEXT("frostheim.oathguard"));
        Equip(TEXT("ArmedTurtle"), TEXT("frostheim.ancient-battleaxe"), TEXT("frostheim.glacier-mail"));
        Equip(TEXT("DragonMaster"), TEXT("gear.sharkhookspear"), TEXT("frostheim.snowline-cloak"));
        Equip(TEXT("GalanMonster"), TEXT("gear.hyper_forginghammer"), TEXT("ironreach.rail-mail"));
        Equip(TEXT("GodBeing"), TEXT("gear.staff_nature_channeling_staff"), TEXT("gear.enigmatic_hooded_cloak"));
        ensure(UGameplayStatics::SaveGameToSlot(Save, Slot, 0));
        return;
    }
    const bool bDarkFantasyGear = Profile == TEXT("scaleborn-character-weapons");
    if (Profile == TEXT("scaleborn") || bDarkFantasyGear)
    {
        Add(TEXT("Panda"), bDarkFantasyGear ? TEXT("gear.plaguehunter_canesword") : TEXT("gear.soulslike_woodensword"),
            bDarkFantasyGear ? TEXT("gear.shieldmaiden_roundshield_l") : TEXT("gear.soulslike_decorativeshield"));
        Add(TEXT("ArmedTurtle"), bDarkFantasyGear ? TEXT("gear.berserker_greataxe") : TEXT("gear.ancientcrypt_ritualaxe"),
            bDarkFantasyGear ? NAME_None : FName(TEXT("eldervale.watch-shield")));
        Add(TEXT("DragonMaster"), TEXT("gear.volcanictemple_statuespear"), NAME_None);
        Add(TEXT("GalanMonster"), TEXT("gear.hyper_forginghammer"), NAME_None);
        Add(TEXT("GodBeing"), TEXT("gear.necromancerstaff"), NAME_None);
        ensure(UGameplayStatics::SaveGameToSlot(Save, TEXT("AetherboundGearAppearancePIE"), 0));
        return;
    }
    if (Profile == TEXT("abilities"))
    {
        Add(TEXT("DragonMaster"), TEXT("gear.sharkhookspear"), NAME_None);
        Add(TEXT("Panda"), TEXT("gear.iron_briar"), TEXT("frostheim.oath-shield"));
        Add(TEXT("GalanMonster"), TEXT("ironreach.foundry-hammer"), NAME_None);
        Add(TEXT("GodBeing"), TEXT("gear.staff_nature_channeling_staff"), NAME_None);
        const FName Oathguard(TEXT("frostheim.oathguard"));
        const FName Cloak(TEXT("gear.enigmatic_hooded_cloak"));
        Save->GearLoadouts.FindChecked(TEXT("Panda")).Armor = Oathguard;
        Save->GearLoadouts.FindChecked(TEXT("GodBeing")).Armor = Cloak;
        Save->OwnedGear.Add(Oathguard);
        Save->OwnedGear.Add(Cloak);
        ensure(UGameplayStatics::SaveGameToSlot(Save, TEXT("AetherboundGearAppearancePIE"), 0));
        return;
    }
    const bool bPandaShield = Profile == TEXT("panda-shield");
    const FName Sword = Profile == TEXT("heavy") ? TEXT("frostheim.frozen-dragonblade") :
        (bPandaShield ? TEXT("gear.swordpacksword") : TEXT("ironreach.wayfarer-sword"));
    Add(TEXT("Panda"), Sword, bPandaShield ? TEXT("eldervale.watch-shield") : TEXT("eldervale.crimson-sword"));
    const bool bSingleAxe = Profile == TEXT("turtle-single");
    const FName Axe = Profile == TEXT("turtle-heavy") ? TEXT("frostheim.ancient-battleaxe") :
        (bSingleAxe ? TEXT("gear.castletown_axe_01") : TEXT("ironreach.riveter-axe"));
    const FName OffHand = bSingleAxe ? NAME_None : Profile == TEXT("axes") ? FName(TEXT("eldervale.stone-war-axe")) :
        (bPandaShield ? FName(TEXT("frostheim.oath-shield")) : FName(TEXT("eldervale.watch-shield")));
    Add(TEXT("ArmedTurtle"), Axe, OffHand);
    ensure(UGameplayStatics::SaveGameToSlot(Save, TEXT("AetherboundGearAppearancePIE"), 0));
}

FAutoConsoleCommand GearAppearanceFixture(TEXT("Aetherbound.TestGearAppearanceFixture"),
    TEXT("Seed the isolated Aetherbound gear appearance test save."),
    FConsoleCommandWithArgsDelegate::CreateStatic(&SaveGearFixture));
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FABSharedInventoryCatalogTest, "Aetherbound.Party.Inventory.Catalog",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FABSharedInventoryCatalogTest::RunTest(const FString& Parameters)
{
    UWorld* World = UWorld::CreateWorld(EWorldType::Game, false);
    if (!TestNotNull(TEXT("An isolated inventory test world exists"), World))
    {
        return false;
    }
    ON_SCOPE_EXIT { World->DestroyWorld(false); };
    AActor* Owner = World->SpawnActor<AActor>();
    if (!TestNotNull(TEXT("The shared inventory has a host"), Owner))
    {
        return false;
    }
    UABPartyInventory* Inventory = NewObject<UABPartyInventory>(Owner);
    Owner->AddInstanceComponent(Inventory);
    Inventory->RegisterComponent();
    TSet<FName> LegacyIds;
    for (const FABGearItem& Item : ABPartyGear::Catalog())
    {
        LegacyIds.Add(Item.Id);
    }
    const FName UnavailableId(TEXT("gear.automation-unavailable"));
    LegacyIds.Add(UnavailableId);
    Inventory->RestoreFromSave(LegacyIds);
    const TSet<FName> Snapshot = Inventory->GetSavedIds();
    TestEqual(TEXT("The entire catalogue and the unavailable ID survive hydration"), Snapshot.Num(), LegacyIds.Num());
    for (const FName Id : LegacyIds)
    {
        TestTrue(FString::Printf(TEXT("%s survives the save round trip"), *Id.ToString()), Snapshot.Contains(Id));
    }
#if AB_WITH_ADVANCED_INVENTORY
    const UInventoryComponent* Backend = Owner->FindComponentByClass<UInventoryComponent>();
    if (TestNotNull(TEXT("The real Advanced Inventory backend is present"), Backend))
    {
        const TArray<UItemInstance*> Items = Backend->GetAllItems();
        TestEqual(TEXT("Each available ID has a single native item instance"), Items.Num(), LegacyIds.Num() - 1);
        TSet<FIntPoint> Locations;
        for (const UItemInstance* Item : Items)
        {
            const FIntPoint Position(Item->GetGridX(), Item->GetGridY());
            Locations.Add(Position);
            TestTrue(TEXT("The item fits inside the configured grid"), Position.X >= 0 &&
                Position.Y >= 0 && Position.X < Backend->GridColumns && Position.Y < Backend->GridRows);
            TestEqual(TEXT("Owned gear is unique"), Item->GetCount(), 1);
        }
        TestEqual(TEXT("Every item has its own grid cell"), Locations.Num(), Items.Num());
    }
#endif
    const FName Sword(TEXT("ironreach.wayfarer-sword"));
    TestFalse(TEXT("An owned sword cannot be added twice"), Inventory->Add(Sword));
    Inventory->Remove(Sword);
    TestFalse(TEXT("Rolling back an acquisition removes that item from the save snapshot"), Inventory->GetSavedIds().Contains(Sword));
    TestTrue(TEXT("The same sword can be acquired again"), Inventory->Add(Sword));
    TestEqual(TEXT("A later acquisition restores the original total"), Inventory->GetSavedIds().Num(), LegacyIds.Num());
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FABImportedGearTest, "Aetherbound.Party.Battle.ImportedGear",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FABImportedGearTest::RunTest(const FString& Parameters)
{
    const FName Panda(TEXT("Panda"));
    const FName Turtle(TEXT("ArmedTurtle"));
    const FName Dragon(TEXT("DragonMaster"));
    const FABGearItem* Blade = ABPartyGear::Find(TEXT("gear.castletown_sword_01"));
    const FABGearItem* Greatsword = ABPartyGear::Find(TEXT("gear.atlas_breaker"));
    const FABGearItem* Paired = ABPartyGear::Find(TEXT("gear.crescent_oath"));
    const FABGearItem* Shield = ABPartyGear::Find(TEXT("gear.castletown_shield_01"));
    const FABGearItem* RivalBow = ABPartyGear::Find(TEXT("gear.etherealbow"));
    if (!TestNotNull(TEXT("The harbor sword exists"), Blade) || !TestNotNull(TEXT("The greatsword exists"), Greatsword) ||
        !TestNotNull(TEXT("The paired sword exists"), Paired) || !TestNotNull(TEXT("The shield exists"), Shield) ||
        !TestNotNull(TEXT("The bow profile exists"), RivalBow))
    {
        return false;
    }
    TestTrue(TEXT("Panda can pair compatible swords"), ABPartyGear::CanEquipOffHand(Panda, *Paired, Blade));
    TestFalse(TEXT("The same owned sword cannot fill both hands"), ABPartyGear::CanEquipOffHand(Panda, *Blade, Blade));
    TestFalse(TEXT("A two-handed blade occupies both hands"), ABPartyGear::CanEquipOffHand(Panda, *Shield, Greatsword));
    TestTrue(TEXT("Panda can pair a shield with a one-handed weapon"), ABPartyGear::CanEquipOffHand(Panda, *Shield, Blade));
    TestTrue(TEXT("Armed Turtle can equip a shield"), Shield->CanEquip(Turtle));
    TestFalse(TEXT("DragonMaster keeps both hands for the spear"), Shield->CanEquip(Dragon));
    TestFalse(TEXT("The bow profile does not change the heroes' weapon families"), RivalBow->CanEquip(Panda));
    TestTrue(TEXT("High-rank greatswords increase power and technique damage"),
        Greatsword->Stats.Power > Blade->Stats.Power && Greatsword->Stats.TechniquePower > Blade->Stats.TechniquePower);
    TestTrue(TEXT("Shields strengthen the Guard action"), Shield->Stats.GuardArmor > 0);

    TSet<FName> Ids;
    TSet<FName> Meshes;
    for (const FABGearItem& Item : ABPartyGear::Catalog())
    {
        TestFalse(TEXT("Save identifiers are unique"), Ids.Contains(Item.Id));
        Ids.Add(Item.Id);
        if (!Item.bEnemyOnly)
        {
            TestFalse(*FString::Printf(TEXT("%s has a combat benefit"), *Item.Id.ToString()),
                ABPartyGear::DescribeEffects(Item.Stats).IsEmpty());
            TestTrue(*FString::Printf(TEXT("%s has usable base stats"), *Item.Id.ToString()),
                Item.IsWeapon() ? Item.Stats.Power > 0 : Item.Stats.Armor + Item.Stats.Health > 0);
        }
        if (!Item.SourceMesh.IsNone())
        {
            TestFalse(TEXT("A source mesh maps to a single item"), Meshes.Contains(Item.SourceMesh));
            Meshes.Add(Item.SourceMesh);
        }
    }
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FABGearAbilitiesTest, "Aetherbound.Party.Battle.GearAbilities",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FABGearAbilitiesTest::RunTest(const FString& Parameters)
{
    const FABGearItem* Spear = ABPartyGear::Find(TEXT("gear.sharkhookspear"));
    const FABGearItem* Axe = ABPartyGear::Find(TEXT("gear.molten_inferno_axe"));
    const FABGearItem* Robe = ABPartyGear::Find(TEXT("gear.constellation_cape"));
    const FABGearItem* Plate = ABPartyGear::Find(TEXT("frostheim.oathguard"));
    const FABGearItem* Leather = ABPartyGear::Find(TEXT("ironreach.work-leather"));
    if (!TestNotNull(TEXT("Aerial spear"), Spear) || !TestNotNull(TEXT("Guard-breaking axe"), Axe) ||
        !TestNotNull(TEXT("Spell-warded cape"), Robe) || !TestNotNull(TEXT("Surge-resistant plate"), Plate) ||
        !TestNotNull(TEXT("Recovery leather"), Leather))
    {
        return false;
    }

    const FABGearStats NoEquipment;
    TestEqual(TEXT("Sharkhook adds three damage to Jump"), Spear->Stats.JumpPower, 3);
    TestEqual(TEXT("A guarded twelve-damage attack normally deals eight"), NoEquipment.AgainstEnemyGuard(12), 8);
    TestEqual(TEXT("The heavy axe can penetrate an enemy's guard"), Axe->Stats.AgainstEnemyGuard(12), 12);
    TestEqual(TEXT("Penetration cannot amplify a guarded attack beyond its full damage"), Axe->Stats.AgainstEnemyGuard(2), 2);
    TestEqual(TEXT("A spell ward reduces spell damage by its rating"), Robe->Stats.AgainstIncomingHit(18, false, false, false) -
        Robe->Stats.AgainstIncomingHit(18, false, true, false), Robe->Stats.SpellArmor);
    TestEqual(TEXT("A spell ward does not absorb non-spell surges"), Robe->Stats.AgainstIncomingHit(18, false, false, true),
        Robe->Stats.AgainstIncomingHit(18, false, false, false));
    TestEqual(TEXT("Surge armor stacks with guard"), Plate->Stats.AgainstIncomingHit(23, true, false, true), 8);
    TestEqual(TEXT("Incoming damage has a one-point minimum"), Plate->Stats.AgainstIncomingHit(2, true, false, true), 1);
    TestEqual(TEXT("Worker's leather increases healing received"), Leather->Stats.HealingReceived, 1);

    const FABGearStats Secondary{.Power = 5, .Armor = 2, .TechniquePower = 3, .GuardPiercing = 3, .SpellArmor = 2};
    FABGearStats Loadout;
    Loadout.Add(Secondary, true);
    TestEqual(TEXT("Off-hand power is scaled"), Loadout.Power, 2);
    TestEqual(TEXT("Off-hand technique is scaled"), Loadout.TechniquePower, 1);
    TestEqual(TEXT("Off-hand penetration is scaled"), Loadout.GuardPiercing, 1);
    TestEqual(TEXT("Off-hand protection is retained"), Loadout.Armor + Loadout.SpellArmor, 4);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FABPartyBattleTest, "Aetherbound.Party.Battle.RoundsAndResults",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FABPartyBattleTest::RunTest(const FString& Parameters)
{
    UABPartyBattleComponent* Battle = NewObject<UABPartyBattleComponent>();
    TestTrue(TEXT("Battle opens from the field"), Battle->StartBattle());
    TestFalse(TEXT("A second start cannot reset an open encounter"), Battle->StartBattle());
    TestEqual(TEXT("The first party turn is fixed"), Battle->GetActingMember(), 0);

    Battle->MoveSelection(-1);
    TestTrue(TEXT("The command cursor wraps to Mend"), Battle->GetSelectedCommand() == EABPartyBattleCommand::Mend);
    Battle->ConfirmSelection();
    TestEqual(TEXT("A full-health party cannot waste a salve"), Battle->GetSalves(), 3);
    TestEqual(TEXT("An unavailable command keeps the current turn"), Battle->GetActingMember(), 0);
    Battle->MoveSelection(1);

    for (int32 Index = 0; Index < 5; ++Index)
    {
        TestEqual(TEXT("All five warriors participate in order"), Battle->GetActingMember(), Index);
        if (Index == 4)
        {
            Battle->MoveSelection(1);
        }
        Battle->ConfirmSelection();
    }
    TestEqual(TEXT("Four opening strikes deal 30 damage"), Battle->GetEnemyHealth(), 34);
    TestTrue(TEXT("The enemy waits for confirmation after all five commands"),
        Battle->GetPhase() == EABPartyBattlePhase::EnemyTurn);
    Battle->ConfirmSelection();
    TestEqual(TEXT("Guard halves the announced eleven damage"), Battle->GetMemberHealth(4), 19);
    TestEqual(TEXT("An enemy action advances the round once"), Battle->GetRound(), 2);

    Battle->MoveSelection(-1);
    Battle->ConfirmSelection();
    TestEqual(TEXT("Mend restores the most wounded conscious member"), Battle->GetMemberHealth(4), 24);
    TestEqual(TEXT("Mend uses one salve"), Battle->GetSalves(), 2);

    for (int32 Step = 0; Step < 60 && Battle->GetPhase() != EABPartyBattlePhase::Result; ++Step)
    {
        Battle->ConfirmSelection();
    }
    TestTrue(TEXT("Strikes win the encounter"), Battle->GetLastOutcome() == EABPartyBattleOutcome::Victory);
    TestTrue(TEXT("The victory result stays open until confirmed"), Battle->IsBattleOpen());

    TArray<EABPartyBattleOutcome> Finished;
    Battle->OnBattleFinished.AddLambda([&Finished](EABPartyBattleOutcome Outcome, AABPartyBattleEncounter*)
    {
        Finished.Add(Outcome);
    });
    Battle->ConfirmSelection();
    Battle->ConfirmSelection();
    TestFalse(TEXT("Confirming the result goes back to the field"), Battle->IsBattleOpen());
    TestEqual(TEXT("Victory broadcasts once"), Finished.Num(), 1);
    TestTrue(TEXT("Victory is the first outcome"), Finished.Num() > 0 && Finished[0] == EABPartyBattleOutcome::Victory);

    TestTrue(TEXT("A fresh attempt opens after the result closes"), Battle->StartBattle());
    TestEqual(TEXT("A new encounter resets the roster's health"), Battle->GetMemberHealth(4), 24);
    TestEqual(TEXT("A new encounter resets the startup resources"), Battle->GetSalves(), 3);
    for (int32 Step = 0; Step < 180 && Battle->GetPhase() != EABPartyBattlePhase::Result; ++Step)
    {
        if (Battle->GetPhase() == EABPartyBattlePhase::PartyTurn)
        {
            TestTrue(TEXT("Defeated members never receive turns"), Battle->GetMemberHealth(Battle->GetActingMember()) > 0);
            Battle->MoveSelection(1);
        }
        Battle->ConfirmSelection();
    }
    TestTrue(TEXT("Guarding alone eventually loses"), Battle->GetLastOutcome() == EABPartyBattleOutcome::Defeat);
    TestEqual(TEXT("The enemy takes no damage while everyone guards"), Battle->GetEnemyHealth(), 64);
    Battle->ConfirmSelection();
    TestEqual(TEXT("Defeat broadcasts once"), Finished.Num(), 2);
    TestTrue(TEXT("Defeat is the second outcome"), Finished.Num() > 1 && Finished[1] == EABPartyBattleOutcome::Defeat);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FABPartyFormationTest, "Aetherbound.Party.Battle.FormationsAndTechniques",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FABPartyFormationTest::RunTest(const FString& Parameters)
{
    UWorld* World = UWorld::CreateWorld(EWorldType::Game, false);
    if (!TestNotNull(TEXT("The test world is available"), World))
    {
        return false;
    }
    AABPartyBattleEncounter* Encounter = World->SpawnActor<AABPartyBattleEncounter>();
    if (!TestNotNull(TEXT("The formation encounter spawns"), Encounter))
    {
        World->DestroyWorld(false);
        return false;
    }
    Encounter->bEnableTechniques = true;
    Encounter->EnemyHealth = 20;
    Encounter->EnemyPower = 8;
    Encounter->EnemyVisual = World->SpawnActor<AActor>();
    FABPartyEnemy& Second = Encounter->AdditionalEnemies.AddDefaulted_GetRef();
    Second.Health = 13;
    Second.Power = 5;
    Second.Visual = World->SpawnActor<AActor>();
    AActor* SecondVisual = Second.Visual;
    FABPartyEnemy& Third = Encounter->AdditionalEnemies.AddDefaulted_GetRef();
    Third.Health = 15;
    Third.Power = 6;
    Third.Visual = World->SpawnActor<AActor>();

    UABPartyBattleComponent* Battle = NewObject<UABPartyBattleComponent>();
    if (!TestTrue(TEXT("The authored formation opens"), Battle->StartEncounter(Encounter)))
    {
        World->DestroyWorld(false);
        return false;
    }
    const auto UseTechnique = [Battle]()
    {
        Battle->MoveSelection(-1);
        Battle->ConfirmSelection();
    };
    TestEqual(TEXT("All three enemies have an independent slot"), Battle->GetEnemyCount(), 3);
    UseTechnique();
    TestTrue(TEXT("DragonMaster chooses a target for Piercing Thrust"), Battle->GetPhase() == EABPartyBattlePhase::ChoosingTarget);
    TestTrue(TEXT("Choosing a target leaves the technique charge intact"), Battle->HasTechniqueCharge(0));
    Battle->CancelTargetSelection();
    TestTrue(TEXT("Cancel returns to the party command menu"), Battle->GetPhase() == EABPartyBattlePhase::PartyTurn);
    TestTrue(TEXT("Cancel preserves the selected technique"), Battle->GetSelectedCommand() == EABPartyBattleCommand::Technique);
    TestTrue(TEXT("Cancel preserves the technique charge"), Battle->HasTechniqueCharge(0));
    Battle->ConfirmSelection();
    Battle->MoveSelection(-1);
    TestEqual(TEXT("Targets wrap backward to the last living foe"), Battle->GetTargetEnemy(), 2);
    Battle->MoveSelection(-1);
    TestEqual(TEXT("The cursor reaches the second foe"), Battle->GetTargetEnemy(), 1);
    Battle->ConfirmSelection();
    TestEqual(TEXT("Piercing Thrust defeats only the selected second foe"), Battle->GetEnemyHealthAt(1), 0);
    TestEqual(TEXT("The primary foe keeps its own health"), Battle->GetEnemyHealth(), 20);
    TestTrue(TEXT("A defeated enemy disappears from the stage"), SecondVisual && SecondVisual->IsHidden());
    TestFalse(TEXT("DragonMaster spends his charge after confirming the attack"), Battle->HasTechniqueCharge(0));

    UseTechnique();
    TestFalse(TEXT("Shield Wall spends Armed Turtle's charge"), Battle->HasTechniqueCharge(1));
    UseTechnique();
    Battle->MoveSelection(1);
    TestEqual(TEXT("Target selection skips the defeated foe"), Battle->GetTargetEnemy(), 2);
    Battle->MoveSelection(1);
    Battle->ConfirmSelection();
    TestEqual(TEXT("Hammer Break damages the primary foe"), Battle->GetEnemyHealth(), 11);
    TestFalse(TEXT("Hammer Break spends Galan Monster's charge"), Battle->HasTechniqueCharge(2));

    UseTechnique();
    Battle->MoveSelection(1);
    Battle->ConfirmSelection();
    TestEqual(TEXT("Sweeping Blade damages its chosen target"), Battle->GetEnemyHealthAt(2), 5);
    TestEqual(TEXT("Sweeping Blade also damages the other living foe"), Battle->GetEnemyHealth(), 8);
    TestFalse(TEXT("Sweeping Blade spends Panda's charge"), Battle->HasTechniqueCharge(3));

    UseTechnique();
    TestTrue(TEXT("God Being retains Rally when everyone is healthy"), Battle->HasTechniqueCharge(4));
    TestEqual(TEXT("Unavailable Rally keeps God Being's turn"), Battle->GetActingMember(), 4);
    Battle->MoveSelection(1);
    Battle->ConfirmSelection();
    Battle->ConfirmSelection();
    Battle->ConfirmSelection();
    TestEqual(TEXT("Hammer Break skips the primary foe's hit and Shield Wall halves the third foe's hit"),
        Battle->GetMemberHealth(4), 21);
    TestEqual(TEXT("All surviving opponents finish in one round"), Battle->GetRound(), 2);

    UseTechnique();
    TestEqual(TEXT("A spent technique keeps the warrior's turn"), Battle->GetActingMember(), 0);
    for (int32 Index = 0; Index < 4; ++Index)
    {
        if (Index == 0)
        {
            Battle->MoveSelection(1);
        }
        Battle->MoveSelection(1);
        Battle->ConfirmSelection();
    }
    UseTechnique();
    TestFalse(TEXT("Rally spends God Being's charge once a warrior needs healing"), Battle->HasTechniqueCharge(4));
    TestEqual(TEXT("Rally restores the wounded warrior's health"), Battle->GetMemberHealth(4), 24);
    Battle->ConfirmSelection();
    TestEqual(TEXT("Both surviving foes act on their sweep round"), Battle->GetMemberHealth(4), 16);

    Battle->ConfirmSelection();
    Battle->ConfirmSelection();
    TestEqual(TEXT("Killing the primary foe leaves its surviving ally active"), Battle->GetEnemyHealth(), 0);
    TestTrue(TEXT("The battle continues until all enemies fall"), Battle->GetPhase() == EABPartyBattlePhase::PartyTurn);
    Battle->ConfirmSelection();
    TestTrue(TEXT("A strike selects the last foe immediately and wins"), Battle->GetLastOutcome() == EABPartyBattleOutcome::Victory);
    Battle->ConfirmSelection();
    TestTrue(TEXT("A replay restores the formation and all technique charges"), Battle->StartEncounter(Encounter));
    TestEqual(TEXT("The second foe's health resets on replay"), Battle->GetEnemyHealthAt(1), 13);
    TestTrue(TEXT("The second foe is visible on replay"), SecondVisual && !SecondVisual->IsHidden());
    TestTrue(TEXT("A replay resets DragonMaster's technique"), Battle->HasTechniqueCharge(0));
    World->DestroyWorld(false);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FABPartyJumpTest, "Aetherbound.Party.Battle.DragonMasterJump",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FABPartyJumpTest::RunTest(const FString& Parameters)
{
    UWorld* World = UWorld::CreateWorld(EWorldType::Game, false);
    AABPartyBattleEncounter* Encounter = World ? World->SpawnActor<AABPartyBattleEncounter>() : nullptr;
    if (!TestNotNull(TEXT("The jump encounter spawns"), Encounter))
    {
        if (World)
        {
            World->DestroyWorld(false);
        }
        return false;
    }
    Encounter->bEnableTechniques = true;
    Encounter->EnemyHealth = 6;
    Encounter->AdditionalEnemies.AddDefaulted_GetRef().Health = 75;
    UABPartyBattleComponent* Battle = NewObject<UABPartyBattleComponent>();
    if (!TestTrue(TEXT("The jump encounter opens"), Battle->StartEncounter(Encounter)))
    {
        World->DestroyWorld(false);
        return false;
    }

    Battle->MoveSelection(-1);
    Battle->MoveSelection(-1);
    TestTrue(TEXT("DragonMaster can pick Jump"), Battle->GetSelectedCommand() == EABPartyBattleCommand::Jump);
    Battle->ConfirmSelection();
    TestFalse(TEXT("Selecting a target does not launch"), Battle->IsMemberAirborne(0));
    Battle->ConfirmSelection();
    TestTrue(TEXT("Confirming the target leaves DragonMaster airborne"), Battle->IsMemberAirborne(0));
    TestEqual(TEXT("Launching leaves the target at full health"), Battle->GetEnemyHealthAt(0), 6);
    TestTrue(TEXT("Jump leaves Piercing Thrust charged"), Battle->HasTechniqueCharge(0));

    Battle->ConfirmSelection();
    Battle->ConfirmSelection();
    TestEqual(TEXT("Armed Turtle can defeat the initial target"), Battle->GetEnemyHealthAt(0), 0);
    for (int32 Warrior = 2; Warrior < 5; ++Warrior)
    {
        Battle->MoveSelection(1);
        Battle->ConfirmSelection();
    }
    Battle->ConfirmSelection();
    TestEqual(TEXT("DragonMaster lands the following round"), Battle->GetRound(), 2);
    TestFalse(TEXT("He returns to the ground after landing"), Battle->IsMemberAirborne(0));
    TestEqual(TEXT("The landing retargets the remaining foe for heavy damage"), Battle->GetEnemyHealthAt(1), 55);
    TestEqual(TEXT("Landing consumes DragonMaster's next turn"), Battle->GetActingMember(), 1);

    for (int32 Warrior = 1; Warrior < 5; ++Warrior)
    {
        Battle->MoveSelection(1);
        Battle->ConfirmSelection();
    }
    Battle->ConfirmSelection();
    TestTrue(TEXT("A grounded DragonMaster can be hit by a sweep"), Battle->GetMemberHealth(0) < 28);
    TestEqual(TEXT("DragonMaster can act in the round after landing"), Battle->GetActingMember(), 0);

    for (int32 Warrior = 0; Warrior < 5; ++Warrior)
    {
        Battle->MoveSelection(1);
        Battle->ConfirmSelection();
    }
    Battle->ConfirmSelection();
    TestEqual(TEXT("The second Jump takes place on the enemy's sweep round"), Battle->GetRound(), 4);
    const int32 HealthBeforeSweep = Battle->GetMemberHealth(0);
    const int32 TurtleBeforeSweep = Battle->GetMemberHealth(1);
    Battle->MoveSelection(-1);
    Battle->MoveSelection(-1);
    Battle->ConfirmSelection();
    TestTrue(TEXT("The second Jump takes DragonMaster off the stage"), Battle->IsMemberAirborne(0));
    for (int32 Warrior = 1; Warrior < 5; ++Warrior)
    {
        Battle->MoveSelection(1);
        Battle->ConfirmSelection();
    }
    TestTrue(TEXT("The sweep awaits confirmation"), Battle->GetPhase() == EABPartyBattlePhase::EnemyTurn);
    Battle->ConfirmSelection();
    TestEqual(TEXT("The enemy sweep advances the round"), Battle->GetRound(), 5);
    TestEqual(TEXT("An enemy sweep cannot hit an airborne DragonMaster"), Battle->GetMemberHealth(0), HealthBeforeSweep);
    TestTrue(TEXT("The sweep still hits grounded allies"), Battle->GetMemberHealth(1) < TurtleBeforeSweep);
    World->DestroyWorld(false);
    return true;
}

#endif
