#include "ABPartyBattleComponent.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "ABPartyBattleEncounter.h"
#include "Engine/World.h"
#include "Misc/AutomationTest.h"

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

#endif
