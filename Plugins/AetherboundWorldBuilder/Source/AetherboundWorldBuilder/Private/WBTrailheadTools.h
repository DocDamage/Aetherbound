#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "WBTrailheadTools.generated.h"

USTRUCT(BlueprintType)
struct FWBTrailheadEndpoint
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Trailhead")
    TSoftObjectPtr<UWorld> Map;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Trailhead")
    FText Name;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Trailhead")
    FVector Arrival = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Trailhead")
    double ArrivalYaw = 0.0;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Trailhead")
    FVector Departure = FVector::ZeroVector;
};

USTRUCT(BlueprintType)
struct FWBTrailheadPreview
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category="Trailhead")
    FVector Arrival = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly, Category="Trailhead")
    FVector Departure = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly, Category="Trailhead")
    TArray<FVector> Path;

    UPROPERTY(BlueprintReadOnly, Category="Trailhead")
    double DistanceCm = 0.0;

    UPROPERTY()
    FSoftObjectPath ValidatedMap;

    UPROPERTY()
    FVector RequestedArrival = FVector::ZeroVector;

    UPROPERTY()
    FVector RequestedDeparture = FVector::ZeroVector;

    UPROPERTY()
    FString MapRevision;
};

UCLASS()
class UWBTrailheadTools : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category="Aetherbound|Trailheads")
    static FText StageTrailheadEndpoint(const FWBTrailheadEndpoint& Endpoint, FWBTrailheadPreview& Preview);

    UFUNCTION(BlueprintCallable, Category="Aetherbound|Trailheads")
    static FText PreviewTrailheadPair(const FWBTrailheadEndpoint& First, const FWBTrailheadEndpoint& Second,
        const FWBTrailheadPreview& StagedFirst, const FWBTrailheadPreview& StagedSecond,
        const FString& RouteId, FWBTrailheadPreview& FirstPreview, FWBTrailheadPreview& SecondPreview);

    UFUNCTION(BlueprintCallable, Category="Aetherbound|Trailheads")
    static FText CreateTrailheadPair(const FWBTrailheadEndpoint& First, const FWBTrailheadEndpoint& Second,
        const FWBTrailheadPreview& StagedFirst, const FWBTrailheadPreview& StagedSecond, const FString& RouteId);

    UFUNCTION(BlueprintCallable, Category="Aetherbound|Trailheads")
    static FText SaveTrailheadMaps(const FWBTrailheadEndpoint& First, const FWBTrailheadEndpoint& Second,
        const FString& RouteId);
};
