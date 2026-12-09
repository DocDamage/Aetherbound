#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "ABBuildingSaveGame.generated.h"

UCLASS()
class AETHERBOUND_API UABBuildingSaveGame : public USaveGame
{
    GENERATED_BODY()

public:
    UPROPERTY(SaveGame)
    TSet<FName> VisitedBuildings;

    UPROPERTY(SaveGame)
    TSet<FName> UnlitBuildingLamps;
};
