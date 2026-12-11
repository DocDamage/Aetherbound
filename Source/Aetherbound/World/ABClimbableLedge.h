#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABClimbableLedge.generated.h"

/** An authored stretch of wall. Place the origin on the lip with local +X pointing onto the landing. */
UCLASS()
class AETHERBOUND_API AABClimbableLedge : public AActor
{
    GENERATED_BODY()

public:
    AABClimbableLedge();

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ledge", meta=(ClampMin="65"))
    double HalfWidth = 170.0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Ledge", meta=(ClampMin="60"))
    double LandingDepth = 96.0;

    FVector Lip(double Side) const { return GetActorLocation() + GetActorRightVector() * Side; }
};
