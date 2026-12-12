#include "ABPlayerController.h"

#include "../Audio/ABAudioSubsystem.h"
#include "../Camera/ABCameraManager.h"
#include "../Movement/ABExplorer.h"
#include "../Party/ABPartyInventory.h"
#include "../World/ABBuildingDoor.h"
#include "../World/ABBuildingSaveGame.h"
#include "../World/ABRoomLamp.h"
#include "../World/ABWorldClock.h"
#include "CometforgeSubsystem.h"
#include "Engine/GameInstance.h"
#include "Engine/Level.h"
#include "Engine/LevelStreamingDynamic.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PawnMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "HAL/PlatformMisc.h"
#include "InteractionComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "TimerManager.h"

void AABPlayerController::BeginPlay()
{
    Super::BeginPlay();
    if (IsLocalController())
    {
        LoadCampaignAccessibility();
        if (QueueBootTitleScreen())
        {
            return;
        }
        BuildingSave = Cast<UABBuildingSaveGame>(UGameplayStatics::LoadGameFromSlot(GetBuildingSaveSlot(), 0));
        if (!BuildingSave)
        {
            BuildingSave = NewObject<UABBuildingSaveGame>(this);
        }
        const bool bManualArrival = RestoreManualArrival();
        PartyInventory->RestoreFromSave(BuildingSave->OwnedGear);
        GetGameInstance()->GetSubsystem<UCometforgeSubsystem>()->RestoreMemorySnapshot(BuildingSave->ResidentMemory);
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->EnterRegion(*GetWorld(), HasDiscovered(TEXT("ashlands.calamity-resolved")));
        }
        if (!bManualArrival)
        {
            RestoreExplorationTimeAndCheckpoint();
        }
        RestoreOpeningState();
    }
}

FString AABPlayerController::GetBuildingSaveSlot() const
{
#if !UE_BUILD_SHIPPING
    FString PlaytestMode;
    if (FParse::Value(FCommandLine::Get(), TEXT("ABFinaleTest="), PlaytestMode))
    {
        return TEXT("AetherboundFinaleAutomation");
    }
    if (FParse::Value(FCommandLine::Get(), TEXT("ABNerathisTest="), PlaytestMode))
    {
        return TEXT("AetherboundNerathisAutomation");
    }
    if (FParse::Value(FCommandLine::Get(), TEXT("ABTidebreakTest="), PlaytestMode))
    {
        return TEXT("AetherboundTidebreakAutomation");
    }
    if (FParse::Value(FCommandLine::Get(), TEXT("ABCatacombsTest="), PlaytestMode))
    {
        return TEXT("AetherboundCatacombsAutomation");
    }
#endif
    if (GetWorld()->WorldType == EWorldType::PIE)
    {
        const FString TestSlot = FPlatformMisc::GetEnvironmentVariable(TEXT("AB_BUILDING_PIE_SAVE_SLOT"));
        return TestSlot.IsEmpty() ? TEXT("AetherboundBuildingsPIE") : TestSlot;
    }
    return TEXT("AetherboundBuildings");
}

bool AABPlayerController::HasVisitedBuilding(FName BuildingId) const
{
    return BuildingSave && BuildingSave->VisitedBuildings.Contains(BuildingId);
}

void AABPlayerController::RecordBuildingVisit(FName BuildingId)
{
    if (!BuildingSave || BuildingId.IsNone())
    {
        return;
    }
    if (!HasVisitedBuilding(BuildingId))
    {
        BuildingSave->VisitedBuildings.Add(BuildingId);
        bExplorationSaveDirty = true;
    }
    FlushExplorationSave();
}

void AABPlayerController::FlushExplorationSave()
{
    if (bExplorationSaveDirty)
    {
        TSet<FName> PreviousOwnedGear = MoveTemp(BuildingSave->OwnedGear);
        BuildingSave->OwnedGear = PartyInventory->GetSavedIds();
        if (IsJournalAvailable())
        {
            if (const UABWorldClock* Clock = GetGameInstance()->GetSubsystem<UABWorldClock>())
            {
                BuildingSave->WorldHours = Clock->GetAbsoluteHours();
            }
        }
        bExplorationSaveDirty = !UGameplayStatics::SaveGameToSlot(BuildingSave, GetBuildingSaveSlot(), 0);
        if (bExplorationSaveDirty)
        {
            BuildingSave->OwnedGear = MoveTemp(PreviousOwnedGear);
        }
    }
}

AABRoomLamp* AABPlayerController::FindInteriorLamp() const
{
    const APawn* ExplorerPawn = GetPawn();
    if (!Interior || !ExteriorDoor.IsValid() || !ExplorerPawn)
    {
        return nullptr;
    }
    TArray<AActor*> Overlaps;
    ExplorerPawn->GetOverlappingActors(Overlaps, AABRoomLamp::StaticClass());
    for (AActor* Actor : Overlaps)
    {
        if (Actor->GetLevel() == Interior->GetLoadedLevel())
        {
            return CastChecked<AABRoomLamp>(Actor);
        }
    }
    return nullptr;
}

AABBuildingDoor* AABPlayerController::FindBuildingDoor() const
{
    const APawn* ExplorerPawn = GetPawn();
    if (!ExplorerPawn)
    {
        return nullptr;
    }

    TArray<AActor*> Overlaps;
    ExplorerPawn->GetOverlappingActors(Overlaps, AABBuildingDoor::StaticClass());
    AABBuildingDoor* Nearest = nullptr;
    double NearestDistance = TNumericLimits<double>::Max();
    for (AActor* Actor : Overlaps)
    {
        AABBuildingDoor* Door = CastChecked<AABBuildingDoor>(Actor);
        const double Distance = FVector::DistSquared(ExplorerPawn->GetActorLocation(), Door->GetActorLocation());
        if (Distance < NearestDistance)
        {
            Nearest = Door;
            NearestDistance = Distance;
        }
    }
    return Nearest;
}

AActor* AABPlayerController::FindBuildingInteractionTarget() const
{
    const APawn* ExplorerPawn = GetPawn();
    const UInteractionComponent* Interaction = ExplorerPawn ? ExplorerPawn->FindComponentByClass<UInteractionComponent>() : nullptr;
    if (!Interaction)
    {
        return nullptr;
    }

    if (AActor* Focus = Interaction->CurrentInteractableActor.Get(); Focus && CanUseBuildingInteraction(*Focus))
    {
        return Focus;
    }
    // Isometric movement can stop with the pawn facing away from a door it is standing beside.
    if (AABBuildingDoor* Door = FindBuildingDoor(); Door && CanUseBuildingInteraction(*Door))
    {
        return Door;
    }
    AABRoomLamp* Lamp = FindInteriorLamp();
    return Lamp && CanUseBuildingInteraction(*Lamp) ? Lamp : nullptr;
}

FText AABPlayerController::GetBuildingInteractionPrompt() const
{
    FText Prompt;
    if (AActor* Target = FindBuildingInteractionTarget())
    {
        IInteractableInterface::Execute_GetInteractionWidgetInfo(Target, GetPawn(), Prompt);
    }
    return Prompt;
}

bool AABPlayerController::CanUseBuildingInteraction(const AActor& Target) const
{
    const APawn* ExplorerPawn = GetPawn();
    if (!ExplorerPawn || !ExplorerPawn->IsOverlappingActor(&Target) || IsJournalOpen() || IsPartyInputModal() ||
        GetWorldTimerManager().IsTimerActive(InteriorLoadTimeout))
    {
        return false;
    }
    if (const AABBuildingDoor* Door = Cast<AABBuildingDoor>(&Target))
    {
        if (IsValid(Door->LinkedDoor) && Door->LinkedDoor->LinkedDoor == Door)
        {
            return true;
        }
        return Door->bInteriorExit
            ? Interior && ExteriorDoor.IsValid() && Door->GetLevel() == Interior->GetLoadedLevel()
            : !Interior && !Door->BuildingId.IsNone() && !Door->InteriorLevel.IsNull();
    }
    return Target.IsA<AABRoomLamp>() && BuildingSave && ExteriorDoor.IsValid() &&
        Interior && Target.GetLevel() == Interior->GetLoadedLevel();
}

bool AABPlayerController::InteractWithBuilding()
{
    if (AActor* Target = FindBuildingInteractionTarget())
    {
        UInteractionComponent* Interaction = GetPawn()->FindComponentByClass<UInteractionComponent>();
        Interaction->CurrentInteractableActor = Target;
        Interaction->PrimaryInteract();
        return true;
    }
    return false;
}

void AABPlayerController::PerformBuildingInteraction(AActor& Target)
{
    if (!HasAuthority() || !CanUseBuildingInteraction(Target))
    {
        return;
    }

    AABBuildingDoor* Door = Cast<AABBuildingDoor>(&Target);
    if (!Door)
    {
        AABRoomLamp& Lamp = *CastChecked<AABRoomLamp>(&Target);
        const FName BuildingId = ExteriorDoor->BuildingId;
        const bool bNewLight = !Lamp.IsLit();
        if (bNewLight)
        {
            BuildingSave->UnlitBuildingLamps.Remove(BuildingId);
        }
        else
        {
            BuildingSave->UnlitBuildingLamps.Add(BuildingId);
        }
        Lamp.SetLit(bNewLight);
        bExplorationSaveDirty = true;
        FlushExplorationSave();
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->PlayEffect(TEXT("Objects"), TEXT("interactive_object_switch_"), Lamp.GetActorLocation(), 0.41f);
        }
        return;
    }

    if (Door->bInteriorExit && Interior && Door->GetLevel() == Interior->GetLoadedLevel())
    {
        if (ExteriorDoor.IsValid() && ArriveAtDoor(*ExteriorDoor.Get()))
        {
            ReleaseInterior();
        }
        return;
    }

    if (IsValid(Door->LinkedDoor) && Door->LinkedDoor->LinkedDoor == Door)
    {
        if (ArriveAtDoor(*Door->LinkedDoor) && !Door->bInteriorExit)
        {
            RecordBuildingVisit(Door->BuildingId);
        }
        return;
    }

    // The authored interiors are local to their level origin. Set them away from the exterior.
    bool bStarted = false;
    Interior = ULevelStreamingDynamic::LoadLevelInstanceBySoftObjectPtr(this, Door->InteriorLevel,
        FVector(-50000.0, 0.0, 5000.0), FRotator::ZeroRotator, bStarted);
    if (!bStarted || !Interior)
    {
        ReleaseInterior();
        return;
    }
    ExteriorDoor = Door;
    Interior->OnLevelShown.AddUniqueDynamic(this, &AABPlayerController::EnterLoadedInterior);
    GetWorldTimerManager().SetTimer(InteriorLoadTimeout, this, &AABPlayerController::ReleaseInterior, 15.0f);
    if (Interior->IsLevelVisible())
    {
        EnterLoadedInterior();
    }
}

void AABPlayerController::EnterLoadedInterior()
{
    ULevel* LoadedLevel = Interior ? Interior->GetLoadedLevel() : nullptr;
    if (!LoadedLevel || !ExteriorDoor.IsValid() || !GetPawn() || !GetPawn()->IsOverlappingActor(ExteriorDoor.Get()))
    {
        ReleaseInterior();
        return;
    }

    AABBuildingDoor* Exit = nullptr;
    const FName BuildingId = ExteriorDoor->BuildingId;
    for (AActor* Actor : LoadedLevel->Actors)
    {
        AABBuildingDoor* Candidate = Cast<AABBuildingDoor>(Actor);
        if (IsValid(Candidate) && Candidate->bInteriorExit)
        {
            if (Exit)
            {
                ReleaseInterior();
                return;
            }
            Exit = Candidate;
        }
        if (AABRoomLamp* Lamp = Cast<AABRoomLamp>(Actor); IsValid(Lamp) && BuildingSave)
        {
            Lamp->SetLit(!BuildingSave->UnlitBuildingLamps.Contains(BuildingId));
        }
    }
    if (!Exit || !ArriveAtDoor(*Exit))
    {
        ReleaseInterior();
        return;
    }

    Interior->OnLevelShown.RemoveDynamic(this, &AABPlayerController::EnterLoadedInterior);
    GetWorldTimerManager().ClearTimer(InteriorLoadTimeout);
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->EnterInterior(ExteriorDoor->InteriorLevel.ToSoftObjectPath().GetAssetFName());
    }
    RecordBuildingVisit(BuildingId);
}

bool AABPlayerController::ArriveAtDoor(const AABBuildingDoor& Door)
{
    APawn* ExplorerPawn = GetPawn();
    const FTransform Spawn = Door.GetArrivalTransform();
    if (!ExplorerPawn || !ExplorerPawn->TeleportTo(Spawn.GetLocation(), Spawn.Rotator()))
    {
        return false;
    }

    StopMovement();
    if (UPawnMovementComponent* Movement = ExplorerPawn->GetMovementComponent())
    {
        Movement->StopMovementImmediately();
    }
    if (AABExplorer* Explorer = Cast<AABExplorer>(ExplorerPawn))
    {
        Explorer->ReleaseMove();
    }
    if (AABCameraManager* Camera = Cast<AABCameraManager>(PlayerCameraManager))
    {
        Camera->ResetFraming();
    }
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->PlayEffect(TEXT("Doors"), Door.bInteriorExit ? TEXT("_squeaky_") : TEXT("_close_"),
            Spawn.GetLocation(), 0.50f);
    }
    return true;
}

void AABPlayerController::ReleaseInterior()
{
    GetWorldTimerManager().ClearTimer(InteriorLoadTimeout);
    if (Interior)
    {
        Interior->OnLevelShown.RemoveDynamic(this, &AABPlayerController::EnterLoadedInterior);
        Interior->SetIsRequestingUnloadAndRemoval(true);
        Interior = nullptr;
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->LeaveInterior();
        }
    }
    ExteriorDoor.Reset();
}

int32 AABPlayerController::GetVisitedBuildingCount() const
{
    return BuildingSave ? BuildingSave->VisitedBuildings.Num() : 0;
}

int32 AABPlayerController::GetClearedEncounterCount() const
{
    return BuildingSave ? BuildingSave->ClearedPartyEncounters.Num() : 0;
}

int32 AABPlayerController::GetOwnedGearCount() const
{
    return BuildingSave ? BuildingSave->OwnedGear.Num() : 0;
}
