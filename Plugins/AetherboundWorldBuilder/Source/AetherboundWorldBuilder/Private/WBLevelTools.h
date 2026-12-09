#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "WBLevelTools.generated.h"

class ANavMeshBoundsVolume;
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

    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static int32 BuildNavigationForStart(ANavMeshBoundsVolume* Volume, FVector Start, bool& bStartOnNavMesh);
};
