#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "WBLevelTools.generated.h"

class ANavMeshBoundsVolume;
class APawn;
class UNavigationPath;
class UStaticMeshComponent;

UCLASS()
class UWBLevelTools : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static bool ConfigureNavigationVolume(ANavMeshBoundsVolume* Volume, FVector Size);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static void SetComponentNavigation(UStaticMeshComponent* Component, bool bRelevant);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Camera")
    static void SetCameraOcclusionTrace(UStaticMeshComponent* Component, bool bOccluder);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static int32 BuildNavigationForStart(ANavMeshBoundsVolume* Volume, FVector Start, bool& bStartOnNavMesh);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static bool ProjectNavigationPoint(UWorld* World, FVector Point, FVector Extent, FVector& Projected);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static UNavigationPath* FindNavigationPath(APawn* Pawn, FVector Start, FVector End);
};
