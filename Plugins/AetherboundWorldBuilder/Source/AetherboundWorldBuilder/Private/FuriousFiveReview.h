#pragma once

#include "InputCoreTypes.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "FuriousFiveReview.generated.h"

class APlayerController;
class USkeletalMeshComponent;
class UAnimSequence;
class USkeletalMesh;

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

/** Lowest skinned points of the current pose, in centimetres above a floor height. */
USTRUCT(BlueprintType)
struct FFuriousFivePoseHeights
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    bool bValid = false;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    FVector2D HandsCm = FVector2D::ZeroVector;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float GarmentCm = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float MeshCm = 0;

    /** The bone with the most weight on the lowest skinned point. */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    FName LowestBone;

    /** Where the lowest skinned point sits in the mesh's reference pose, in centimetres. */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    FVector LowestRest = FVector::ZeroVector;
};

UCLASS()
class UFuriousFiveReview : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    /** Skins LOD 0 of the pose the component is showing and measures it against FloorZ. */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static FFuriousFivePoseHeights MeasurePose(USkeletalMeshComponent* Mesh, float FloorZ);

    /** Sends a key press or release through a PIE player's input stack, as a keyboard or pad would. */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static bool PressKey(APlayerController* Player, FKey Key, bool bPressed);

    /** Waits for shaders, textures and other assets still compiling, so preview captures show the final materials. */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static void FinishCompiling();

    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static float BindBottom(const USkeletalMeshComponent* Mesh);

    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static void EvaluatePose(USkeletalMeshComponent* Mesh, float Seconds);

    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static FFuriousFiveFloorReport Audit(USkeletalMeshComponent* Mesh, UAnimSequence* Animation,
        const TArray<FVector2D>& LeftPlants, const TArray<FVector2D>& RightPlants, int32 SamplesPerSecond = 1600);
};
