#include "WBLevelTools.h"

#include "ActorFactories/ActorFactory.h"
#include "Builders/CubeBuilder.h"
#include "Components/BrushComponent.h"
#include "NavMesh/NavMeshBoundsVolume.h"
#include "NavigationSystem.h"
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

#undef LOCTEXT_NAMESPACE
