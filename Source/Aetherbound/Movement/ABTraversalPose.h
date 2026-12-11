#pragma once

#include "CoreMinimal.h"

enum class EABTraversalTake : uint8
{
    None,
    LadderIdle,
    LadderUpLeft,
    LadderUpRight,
    LadderDownLeft,
    LadderDownRight,
    LadderMountBottom,
    LadderMountTop,
    LadderDismountBottom,
    LadderDismountTop,
    LedgeHang,
    LedgeShimmyLeft,
    LedgeShimmyRight,
    LedgeCatch,
    LedgeMantle,
    LedgeLower,
    LedgeRelease,
    Count
};

struct FABTraversalPose
{
    EABTraversalTake Take = EABTraversalTake::None;
    float Phase = 0.0f;
    // These axes and points are in world space, for the mesh pose to resolve against the actual surface.
    FVector Plane = FVector::ZeroVector;
    FVector Toward = FVector::ZeroVector;
    FVector LedgeHands[2] = {};
    double RungSpacing = 0.0;
    double LastRungZ = 0.0;
    double HalfGripWidth = 0.0;
    double UpperHandrailEndZ = 0.0;
    float ContactWeight = 0.0f;
};
