#include "ABBuildingDoor.h"

#include "../Core/ABPlayerController.h"
#include "Components/BoxComponent.h"

AABBuildingDoor::AABBuildingDoor()
{
    InteractionBounds = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractionBounds"));
    SetRootComponent(InteractionBounds);
    InteractionBounds->InitBoxExtent(FVector(115.0, 90.0, 120.0));
    InteractionBounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    InteractionBounds->SetCollisionObjectType(ECC_WorldDynamic);
    InteractionBounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    InteractionBounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
    InteractionBounds->SetCollisionResponseToChannel(ECC_GameTraceChannel3, ECR_Block);

    ArrivalPoint = CreateDefaultSubobject<USceneComponent>(TEXT("ArrivalPoint"));
    ArrivalPoint->SetupAttachment(InteractionBounds);
    ArrivalPoint->SetRelativeLocation(FVector(150.0, 0.0, 0.0));
}

FTransform AABBuildingDoor::GetArrivalTransform() const
{
    return ArrivalPoint->GetComponentTransform();
}

bool AABBuildingDoor::CanInteract_Implementation(APawn* InteractorPawn) const
{
    const AABPlayerController* Player = InteractorPawn ? InteractorPawn->GetController<AABPlayerController>() : nullptr;
    return Player && Player->CanUseBuildingInteraction(*this);
}

void AABBuildingDoor::OnInteract_Implementation(APawn* InteractorPawn)
{
    if (AABPlayerController* Player = InteractorPawn ? InteractorPawn->GetController<AABPlayerController>() : nullptr)
    {
        Player->PerformBuildingInteraction(*this);
    }
}

void AABBuildingDoor::GetInteractionWidgetInfo_Implementation(APawn*, FText& OutActionText) const
{
    OutActionText = bInteriorExit
        ? NSLOCTEXT("ABExplorationHUD", "LeaveBuilding", "E / West button   Leave")
        : FText::Format(NSLOCTEXT("ABExplorationHUD", "EnterBuilding", "E / West button   Enter {0}"), BuildingName);
}
