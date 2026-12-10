#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "ABExplorationHUD.generated.h"

class AABPlayerController;
class AABCatacombsWard;
class AABExplorer;

UCLASS()
class AETHERBOUND_API AABExplorationHUD : public AHUD
{
    GENERATED_BODY()

public:
    virtual void DrawHUD() override;

private:
    void DrawJournal(const AABPlayerController& Player);
    void DrawWardCombat(const AABCatacombsWard& Ward, const AABExplorer* Explorer);
    void DrawInteraction(const FText& Message);
};
