#include "ABPlayerController.h"

#include "../Combat/ABCatacombsWard.h"
#include "../Party/ABPartyBattleComponent.h"
#include "../Party/ABPartyBattleEncounter.h"
#include "../World/ABBuildingSaveGame.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"

#define LOCTEXT_NAMESPACE "ABCatacombsQuest"

const FName AABPlayerController::CatacombsPageId(TEXT("eldervale.silent-watch"));

EABCatacombsProgress AABPlayerController::GetCatacombsProgress() const
{
    return BuildingSave ? BuildingSave->CatacombsProgress : EABCatacombsProgress::NotStarted;
}

AABCatacombsArchive* AABPlayerController::FindCatacombsArchive() const
{
    TArray<AActor*> Hits;
    if (const APawn* ControlledPawn = GetPawn())
    {
        ControlledPawn->GetOverlappingActors(Hits, AABCatacombsArchive::StaticClass());
    }
    return Hits.IsEmpty() ? nullptr : CastChecked<AABCatacombsArchive>(Hits[0]);
}

bool AABPlayerController::SaveCatacombsProgress(EABCatacombsProgress Progress)
{
    if (!BuildingSave)
    {
        return false;
    }
    const EABCatacombsProgress PreviousProgress = BuildingSave->CatacombsProgress;
    const double PreviousHours = BuildingSave->WorldHours;
    const bool bWasDirty = bExplorationSaveDirty;
    BuildingSave->CatacombsProgress = Progress;
    bExplorationSaveDirty = true;
    FlushExplorationSave();
    if (bExplorationSaveDirty)
    {
        BuildingSave->CatacombsProgress = PreviousProgress;
        BuildingSave->WorldHours = PreviousHours;
        bExplorationSaveDirty = bWasDirty;
        SetWaystationNotice(LOCTEXT("SaveFailed", "Quest progress could not be saved. Try again."));
        return false;
    }
    return true;
}

void AABPlayerController::InteractWithCatacombsArchive()
{
    const EABCatacombsProgress Progress = GetCatacombsProgress();
    if (Progress == EABCatacombsProgress::NotStarted && !SaveCatacombsProgress(EABCatacombsProgress::Investigating))
    {
        return;
    }
    if (Progress == EABCatacombsProgress::WardDispelled && !SaveCatacombsProgress(EABCatacombsProgress::Complete))
    {
        return;
    }
    OpenJournal(CatacombsPageId);
}

void AABPlayerController::FinishCatacombsEncounter(EABPartyBattleOutcome Outcome, AABPartyBattleEncounter& Encounter)
{
    if (Outcome == EABPartyBattleOutcome::Defeat)
    {
        RetryCatacombsEncounter();
    }
    else if (Outcome == EABPartyBattleOutcome::Victory && GetCatacombsProgress() == EABCatacombsProgress::Investigating &&
        SaveCatacombsProgress(EABCatacombsProgress::WardDispelled))
    {
        Encounter.SetCleared(true);
        SetWaystationNotice(LOCTEXT("StairOpened", "Hollow Sentinel defeated. The Ward Stair is open."));
    }
}

void AABPlayerController::RetryCatacombsEncounter()
{
    int32 NumStarts = 0;
    for (const APlayerStart* Start : TActorRange<APlayerStart>(GetWorld()))
    {
        NumStarts += Start->PlayerStartTag == AABCatacombsWard::RetryArrival ? 1 : 0;
    }
    FlushExplorationSave();
    if (bExplorationSaveDirty || NumStarts != 1)
    {
        SetWaystationNotice(LOCTEXT("RetryBlocked", "The retry checkpoint could not be loaded."));
        return;
    }
    SetPartyMenuMovementLock(true);
    const FString Package = UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName());
    UGameplayStatics::OpenLevel(this, FName(*Package), true,
        TEXT("Arrival=") + AABCatacombsWard::RetryArrival.ToString());
}

const FABDiscoveryEntry* AABPlayerController::GetCatacombsPage() const
{
    static const FText Title = LOCTEXT("Title", "The Silent Watch");
    static const FABDiscoveryEntry Investigating{
        Title, LOCTEXT("Investigate", "Next stop | Keepers' Rest"),
        LOCTEXT("RequestParty", "The Royal Archive asks the five to quiet the Hollow Sentinel. Enter the Catacombs from Crownfall's west aisle and touch the Ward Seal. Watch which warrior it targets and use Guard to soften its attacks.")};
    static const FABDiscoveryEntry Cleared{
        Title, LOCTEXT("Dispelled", "Next stop | Royal Archive"),
        LOCTEXT("Return", "The Hollow Sentinel has fallen silent. Use the Ward Stair on the north side of Keepers' Rest to return directly to Crownfall, then report to the Royal Archive.")};
    static const FABDiscoveryEntry Complete{
        Title, LOCTEXT("Complete", "Complete | Ward Stair open"),
        LOCTEXT("Reported", "The Royal Archive recorded the end of the Silent Watch. The Keepers' Rest is quiet, and the Ward Stair remains open.")};
    switch (GetCatacombsProgress())
    {
        case EABCatacombsProgress::Investigating: return &Investigating;
        case EABCatacombsProgress::WardDispelled: return &Cleared;
        case EABCatacombsProgress::Complete: return &Complete;
        default: return nullptr;
    }
}

#undef LOCTEXT_NAMESPACE
