#include "ABCatacombsWard.h"

#include "Components/StaticMeshComponent.h"

const FName AABCatacombsWard::EncounterId(TEXT("catacombs.hollow-sentinel"));
const FName AABCatacombsWard::RetryArrival(TEXT("Catacombs.FromWardDefeat"));

AABCatacombsWard::AABCatacombsWard()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("WardRoot")));
    Sentinel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Sentinel"));
    Sentinel->SetupAttachment(GetRootComponent());
    Sentinel->SetCollisionProfileName(TEXT("NoCollision"));
    Sentinel->SetCanEverAffectNavigation(false);
}
