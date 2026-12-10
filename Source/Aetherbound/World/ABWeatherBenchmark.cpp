#include "ABWeatherBenchmark.h"
#include "ProfilingDebugging/CsvProfiler.h"

#if !UE_BUILD_SHIPPING && CSV_PROFILER
#include "ABEnvironmentController.h"
#include "ABTravelExit.h"
#include "ABWorldClock.h"
#include "Blueprint/AIBlueprintHelperLibrary.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NavigationData.h"
#include "NavigationSystem.h"
#include "Kismet/GameplayStatics.h"
#include "Scalability.h"

namespace
{
enum class ECoursePhase
{
    Setup,
    Warmup,
    Settle,
    Measure,
    Write
};

struct FWeatherCourse
{
    TWeakObjectPtr<UWorld> World;
    EABWeather Weather = EABWeather::Clear;
    FString Mode;
    FString Folder;
    double Started = FPlatformTime::Seconds();
    double PhaseStarted = 0.0;
    double WarmupWorstMs = 0.0;
    ECoursePhase Phase = ECoursePhase::Setup;
    FTransform StartTransform;
    FVector Finish = FVector::ZeroVector;
    TSharedFuture<FString> CaptureFile;

    bool Fail(const TCHAR* Reason) const
    {
        UE_LOG(LogTemp, Error, TEXT("AB_WEATHER_BENCHMARK_FAILED %s"), Reason);
        FPlatformMisc::RequestExitWithStatus(false, 1);
        return false;
    }

    void Enter(ECoursePhase Next)
    {
        Phase = Next;
        PhaseStarted = FPlatformTime::Seconds();
    }

    bool Setup(ACharacter& Pawn, AABEnvironmentController& Environment, const AABTravelExit& Exit)
    {
        UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World.Get());
        const ANavigationData* NavData = Nav ? Nav->GetNavDataForProps(Pawn.GetNavAgentPropertiesRef()) : nullptr;
        FNavLocation Origin, Destination;
        const FVector Extent(80.0, 80.0, 180.0);
        if (!NavData || !Nav->ProjectPointToNavigation(Pawn.GetActorLocation(), Origin, Extent, NavData)
            || !Nav->ProjectPointToNavigation(Exit.GetActorLocation(), Destination, Extent, NavData))
        {
            return Fail(TEXT("The Elderboom course endpoints did not project to navigation."));
        }
        const FPathFindingResult Route = Nav->FindPathSync(FPathFindingQuery(&Pawn, *NavData, Origin.Location, Destination.Location));
        if (!Route.IsSuccessful() || Route.IsPartial())
        {
            return Fail(TEXT("The Elderboom course does not have a complete path."));
        }

        StartTransform = Pawn.GetActorTransform();
        Finish = Destination.Location;
        Environment.GetWorldClock()->SetHour(9.5);
        Environment.PreviewWeather(Weather);
        UE_LOG(LogTemp, Display, TEXT("AB_WEATHER_BENCHMARK_COURSE %s length_cm=%.2f start=%s finish=%s"),
            *Mode, Route.Path->GetLength(), *StartTransform.GetLocation().ToCompactString(), *Finish.ToCompactString());
        Enter(ECoursePhase::Warmup);
        return true;
    }

    bool Tick(float DeltaSeconds)
    {
        if (!World.IsValid())
        {
            return false;
        }
        const double Now = FPlatformTime::Seconds();
        if (Now - Started > 180.0)
        {
            return Fail(TEXT("The benchmark timed out."));
        }
        if (Phase == ECoursePhase::Write)
        {
            if (!CaptureFile.IsReady())
            {
                return true;
            }
            const FString Path = CaptureFile.Get();
            if (Path.IsEmpty())
            {
                return Fail(TEXT("The CSV profiler did not produce a file."));
            }
            UE_LOG(LogTemp, Display, TEXT("AB_WEATHER_BENCHMARK_OK %s measured_seconds=%.3f warmup_peak_ms=%.2f file=%s"),
                *Mode, PhaseStarted - MeasureStarted, WarmupWorstMs, *Path);
            FPlatformMisc::RequestExit(false);
            return false;
        }

        APlayerController* Player = World->GetFirstPlayerController();
        ACharacter* Pawn = Player ? Cast<ACharacter>(Player->GetPawn()) : nullptr;
        if (!Pawn)
        {
            return true;
        }
        AABEnvironmentController* Environment = nullptr;
        for (AABEnvironmentController* Candidate : TActorRange<AABEnvironmentController>(World.Get()))
        {
            Environment = Candidate;
            break;
        }
        if (!Environment || !Environment->GetWorldClock())
        {
            return true;
        }
        const bool bGrounded = Pawn->GetCharacterMovement()->IsMovingOnGround();
        if (Phase == ECoursePhase::Setup && bGrounded)
        {
            for (const AABTravelExit* Exit : TActorRange<AABTravelExit>(World.Get()))
            {
                if (Exit->ExitId == TEXT("elderboom.to-whisperwood"))
                {
                    return Setup(*Pawn, *Environment, *Exit);
                }
            }
            return Fail(TEXT("The Elderboom to Whisperwood trailhead is missing."));
        }

        const double Elapsed = Now - PhaseStarted;
        const double Distance = FVector::Dist2D(Pawn->GetActorLocation(), Finish);
        if (Phase == ECoursePhase::Warmup)
        {
            WarmupWorstMs = FMath::Max(WarmupWorstMs, 1000.0 * DeltaSeconds);
            if (!bWalking && Elapsed >= 8.0)
            {
                UAIBlueprintHelperLibrary::SimpleMoveToLocation(Player, Finish);
                bWalking = true;
            }
            if (bWalking && bGrounded && Distance <= 70.0)
            {
                Player->StopMovement();
                Pawn->GetCharacterMovement()->StopMovementImmediately();
                if (!Pawn->TeleportTo(StartTransform.GetLocation(), StartTransform.Rotator()))
                {
                    return Fail(TEXT("Could not reset the player to the course start."));
                }
                Environment->GetWorldClock()->SetHour(9.5);
                Enter(ECoursePhase::Settle);
            }
        }
        else if (Phase == ECoursePhase::Settle && Elapsed >= 3.0 && bGrounded)
        {
            const bool bWeatherReady = Weather == EABWeather::Rain ? Environment->GetRainAmount() >= 0.99f
                : Environment->GetRainAmount() <= 0.01f;
            if (!bWeatherReady || Environment->GetWeather() != Weather ||
                FVector::Dist2D(Pawn->GetActorLocation(), StartTransform.GetLocation()) > 15.0)
            {
                return Fail(TEXT("The measured weather or starting point differs from the requested course."));
            }
            FVector2D ViewportSize = FVector2D::ZeroVector;
            if (GEngine->GameViewport)
            {
                GEngine->GameViewport->GetViewportSize(ViewportSize);
            }
            if (ViewportSize != FVector2D(1920.0, 1080.0))
            {
                return Fail(TEXT("The benchmark viewport is not 1920 x 1080."));
            }
            UE_LOG(LogTemp, Display, TEXT("AB_WEATHER_BENCHMARK_CAPTURE %s size=1920x1080 quality=Epic"),
                *Mode);
            CSV_METADATA(TEXT("ABWeather"), *Mode);
            FCsvProfiler::Get()->BeginCapture(-1, Folder, FString::Printf(TEXT("Elderboom-%s.csv"), *Mode));
            MeasureStarted = Now;
            UAIBlueprintHelperLibrary::SimpleMoveToLocation(Player, Finish);
            Enter(ECoursePhase::Measure);
        }
        else if (Phase == ECoursePhase::Measure && bGrounded && Distance <= 70.0)
        {
            Player->StopMovement();
            CaptureFile = FCsvProfiler::Get()->EndCapture();
            Enter(ECoursePhase::Write);
        }
        return true;
    }

    double MeasureStarted = 0.0;
    bool bWalking = false;
};
}
#endif

void ABWeatherBenchmark::Start(UWorld& World)
{
#if !UE_BUILD_SHIPPING && CSV_PROFILER
    FString Mode;
    if (!FParse::Value(FCommandLine::Get(), TEXT("ABWeatherBenchmark="), Mode))
    {
        return;
    }
    if (UGameplayStatics::GetCurrentLevelName(&World) != TEXT("L_Elderboom") ||
        (!Mode.Equals(TEXT("clear"), ESearchCase::IgnoreCase) && !Mode.Equals(TEXT("rain"), ESearchCase::IgnoreCase)))
    {
        UE_LOG(LogTemp, Error, TEXT("AB_WEATHER_BENCHMARK_FAILED Use clear or rain and open L_Elderboom."));
        FPlatformMisc::RequestExitWithStatus(false, 1);
        return;
    }

    Scalability::FQualityLevels Quality;
    Quality.SetFromSingleQualityLevel(3);
    Quality.ResolutionQuality = 100.0f;
    Scalability::SetQualityLevels(Quality);

    const TSharedRef<FWeatherCourse> Course = MakeShared<FWeatherCourse>();
    Course->World = &World;
    Course->Mode = Mode.ToLower();
    Course->Weather = Course->Mode == TEXT("rain") ? EABWeather::Rain : EABWeather::Clear;
    FParse::Value(FCommandLine::Get(), TEXT("ABBenchmarkOutput="), Course->Folder);
    FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
        [Course](float DeltaSeconds) { return Course->Tick(DeltaSeconds); }));
#endif
}
