#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABPartySpellCircle.generated.h"

class AABPartyBattleEncounter;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;

UCLASS(NotPlaceable)
class AABPartySpellCircle : public AActor
{
    GENERATED_BODY()

public:
    AABPartySpellCircle();
    static void Play(AABPartyBattleEncounter& Encounter, FVector Ground, FLinearColor Tint, float Seconds);
    virtual void Tick(float DeltaSeconds) override;

private:
    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> GlyphMeshes;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UMaterialInstanceDynamic>> Materials;

    float Age = 0.0f;
    float Duration = 1.0f;
};
