#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABEnvironmentController.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class ASkyLight;
class UABWorldClock;
class UInstancedStaticMeshComponent;

UENUM(BlueprintType)
enum class EABWeather : uint8
{
    Clear,
    Mist,
    Rain
};

USTRUCT(BlueprintType)
struct FABRegionalEnvironment
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weather")
    int32 Seed = 268;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weather")
    EABWeather FirstMorning = EABWeather::Clear;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weather", meta=(ClampMin="0", ClampMax="1"))
    float RainChance = 0.22f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weather", meta=(ClampMin="0", ClampMax="1"))
    float MistChance = 0.24f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weather", meta=(ClampMin="0", ClampMax="0.1"))
    float ClearFog = 0.012f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weather")
    FLinearColor DayTint = FLinearColor(1.0f, 0.97f, 0.9f);

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weather")
    bool bSheltered = false;
};

UCLASS(Blueprintable)
class AETHERBOUND_API AABEnvironmentController : public AActor
{
    GENERATED_BODY()

public:
    AABEnvironmentController();
    virtual void Tick(float DeltaSeconds) override;

    static bool HasEldervaleProfile(const UWorld& World);

    UFUNCTION(BlueprintPure, Category="Environment")
    UABWorldClock* GetWorldClock() const { return Clock; }

    UFUNCTION(BlueprintPure, Category="Environment")
    EABWeather GetWeather() const { return CurrentWeather; }

    UFUNCTION(BlueprintPure, Category="Environment")
    float GetRainAmount() const { return RainAmount; }

    UFUNCTION(BlueprintPure, Category="Environment")
    FName GetRegion() const { return Region; }

    UFUNCTION(BlueprintCallable, Category="Environment")
    void PreviewWeather(EABWeather Weather);

    UFUNCTION(BlueprintCallable, Category="Environment")
    void ResumeForecast();

protected:
    virtual void BeginPlay() override;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category="Environment")
    bool bUseCustomProfile = false;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category="Environment", meta=(EditCondition="bUseCustomProfile"))
    FABRegionalEnvironment Profile;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category="Environment")
    TObjectPtr<ADirectionalLight> Sun;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category="Environment")
    TObjectPtr<ASkyLight> Skylight;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category="Environment")
    TObjectPtr<AExponentialHeightFog> Fog;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Environment")
    TObjectPtr<UInstancedStaticMeshComponent> Rain;

private:
    EABWeather Forecast() const;
    void BindLighting();
    void ApplyLighting();
    void UpdatePrecipitation(float DeltaSeconds);

    UPROPERTY(Transient)
    TObjectPtr<UABWorldClock> Clock;

    UPROPERTY(Transient)
    TObjectPtr<ADirectionalLight> Moon;

    FName Region;
    EABWeather CurrentWeather = EABWeather::Clear;
    TOptional<EABWeather> WeatherPreview;
    float RainAmount = 0.0f;
    float MistAmount = 0.0f;
    float SunIntensity = 5.0f;
    float SkyIntensity = 1.0f;
    float AtmosphereAzimuth = 0.0f;
    float LightingElapsed = 0.0f;
    double RainSeconds = 0.0;
    bool bExistingVolumetricFog = false;
    TArray<FTransform> RainTransforms;
};
