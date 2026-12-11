#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ABBattleEffectCookAssets.generated.h"

class UNiagaraSystem;

UCLASS()
class UABBattleEffectCookAssets : public UDataAsset
{
    GENERATED_BODY()

public:
    // The effects are soft-loaded in combat. This asset gives the cooker a hard dependency on each used system.
    UPROPERTY(EditAnywhere, Category = "Battle Effects")
    TArray<TObjectPtr<UNiagaraSystem>> Systems;
};
