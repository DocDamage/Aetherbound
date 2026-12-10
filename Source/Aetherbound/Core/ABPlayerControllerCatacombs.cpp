#include "ABPlayerController.h"

#include "../Combat/ABCatacombsWard.h"
#include "../Movement/ABExplorer.h"
#include "../World/ABBuildingSaveGame.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"

#define LOCTEXT_NAMESPACE "ABCatacombsQuest"

namespace
{
template <class T>
T* FindOverlapping(const APawn* Pawn)
{
    if (Pawn)
    {
        TArray<AActor*> Hits;
        Pawn->GetOverlappingActors(Hits, T::StaticClass());
        if (!Hits.IsEmpty())
        {
            return CastChecked<T>(Hits[0]);
        }
    }
    return nullptr;
}
}

const FName AABPlayerController::CatacombsPageId(TEXT("eldervale.silent-watch"));

EABCatacombsProgress AABPlayerController::GetCatacombsProgress() const
{
    return BuildingSave ? BuildingSave->CatacombsProgress : EABCatacombsProgress::NotStarted;
}

AABCatacombsArchive* AABPlayerController::FindCatacombsArchive() const
{
    return FindOverlapping<AABCatacombsArchive>(GetPawn());
}

AABCatacombsWard* AABPlayerController::FindCatacombsWard() const
{
    return FindOverlapping<AABCatacombsWard>(GetPawn());
}

AABCatacombsWard* AABPlayerController::GetActiveCatacombsWard() const
{
    AABCatacombsWard* Ward = CatacombsWard.Get();
    return Ward && (Ward->IsFighting() || Ward->GetPhase() == EABWardPhase::Defeated) ? Ward : nullptr;
}

bool AABPlayerController::IsInCatacombsCombat() const
{
    return GetActiveCatacombsWard() != nullptr;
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

void AABPlayerController::RestoreCatacombsWard()
{
    if (GetCatacombsProgress() >= EABCatacombsProgress::WardDispelled)
    {
        for (AABCatacombsWard* Ward : TActorRange<AABCatacombsWard>(GetWorld()))
        {
            Ward->RestoreCleared();
        }
    }
}

bool AABPlayerController::DispelCatacombsWard()
{
    if (!SaveCatacombsProgress(EABCatacombsProgress::WardDispelled))
    {
        return false;
    }
    SetWaystationNotice(LOCTEXT("StairOpened", "Hollow Sentinel defeated. The Ward Stair is open."));
    return true;
}

void AABPlayerController::OnCatacombsDefeat(const AABCatacombsWard& Ward)
{
    if (CatacombsWard.Get() != &Ward)
    {
        return;
    }
    SetIgnoreMoveInput(true);
    StopMovement();
    if (AABExplorer* Explorer = Cast<AABExplorer>(GetPawn()))
    {
        Explorer->ReleaseMove();
        Explorer->GetCharacterMovement()->StopMovementImmediately();
    }
}

void AABPlayerController::RetryCatacombsWard()
{
    const AABCatacombsWard* Ward = GetActiveCatacombsWard();
    if (!Ward || Ward->GetPhase() != EABWardPhase::Defeated || bCatacombsRetryQueued)
    {
        return;
    }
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
    bCatacombsRetryQueued = true;
    const FString Package = UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName());
    UGameplayStatics::OpenLevel(this, FName(*Package), true,
        TEXT("Arrival=") + AABCatacombsWard::RetryArrival.ToString());
}

void AABPlayerController::StrikeCatacombsWard()
{
    AABExplorer* Explorer = Cast<AABExplorer>(GetPawn());
    if (AABCatacombsWard* Ward = GetActiveCatacombsWard(); Explorer && Ward && IsLocalController())
    {
        Ward->Strike(*Explorer);
    }
}

void AABPlayerController::DodgeCatacombsWard()
{
    const AABCatacombsWard* Ward = GetActiveCatacombsWard();
    if (AABExplorer* Explorer = Cast<AABExplorer>(GetPawn()); Explorer && Ward && Ward->IsFighting() && IsLocalController())
    {
        Explorer->TryWardDodge();
    }
}

const FABDiscoveryEntry* AABPlayerController::GetCatacombsPage() const
{
    static const FText Title = LOCTEXT("Title", "The Silent Watch");
    static const FABDiscoveryEntry Investigating{
        Title, LOCTEXT("Investigate", "Next stop | Keepers' Rest"),
        LOCTEXT("Request", "The Royal Archive asks you to quiet the Hollow Sentinel. Enter the Catacombs from Crownfall's west aisle and touch the Ward Seal. Dodge its amber pulse, then strike when the ward turns blue.")};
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
