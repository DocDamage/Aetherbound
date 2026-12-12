#include "ABPlayerController.h"

#include "../World/ABTravelExit.h"
#include "Blueprint/UserWidget.h"
#include "Components/SceneComponent.h"
#include "Engine/LocalPlayer.h"
#include "EngineUtils.h"
#include "JRPGUIMenuRouter.h"
#include "Interfaces/IPluginManager.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogAetherboundCompass, Log, All);

namespace
{
constexpr TCHAR CompassClassPath[] = TEXT("/SolidCompassSystem/Blueprints/BP_SolidCompass.BP_SolidCompass_C");
constexpr TCHAR IndicatorClassPath[] = TEXT("/SolidCompassSystem/Blueprints/BP_CompassIndicator.BP_CompassIndicator_C");

bool IsCompassContentMounted()
{
    if (FPackageName::MountPointExists(TEXT("/SolidCompassSystem/")))
    {
        return true;
    }
#if !WITH_EDITOR
    // Installed-engine Win64 builds can stage optional project plugins without mounting them at launch.
    const FString Name = TEXT("SolidCompassSystem");
    FString Disabled;
    FParse::Value(FCommandLine::Get(), TEXT("DisablePlugins="), Disabled);
    TArray<FString> DisabledPlugins;
    Disabled.ParseIntoArray(DisabledPlugins, TEXT(","), true);
    IPluginManager& Plugins = IPluginManager::Get();
    if (!DisabledPlugins.Contains(Name) && Plugins.FindPlugin(Name))
    {
        Plugins.MountNewlyCreatedPlugin(Name);
        return FPackageName::MountPointExists(TEXT("/SolidCompassSystem/"));
    }
#endif
    return false;
}

bool SetTrackedIndicator(UActorComponent& Compass, FName Operation, USceneComponent& Indicator)
{
    UFunction* Function = Compass.FindFunction(Operation);
    const FObjectPropertyBase* Parameter = FindFProperty<FObjectPropertyBase>(Function, TEXT("Indicator"));
    if (!Parameter || !Indicator.IsA(Parameter->PropertyClass))
    {
        return false;
    }

    FStructOnScope Arguments(Function);
    Parameter->SetObjectPropertyValue_InContainer(Arguments.GetStructMemory(), &Indicator);
    Compass.ProcessEvent(Function, Arguments.GetStructMemory());
    return true;
}

void SetRouteTitle(USceneComponent& Indicator, const FText& Name)
{
    const FStructProperty* Style = FindFProperty<FStructProperty>(Indicator.GetClass(), TEXT("StyleData"));
    const FTextProperty* Title = Style ? FindFProperty<FTextProperty>(Style->Struct, TEXT("Title")) : nullptr;
    if (Title)
    {
        Title->SetPropertyValue_InContainer(Style->ContainerPtrToValuePtr<void>(&Indicator), Name);
    }
}
}

void AABPlayerController::UpdateCompass()
{
    const APawn* Explorer = GetPawn();
    const ULocalPlayer* LocalPlayer = GetLocalPlayer();
    const UJRPGUIMenuRouter* Router = LocalPlayer ? LocalPlayer->GetSubsystem<UJRPGUIMenuRouter>() : nullptr;
    const bool bMenuOpen = Router && Router->GetDepth() > 0;
    const bool bExploring = IsLocalController() && Explorer && IsJournalAvailable() && !Interior &&
        GetViewTarget() == Explorer && !IsJournalOpen() && !IsPartyInputModal() && !bMenuOpen && !IsAtTitleScreen();
    if (bExploring && !bCompassSetupAttempted)
    {
        bCompassSetupAttempted = true;
        if (IsCompassContentMounted())
        {
            if (UClass* Class = LoadClass<UActorComponent>(nullptr, CompassClassPath))
            {
                CompassComponent = NewObject<UActorComponent>(this, Class, NAME_None, RF_Transient);
                CompassComponent->RegisterComponent();
                if (const FObjectPropertyBase* Widget = FindFProperty<FObjectPropertyBase>(Class, TEXT("CompassWidgetRef")))
                {
                    CompassWidget = Cast<UUserWidget>(Widget->GetObjectPropertyValue_InContainer(CompassComponent.Get()));
                }
            }
            if (CompassWidget)
            {
                UE_LOG(LogAetherboundCompass, Log, TEXT("Solid Compass ready in %s"), *GetWorld()->GetMapName());
            }
            else
            {
                UE_LOG(LogAetherboundCompass, Warning, TEXT("The installed Solid Compass plugin could not create its HUD"));
            }
        }
    }

    if (CompassWidget)
    {
        const ESlateVisibility Visibility = bExploring ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;
        if (CompassWidget->GetVisibility() != Visibility)
        {
            CompassWidget->SetVisibility(Visibility);
            CompassComponent->SetComponentTickEnabled(bExploring);
        }
    }
    if (RoutePingComponent && (!CompassRoute.IsValid() || !CanUseTravelExit(*CompassRoute.Get())))
    {
        ClearRoutePing();
    }
}

bool AABPlayerController::IsCompassVisible() const
{
    return CompassWidget && CompassWidget->IsInViewport() &&
        CompassWidget->GetVisibility() == ESlateVisibility::HitTestInvisible;
}

FName AABPlayerController::GetRoutePingId() const
{
    return CompassRoute.IsValid() ? CompassRoute->ExitId : NAME_None;
}

TArray<AABTravelExit*> AABPlayerController::GetMapRoutes() const
{
    TArray<AABTravelExit*> Routes;
    if (!IsJournalAvailable() || IsInBuildingInterior())
    {
        return Routes;
    }
    for (AABTravelExit* Exit : TActorRange<AABTravelExit>(GetWorld()))
    {
        if (!Exit->ExitId.IsNone() && !Exit->Destination.IsNull() && !Exit->DestinationStart.IsNone() &&
            !Exit->DestinationName.IsEmpty() && CanUseTravelExit(*Exit))
        {
            Routes.Add(Exit);
        }
    }
    Routes.Sort([](const AABTravelExit& A, const AABTravelExit& B)
    {
        return FNameLexicalLess()(A.ExitId, B.ExitId);
    });
    return Routes;
}

bool AABPlayerController::SelectMapRoute(FName ExitId)
{
    if (ExitId == GetRoutePingId())
    {
        ClearRoutePing();
        return true;
    }
    for (AABTravelExit* Exit : GetMapRoutes())
    {
        if (Exit->ExitId == ExitId)
        {
            return TrackCompassRoute(*Exit);
        }
    }
    return false;
}

AABTravelExit* AABPlayerController::FindReachableCompassRoute() const
{
    UWorld* World = GetWorld();
    APawn* Explorer = GetPawn();
    UNavigationSystemV1* Navigation = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
    const FVector Extent(100.0, 100.0, 185.0);
    FNavLocation Start;
    if (!Explorer || !Navigation || !Navigation->ProjectPointToNavigation(Explorer->GetActorLocation(), Start, Extent))
    {
        return nullptr;
    }

    AABTravelExit* BestExit = nullptr;
    double BestLength = TNumericLimits<double>::Max();
    for (AABTravelExit* Exit : TActorRange<AABTravelExit>(World))
    {
        FNavLocation Finish;
        if (Exit->ExitId.IsNone() || Exit->Destination.IsNull() || Exit->DestinationStart.IsNone() ||
            !CanUseTravelExit(*Exit) || !Navigation->ProjectPointToNavigation(Exit->GetActorLocation(), Finish, Extent))
        {
            continue;
        }
        UNavigationPath* Path = Navigation->FindPathToLocationSynchronously(World, Start.Location, Finish.Location, Explorer);
        if (Path && Path->IsValid() && !Path->IsPartial() && Path->GetPathLength() < BestLength)
        {
            BestExit = Exit;
            BestLength = Path->GetPathLength();
        }
    }
    return BestExit;
}

void AABPlayerController::ToggleRoutePing()
{
    UpdateCompass();
    if (!IsCompassVisible())
    {
        return;
    }
    if (RoutePingComponent)
    {
        ClearRoutePing();
        return;
    }

    if (AABTravelExit* Exit = FindReachableCompassRoute())
    {
        TrackCompassRoute(*Exit);
    }
}

bool AABPlayerController::TrackCompassRoute(AABTravelExit& Exit)
{
    if (!IsValid(CompassComponent) || !CanUseTravelExit(Exit))
    {
        return false;
    }
    UClass* Class = LoadClass<USceneComponent>(nullptr, IndicatorClassPath);
    if (!Class)
    {
        return false;
    }

    USceneComponent* Indicator = NewObject<USceneComponent>(&Exit, Class, NAME_None, RF_Transient);
    SetRouteTitle(*Indicator, Exit.DestinationName);
    Indicator->SetupAttachment(Exit.GetRootComponent());
    Indicator->SetRelativeLocation(FVector(0.0, 0.0, 165.0));
    Indicator->RegisterComponent();
    if (!SetTrackedIndicator(*CompassComponent, TEXT("AddTrackedIndicator"), *Indicator))
    {
        Indicator->DestroyComponent();
        return false;
    }

    ClearRoutePing();
    RoutePingComponent = Indicator;
    CompassRoute = &Exit;
    UE_LOG(LogAetherboundCompass, Log, TEXT("Marked route %s"), *Exit.ExitId.ToString());
    return true;
}

void AABPlayerController::ClearRoutePing()
{
    if (IsValid(RoutePingComponent))
    {
        if (IsValid(CompassComponent))
        {
            SetTrackedIndicator(*CompassComponent, TEXT("RemoveTrackedIndicator"), *RoutePingComponent);
        }
        RoutePingComponent->DestroyComponent();
    }
    RoutePingComponent = nullptr;
    CompassRoute.Reset();
}
