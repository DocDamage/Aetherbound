#include "ABCameraZone.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"

AABCameraZone::AABCameraZone()
{
    Bounds = CreateDefaultSubobject<UBoxComponent>(TEXT("Bounds"));
    SetRootComponent(Bounds);
    Bounds->InitBoxExtent(FVector(350.0, 350.0, 200.0));
    ConfigurePawnOverlap();

    FixedCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FixedCamera"));
    FixedCamera->SetupAttachment(Bounds);
    FixedCamera->SetRelativeLocationAndRotation(FVector(-720.0, 720.0, 900.0), FRotator(-43.0, -45.0, 0.0));
    FixedCamera->SetAutoActivate(false);
}

void AABCameraZone::ConfigurePawnOverlap()
{
    Bounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Bounds->SetCollisionObjectType(ECC_WorldDynamic);
    Bounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    Bounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
}

const FABCameraSettings& AABCameraZone::GetSettings() const
{
    return Profile ? Profile->Settings : LocalSettings;
}
