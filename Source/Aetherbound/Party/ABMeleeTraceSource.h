#pragma once

#include "Components/StaticMeshComponent.h"
#include "ABMeleeTraceSource.generated.h"

/** Exposes the current hand or weapon segment to Melee Trace for procedural party poses. */
UCLASS()
class UABMeleeTraceSource : public UStaticMeshComponent
{
    GENERATED_BODY()

public:
    static const FName Hilt;
    static const FName Tip;

    void SetSegment(FVector Start, FVector End, FVector Direction);
    virtual bool DoesSocketExist(FName Name) const override;
    virtual FTransform GetSocketTransform(FName Name, ERelativeTransformSpace Space = RTS_World) const override;

private:
    FVector StartPoint = FVector::ZeroVector;
    FVector EndPoint = FVector::ZeroVector;
    FQuat Orientation = FQuat::Identity;
};
