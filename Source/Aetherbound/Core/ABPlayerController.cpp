#include "ABPlayerController.h"
#include "../Camera/ABCameraManager.h"
#include "../Camera/ABCameraOcclusion.h"
#include "Components/PrimitiveComponent.h"
#include "GameFramework/Pawn.h"
#include "PrimitiveComponentId.h"

AABPlayerController::AABPlayerController()
{
    PlayerCameraManagerClass = AABCameraManager::StaticClass();
    bShowMouseCursor = false;
}

void AABPlayerController::UpdateHiddenComponents(const FVector& ViewLocation,
    TSet<FPrimitiveComponentId>& HiddenComponents)
{
    Super::UpdateHiddenComponents(ViewLocation, HiddenComponents);
    if (const APawn* ViewedPawn = GetPawn(); ViewedPawn && GetViewTarget() == ViewedPawn)
    {
        ABCameraOcclusion::CollectHiddenPrimitives(*ViewedPawn, ViewLocation, HiddenComponents);
    }
}

bool AABPlayerController::IsComponentHiddenFromCamera(const UPrimitiveComponent* Component)
{
    if (!IsValid(Component) || !Component->IsRegistered() || !PlayerCameraManager)
    {
        return false;
    }

    TSet<FPrimitiveComponentId> HiddenComponents;
    BuildHiddenComponentList(PlayerCameraManager->GetCameraLocation(), HiddenComponents);
    return HiddenComponents.Contains(Component->GetPrimitiveSceneId());
}
