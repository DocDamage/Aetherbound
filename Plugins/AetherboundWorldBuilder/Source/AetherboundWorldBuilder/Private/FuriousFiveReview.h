#pragma once

#include "Kismet/BlueprintFunctionLibrary.h"
#include "FuriousFiveReview.generated.h"

class USkeletalMeshComponent;
class UAnimSequence;

USTRUCT(BlueprintType)
struct FFuriousFiveFloorReport
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    int32 Samples = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    int32 HandPlantCount = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    FVector2D HandMinimumCm = FVector2D::ZeroVector;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    FVector2D PlantMaximumCm = FVector2D::ZeroVector;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    FVector2D HandMinimumTime = FVector2D::ZeroVector;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    FVector2D PlantMaximumTime = FVector2D::ZeroVector;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float GarmentMinimumCm = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float GarmentMinimumTime = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float MeshMinimumCm = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float MeshMinimumTime = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float RootTravelCm = 0;
};

UCLASS()
class UFuriousFiveReview : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static float BindBottom(const USkeletalMeshComponent* Mesh);

    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static void EvaluatePose(USkeletalMeshComponent* Mesh, float Seconds);

    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static FFuriousFiveFloorReport Audit(USkeletalMeshComponent* Mesh, UAnimSequence* Animation,
        const TArray<FVector2D>& LeftPlants, const TArray<FVector2D>& RightPlants, int32 SamplesPerSecond = 1600);
};
