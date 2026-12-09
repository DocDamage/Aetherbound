#include "ABCameraZone.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"

AABCameraZone::AABCameraZone()
{
    Bounds = CreateDefaultSubobject<UBoxComponent>(TEXT("Bounds"));
    SetRootComponent(Bounds);
    Bounds->InitBoxExtent(FVector(350.0, 350.0, 200.0));
    Bounds->SetCollisionProfileName(TEXT("OverlapOnlyPawn"));

    FixedCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FixedCamera"));
    FixedCamera->SetupAttachment(Bounds);
    FixedCamera->SetRelativeLocationAndRotation(FVector(-720.0, 720.0, 900.0), FRotator(-43.0, -45.0, 0.0));
    FixedCamera->SetAutoActivate(false);
}

const FABCameraSettings& AABCameraZone::GetSettings() const
{
    return Profile ? Profile->Settings : LocalSettings;
}
