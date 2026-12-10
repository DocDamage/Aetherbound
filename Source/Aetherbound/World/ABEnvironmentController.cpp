#include "ABEnvironmentController.h"

#include "../Core/ABPlayerController.h"
#include "ABWorldClock.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/GameInstance.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "Scalability.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
constexpr double StartingHour = 9.5;
constexpr float WeatherTransitionRate = 0.25f;
const FName Elderboom(TEXT("L_Elderboom"));
const FName Whisperwood(TEXT("L_Whisperwood"));
const FName Faymere(TEXT("L_Faymere"));
const FName Overworld(TEXT("L_EldervaleOverworld"));
const FName Crownfall(TEXT("L_Crownfall"));
const FName Catacombs(TEXT("L_ForgottenCatacombs"));

bool IsShelteredInterior(const FName Region)
{
    return Region == Crownfall || Region == Catacombs;
}

FName RegionFor(const UWorld& World)
{
    const FString Package = UWorld::RemovePIEPrefix(World.GetOutermost()->GetName());
    return FName(*FPackageName::GetShortName(Package));
}

FABRegionalEnvironment DefaultProfile(FName Region)
{
    if (Region == Whisperwood)
    {
        return {249, EABWeather::Mist, 0.18f, 0.50f, 0.022f, FLinearColor(0.87f, 0.96f, 0.93f), false};
    }
    if (Region == Faymere)
    {
        return {811, EABWeather::Rain, 0.44f, 0.31f, 0.017f, FLinearColor(0.93f, 0.96f, 1.0f), false};
    }
    if (Region == Overworld)
    {
        return {367, EABWeather::Clear, 0.17f, 0.18f, 0.007f, FLinearColor(1.0f, 0.96f, 0.87f), false};
    }

    FABRegionalEnvironment Base;
    Base.bSheltered = IsShelteredInterior(Region);
    return Base;
}

FRotator SolarRotation(double Hour)
{
    const double Phase = (Hour - 6.0) * UE_DOUBLE_TWO_PI / 24.0;
    const double Elevation = FMath::Sin(Phase);
    return FVector(FMath::Cos(Phase), 0.55 * Elevation, -0.96 * Elevation).Rotation();
}

double WrapAround(double Coordinate, double Center, double Span)
{
    const double Offset = FMath::Fmod(Coordinate - Center + Span * 0.5, Span);
    return Center + (Offset < 0.0 ? Offset + Span : Offset) - Span * 0.5;
}
}

AABEnvironmentController::AABEnvironmentController()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickInterval = 0.05f;

    Rain = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Rain"));
    SetRootComponent(Rain);
    Rain->SetMobility(EComponentMobility::Movable);
    Rain->SetCollisionProfileName(TEXT("NoCollision"));
    Rain->SetCanEverAffectNavigation(false);
    Rain->SetCastShadow(false);
    Rain->bAffectDistanceFieldLighting = false;
    Rain->bVisibleInRayTracing = false;
    Rain->SetCullDistances(1600, 2300);

    static ConstructorHelpers::FObjectFinder<UStaticMesh> Streak(TEXT("/Engine/BasicShapes/Cube.Cube"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> RainMaterial(
        TEXT("/Engine/EngineMaterials/EmissiveMeshMaterial.EmissiveMeshMaterial"));
    Rain->SetStaticMesh(Streak.Object);
    if (RainMaterial.Succeeded())
    {
        Rain->SetMaterial(0, RainMaterial.Object);
    }
}

bool AABEnvironmentController::HasEldervaleProfile(const UWorld& World)
{
    const FName Region = RegionFor(World);
    return Region == Elderboom || Region == Whisperwood || Region == Faymere || Region == Overworld ||
        IsShelteredInterior(Region);
}

void AABEnvironmentController::BeginPlay()
{
    Super::BeginPlay();
    Clock = GetGameInstance()->GetSubsystem<UABWorldClock>();
    Region = RegionFor(*GetWorld());
    if (!bUseCustomProfile)
    {
        Profile = DefaultProfile(Region);
    }

    CurrentWeather = Forecast();
    RainAmount = CurrentWeather == EABWeather::Rain ? 1.0f : 0.0f;
    MistAmount = CurrentWeather == EABWeather::Mist ? 1.0f : 0.0f;
    if (!Profile.bSheltered)
    {
        BindLighting();
        ApplyLighting();
        if (UMaterialInstanceDynamic* Streak = Rain->CreateDynamicMaterialInstance(0))
        {
            Streak->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.22f, 0.31f, 0.43f));
        }
    }
}

void AABEnvironmentController::BindLighting()
{
    if (!Sun)
    {
        for (ADirectionalLight* Candidate : TActorRange<ADirectionalLight>(GetWorld()))
        {
            const ULightComponent* Light = Candidate->GetLightComponent();
            if (Light->IsUsedAsAtmosphereSunLight() && Light->GetAtmosphereSunLightIndex() == 0)
            {
                Sun = Candidate;
                break;
            }
            if (!Sun || Light->Intensity > Sun->GetLightComponent()->Intensity)
            {
                Sun = Candidate;
            }
        }
    }
    if (!Sun)
    {
        Sun = GetWorld()->SpawnActor<ADirectionalLight>();
        Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
        Sun->GetLightComponent()->SetIntensity(SunIntensity);
    }

    UDirectionalLightComponent* SunComponent = CastChecked<UDirectionalLightComponent>(Sun->GetLightComponent());
    AtmosphereAzimuth = Sun->GetActorRotation().Yaw - SolarRotation(StartingHour).Yaw;
    SunIntensity = SunComponent->Intensity;
    SunComponent->SetMobility(EComponentMobility::Movable);
    SunComponent->SetAtmosphereSunLight(true);
    SunComponent->SetAtmosphereSunLightIndex(0);

    Moon = GetWorld()->SpawnActor<ADirectionalLight>();
    UDirectionalLightComponent* MoonComponent = CastChecked<UDirectionalLightComponent>(Moon->GetLightComponent());
    MoonComponent->SetMobility(EComponentMobility::Movable);
    MoonComponent->SetAtmosphereSunLight(false);
    MoonComponent->SetCastShadows(false);
    MoonComponent->SetLightColor(FLinearColor(0.41f, 0.57f, 1.0f));

    if (!Skylight)
    {
        Skylight = Cast<ASkyLight>(UGameplayStatics::GetActorOfClass(this, ASkyLight::StaticClass()));
    }
    if (!Skylight)
    {
        Skylight = GetWorld()->SpawnActor<ASkyLight>();
    }
    Skylight->GetLightComponent()->SetMobility(EComponentMobility::Movable);
    SkyIntensity = Skylight->GetLightComponent()->Intensity;

    if (!UGameplayStatics::GetActorOfClass(this, ASkyAtmosphere::StaticClass()))
    {
        GetWorld()->SpawnActor<ASkyAtmosphere>();
    }
    if (!Fog)
    {
        Fog = Cast<AExponentialHeightFog>(UGameplayStatics::GetActorOfClass(this, AExponentialHeightFog::StaticClass()));
    }
    if (!Fog)
    {
        Fog = GetWorld()->SpawnActor<AExponentialHeightFog>();
        Fog->GetComponent()->SetStartDistance(280.0f);
        Fog->GetComponent()->SetFogMaxOpacity(0.88f);
    }
    bExistingVolumetricFog = Fog->GetComponent()->bEnableVolumetricFog;
}

EABWeather AABEnvironmentController::Forecast() const
{
    if (Profile.bSheltered)
    {
        return EABWeather::Clear;
    }
    if (WeatherPreview.IsSet())
    {
        return WeatherPreview.GetValue();
    }

    const int32 Block = FMath::FloorToInt32(Clock->GetHour() / 6.0);
    const int32 Day = Clock->GetDay();
    if (Day == 0 && Block == 1)
    {
        return Profile.FirstMorning;
    }

    const uint32 Period = static_cast<uint32>(Day) * 4u + static_cast<uint32>(Block);
    FRandomStream ForecastRandom(static_cast<int32>(HashCombineFast(GetTypeHash(Profile.Seed), Period)));
    const float Sample = ForecastRandom.GetFraction();
    if (Sample < Profile.RainChance)
    {
        return EABWeather::Rain;
    }
    return Sample < Profile.RainChance + Profile.MistChance ? EABWeather::Mist : EABWeather::Clear;
}

void AABEnvironmentController::PreviewWeather(EABWeather Weather)
{
    WeatherPreview = Weather;
}

void AABEnvironmentController::ResumeForecast()
{
    WeatherPreview.Reset();
}

void AABEnvironmentController::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    Clock->Advance(DeltaSeconds);
    if (Profile.bSheltered)
    {
        return;
    }

    CurrentWeather = Forecast();
    RainAmount = FMath::FInterpConstantTo(RainAmount, CurrentWeather == EABWeather::Rain ? 1.0f : 0.0f,
        DeltaSeconds, WeatherTransitionRate);
    MistAmount = FMath::FInterpConstantTo(MistAmount, CurrentWeather == EABWeather::Mist ? 1.0f : 0.0f,
        DeltaSeconds, WeatherTransitionRate);
    LightingElapsed += DeltaSeconds;
    if (LightingElapsed >= 0.25f)
    {
        LightingElapsed = 0.0f;
        ApplyLighting();
    }
    UpdatePrecipitation(DeltaSeconds);
}

void AABEnvironmentController::ApplyLighting()
{
    const double Hour = Clock->GetHour();
    FRotator SunRotation = SolarRotation(Hour);
    SunRotation.Yaw += AtmosphereAzimuth;
    if (!Sun->GetActorRotation().Equals(SunRotation, 0.2))
    {
        Sun->SetActorRotation(SunRotation);
    }
    FRotator MoonRotation = SolarRotation(Hour + 12.0);
    MoonRotation.Yaw += AtmosphereAzimuth;
    Moon->SetActorRotation(MoonRotation);

    const float Elevation = static_cast<float>(-SunRotation.Pitch / 60.0);
    const float Daylight = FMath::SmoothStep(-0.06f, 0.48f, Elevation);
    const float Warmth = Daylight * (1.0f - FMath::SmoothStep(0.22f, 0.70f, Elevation));
    const float Clouding = FMath::Clamp(RainAmount + MistAmount * 0.58f, 0.0f, 1.0f);
    const FLinearColor Sunset(1.0f, 0.60f, 0.36f);
    Sun->GetLightComponent()->SetLightColor(FMath::Lerp(Profile.DayTint, Sunset, Warmth));
    Sun->GetLightComponent()->SetIntensity(SunIntensity * Daylight * FMath::Lerp(1.0f, 0.32f, Clouding));
    Moon->GetLightComponent()->SetIntensity(SunIntensity * 0.055f * (1.0f - Daylight));

    const FLinearColor NightTint(0.32f, 0.47f, 0.78f);
    Skylight->GetLightComponent()->SetLightColor(FMath::Lerp(NightTint, Profile.DayTint, Daylight));
    Skylight->GetLightComponent()->SetIntensity(SkyIntensity * FMath::Lerp(0.22f, 1.0f, Daylight)
        * FMath::Lerp(1.0f, 0.83f, Clouding));

    UExponentialHeightFogComponent* FogComponent = Fog->GetComponent();
    FogComponent->SetFogDensity(Profile.ClearFog + RainAmount * 0.035f + MistAmount * 0.060f);
    FogComponent->SetFogInscatteringColor(FMath::Lerp(FLinearColor(0.021f, 0.035f, 0.069f),
        FMath::Lerp(Profile.DayTint * 0.37f, FLinearColor(0.29f, 0.36f, 0.45f), Clouding), Daylight));
    FogComponent->SetVolumetricFog(bExistingVolumetricFog && Scalability::GetQualityLevels().EffectsQuality > 1);
}

void AABEnvironmentController::UpdatePrecipitation(float DeltaSeconds)
{
    const AABPlayerController* Player = Cast<AABPlayerController>(UGameplayStatics::GetPlayerController(this, 0));
    const APawn* Pawn = Player ? Player->GetPawn() : nullptr;
    static constexpr int32 DropBudget[] = {36, 72, 120, 180, 216};
    const int32 Tier = FMath::Clamp(Scalability::GetQualityLevels().EffectsQuality, 0, static_cast<int32>(UE_ARRAY_COUNT(DropBudget)) - 1);
    const int32 Count = Pawn && !Player->IsInBuildingInterior()
        ? FMath::RoundToInt32(RainAmount * DropBudget[Tier]) : 0;

    if (Count == 0)
    {
        if (Rain->GetInstanceCount() > 0)
        {
            Rain->ClearInstances();
        }
        return;
    }

    RainSeconds += DeltaSeconds;
    const FVector Center = Pawn->GetActorLocation() + FVector(0, 0, 440);
    const FQuat Tilt = FQuat::FindBetweenNormals(FVector::UpVector, FVector(-0.19, -0.07, 1).GetSafeNormal());
    RainTransforms.SetNumUninitialized(Count);
    for (int32 Index = 0; Index < Count; ++Index)
    {
        FRandomStream Drop(Index + 901);
        const double X = Drop.FRandRange(-700, 700) + RainSeconds * 170.0;
        const double Y = Drop.FRandRange(-700, 700) + RainSeconds * 60.0;
        const double Z = Drop.FRandRange(-500, 500) - RainSeconds * 900.0;
        const FVector Location(WrapAround(X, Center.X, 1400), WrapAround(Y, Center.Y, 1400),
            WrapAround(Z, Center.Z, 1000));
        RainTransforms[Index] = FTransform(Tilt, Location, FVector(0.006, 0.006, Drop.FRandRange(0.16, 0.27)));
    }

    // Resize only when the blend or quality changes, then upload the streaks together.
    int32 Existing = Rain->GetInstanceCount();
    while (Existing > Count)
    {
        Rain->RemoveInstance(--Existing);
    }
    for (int32 Index = Existing; Index < Count; ++Index)
    {
        Rain->AddInstance(RainTransforms[Index], true);
    }
    Rain->BatchUpdateInstancesTransforms(0, RainTransforms, true, true, true);
}
