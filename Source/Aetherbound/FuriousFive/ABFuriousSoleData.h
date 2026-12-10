#pragma once

#include "CoreMinimal.h"
#include "Engine/AssetUserData.h"
#include "ABFuriousSoleData.generated.h"

class USkeletalMesh;

/** One bone carrying a point on the skin of a sole, by its skin weight. */
USTRUCT()
struct FABFuriousSoleInfluence
{
    GENERATED_BODY()

    UPROPERTY()
    FName Bone;

    /** The point in the bone's space in the reference pose, in centimetres. */
    UPROPERTY()
    FVector Offset = FVector::ZeroVector;

    UPROPERTY()
    float Weight = 0.0f;
};

/** A point on the skin of a sole, skinned like the mesh vertex it came from. */
USTRUCT()
struct FABFuriousSolePoint
{
    GENERATED_BODY()

    UPROPERTY()
    TArray<FABFuriousSoleInfluence> Influences;
};

/**
 * Points on the skin of each foot of a Furious Five skeleton. The party animation counts them as floor contacts
 * when it blends: a heel reaching back behind the ankle, a toe tip curled up off the floor or the skin under a
 * bending toe can touch the floor where no joint is.
 */
UCLASS()
class AETHERBOUND_API UABFuriousSoleData : public UAssetUserData
{
    GENERATED_BODY()

public:
    UPROPERTY()
    TArray<FABFuriousSolePoint> Points;

#if WITH_EDITOR
    /**
     * Replaces the sole points on the mesh's skeleton, from the mesh's reference pose: every vertex of each flat
     * sole, and the skin that touches the floor first as the foot tips up to 45 degrees any way. Returns how many
     * points it added.
     */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static int32 Build(USkeletalMesh* Mesh);
#endif
};
