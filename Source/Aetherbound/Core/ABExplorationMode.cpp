#include "ABExplorationMode.h"
#include "ABExplorationHUD.h"
#include "ABPlayerController.h"
#include "../Combat/ABChapterPlaytest.h"
#include "../Movement/ABExplorer.h"
#include "../World/ABEnvironmentController.h"
#include "../World/ABWeatherBenchmark.h"
#include "Engine/World.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/PlayerStartPIE.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"

namespace
{
void SpawnOutdoorSky(UWorld& World)
{
    // These exterior maps use fixed lighting. The weather-driven region profiles own their sky.
    static const TSet<FString> OutdoorMaps = {
        TEXT("L_WhisperwoodHamlet"), TEXT("L_FaymereDocks"), TEXT("L_CrownfallRuins"),
        TEXT("L_Highcrest"), TEXT("L_HighcrestCastle"), TEXT("L_ZeppelinStation"),
        TEXT("L_BrassportLanding"), TEXT("L_RivetMarket"), TEXT("L_FarSideRoute"), TEXT("L_FarSideOutpost"),
        TEXT("L_DustgatePass"), TEXT("L_SaffronBazaar"), TEXT("L_GlassDunes"), TEXT("L_SunspireCrossing"),
        TEXT("L_CanopyRoad"), TEXT("L_Rainmarket"), TEXT("L_VinewaterBasin"), TEXT("L_EstuaryWatch"),
        TEXT("L_SaltwindApproach"), TEXT("L_Driftmarket"), TEXT("L_TideglassMarsh"), TEXT("L_WreckwaterCove"),
        TEXT("L_BreakwaterCitadel"), TEXT("L_SnowlinePass"), TEXT("L_Ridgehold"), TEXT("L_BellRoad")
    };
    if (!OutdoorMaps.Contains(UGameplayStatics::GetCurrentLevelName(&World)))
    {
        return;
    }
    UClass* SkyClass = LoadClass<AActor>(nullptr, TEXT("/Game/GoodSkyV3/Blueprints/BP_GoodSkyV3.BP_GoodSkyV3_C"));
    if (!SkyClass || UGameplayStatics::GetActorOfClass(&World, SkyClass))
    {
        return;
    }
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (AActor* Sky = World.SpawnActor<AActor>(SkyClass, FVector::ZeroVector, FRotator::ZeroRotator, Spawn))
    {
        Sky->SetActorEnableCollision(false);
        TInlineComponentArray<UStaticMeshComponent*> Meshes(Sky);
        for (UStaticMeshComponent* Mesh : Meshes)
        {
            Mesh->SetCastShadow(false);
            Mesh->SetCanEverAffectNavigation(false);
        }
    }
}
}

AABExplorationMode::AABExplorationMode()
{
    PlayerControllerClass = AABPlayerController::StaticClass();
    DefaultPawnClass = AABExplorer::StaticClass();
    HUDClass = AABExplorationHUD::StaticClass();
}

void AABExplorationMode::BeginPlay()
{
    Super::BeginPlay();
    SpawnOutdoorSky(*GetWorld());
    if (AABEnvironmentController::HasEldervaleProfile(*GetWorld()) &&
        !UGameplayStatics::GetActorOfClass(this, AABEnvironmentController::StaticClass()))
    {
        GetWorld()->SpawnActor<AABEnvironmentController>();
    }
    ABWeatherBenchmark::Start(*GetWorld());
    ABChapterPlaytest::Start(*GetWorld());
}

AActor* AABExplorationMode::ChoosePlayerStart_Implementation(AController* Player)
{
    const FString RequestedArrival = UGameplayStatics::ParseOption(OptionsString, TEXT("Arrival"));
    const FName ArrivalTag(*RequestedArrival);
    APlayerStart* DefaultArrival = nullptr;
    for (APlayerStart* Start : TActorRange<APlayerStart>(GetWorld()))
    {
        if ((ArrivalTag.IsNone() && Start->IsA<APlayerStartPIE>()) ||
            (!ArrivalTag.IsNone() && Start->PlayerStartTag == ArrivalTag))
        {
            return Start;
        }
        if (Start->PlayerStartTag == TEXT("DefaultArrival"))
        {
            DefaultArrival = Start;
        }
    }

    if (!ArrivalTag.IsNone())
    {
        UE_LOG(LogTemp, Warning, TEXT("No Player Start has the arrival tag %s in %s"), *RequestedArrival, *GetNameSafe(GetWorld()));
    }
    return DefaultArrival ? DefaultArrival : Super::ChoosePlayerStart_Implementation(Player);
}
