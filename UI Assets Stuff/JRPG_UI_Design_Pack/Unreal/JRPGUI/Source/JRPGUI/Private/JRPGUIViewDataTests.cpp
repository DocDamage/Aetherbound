#include "JRPGUIViewData.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJRPGSaveRulesTest, "JRPG.UI.SaveRules",
    EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FJRPGSaveRulesTest::RunTest(const FString& Parameters)
{
    FJRPGSaveContext C;
    auto Check = [this, &C](const TCHAR* Label, EJRPGSaveAvailability Expected)
    {
        TestEqual(Label, static_cast<uint8>(UJRPGUIViewData::EvaluateManualSave(C)), static_cast<uint8>(Expected));
    };
    Check(TEXT("Unknown location fails closed"), EJRPGSaveAvailability::UnknownLocation);
    C.Location = EJRPGLocationKind::WildernessOrOverworld;
    Check(TEXT("Overworld save"), EJRPGSaveAvailability::Allowed);
    for (EJRPGLocationKind L : {EJRPGLocationKind::Town, EJRPGLocationKind::Castle, EJRPGLocationKind::Dungeon})
    {
        C.Location = L;
        C.bAtDesignatedSavePoint = false;
        Check(TEXT("Restricted area needs a point"), EJRPGSaveAvailability::NeedSavePoint);
        C.bAtDesignatedSavePoint = true;
        Check(TEXT("Designated point allowed"), EJRPGSaveAvailability::Allowed);
    }
    C.bInCombat = true;
    Check(TEXT("Combat overrides point"), EJRPGSaveAvailability::InCombat);
    C.bInCombat = false;
    C.bTransitioning = true;
    Check(TEXT("Transition overrides point"), EJRPGSaveAvailability::Transitioning);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJRPGPartyViewTest, "JRPG.UI.PartyView",
    EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FJRPGPartyViewTest::RunTest(const FString& Parameters)
{
    TArray<FJRPGPartyMemberView> Party;
    TestFalse(TEXT("Empty is invalid"), UJRPGUIViewData::IsFiveMemberParty(Party));
    for (int32 I = 0; I < 5; ++I)
    {
        FJRPGPartyMemberView& Member = Party.AddDefaulted_GetRef();
        Member.CharacterId = FName(*FString::Printf(TEXT("TestCharacter%d"), I));
    }
    TestTrue(TEXT("Five unique members"), UJRPGUIViewData::IsFiveMemberParty(Party));
    Party[4].CharacterId = Party[0].CharacterId;
    TestFalse(TEXT("Duplicate is invalid"), UJRPGUIViewData::IsFiveMemberParty(Party));
    TestEqual(TEXT("Zero maximum"), UJRPGUIViewData::SafeFraction(10, 0), 0.0f);
    TestEqual(TEXT("Half"), UJRPGUIViewData::SafeFraction(5, 10), 0.5f);
    TestEqual(TEXT("Upper clamp"), UJRPGUIViewData::SafeFraction(20, 10), 1.0f);
    TestEqual(TEXT("Lower clamp"), UJRPGUIViewData::SafeFraction(-1, 10), 0.0f);
    return true;
}
#endif
