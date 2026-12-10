#include "ABTraversalLadder.h"

#include "Components/SceneComponent.h"

AABTraversalLadder::AABTraversalLadder()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("LadderOrigin")));
}

FVector AABTraversalLadder::ClimbPoint(bool bUpper) const
{
    return GetActorLocation() + (bUpper ? FVector(0, 0, Rise) : FVector::ZeroVector);
}

FVector AABTraversalLadder::Landing(bool bUpper) const
{
    return ClimbPoint(bUpper) + GetActorForwardVector() *
        (bUpper ? UpperLandingDistance : -LowerLandingDistance);
}
