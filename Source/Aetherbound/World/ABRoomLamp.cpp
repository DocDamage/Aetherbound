#include "ABRoomLamp.h"

#include "../Core/ABPlayerController.h"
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
    InteractionBounds->SetCollisionResponseToChannel(ECC_GameTraceChannel3, ECR_Block);
}

bool AABRoomLamp::IsLit() const
{
    return GetLightComponent()->IsVisible();
}

void AABRoomLamp::SetLit(bool bLit)
{
    GetLightComponent()->SetVisibility(bLit);
}

bool AABRoomLamp::CanInteract_Implementation(APawn* InteractorPawn) const
{
    const AABPlayerController* Player = InteractorPawn ? InteractorPawn->GetController<AABPlayerController>() : nullptr;
    return Player && Player->CanUseBuildingInteraction(*this);
}

void AABRoomLamp::OnInteract_Implementation(APawn* InteractorPawn)
{
    if (AABPlayerController* Player = InteractorPawn ? InteractorPawn->GetController<AABPlayerController>() : nullptr)
    {
        Player->PerformBuildingInteraction(*this);
    }
}

void AABRoomLamp::GetInteractionWidgetInfo_Implementation(APawn*, FText& OutActionText) const
{
    OutActionText = IsLit() ? NSLOCTEXT("ABExplorationHUD", "ExtinguishLamp", "E / West button   Extinguish lamp")
                            : NSLOCTEXT("ABExplorationHUD", "LightLamp", "E / West button   Light lamp");
}
