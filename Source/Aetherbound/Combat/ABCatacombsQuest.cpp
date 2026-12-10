#include "ABCatacombsQuest.h"

#include "Components/BoxComponent.h"

AABCatacombsArchive::AABCatacombsArchive()
{
    InteractionBounds = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractionBounds"));
    SetRootComponent(InteractionBounds);
    InteractionBounds->InitBoxExtent(FVector(110, 110, 105));
    InteractionBounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    InteractionBounds->SetCollisionObjectType(ECC_WorldDynamic);
    InteractionBounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    InteractionBounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
    InteractionBounds->SetCanEverAffectNavigation(false);
}
