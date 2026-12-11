#include "ABDiscoveryPresentation.h"

#include "Components/SceneComponent.h"
#include "Components/LightComponent.h"
#include "Engine/Light.h"

AABDiscoveryPresentation::AABDiscoveryPresentation()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("DiscoveryPresentationRoot")));
}

void AABDiscoveryPresentation::ApplyState(bool bDiscovered)
{
    const auto SetVisible = [](const TArray<TObjectPtr<AActor>>& Actors, bool bVisible)
    {
        for (AActor* Actor : Actors)
        {
            if (!IsValid(Actor))
            {
                continue;
            }
            Actor->SetActorHiddenInGame(!bVisible);
            if (ALight* Light = Cast<ALight>(Actor))
            {
                Light->GetLightComponent()->SetVisibility(bVisible);
            }
        }
    };
    bAfterDiscovery = bDiscovered;
    SetVisible(BeforeDiscovery, !bDiscovered);
    SetVisible(AfterDiscovery, bDiscovered);
    for (AActor* Barrier : CollisionBeforeDiscovery)
    {
        if (IsValid(Barrier))
        {
            Barrier->SetActorEnableCollision(!bDiscovered);
        }
    }
    for (AActor* Effect : EffectsAfterDiscovery)
    {
        if (IsValid(Effect))
        {
            Effect->SetActorHiddenInGame(!bDiscovered);
            if (USceneComponent* Emitter = Effect->GetRootComponent())
            {
                Emitter->SetActive(bDiscovered);
            }
        }
    }
}
