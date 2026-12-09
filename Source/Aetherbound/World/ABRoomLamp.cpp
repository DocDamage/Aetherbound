#include "ABRoomLamp.h"

#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"

AABRoomLamp::AABRoomLamp()
{
    InteractionBounds = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractionBounds"));
    InteractionBounds->SetupAttachment(GetRootComponent());
    InteractionBounds->SetRelativeLocation(FVector(0.0, 0.0, -125.0));
    InteractionBounds->InitBoxExtent(FVector(110.0, 110.0, 105.0));
    InteractionBounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    InteractionBounds->SetCollisionObjectType(ECC_WorldDynamic);
    InteractionBounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    InteractionBounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
}

bool AABRoomLamp::IsLit() const
{
    return GetLightComponent()->IsVisible();
}

void AABRoomLamp::SetLit(bool bLit)
{
    GetLightComponent()->SetVisibility(bLit);
}
