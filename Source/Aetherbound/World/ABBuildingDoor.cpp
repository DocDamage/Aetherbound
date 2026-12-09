#include "ABBuildingDoor.h"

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

    ArrivalPoint = CreateDefaultSubobject<USceneComponent>(TEXT("ArrivalPoint"));
    ArrivalPoint->SetupAttachment(InteractionBounds);
    ArrivalPoint->SetRelativeLocation(FVector(150.0, 0.0, 0.0));
}

FTransform AABBuildingDoor::GetArrivalTransform() const
{
    return ArrivalPoint->GetComponentTransform();
}
