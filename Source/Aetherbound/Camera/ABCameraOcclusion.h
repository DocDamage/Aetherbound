#pragma once

#include "CoreMinimal.h"

class APawn;
class UPrimitiveComponent;
class FPrimitiveComponentId;

namespace ABCameraOcclusion
{
    bool CanHide(const UPrimitiveComponent* Component);
    void CollectFloorCutaways(const APawn& Pawn, TArray<UPrimitiveComponent*>& OutComponents);
    void CollectHiddenPrimitives(const APawn& Pawn, const FVector& ViewLocation,
        TSet<FPrimitiveComponentId>& HiddenComponents);
}
