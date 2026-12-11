#include "ABPlayerController.h"

#include "ABExplorationMode.h"
#include "../Audio/ABAudioSubsystem.h"
#include "../World/ABBuildingSaveGame.h"
#include "../World/ABTravelExit.h"
#include "../World/ABWorldClock.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "TimerManager.h"

#define LOCTEXT_NAMESPACE "ABWaystations"

namespace
{
const TCHAR* EldervalePath = TEXT("/Game/Aetherbound/World/Eldervale/");
const TCHAR* ElderboomPackage = TEXT("/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom");
const TCHAR* WaystationTagPrefix = TEXT("Waystation.");

bool SupportsCheckpoints(const FString& Map)
{
    return Map.StartsWith(EldervalePath) || Map.StartsWith(TEXT("/Game/Aetherbound/World/Tidebreak/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Nerathis/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Frostheim/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Skyreach/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Solkaris/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Kenzora/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Ashlands/"));
}

EABCourierProgress AdvanceCourier(EABCourierProgress Progress, FName Station)
{
    if (Progress == EABCourierProgress::Unstarted && Station == TEXT("elderboom"))
    {
        return EABCourierProgress::CarryingDispatch;
    }
    if (Progress == EABCourierProgress::CarryingDispatch && Station == TEXT("faymere"))
    {
        return EABCourierProgress::StampedAtFaymere;
    }
    if (Progress == EABCourierProgress::StampedAtFaymere && Station == TEXT("highcrest"))
    {
        return EABCourierProgress::Delivered;
    }
    return Progress;
}
}

const FName AABPlayerController::CourierPageId(TEXT("eldervale.river-dispatch"));

void AABPlayerController::RestoreExplorationTimeAndCheckpoint()
{
    if (!IsJournalAvailable())
    {
        return;
    }
    if (UABWorldClock* Clock = GetGameInstance()->GetSubsystem<UABWorldClock>())
    {
        Clock->RestoreOnce(BuildingSave->WorldHours);
    }

    const UWorld* World = GetWorld();
    const AABExplorationMode* Mode = World->GetAuthGameMode<AABExplorationMode>();
    const FString& Map = BuildingSave->CheckpointMap;
    const FString Arrival = BuildingSave->CheckpointArrival.ToString();
    const bool bCanResumeHere = UWorld::RemovePIEPrefix(World->GetOutermost()->GetName()) == ElderboomPackage ||
        (IsCoastalHometown() && HasCompletedOpening());
    if (!Mode || GetNetMode() != NM_Standalone ||
        !bCanResumeHere ||
        UGameplayStatics::HasOption(Mode->OptionsString, TEXT("Arrival")) ||
        FParse::Param(FCommandLine::Get(), TEXT("ABStayAtStart")) ||
        !SupportsCheckpoints(Map) || !Arrival.StartsWith(WaystationTagPrefix) ||
        !FPackageName::DoesPackageExist(Map))
    {
        return;
    }

    // Complete the initial level startup before requesting the saved arrival.
    GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,
        [this, Destination = FName(*Map), Options = TEXT("Arrival=") + Arrival]()
        {
            UGameplayStatics::OpenLevel(this, Destination, true, Options);
        }));
}

AABWaystation* AABPlayerController::FindWaystation() const
{
    const APawn* Explorer = GetPawn();
    if (Interior || !Explorer || !IsJournalAvailable())
    {
        return nullptr;
    }

    TArray<AActor*> Overlaps;
    Explorer->GetOverlappingActors(Overlaps, AABWaystation::StaticClass());
    AABWaystation* Nearest = nullptr;
    double NearestDistance = TNumericLimits<double>::Max();
    for (AActor* Actor : Overlaps)
    {
        AABWaystation* Station = CastChecked<AABWaystation>(Actor);
        const double Distance = FVector::DistSquared(Explorer->GetActorLocation(), Station->GetActorLocation());
        if (!Station->StationId.IsNone() && !Station->ArrivalTag.IsNone() && Distance < NearestDistance)
        {
            Nearest = Station;
            NearestDistance = Distance;
        }
    }
    return Nearest;
}

FName AABPlayerController::GetCheckpointArrival() const
{
    return BuildingSave ? BuildingSave->CheckpointArrival : NAME_None;
}

EABCourierProgress AABPlayerController::GetCourierProgress() const
{
    return BuildingSave ? BuildingSave->CourierProgress : EABCourierProgress::Unstarted;
}

bool AABPlayerController::CanUseTravelExit(const AABTravelExit& Exit) const
{
    return (!Exit.bRequiresCourierDelivery || GetCourierProgress() == EABCourierProgress::Delivered) &&
        (!Exit.bRequiresCatacombsClear || GetCatacombsProgress() >= EABCatacombsProgress::WardDispelled) &&
        (Exit.RequiredDiscovery.IsNone() || HasDiscovered(Exit.RequiredDiscovery)) &&
        (Exit.ExitId != TEXT("hometown.to-elderboom") || HasCompletedOpening());
}

void AABPlayerController::RestAtWaystation()
{
    if (IsLocalController() && !IsJournalOpen() && !IsPartyInputModal() && !FindBuildingDoor())
    {
        if (const AABWaystation* Station = FindWaystation())
        {
            UseWaystation(*Station, true);
        }
    }
}

void AABPlayerController::UseWaystation(const AABWaystation& Station, bool bRest)
{
    if (!BuildingSave)
    {
        return;
    }
    const FString Map = UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName());
    int32 NumStarts = 0;
    for (const APlayerStart* Start : TActorRange<APlayerStart>(GetWorld()))
    {
        NumStarts += Start->PlayerStartTag == Station.ArrivalTag ? 1 : 0;
    }
    if (!SupportsCheckpoints(Map) || !Station.ArrivalTag.ToString().StartsWith(WaystationTagPrefix) ||
        NumStarts != 1)
    {
        SetWaystationNotice(LOCTEXT("Unavailable", "This waystation is unavailable."));
        return;
    }

    UABWorldClock* Clock = GetGameInstance()->GetSubsystem<UABWorldClock>();
    const double PreviousHours = Clock ? Clock->GetAbsoluteHours() : 0.0;
    const double PreviousSavedHours = BuildingSave->WorldHours;
    const FString PreviousMap = BuildingSave->CheckpointMap;
    const FName PreviousArrival = BuildingSave->CheckpointArrival;
    const EABCourierProgress PreviousProgress = BuildingSave->CourierProgress;
    const bool bWasDirty = bExplorationSaveDirty;
    BuildingSave->CheckpointMap = Map;
    BuildingSave->CheckpointArrival = Station.ArrivalTag;
    if (bRest)
    {
        if (Clock)
        {
            Clock->RestUntilDawn();
        }
    }
    else
    {
        BuildingSave->CourierProgress = AdvanceCourier(PreviousProgress, Station.StationId);
    }
    bExplorationSaveDirty = true;
    FlushExplorationSave();
    if (bExplorationSaveDirty)
    {
        if (bRest && Clock)
        {
            Clock->SetAbsoluteHours(PreviousHours);
        }
        BuildingSave->WorldHours = PreviousSavedHours;
        BuildingSave->CheckpointMap = PreviousMap;
        BuildingSave->CheckpointArrival = PreviousArrival;
        BuildingSave->CourierProgress = PreviousProgress;
        bExplorationSaveDirty = bWasDirty;
        SetWaystationNotice(LOCTEXT("SaveFailed", "Checkpoint could not be saved. Try again."));
        return;
    }
    SetWaystationNotice(bRest ? LOCTEXT("Rested", "Rested until dawn. Checkpoint saved.")
                              : LOCTEXT("CheckedIn", "Checkpoint saved."));
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->PlayEffect(TEXT("UI"), bRest ? TEXT("_continue_") : TEXT("_option_confirm_"), {}, 0.34f);
    }
    if (BuildingSave->CourierProgress != PreviousProgress)
    {
        OpenJournal(CourierPageId);
    }
}

FText AABPlayerController::GetWaystationNotice() const
{
    return GetWorld()->GetTimeSeconds() < WaystationNoticeUntil ? WaystationNotice : FText::GetEmpty();
}

void AABPlayerController::SetWaystationNotice(const FText& Text)
{
    WaystationNotice = Text;
    WaystationNoticeUntil = GetWorld()->GetTimeSeconds() + 4.0;
}

const FABDiscoveryEntry* AABPlayerController::GetCourierPage() const
{
    static const FText Title = LOCTEXT("Dispatch", "The River Dispatch");
    static const FABDiscoveryEntry Outbound{
        Title, LOCTEXT("Faymere", "Next stop | Faymere waystation"),
        LOCTEXT("Outbound", "Elderboom's road wardens have sent a dispatch about the spring floods. Check in at Faymere's waystation to have the ferrymaster stamp it.")};
    static const FABDiscoveryEntry Forward{
        Title, LOCTEXT("Highcrest", "Next stop | Highcrest waystation"),
        LOCTEXT("Forward", "The ferrymaster has stamped the dispatch. Take the road to Highcrest and check in at the waystation in Terrace Plaza.")};
    static const FABDiscoveryEntry Delivered{
        Title, LOCTEXT("Delivered", "Delivered | Coach route open"),
        LOCTEXT("Reward", "Highcrest received the dispatch. The road wardens have reopened the coach route. Use the coach signs near the Elderboom and Highcrest waystations to travel directly between them.")};
    switch (GetCourierProgress())
    {
        case EABCourierProgress::CarryingDispatch: return &Outbound;
        case EABCourierProgress::StampedAtFaymere: return &Forward;
        case EABCourierProgress::Delivered: return &Delivered;
        default: return nullptr;
    }
}

#undef LOCTEXT_NAMESPACE
