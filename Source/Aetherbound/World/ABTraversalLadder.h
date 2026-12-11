#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABTraversalLadder.generated.h"

UCLASS(Blueprintable)
class AETHERBOUND_API AABTraversalLadder : public AActor
{
    GENERATED_BODY()

public:
    AABTraversalLadder();

    // The actor origin marks the lower floor directly under the climbing line.
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ladder", meta=(ClampMin="120"))
    double Rise = 1100.0;

    // The upper landing is in front of the ladder (local +X).
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ladder", meta=(ClampMin="45"))
    double UpperLandingDistance = 125.0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ladder", meta=(ClampMin="0"))
    double LowerLandingDistance = 85.0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ladder", meta=(ClampMin="15"))
    double RungSpacing = 32.0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ladder")
    double FirstRungHeight = 14.0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ladder")
    double GripDepth = 42.0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ladder", meta=(ClampMin="20"))
    double HalfGripWidth = 38.0;

    // Distance the two stiles continue above the upper landing. Zero describes a ladder without these handrails.
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ladder", meta=(ClampMin="0"))
    double HandrailExtension = 0.0;

    FVector ClimbPoint(bool bUpper) const;
    FVector Landing(bool bUpper) const;
};
