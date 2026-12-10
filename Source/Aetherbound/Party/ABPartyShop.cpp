#include "ABPartyShop.h"
#include "Components/BoxComponent.h"

AABPartyShop::AABPartyShop()
{
    Bounds = CreateDefaultSubobject<UBoxComponent>(TEXT("ShopBounds"));
    SetRootComponent(Bounds);
    Bounds->InitBoxExtent(FVector(125.0, 95.0, 110.0));
    Bounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Bounds->SetCollisionObjectType(ECC_WorldDynamic);
    Bounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    Bounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
    Bounds->SetGenerateOverlapEvents(true);
    Bounds->SetCanEverAffectNavigation(false);
}
