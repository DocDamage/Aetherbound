#pragma once

#include "CoreMinimal.h"

class UNiagaraComponent;

enum class EABBattleEffect : uint8
{
    GhostBolt,
    GhostImpact,
    FireBolt,
    FireImpact,
    StoneBolt,
    StoneImpact,
    FrostBolt,
    FrostImpact,
    GlassBolt,
    GlassImpact,
    LightningBolt,
    LightningImpact,
    GuardWard,
    SpellWard,
    SurgeWard,
    SwordSweep,
    SwordImpact,
    HammerImpact,
    JumpImpact
};

namespace ABBattleEffects
{
void Preload(EABBattleEffect Effect);
UNiagaraComponent* Spawn(const UObject& Context, EABBattleEffect Effect, FVector Origin, FRotator Facing,
    float Scale, bool bInFlight = false);
}
