#include "ABPlayerController.h"

#include "../Party/ABPartyInventory.h"
#include "../Audio/ABAudioSubsystem.h"
#include "../Camera/ABCameraManager.h"
#include "../Camera/ABCameraOcclusion.h"
#include "../Movement/ABExplorer.h"
#include "../Party/ABPartyBattleComponent.h"
#include "../World/ABDiscoveryMarker.h"
#include "../World/ABTravelExit.h"
#include "../World/ABWaystation.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "PrimitiveComponentId.h"

AABPlayerController::AABPlayerController()
{
    PartyBattle = CreateDefaultSubobject<UABPartyBattleComponent>(TEXT("PartyBattle"));
    PartyInventory = CreateDefaultSubobject<UABPartyInventory>(TEXT("PartyInventory"));
    PlayerCameraManagerClass = AABCameraManager::StaticClass();
    bShowMouseCursor = false;
}

void AABPlayerController::PlayerTick(float DeltaSeconds)
{
    Super::PlayerTick(DeltaSeconds);
    UpdateRandomEncounters();
    UpdateCompass();
}

void AABPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ClearRoutePing();
    Super::EndPlay(EndPlayReason);
}

void AABPlayerController::UpdateHiddenComponents(const FVector& ViewLocation,
    TSet<FPrimitiveComponentId>& HiddenComponents)
{
    Super::UpdateHiddenComponents(ViewLocation, HiddenComponents);
    if (const APawn* ViewedPawn = GetPawn(); ViewedPawn && GetViewTarget() == ViewedPawn)
    {
        ABCameraOcclusion::CollectHiddenPrimitives(*ViewedPawn, ViewLocation, HiddenComponents);
    }
}

bool AABPlayerController::IsComponentHiddenFromCamera(const UPrimitiveComponent* Component)
{
    if (!IsValid(Component) || !Component->IsRegistered() || !PlayerCameraManager)
    {
        return false;
    }

    TSet<FPrimitiveComponentId> HiddenComponents;
    BuildHiddenComponentList(PlayerCameraManager->GetCameraLocation(), HiddenComponents);
    return HiddenComponents.Contains(Component->GetPrimitiveSceneId());
}

AABTravelExit* AABPlayerController::FindTravelExit() const
{
    const APawn* Explorer = GetPawn();
    if (Interior || !Explorer)
    {
        return nullptr;
    }

    TArray<AActor*> Overlaps;
    Explorer->GetOverlappingActors(Overlaps, AABTravelExit::StaticClass());
    AABTravelExit* Nearest = nullptr;
    double NearestDistance = TNumericLimits<double>::Max();
    for (AActor* Actor : Overlaps)
    {
        AABTravelExit* Exit = CastChecked<AABTravelExit>(Actor);
        const double Distance = FVector::DistSquared(Explorer->GetActorLocation(), Exit->GetActorLocation());
        if (!Exit->Destination.IsNull() && !Exit->DestinationStart.IsNone() && Distance < NearestDistance)
        {
            Nearest = Exit;
            NearestDistance = Distance;
        }
    }
    return Nearest;
}

void AABPlayerController::Interact()
{
    if (!IsLocalController() || IsJournalOpen())
    {
        return;
    }
    if (HandlePartyInteraction())
    {
        return;
    }
    if (InteractWithBuilding() || TryTalkToResident())
    {
        return;
    }
    if (AABExplorer* Explorer = Cast<AABExplorer>(GetPawn()); Explorer && Explorer->InteractWithTraversal())
    {
        return;
    }
    if (FindCatacombsArchive())
    {
        InteractWithCatacombsArchive();
        return;
    }
    if (const AABDiscoveryMarker* Marker = FindDiscovery())
    {
        ReadDiscovery(*Marker);
        return;
    }
    if (const AABWaystation* Station = FindWaystation())
    {
        UseWaystation(*Station, false);
        return;
    }

    const AABTravelExit* Exit = FindTravelExit();
    if (!Exit)
    {
        return;
    }
    if (!CanUseTravelExit(*Exit))
    {
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->PlayEffect(TEXT("UI"), TEXT("_option_locked_"), {}, 0.29f);
        }
        return;
    }

    const FString DestinationPackage = UWorld::RemovePIEPrefix(Exit->Destination.ToSoftObjectPath().GetLongPackageName());
    if (!FPackageName::DoesPackageExist(DestinationPackage))
    {
        UE_LOG(LogTemp, Warning, TEXT("Travel exit %s points to missing map %s"), *Exit->ExitId.ToString(), *DestinationPackage);
        return;
    }

    bExplorationSaveDirty |= IsJournalAvailable();
    FlushExplorationSave();
    if (bExplorationSaveDirty)
    {
        UE_LOG(LogTemp, Warning, TEXT("Travel postponed because exploration state could not be saved"));
        return;
    }

    const FString Options = FString::Printf(TEXT("Arrival=%s"), *Exit->DestinationStart.ToString());
    UGameplayStatics::OpenLevel(this, FName(*DestinationPackage), true, Options);
}
