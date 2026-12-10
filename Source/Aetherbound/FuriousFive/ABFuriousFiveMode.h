#pragma once

#include "CoreMinimal.h"
#include "../Core/ABExplorationHUD.h"
#include "../Core/ABExplorationMode.h"
#include "ABFuriousFiveMode.generated.h"

/** Exploration rules with the Furious Five party as the player. Set it as a level's GameMode Override. */
UCLASS(Blueprintable)
class AETHERBOUND_API AABFuriousFiveMode : public AABExplorationMode
{
    GENERATED_BODY()

public:
    AABFuriousFiveMode();
};

/** The exploration prompts plus the party member's name and the acrobatics controls. */
UCLASS()
class AETHERBOUND_API AABFuriousFiveHUD : public AABExplorationHUD
{
    GENERATED_BODY()

public:
    virtual void DrawHUD() override;
};
