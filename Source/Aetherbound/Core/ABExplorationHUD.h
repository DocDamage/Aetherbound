#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "ABExplorationHUD.generated.h"

class AABPlayerController;

UCLASS()
class AETHERBOUND_API AABExplorationHUD : public AHUD
{
    GENERATED_BODY()

public:
    virtual void DrawHUD() override;

private:
    void DrawJournal(const AABPlayerController& Player);
};
