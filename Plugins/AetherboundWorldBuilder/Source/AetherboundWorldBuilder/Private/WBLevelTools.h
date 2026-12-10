#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "WBLevelTools.generated.h"

class ANavMeshBoundsVolume;
class APawn;
class APlayerController;
class ULevel;
class UNavigationPath;
class UStaticMeshComponent;
class UAnimSequence;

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

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Level")
    static int32 CompactGroundCover(ULevel* Level, const TArray<FString>& MeshPrefixes);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static int32 BuildNavigationForStart(ANavMeshBoundsVolume* Volume, FVector Start, bool& bStartOnNavMesh);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static bool ProjectNavigationPoint(UWorld* World, FVector Point, FVector Extent, FVector& Projected);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static UNavigationPath* FindNavigationPath(UObject* WorldContext, FVector Start, FVector End);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Playtest")
    static bool SendPIEKey(APlayerController* Controller, FName KeyName, bool bPressed);

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Animation")
    static bool BakeFootContacts(UAnimSequence* Sequence, bool bInPlaceLocomotion,
        float HeightTolerance, float SpeedTolerance, int32& LeftContactFrames, int32& RightContactFrames);
};
