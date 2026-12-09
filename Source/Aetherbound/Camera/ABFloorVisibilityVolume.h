#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABFloorVisibilityVolume.generated.h"

class APawn;
class UBoxComponent;
class UPrimitiveComponent;

USTRUCT(BlueprintType)
struct FABFloorVisibilityLevel
{
    GENERATED_BODY()

    // Walkable surface height relative to the visibility box's local origin.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Floor Visibility")
    float SurfaceHeight = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Floor Visibility")
    TArray<TObjectPtr<AActor>> Geometry;
};

UCLASS()
class AETHERBOUND_API AABFloorVisibilityVolume : public AActor
{
    GENERATED_BODY()

public:
    AABFloorVisibilityVolume();

    void CollectUpperFloorComponents(const APawn& Pawn, TArray<UPrimitiveComponent*>& OutComponents) const;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Floor Visibility")
    TObjectPtr<UBoxComponent> Bounds;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Floor Visibility")
    TArray<FABFloorVisibilityLevel> Floors;
};
