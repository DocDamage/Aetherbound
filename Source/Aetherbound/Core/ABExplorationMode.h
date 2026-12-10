#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "ABExplorationMode.generated.h"

UCLASS(Blueprintable)
class AETHERBOUND_API AABExplorationMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AABExplorationMode();

    virtual AActor* ChoosePlayerStart_Implementation(AController* Player) override;

protected:
    virtual void BeginPlay() override;
};
