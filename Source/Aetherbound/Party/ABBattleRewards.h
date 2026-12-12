#pragma once

#include "CoreMinimal.h"

class AABPartyBattleEncounter;
class AABPlayerController;

struct FABBattleRewards
{
    int32 Gold = 0;
    int32 Experience = 0;
    FName Gear;
    bool bOpensWardStair = false;
};

FABBattleRewards GetBattleRewards(const AABPlayerController& Player, const AABPartyBattleEncounter* Encounter);
