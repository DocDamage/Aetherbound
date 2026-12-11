#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "ABExplorationHUD.generated.h"

class AABPlayerController;
class AABOpeningGathering;

UCLASS()
class AETHERBOUND_API AABExplorationHUD : public AHUD
{
    GENERATED_BODY()

public:
    virtual void DrawHUD() override;

private:
    void DrawJournal(const AABPlayerController& Player);
    void DrawEquipment(const AABPlayerController& Player);
    void DrawInteraction(const FText& Message);
    void DrawFieldSelection(const AABPlayerController& Player);
    void DrawOpeningGathering(const AABOpeningGathering& Gathering, const FText& Notice);
    void DrawResidentConversation(const AABPlayerController& Player);
};
