#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "WBLevelTools.generated.h"

class ANavMeshBoundsVolume;

UCLASS()
class UWBLevelTools : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category = "Aetherbound|Navigation")
    static bool ConfigureNavigationVolume(ANavMeshBoundsVolume* Volume, FVector Size);
};
