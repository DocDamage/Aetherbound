#include "ABPlayerController.h"

#include "../Movement/ABExplorer.h"
#include "../World/ABBuildingSaveGame.h"
#include "../World/ABDiscoveryMarker.h"
#include "Components/InputComponent.h"
#include "Engine/World.h"
#include "GameFramework/PawnMovementComponent.h"
#include "InputCoreTypes.h"

#define LOCTEXT_NAMESPACE "ABExplorationJournal"

namespace
{
struct FTrailClue
{
    FName Id;
    FABDiscoveryEntry Page;
};

const TArray<FTrailClue>& GetEldervaleTrail()
{
    static const TArray<FTrailClue> Trail = {
        {TEXT("eldervale.elderboom.roadstone"),
            {LOCTEXT("Roadstone", "Elderboom roadstone"), LOCTEXT("Elderboom", "Elderboom Village"),
             LOCTEXT("RoadstoneClue", "Follow the village road to the signed Whisperwood trail and look for the carved stone beside it.")}},
        {TEXT("eldervale.whisperwood.birch-trail"),
            {LOCTEXT("BirchTrail", "Birch trail marker"), LOCTEXT("Whisperwood", "Whisperwood Forest"),
             LOCTEXT("BirchTrailClue", "Look among the birches beyond Whisperwood's arrival from Elderboom.")}},
        {TEXT("eldervale.faymere.ferry"),
            {LOCTEXT("Ferry", "Ferry tally"), LOCTEXT("Faymere", "Faymere River Village"),
             LOCTEXT("FerryClue", "Follow Faymere's west bank toward the road to Highcrest.")}},
        {TEXT("eldervale.highcrest.terrace"),
            {LOCTEXT("Terrace", "Terrace inscription"), LOCTEXT("Highcrest", "Highcrest Capital"),
             LOCTEXT("TerraceClue", "Climb the Marble Stair and look beside the monument in Terrace Plaza.")}},
    };
    return Trail;
}
}

void AABPlayerController::SetupInputComponent()
{
    Super::SetupInputComponent();
    if (!InputComponent)
    {
        return;
    }

    auto BindKey = [this](const FKey& Key, void (AABPlayerController::*Handler)())
    {
        InputComponent->BindKey(Key, IE_Pressed, this, Handler).bConsumeInput = false;
    };
    BindKey(EKeys::J, &AABPlayerController::ToggleJournal);
    BindKey(EKeys::Gamepad_Special_Left, &AABPlayerController::ToggleJournal);
    BindKey(EKeys::PageUp, &AABPlayerController::PreviousJournalPage);
    BindKey(EKeys::PageDown, &AABPlayerController::NextJournalPage);
    BindKey(EKeys::Gamepad_LeftShoulder, &AABPlayerController::PreviousJournalPage);
    BindKey(EKeys::Gamepad_RightShoulder, &AABPlayerController::NextJournalPage);
    BindKey(EKeys::R, &AABPlayerController::RestAtWaystation);
    BindKey(EKeys::Gamepad_FaceButton_Top, &AABPlayerController::RestAtWaystation);
    BindKey(EKeys::F, &AABPlayerController::StrikeCatacombsWard);
    BindKey(EKeys::Gamepad_FaceButton_Right, &AABPlayerController::StrikeCatacombsWard);
    BindKey(EKeys::LeftShift, &AABPlayerController::DodgeCatacombsWard);
    BindKey(EKeys::Gamepad_RightShoulder, &AABPlayerController::DodgeCatacombsWard);
}

bool AABPlayerController::IsJournalAvailable() const
{
    if (const UWorld* World = GetWorld())
    {
        const FString Package = UWorld::RemovePIEPrefix(World->GetOutermost()->GetName());
        return Package.StartsWith(TEXT("/Game/Aetherbound/World/Eldervale/")) ||
            Package.StartsWith(TEXT("/Game/Aetherbound/World/Overworld/"));
    }
    return false;
}

AABDiscoveryMarker* AABPlayerController::FindDiscovery() const
{
    const APawn* Explorer = GetPawn();
    if (!Explorer || !IsJournalAvailable())
    {
        return nullptr;
    }

    TArray<AActor*> Overlaps;
    Explorer->GetOverlappingActors(Overlaps, AABDiscoveryMarker::StaticClass());
    AABDiscoveryMarker* Nearest = nullptr;
    double NearestDistance = TNumericLimits<double>::Max();
    for (AActor* Actor : Overlaps)
    {
        AABDiscoveryMarker* Marker = CastChecked<AABDiscoveryMarker>(Actor);
        const double Distance = FVector::DistSquared(Explorer->GetActorLocation(), Marker->GetActorLocation());
        if (!Marker->DiscoveryId.IsNone() && !Marker->Entry.Title.IsEmpty() &&
            (Distance < NearestDistance ||
             (Nearest && Distance == NearestDistance && Marker->DiscoveryId.LexicalLess(Nearest->DiscoveryId))))
        {
            Nearest = Marker;
            NearestDistance = Distance;
        }
    }
    return Nearest;
}

bool AABPlayerController::HasDiscovered(FName DiscoveryId) const
{
    return BuildingSave && BuildingSave->Discoveries.Contains(DiscoveryId);
}

int32 AABPlayerController::GetDiscoveryCount() const
{
    return BuildingSave ? BuildingSave->Discoveries.Num() : 0;
}

int32 AABPlayerController::GetEldervaleTrailCount() const
{
    int32 Count = 0;
    for (const FTrailClue& Clue : GetEldervaleTrail())
    {
        Count += HasDiscovered(Clue.Id) ? 1 : 0;
    }
    return Count;
}

int32 AABPlayerController::GetEldervaleTrailTotal() const
{
    return GetEldervaleTrail().Num();
}

FName AABPlayerController::GetJournalSelection() const
{
    return JournalPages.IsValidIndex(JournalPageIndex) ? JournalPages[JournalPageIndex] : NAME_None;
}

const FABDiscoveryEntry* AABPlayerController::GetJournalEntry() const
{
    const FName Selection = GetJournalSelection();
    if (Selection == CourierPageId)
    {
        return GetCourierPage();
    }
    if (Selection == CatacombsPageId)
    {
        return GetCatacombsPage();
    }
    if (BuildingSave)
    {
        if (const FABDiscoveryEntry* Discovered = BuildingSave->Discoveries.Find(Selection))
        {
            return Discovered;
        }
    }

    const FTrailClue* Clue = GetEldervaleTrail().FindByPredicate([Selection](const FTrailClue& Entry)
    {
        return Entry.Id == Selection;
    });
    return Clue ? &Clue->Page : nullptr;
}

void AABPlayerController::ReadDiscovery(const AABDiscoveryMarker& Marker)
{
    if (!BuildingSave)
    {
        return;
    }
    if (!HasDiscovered(Marker.DiscoveryId))
    {
        BuildingSave->Discoveries.Add(Marker.DiscoveryId, Marker.Entry);
        bExplorationSaveDirty = true;
    }
    FlushExplorationSave();
    OpenJournal(Marker.DiscoveryId);
}

void AABPlayerController::OpenJournal(FName Selection)
{
    if (!IsLocalController() || bJournalOpen || IsInCatacombsCombat() || !IsJournalAvailable())
    {
        return;
    }
    JournalPages.Reset();
    for (const FTrailClue& Clue : GetEldervaleTrail())
    {
        JournalPages.Add(Clue.Id);
    }
    if (BuildingSave)
    {
        TArray<FName> Optional;
        BuildingSave->Discoveries.GetKeys(Optional);
        Optional.Sort(FNameLexicalLess());
        for (const FName Id : Optional)
        {
            JournalPages.AddUnique(Id);
        }
    }
    if (GetCourierPage())
    {
        JournalPages.Add(CourierPageId);
    }
    if (GetCatacombsPage())
    {
        JournalPages.Add(CatacombsPageId);
    }
    JournalPageIndex = FMath::Max(0, JournalPages.IndexOfByKey(Selection));
    bJournalOpen = true;
    SetIgnoreMoveInput(true);
    StopMovement();
    if (AABExplorer* Explorer = Cast<AABExplorer>(GetPawn()))
    {
        Explorer->ReleaseMove();
        Explorer->GetMovementComponent()->StopMovementImmediately();
    }
}

void AABPlayerController::ToggleJournal()
{
    if (!bJournalOpen)
    {
        OpenJournal(GetJournalSelection());
        return;
    }
    bJournalOpen = false;
    SetIgnoreMoveInput(false);
    FlushExplorationSave();
}

void AABPlayerController::PreviousJournalPage()
{
    if (bJournalOpen)
    {
        JournalPageIndex = FMath::Max(0, JournalPageIndex - 1);
    }
}

void AABPlayerController::NextJournalPage()
{
    if (bJournalOpen)
    {
        JournalPageIndex = FMath::Min(JournalPages.Num() - 1, JournalPageIndex + 1);
    }
}

#undef LOCTEXT_NAMESPACE
