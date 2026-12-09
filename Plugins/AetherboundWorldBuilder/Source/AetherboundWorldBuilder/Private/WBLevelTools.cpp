#include "WBLevelTools.h"

#include "ActorFactories/ActorFactory.h"
#include "Builders/CubeBuilder.h"
#include "Components/BrushComponent.h"
#include "Components/StaticMeshComponent.h"
#include "NavMesh/RecastNavMesh.h"
#include "NavMesh/NavMeshBoundsVolume.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "PhysicsEngine/BodySetup.h"
#include "ScopedTransaction.h"

#define LOCTEXT_NAMESPACE "AetherboundWorldBuilderNavigation"

bool UWBLevelTools::ConfigureNavigationVolume(ANavMeshBoundsVolume* Volume, FVector Size)
{
    if (!IsValid(Volume) || !Volume->GetWorld() || Volume->GetWorld()->IsGameWorld()
        || Size.GetMin() <= 0.0)
    {
        return false;
    }

    const FScopedTransaction Transaction(LOCTEXT("BuildNavBounds", "Configure navigation bounds"));
    Volume->Modify();
    Volume->SetActorScale3D(FVector::OneVector);

    UCubeBuilder* Builder = NewObject<UCubeBuilder>(Volume);
    Builder->X = static_cast<float>(Size.X);
    Builder->Y = static_cast<float>(Size.Y);
    Builder->Z = static_cast<float>(Size.Z);
    UActorFactory::CreateBrushForVolumeActor(Volume, Builder);
    Volume->GetBrushComponent()->UpdateBounds();
    Volume->MarkPackageDirty();

    if (UNavigationSystemV1* Navigation = FNavigationSystem::GetCurrent<UNavigationSystemV1>(Volume->GetWorld()))
    {
        Navigation->OnNavigationBoundsUpdated(Volume);
    }
    return Volume->GetBrushComponent()->Bounds.BoxExtent.GetMin() > 0.0;
}

void UWBLevelTools::SetComponentNavigation(UStaticMeshComponent* Component, bool bRelevant)
{
    if (!IsValid(Component) || !Component->GetWorld() || Component->GetWorld()->IsGameWorld())
    {
        return;
    }

    const UBodySetup* Body = Component->GetBodySetup();
    // Interchange meshes can have an empty custom nav collision cache and valid physics triangles.
    const bool bUsePhysicsGeometry = bRelevant && Body && Body->CollisionTraceFlag == CTF_UseComplexAsSimple
        && Component->HasCustomNavigableGeometry() == EHasCustomNavigableGeometry::Yes;
    const bool bRelevanceChanged = Component->CanEverAffectNavigation() != bRelevant;
    if (!bUsePhysicsGeometry && !bRelevanceChanged)
    {
        return;
    }

    Component->Modify();
    if (bUsePhysicsGeometry)
    {
        Component->SetCustomNavigableGeometry(EHasCustomNavigableGeometry::No);
    }
    if (bRelevanceChanged)
    {
        Component->SetCanEverAffectNavigation(bRelevant);
    }
    else
    {
        FNavigationSystem::UpdateComponentData(*Component);
    }
}

void UWBLevelTools::SetCameraOcclusionTrace(UStaticMeshComponent* Component, bool bOccluder)
{
    if (!IsValid(Component) || !Component->GetWorld() || Component->GetWorld()->IsGameWorld())
    {
        return;
    }

    // ABCameraOcclusion is the first project trace channel in DefaultEngine.ini.
    const ECollisionResponse Response = bOccluder ? ECR_Overlap : ECR_Ignore;
    if ((bOccluder && Component->bUseDefaultCollision)
        || Component->GetCollisionResponseToChannel(ECC_GameTraceChannel1) != Response)
    {
        Component->Modify();
        // Keep the loaded responses on this instance so the mesh asset cannot reset the trace channel on load.
        Component->bUseDefaultCollision = false;
        Component->SetCollisionResponseToChannel(ECC_GameTraceChannel1, Response);
    }
}

int32 UWBLevelTools::BuildNavigationForStart(ANavMeshBoundsVolume* Volume, FVector Start, bool& bStartOnNavMesh)
{
    bStartOnNavMesh = false;
    if (!IsValid(Volume) || !Volume->GetWorld() || Volume->GetWorld()->IsGameWorld())
    {
        return 0;
    }

    UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(Volume->GetWorld());
    if (!NavSystem)
    {
        return 0;
    }

    NavSystem->OnNavigationBoundsUpdated(Volume);
    NavSystem->Build();
    ARecastNavMesh* Mesh = Cast<ARecastNavMesh>(NavSystem->GetDefaultNavDataInstance(FNavigationSystem::Create));
    if (!Mesh)
    {
        return 0;
    }

    Mesh->EnsureBuildCompletion();
    FNavLocation Projected;
    bStartOnNavMesh = NavSystem->ProjectPointToNavigation(Start, Projected, FVector(60.0, 60.0, 160.0), Mesh);
    if (bStartOnNavMesh)
    {
        Mesh->MarkPackageDirty();
    }
    return Mesh->GetNumActiveTiles();
}

bool UWBLevelTools::ProjectNavigationPoint(UWorld* World, FVector Point, FVector Extent, FVector& Projected)
{
    UNavigationSystemV1* Navigation = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;
    FNavLocation Location;
    if (!Navigation || !Navigation->ProjectPointToNavigation(Point, Location, Extent))
    {
        return false;
    }
    Projected = Location.Location;
    return true;
}

UNavigationPath* UWBLevelTools::FindNavigationPath(APawn* Pawn, FVector Start, FVector End)
{
    return IsValid(Pawn) ? UNavigationSystemV1::FindPathToLocationSynchronously(Pawn, Start, End, Pawn) : nullptr;
}

#undef LOCTEXT_NAMESPACE
