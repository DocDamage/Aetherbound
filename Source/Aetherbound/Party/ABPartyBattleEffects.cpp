#include "ABPartyBattleEffects.h"

#include "Engine/World.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "TimerManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogABBattleEffects, Log, All);

namespace
{
const TCHAR* EffectPath(EABBattleEffect Effect)
{
    switch (Effect)
    {
        case EABBattleEffect::GhostBolt:
            return TEXT("/Game/MagicProjectilesVol5/Particles/NiagaraSystems/Projectiles/NS_Projectile_Ghostly01.NS_Projectile_Ghostly01");
        case EABBattleEffect::GhostImpact:
            return TEXT("/Game/MagicProjectilesVol5/Particles/NiagaraSystems/Hits/NS_Hit_Ghostly01.NS_Hit_Ghostly01");
        case EABBattleEffect::FireBolt:
            return TEXT("/Game/MagicProjectilesVol5/Particles/NiagaraSystems/Projectiles/NS_Projectile_Fireball01.NS_Projectile_Fireball01");
        case EABBattleEffect::FireImpact:
            return TEXT("/Game/MagicProjectilesVol5/Particles/NiagaraSystems/Hits/NS_Hit_Fireball01.NS_Hit_Fireball01");
        case EABBattleEffect::StoneBolt:
            return TEXT("/Game/MagicProjectilesVol4/Particles/NiagaraSystems/NS_Projectile_Rock_V2.NS_Projectile_Rock_V2");
        case EABBattleEffect::StoneImpact:
            return TEXT("/Game/MagicProjectilesVol4/Particles/NiagaraSystems/NS_Hit_Rock_V2.NS_Hit_Rock_V2");
        case EABBattleEffect::FrostBolt:
            return TEXT("/Game/MagicProjectilesVol4/Particles/NiagaraSystems/NS_Projectile_Shard_V1.NS_Projectile_Shard_V1");
        case EABBattleEffect::FrostImpact:
            return TEXT("/Game/MagicProjectilesVol4/Particles/NiagaraSystems/NS_Hit_Shard_V1.NS_Hit_Shard_V1");
        case EABBattleEffect::GlassBolt:
            return TEXT("/Game/MagicProjectilesVol4/Particles/NiagaraSystems/NS_Projectile_Shard_V2.NS_Projectile_Shard_V2");
        case EABBattleEffect::GlassImpact:
            return TEXT("/Game/MagicProjectilesVol4/Particles/NiagaraSystems/NS_Hit_Shard_V2.NS_Hit_Shard_V2");
        case EABBattleEffect::LightningBolt:
            return TEXT("/Game/MagicProjectilesVol5/Particles/NiagaraSystems/Projectiles/NS_Projectile_Lightning01.NS_Projectile_Lightning01");
        case EABBattleEffect::LightningImpact:
            return TEXT("/Game/MagicProjectilesVol5/Particles/NiagaraSystems/Hits/NS_Hit_Lightning01.NS_Hit_Lightning01");
        case EABBattleEffect::GuardWard:
            return TEXT("/Game/StylizedShieldsVol1/Particles/NiagaraSystems/NS_Shield_Light_01.NS_Shield_Light_01");
        case EABBattleEffect::SpellWard:
            return TEXT("/Game/StylizedShieldsVol1/Particles/NiagaraSystems/NS_Shield_Cosmic_01.NS_Shield_Cosmic_01");
        case EABBattleEffect::SurgeWard:
            return TEXT("/Game/StylizedShieldsVol1/Particles/NiagaraSystems/NS_Shield_Rock_01.NS_Shield_Rock_01");
        case EABBattleEffect::SwordSweep:
            return TEXT("/Game/StylizedSlashesV2/Particles/NiagaraSystems/NS_Slash_Wind.NS_Slash_Wind");
        case EABBattleEffect::SwordImpact:
            return TEXT("/Game/StylizedSlashesV2/Particles/NiagaraSystems/NS_SlashImpact_Wind.NS_SlashImpact_Wind");
        case EABBattleEffect::HammerImpact:
            return TEXT("/Game/ToonExplosionVol1/Particles/NiagaraSystems/NS_GroundExplosion_02.NS_GroundExplosion_02");
        case EABBattleEffect::JumpImpact:
            return TEXT("/Game/ToonExplosionsVol2/Particles/NiagaraSystems/NS_Explosion_01.NS_Explosion_01");
    }
    return nullptr;
}

UNiagaraSystem* LoadEffect(EABBattleEffect Effect)
{
    const TCHAR* Path = EffectPath(Effect);
    return Path ? LoadObject<UNiagaraSystem>(nullptr, Path, nullptr, LOAD_NoWarn) : nullptr;
}
}

void ABBattleEffects::Preload(EABBattleEffect Effect)
{
    LoadEffect(Effect);
}

UNiagaraComponent* ABBattleEffects::Spawn(const UObject& Context, EABBattleEffect Effect, FVector Origin,
    FRotator Facing, float Scale, bool bInFlight)
{
    UWorld* World = Context.GetWorld();
    if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_DedicatedServer)
    {
        return nullptr;
    }
    UNiagaraSystem* System = LoadEffect(Effect);
    if (!System)
    {
        return nullptr;
    }
    static const FName ScaleName(TEXT("User.Scale"));
    const FNiagaraVariableBase ScaleParameter(FNiagaraTypeDefinition::GetFloatDef(), ScaleName);
    const FNiagaraUserRedirectionParameterStore& Parameters = System->GetExposedParameters();
    const bool bBurst = Effect == EABBattleEffect::FireImpact || Effect == EABBattleEffect::JumpImpact ||
        Effect == EABBattleEffect::GlassImpact || Effect == EABBattleEffect::LightningImpact;
    const bool bScaleBurst = bBurst && Parameters.FindParameterOffset(ScaleParameter) != nullptr;
    UNiagaraComponent* Component = UNiagaraFunctionLibrary::SpawnSystemAtLocation(&Context, System, Origin, Facing,
        FVector(bScaleBurst ? 1.0f : Scale), !bInFlight, !bScaleBurst, ENCPoolMethod::None, false);
    if (Component && bScaleBurst)
    {
        Component->SetVariableFloat(ScaleName, Parameters.GetParameterValueOrDefault(ScaleParameter, 1.0f) * Scale);
        Component->Activate();
    }
    if (Component && !bInFlight)
    {
        // The shield systems can loop indefinitely. Stop them after the combat cue.
        FTimerHandle Expiry;
        const bool bWard = Effect == EABBattleEffect::GuardWard || Effect == EABBattleEffect::SpellWard ||
            Effect == EABBattleEffect::SurgeWard;
        const float Seconds = bWard ? 0.72f : 2.0f;
        World->GetTimerManager().SetTimer(Expiry, FTimerDelegate::CreateWeakLambda(Component,
            [Component]() { Component->DestroyComponent(); }), Seconds, false);
    }
    if (Component)
    {
        UE_LOG(LogABBattleEffects, Verbose, TEXT("Spawn %s flight=%d"), *System->GetName(), bInFlight);
    }
    return Component;
}
