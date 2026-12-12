#include "ABPlayerController.h"

#include "ABCampaignMenu.h"
#include "Engine/LocalPlayer.h"
#include "JRPGUIMenuRouter.h"

#include "../Party/ABBattleRewards.h"
#include "../Party/ABPartyInventory.h"
#include "../World/ABTownResident.h"

#include "../Audio/ABAudioSubsystem.h"
#include "../Combat/ABCatacombsWard.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "../Movement/ABExplorer.h"
#include "../Party/ABFieldAppearance.h"
#include "../Party/ABOpeningGathering.h"
#include "../Party/ABPartyBattleComponent.h"
#include "../Party/ABPartyBattleEncounter.h"
#include "../Party/ABPartyShop.h"
#include "../World/ABBuildingSaveGame.h"
#include "Components/BoxComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"

#define LOCTEXT_NAMESPACE "ABFieldParty"

namespace ABFieldParty
{
const TCHAR* HometownPackage = TEXT("/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown");

const TArray<FABFuriousFiveMember>& Roster()
{
    return GetDefault<AABFuriousFiveExplorer>()->Roster;
}

int32 FindIndex(FName Member)
{
    return Roster().IndexOfByPredicate([Member](const FABFuriousFiveMember& Entry) { return Entry.MemberId == Member; });
}

}

bool AABPlayerController::IsCoastalHometown() const
{
    return GetWorld() &&
        UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName()) == ABFieldParty::HometownPackage;
}

void AABPlayerController::OnPossess(APawn* InPawn)
{
    Super::OnPossess(InPawn);
    if (IsLocalController() && IsJournalAvailable())
    {
        const auto& Roster = ABFieldParty::Roster();
        if (bFieldSelectionOpen && Roster.IsValidIndex(FieldSelectionIndex))
        {
            ApplyFieldAppearance(Roster[FieldSelectionIndex].MemberId);
        }
        else
        {
            ApplyFieldAppearance(GetFieldRepresentative());
        }
    }
}

void AABPlayerController::RestoreOpeningState()
{
    PartyBattle->OnBattleFinished.AddUObject(this, &AABPlayerController::FinishPartyBattle);
    if (!IsJournalAvailable())
    {
        return;
    }
    ApplyFieldAppearance(GetFieldRepresentative());
    for (AABOpeningGathering* Gathering : TActorRange<AABOpeningGathering>(GetWorld()))
    {
        Gathering->SetCompleted(Gathering->StoryDiscovery.IsNone()
            ? HasCompletedOpening() : HasDiscovered(Gathering->StoryDiscovery));
    }
    RefreshDiscoveryPresentations();
    if (IsCoastalHometown())
    {
        if (ABFieldParty::FindIndex(GetFieldRepresentative()) == INDEX_NONE)
        {
            ToggleFieldSelection();
        }
    }
    for (AABPartyBattleEncounter* Encounter : TActorRange<AABPartyBattleEncounter>(GetWorld()))
    {
        const bool bCleared = Encounter->EncounterId == AABCatacombsWard::EncounterId
            ? GetCatacombsProgress() >= EABCatacombsProgress::WardDispelled
            : BuildingSave->ClearedPartyEncounters.Contains(Encounter->EncounterId);
        Encounter->SetCleared(bCleared);
    }
}

TArray<FName> AABPlayerController::GetBattlePositionOrder() const
{
    TArray<FName> Order;
    if (BuildingSave)
    {
        for (FName Member : BuildingSave->BattlePositionOrder)
        {
            if (ABFieldParty::FindIndex(Member) != INDEX_NONE)
            {
                Order.AddUnique(Member);
            }
        }
    }
    for (const auto& Member : ABFieldParty::Roster())
    {
        Order.AddUnique(Member.MemberId);
    }
    return Order;
}

bool AABPlayerController::SetBattlePositionOrder(const TArray<FName>& Order)
{
    if (!BuildingSave || IsPartyInputModal() || GetActiveResident() || Order.Num() != ABFieldParty::Roster().Num())
    {
        return false;
    }
    TSet<FName> Seen;
    for (FName Member : Order)
    {
        if (Seen.Contains(Member) || ABFieldParty::FindIndex(Member) == INDEX_NONE)
        {
            return false;
        }
        Seen.Add(Member);
    }
    const TArray<FName> Previous = BuildingSave->BattlePositionOrder;
    const double PreviousHours = BuildingSave->WorldHours;
    const bool bWasDirty = bExplorationSaveDirty;
    BuildingSave->BattlePositionOrder = Order;
    bExplorationSaveDirty = true;
    FlushExplorationSave();
    if (bExplorationSaveDirty)
    {
        BuildingSave->BattlePositionOrder = Previous;
        BuildingSave->WorldHours = PreviousHours;
        bExplorationSaveDirty = bWasDirty;
        return false;
    }
    return true;
}

FName AABPlayerController::GetFieldRepresentative() const
{
    return BuildingSave ? BuildingSave->FieldRepresentative : NAME_None;
}

bool AABPlayerController::ApplyFieldAppearance(FName Member)
{
    const int32 Index = ABFieldParty::FindIndex(Member);
    AABExplorer* Explorer = Cast<AABExplorer>(GetPawn());
    if (Index == INDEX_NONE || !Explorer || Explorer->IsA<AABFuriousFiveExplorer>())
    {
        return false;
    }
    UABFieldAppearance* Appearance = Explorer->GetFieldAppearance();
    if (!Appearance->Apply(ABFieldParty::Roster()[Index]))
    {
        return false;
    }
    Appearance->ApplyGear(GetGearLoadout(Member));
    return true;
}

bool AABPlayerController::HasCompletedOpening() const
{
    return BuildingSave && BuildingSave->bOpeningGathered;
}

AABOpeningGathering* AABPlayerController::FindOpeningGathering() const
{
    const APawn* Explorer = GetPawn();
    if (!Explorer || !BuildingSave || !IsJournalAvailable())
    {
        return nullptr;
    }
    TArray<AActor*> Overlaps;
    Explorer->GetOverlappingActors(Overlaps, AABOpeningGathering::StaticClass());
    for (AActor* Actor : Overlaps)
    {
        AABOpeningGathering* Gathering = CastChecked<AABOpeningGathering>(Actor);
        const bool bAvailable = Gathering->StoryDiscovery.IsNone()
            ? IsCoastalHometown() && !HasCompletedOpening()
            : !HasDiscovered(Gathering->StoryDiscovery) &&
                (Gathering->RequiredDiscovery.IsNone() || HasDiscovered(Gathering->RequiredDiscovery)) &&
                !Gathering->AdditionalRequiredDiscoveries.ContainsByPredicate(
                    [this](FName Id) { return !HasDiscovered(Id); });
        if (bAvailable && !Gathering->GetPrompt().IsEmpty())
        {
            return Gathering;
        }
    }
    return nullptr;
}

AABPartyBattleEncounter* AABPlayerController::FindPartyEncounter() const
{
    TArray<AActor*> Overlaps;
    if (const APawn* Explorer = GetPawn())
    {
        Explorer->GetOverlappingActors(Overlaps, AABPartyBattleEncounter::StaticClass());
    }
    for (AActor* Actor : Overlaps)
    {
        AABPartyBattleEncounter* Encounter = CastChecked<AABPartyBattleEncounter>(Actor);
        if (!Encounter->bRandomEncounter && !Encounter->IsCleared() &&
            (!IsCoastalHometown() || HasCompletedOpening() || Encounter->EncounterId == AABCatacombsWard::EncounterId))
        {
            return Encounter;
        }
    }
    return nullptr;
}

bool AABPlayerController::HasClearedPartyEncounter(FName EncounterId) const
{
    if (EncounterId == AABCatacombsWard::EncounterId)
    {
        return GetCatacombsProgress() >= EABCatacombsProgress::WardDispelled;
    }
    return BuildingSave && BuildingSave->ClearedPartyEncounters.Contains(EncounterId);
}

void AABPlayerController::UpdateRandomEncounters()
{
    const AABExplorer* Explorer = Cast<AABExplorer>(GetPawn());
    if (!IsLocalController() || !BuildingSave || !Explorer || IsInBuildingInterior() ||
        (IsCoastalHometown() && !HasCompletedOpening()))
    {
        RandomEncounterZone.Reset();
        return;
    }

    AABPartyBattleEncounter* Zone = RandomEncounterZone.Get();
    const FVector Position = Explorer->GetActorLocation();
    const auto RollDistance = [](const AABPartyBattleEncounter& Encounter)
    {
        return FMath::FRandRange(FMath::Max(100.0f, Encounter.MinimumTravel),
            FMath::Max3(100.0f, Encounter.MinimumTravel, Encounter.MaximumTravel));
    };
    if (!Zone || !Zone->Bounds->IsOverlappingActor(Explorer))
    {
        RandomEncounterZone.Reset();
        if (IsPartyInputModal() || IsJournalOpen())
        {
            return;
        }
        TArray<AActor*> Overlaps;
        Explorer->GetOverlappingActors(Overlaps, AABPartyBattleEncounter::StaticClass());
        for (AActor* Actor : Overlaps)
        {
            Zone = CastChecked<AABPartyBattleEncounter>(Actor);
            if (Zone->bRandomEncounter)
            {
                RandomEncounterZone = Zone;
                RemainingEncounterDistance = RollDistance(*Zone);
                PreviousEncounterPosition = Position;
                break;
            }
        }
        return;
    }

    const double Step = FVector::Dist2D(Position, PreviousEncounterPosition);
    PreviousEncounterPosition = Position;
    if (IsPartyInputModal() || IsJournalOpen() || !Explorer->GetCharacterMovement()->IsMovingOnGround() ||
        Explorer->IsTraversing() || Step > 220.0)
    {
        return;
    }
    RemainingEncounterDistance -= Step;
    if (RemainingEncounterDistance > 0.0)
    {
        return;
    }

    AABPartyBattleEncounter* Opponent = Zone;
    if (!Zone->RandomGroup.IsNone())
    {
        TArray<AActor*> Overlaps;
        Explorer->GetOverlappingActors(Overlaps, AABPartyBattleEncounter::StaticClass());
        TArray<AABPartyBattleEncounter*> Profiles;
        for (AActor* Actor : Overlaps)
        {
            AABPartyBattleEncounter* Profile = CastChecked<AABPartyBattleEncounter>(Actor);
            if (Profile->bRandomEncounter && Profile->RandomGroup == Zone->RandomGroup && !Profile->IsCleared())
            {
                Profiles.Add(Profile);
            }
        }
        if (!Profiles.IsEmpty())
        {
            Opponent = Profiles[FMath::RandHelper(Profiles.Num())];
        }
    }
    if (PartyBattle->StartEncounter(Opponent))
    {
        RemainingEncounterDistance = RollDistance(*Zone);
        SetPartyMenuMovementLock(true);
    }
}

FText AABPlayerController::DescribePartyEncounter(const AABPartyBattleEncounter& Encounter) const
{
    if (!Encounter.RequiredDiscovery.IsNone() && !HasDiscovered(Encounter.RequiredDiscovery))
    {
        return Encounter.LockedMessage.IsEmpty()
            ? LOCTEXT("EncounterLocked", "Investigate the area before approaching.") : Encounter.LockedMessage;
    }
    if (Encounter.EncounterId == AABCatacombsWard::EncounterId)
    {
        return GetCatacombsProgress() == EABCatacombsProgress::Investigating
            ? LOCTEXT("TouchWardSeal", "E / West   Touch the Ward Seal")
            : LOCTEXT("WardSealLocked", "The Ward Seal awaits a request from the Royal Archive.");
    }
    return Encounter.GetPrompt();
}

const AABOpeningGathering* AABPlayerController::GetActiveOpeningGathering() const
{
    const AABOpeningGathering* Gathering = OpeningGathering.Get();
    return Gathering && Gathering->IsOpenFor(*this) ? Gathering : nullptr;
}

bool AABPlayerController::IsPartyInputModal() const
{
    return bFieldSelectionOpen || bEquipmentOpen || GetActiveOpeningGathering() ||
        GetActiveResident() || PartyBattle->IsBattleOpen();
}

bool AABPlayerController::ConfirmPartyFromJump()
{
    if (!IsPartyInputModal())
    {
        return false;
    }
    ConfirmPartyOption();
    return true;
}

void AABPlayerController::SetPartyMenuMovementLock(bool bLock)
{
    SetIgnoreMoveInput(bLock);
    if (bLock)
    {
        StopMovement();
        if (AABExplorer* Explorer = Cast<AABExplorer>(GetPawn()))
        {
            Explorer->ReleaseMove();
            Explorer->StopJumping();
            Explorer->GetCharacterMovement()->StopMovementImmediately();
        }
    }
}

void AABPlayerController::ToggleFieldSelection()
{
    if (bFieldSelectionOpen)
    {
        CancelFieldSelection();
        return;
    }
    if (!IsJournalAvailable() || IsJournalOpen() || IsPartyInputModal() ||
        (!IsCoastalHometown() && ABFieldParty::FindIndex(GetFieldRepresentative()) == INDEX_NONE))
    {
        return;
    }
    if (const AABExplorer* Explorer = Cast<AABExplorer>(GetPawn());
        Explorer && Explorer->IsTraversing())
    {
        return;
    }
    const auto& Roster = ABFieldParty::Roster();
    if (Roster.IsEmpty())
    {
        return;
    }
    FieldSelectionIndex = FMath::Max(0, ABFieldParty::FindIndex(GetFieldRepresentative()));
    bFieldSelectionOpen = true;
    SetPartyMenuMovementLock(true);
    ApplyFieldAppearance(Roster[FieldSelectionIndex].MemberId);
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->PlayEffect(TEXT("UI"), TEXT("basic_confirm"), {}, 0.36f);
        Audio->SetMusic(EABMusic::Menu);
    }
}

void AABPlayerController::CloseFieldSelection()
{
    bFieldSelectionOpen = false;
    SetPartyMenuMovementLock(false);
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->SetMusic(EABMusic::Explore);
    }
}

void AABPlayerController::AnalyzeBattleTarget()
{
    if (PartyBattle)
    {
        PartyBattle->BeginAnalyze();
    }
}

void AABPlayerController::CancelFieldSelection()
{
    if (GetActiveResident())
    {
        CloseResidentConversation();
        return;
    }
    if (PartyBattle && PartyBattle->IsBattleOpen())
    {
        PartyBattle->CancelTargetSelection();
        return;
    }
    if (bEquipmentOpen)
    {
        CloseEquipment();
        return;
    }
    if (bFieldSelectionOpen && ABFieldParty::FindIndex(GetFieldRepresentative()) != INDEX_NONE)
    {
        ApplyFieldAppearance(GetFieldRepresentative());
        CloseFieldSelection();
    }
}

void AABPlayerController::PreviousPartyOption()
{
    MovePartySelection(-1);
}

void AABPlayerController::NextPartyOption()
{
    MovePartySelection(1);
}

void AABPlayerController::MovePartySelection(int32 Direction)
{
    if (PartyBattle->IsBattleOpen() || bEquipmentOpen || bFieldSelectionOpen)
    {
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->PlayEffect(TEXT("UI"), TEXT("basic_navigate"), {}, 0.24f);
        }
    }
    if (PartyBattle->IsBattleOpen())
    {
        PartyBattle->MoveSelection(Direction);
    }
    else if (bEquipmentOpen)
    {
        const int32 Count = GetGearMenuItems().Num();
        if (Count > 0)
        {
            GearCursor = (GearCursor + Direction + Count) % Count;
        }
    }
    else if (bFieldSelectionOpen)
    {
        const auto& Roster = ABFieldParty::Roster();
        FieldSelectionIndex = (FieldSelectionIndex + Direction + Roster.Num()) % Roster.Num();
        ApplyFieldAppearance(Roster[FieldSelectionIndex].MemberId);
    }
    else if (const AABTownResident* Resident = GetActiveResident())
    {
        const int32 Count = Resident->Topics.Num();
        ResidentTopic = (ResidentTopic + Direction + Count) % Count;
    }
}

void AABPlayerController::ConfirmPartyOption()
{
    if (GetActiveResident())
    {
        SelectResidentTopic();
        return;
    }
    if (PartyBattle->IsBattleOpen())
    {
        PartyBattle->ConfirmSelection();
        return;
    }
    if (bEquipmentOpen)
    {
        ConfirmEquipment();
        return;
    }
    if (GetActiveOpeningGathering())
    {
        HandlePartyInteraction();
        return;
    }
    if (!bFieldSelectionOpen || !BuildingSave)
    {
        return;
    }
    const FName Member = ABFieldParty::Roster()[FieldSelectionIndex].MemberId;
    if (!ApplyFieldAppearance(Member))
    {
        SetWaystationNotice(LOCTEXT("MissingRig", "This warrior's appearance could not be loaded."));
        return;
    }
    const FName PreviousMember = BuildingSave->FieldRepresentative;
    if (PreviousMember != Member)
    {
        const bool bWasDirty = bExplorationSaveDirty;
        const double PreviousHours = BuildingSave->WorldHours;
        BuildingSave->FieldRepresentative = Member;
        bExplorationSaveDirty = true;
        FlushExplorationSave();
        if (bExplorationSaveDirty)
        {
            BuildingSave->FieldRepresentative = PreviousMember;
            BuildingSave->WorldHours = PreviousHours;
            bExplorationSaveDirty = bWasDirty;
            SetWaystationNotice(LOCTEXT("LeaderSaveFailed", "The choice could not be saved. Try again."));
            return;
        }
    }
    CloseFieldSelection();
}

bool AABPlayerController::HandlePartyInteraction()
{
    if (bFieldSelectionOpen || bEquipmentOpen || PartyBattle->IsBattleOpen() || GetActiveResident())
    {
        ConfirmPartyOption();
        return true;
    }
    if (AABOpeningGathering* Gathering = OpeningGathering.Get(); Gathering && Gathering->IsOpenFor(*this))
    {
        if (Gathering->Advance(*this))
        {
            const FName Story = Gathering->StoryDiscovery;
            const bool bWasDirty = bExplorationSaveDirty;
            const double PreviousHours = BuildingSave->WorldHours;
            const int32 PreviousGold = BuildingSave->PartyGold;
            const FABGearItem* Reward = ABPartyGear::Find(Gathering->RewardGear);
            const bool bGrantGear = !Story.IsNone() && Reward && !OwnsGear(Reward->Id);
            if (bGrantGear && !PartyInventory->Add(Reward->Id))
            {
                SetWaystationNotice(LOCTEXT("ConversationInventoryFailed", "The reward could not be stored. Retry the conversation."));
                return true;
            }
            const int32 GoldAward = FMath::Clamp(Gathering->RewardGold, 0, 9999);
            if (Story.IsNone())
            {
                BuildingSave->bOpeningGathered = true;
            }
            else
            {
                BuildingSave->Discoveries.Add(Story, Gathering->StoryEntry);
                BuildingSave->PartyGold = FMath::Min(999999, BuildingSave->PartyGold + GoldAward);
            }
            bExplorationSaveDirty = true;
            FlushExplorationSave();
            if (bExplorationSaveDirty)
            {
                if (Story.IsNone())
                {
                    BuildingSave->bOpeningGathered = false;
                }
                else
                {
                    BuildingSave->Discoveries.Remove(Story);
                    BuildingSave->PartyGold = PreviousGold;
                    if (bGrantGear)
                    {
                        PartyInventory->Remove(Reward->Id);
                    }
                }
                BuildingSave->WorldHours = PreviousHours;
                bExplorationSaveDirty = bWasDirty;
                SetWaystationNotice(LOCTEXT("OpeningSaveFailed", "The conversation could not be saved. Try again."));
                return true;
            }
            Gathering->SetCompleted(true);
            OpeningGathering.Reset();
            if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
            {
                Audio->SetMusic(Story == TEXT("ashlands.calamity-resolved") ? EABMusic::Epilogue : EABMusic::Explore);
                Audio->PlayDiscovery(Story, Gathering->GetActorLocation(), false);
            }
            if (Story.IsNone())
            {
                SetWaystationNotice(LOCTEXT("RoadObjective", "Take the inland road to Elderboom."));
            }
            else
            {
                RefreshDiscoveryPresentations();
                if (bGrantGear)
                {
                    SetWaystationNotice(GoldAward > 0
                        ? FText::Format(LOCTEXT("StoryReward", "Received {0} and {1} gold."), Reward->Name, GoldAward)
                        : FText::Format(LOCTEXT("StoryGearReward", "Received {0}."), Reward->Name));
                }
                else
                {
                    SetWaystationNotice(LOCTEXT("StoryRecorded", "Objective updated in the journal."));
                }
            }
        }
        return true;
    }
    if (AABOpeningGathering* Gathering = FindOpeningGathering(); Gathering && Gathering->TryBegin(*this))
    {
        OpeningGathering = Gathering;
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->StartStoryMusic(Gathering->StoryDiscovery);
        }
        return true;
    }
    if (AABPartyBattleEncounter* Encounter = FindPartyEncounter())
    {
        if ((Encounter->RequiredDiscovery.IsNone() || HasDiscovered(Encounter->RequiredDiscovery)) &&
            (Encounter->EncounterId != AABCatacombsWard::EncounterId ||
            GetCatacombsProgress() == EABCatacombsProgress::Investigating) && PartyBattle->StartEncounter(Encounter))
        {
            SetPartyMenuMovementLock(true);
        }
        return true;
    }
    if (const AABPartyShop* Shop = FindPartyShop())
    {
        if (Shop->RequiredDiscovery.IsNone() || HasDiscovered(Shop->RequiredDiscovery))
        {
            if (ULocalPlayer* LocalPlayer = GetLocalPlayer())
            {
                SetWaystationNotice(FText::GetEmpty());
                if (LocalPlayer->GetSubsystem<UJRPGUIMenuRouter>()->OpenRoot(UABShopScreen::StaticClass(), true, true))
                {
                    UpdateCompass();
                }
            }
        }
        return true;
    }
    return false;
}

FABBattleRewards GetBattleRewards(const AABPlayerController& Player, const AABPartyBattleEncounter* Encounter)
{
    FABBattleRewards Rewards;
    if (!Encounter || Encounter->EncounterId.IsNone())
    {
        return Rewards;
    }
    if (Encounter->EncounterId == AABCatacombsWard::EncounterId)
    {
        Rewards.bOpensWardStair = Player.GetCatacombsProgress() == EABCatacombsProgress::Investigating;
        return Rewards;
    }
    if (!Encounter->bRandomEncounter && Player.HasClearedPartyEncounter(Encounter->EncounterId))
    {
        return Rewards;
    }
    const int32 Award = FMath::Clamp(Encounter->GoldReward, 0, 9999);
    const int32 DefaultExperience = Encounter->bRandomEncounter ? 12 + Award / 2 : 30 + Award / 2;
    const int32 Experience = Encounter->ExperienceReward > 0
        ? FMath::Min(9999, Encounter->ExperienceReward)
        : DefaultExperience + (Encounter->GetEnemyCount() - 1) * 12;
    Rewards.Gold = FMath::Clamp(999999 - Player.GetPartyGold(), 0, Award);
    Rewards.Experience = FMath::Clamp(999999 - Player.GetPartyExperience(), 0, Experience);
    const FABGearItem* Gear = ABPartyGear::Find(Encounter->GearReward);
    if (Gear && !Player.OwnsGear(Gear->Id))
    {
        Rewards.Gear = Gear->Id;
    }
    return Rewards;
}

void AABPlayerController::FinishPartyBattle(EABPartyBattleOutcome Outcome, AABPartyBattleEncounter* Encounter)
{
    SetPartyMenuMovementLock(false);
    if (Encounter && Encounter->EncounterId == AABCatacombsWard::EncounterId)
    {
        FinishCatacombsEncounter(Outcome, *Encounter);
        return;
    }
    if (Outcome == EABPartyBattleOutcome::Victory && Encounter && !Encounter->EncounterId.IsNone() && BuildingSave)
    {
        const bool bOneTime = !Encounter->bRandomEncounter;
        if (bOneTime && HasClearedPartyEncounter(Encounter->EncounterId))
        {
            return;
        }
        const FABBattleRewards Rewards = GetBattleRewards(*this, Encounter);
        const FABGearItem* Reward = ABPartyGear::Find(Rewards.Gear);
        const bool bGrantGear = Reward != nullptr;
        if (bGrantGear && !PartyInventory->Add(Reward->Id))
        {
            SetWaystationNotice(LOCTEXT("BattleInventoryFailed", "The reward could not be stored. The encounter is available to retry."));
            return;
        }
        const int32 PreviousGold = BuildingSave->PartyGold;
        const int32 PreviousExperience = BuildingSave->PartyExperience;
        const int32 PreviousRank = GetPartyRank();
        const double PreviousHours = BuildingSave->WorldHours;
        const bool bWasDirty = bExplorationSaveDirty;
        if (bOneTime)
        {
            BuildingSave->ClearedPartyEncounters.Add(Encounter->EncounterId);
        }
        BuildingSave->PartyGold = FMath::Min(999999, PreviousGold + Rewards.Gold);
        BuildingSave->PartyExperience = FMath::Min(999999, PreviousExperience + Rewards.Experience);
        bExplorationSaveDirty = true;
        FlushExplorationSave();
        if (bExplorationSaveDirty)
        {
            if (bOneTime)
            {
                BuildingSave->ClearedPartyEncounters.Remove(Encounter->EncounterId);
            }
            BuildingSave->PartyGold = PreviousGold;
            BuildingSave->PartyExperience = PreviousExperience;
            if (bGrantGear)
            {
                PartyInventory->Remove(Reward->Id);
            }
            BuildingSave->WorldHours = PreviousHours;
            bExplorationSaveDirty = bWasDirty;
            SetWaystationNotice(LOCTEXT("BattleSaveFailed", "Victory could not be saved. The encounter is available to retry."));
        }
        else
        {
            if (bOneTime)
            {
                Encounter->SetCleared(true);
            }
            const int32 Rank = GetPartyRank();
            FText Notice = FText::Format(LOCTEXT("VictoryRewards", "Victory. +{0} gold, +{1} XP."),
                BuildingSave->PartyGold - PreviousGold, BuildingSave->PartyExperience - PreviousExperience);
            if (bGrantGear)
            {
                Notice = FText::Format(LOCTEXT("VictoryGearReward", "{0} Found {1}."), Notice, Reward->Name);
            }
            if (Rank > PreviousRank)
            {
                Notice = FText::Format(LOCTEXT("VictoryRankReward", "{0} Party rank {1}."), Notice, Rank);
            }
            SetWaystationNotice(Notice);
        }
    }
}

#undef LOCTEXT_NAMESPACE
