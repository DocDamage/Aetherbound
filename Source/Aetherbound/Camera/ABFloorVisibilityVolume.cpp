#include "ABFloorVisibilityVolume.h"

#include "Components/BoxComponent.h"
#include "Components/PrimitiveComponent.h"
#include "GameFramework/Pawn.h"

namespace
{
    constexpr float SurfaceTolerance = 2.0f;
    const FName FloorKeepVisibleTag(TEXT("AB.Occlusion.KeepVisible"));
}

AABFloorVisibilityVolume::AABFloorVisibilityVolume()
{
    Bounds = CreateDefaultSubobject<UBoxComponent>(TEXT("Bounds"));
    SetRootComponent(Bounds);
    Bounds->InitBoxExtent(FVector(400.0, 400.0, 500.0));
    Bounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Bounds->SetCollisionObjectType(ECC_WorldDynamic);
    Bounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    Bounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
}

void AABFloorVisibilityVolume::CollectUpperFloorComponents(
    const APawn& Pawn, TArray<UPrimitiveComponent*>& OutComponents) const
{
    const FVector Feet = Pawn.GetActorLocation() - FVector::UpVector * Pawn.GetSimpleCollisionHalfHeight();
    const FVector LocalFeet = Bounds->GetComponentTransform().InverseTransformPosition(Feet);
    if (!FBox(-Bounds->GetUnscaledBoxExtent(), Bounds->GetUnscaledBoxExtent()).IsInsideOrOn(LocalFeet))
    {
        return;
    }

    for (const FABFloorVisibilityLevel& Floor : Floors)
    {
        if (Floor.SurfaceHeight <= LocalFeet.Z + SurfaceTolerance)
        {
            continue;
        }

        for (AActor* Piece : Floor.Geometry)
        {
            if (!IsValid(Piece))
            {
                continue;
            }

            TInlineComponentArray<UPrimitiveComponent*> Components(Piece);
            for (UPrimitiveComponent* Component : Components)
            {
                if (Component->IsRegistered() && !Component->ComponentHasTag(FloorKeepVisibleTag))
                {
                    OutComponents.AddUnique(Component);
                }
            }
        }
    }
}
