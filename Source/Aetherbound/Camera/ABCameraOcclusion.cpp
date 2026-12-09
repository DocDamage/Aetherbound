#include "ABCameraOcclusion.h"
#include "ABFloorVisibilityVolume.h"

#include "CollisionQueryParams.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "PrimitiveComponentId.h"

namespace
{
    constexpr ECollisionChannel OcclusionChannel = ECC_GameTraceChannel1;
    const FName WallTag(TEXT("AB.Occlusion.Wall"));
    const FName RoofTag(TEXT("AB.Occlusion.Roof"));
    const FName VegetationTag(TEXT("AB.Occlusion.Vegetation"));
    const FName PropTag(TEXT("AB.Occlusion.Prop"));
    const FName KeepVisibleTag(TEXT("AB.Occlusion.KeepVisible"));
}

bool ABCameraOcclusion::CanHide(const UPrimitiveComponent* Component)
{
    return IsValid(Component)
        && Component->GetCollisionResponseToChannel(OcclusionChannel) == ECR_Overlap
        && !Component->ComponentHasTag(KeepVisibleTag)
        && (Component->ComponentHasTag(WallTag) || Component->ComponentHasTag(RoofTag)
            || Component->ComponentHasTag(VegetationTag) || Component->ComponentHasTag(PropTag));
}

void ABCameraOcclusion::CollectFloorCutaways(const APawn& Pawn, TArray<UPrimitiveComponent*>& OutComponents)
{
    TArray<AActor*> Overlaps;
    Pawn.GetOverlappingActors(Overlaps, AABFloorVisibilityVolume::StaticClass());
    for (AActor* Actor : Overlaps)
    {
        CastChecked<AABFloorVisibilityVolume>(Actor)->CollectUpperFloorComponents(Pawn, OutComponents);
    }
}

void ABCameraOcclusion::CollectHiddenPrimitives(const APawn& Pawn, const FVector& ViewLocation,
    TSet<FPrimitiveComponentId>& HiddenComponents)
{
    TArray<UPrimitiveComponent*> FloorCutaways;
    CollectFloorCutaways(Pawn, FloorCutaways);
    for (const UPrimitiveComponent* Component : FloorCutaways)
    {
        HiddenComponents.Add(Component->GetPrimitiveSceneId());
    }

    const FVector Center = Pawn.GetActorLocation();
    float Radius = 0.0f;
    float HalfHeight = 0.0f;
    Pawn.GetSimpleCollisionCylinder(Radius, HalfHeight);
    const FVector Chest = Center + FVector::UpVector * (HalfHeight * 0.32f);
    const FVector Shoulder = FVector::CrossProduct(FVector::UpVector, Center - ViewLocation).GetSafeNormal()
        * (Radius * 0.55f);
    const FVector Samples[] = {
        Chest, Chest + Shoulder, Chest - Shoulder,
        Center + FVector::UpVector * (HalfHeight * 0.8f),
        Center - FVector::UpVector * (HalfHeight * 0.4f)
    };

    FCollisionQueryParams Query(SCENE_QUERY_STAT(AetherboundCameraOcclusion), true, &Pawn);
    Query.bIgnoreBlocks = true;
    TArray<FHitResult> Hits;
    for (const FVector& Sample : Samples)
    {
        // The channel uses overlaps, so a ray can report both the wall and roof in its way.
        Pawn.GetWorld()->LineTraceMultiByChannel(Hits, ViewLocation, Sample, OcclusionChannel, Query);
        for (const FHitResult& Hit : Hits)
        {
            const UPrimitiveComponent* Component = Hit.GetComponent();
            if (CanHide(Component) && Component->IsRegistered())
            {
                HiddenComponents.Add(Component->GetPrimitiveSceneId());
                Query.AddIgnoredComponent(Component);
            }
        }
        Hits.Reset();
    }
}
