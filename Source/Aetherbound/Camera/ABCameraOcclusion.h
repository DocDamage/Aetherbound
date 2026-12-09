#pragma once

#include "CoreMinimal.h"

class APawn;
class UPrimitiveComponent;
class FPrimitiveComponentId;

namespace ABCameraOcclusion
{
    bool CanHide(const UPrimitiveComponent* Component);
    void CollectHiddenPrimitives(const APawn& Pawn, const FVector& ViewLocation,
        TSet<FPrimitiveComponentId>& HiddenComponents);
}
