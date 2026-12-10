#include "ABPartyBattleComponent.h"

#if WITH_DEV_AUTOMATION_TESTS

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

#endif
