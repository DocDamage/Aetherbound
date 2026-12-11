#include "ABClimbableLedge.h"

#include "Components/SceneComponent.h"

AABClimbableLedge::AABClimbableLedge()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Lip")));
}
