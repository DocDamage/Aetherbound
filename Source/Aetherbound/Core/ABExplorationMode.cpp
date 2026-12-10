#include "ABExplorationMode.h"
#include "ABExplorationHUD.h"
#include "ABPlayerController.h"
#include "../Combat/ABCatacombsPlaytest.h"
#include "../Movement/ABExplorer.h"
#include "../World/ABEnvironmentController.h"
#include "../World/ABWeatherBenchmark.h"
#include "Engine/World.h"
#include "Engine/PlayerStartPIE.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"

AABExplorationMode::AABExplorationMode()
{
    PlayerControllerClass = AABPlayerController::StaticClass();
    DefaultPawnClass = AABExplorer::StaticClass();
    HUDClass = AABExplorationHUD::StaticClass();
}

void AABExplorationMode::BeginPlay()
{
    Super::BeginPlay();
    if (AABEnvironmentController::HasEldervaleProfile(*GetWorld()) &&
        !UGameplayStatics::GetActorOfClass(this, AABEnvironmentController::StaticClass()))
    {
        GetWorld()->SpawnActor<AABEnvironmentController>();
    }
    ABWeatherBenchmark::Start(*GetWorld());
    ABCatacombsPlaytest::Start(*GetWorld());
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
