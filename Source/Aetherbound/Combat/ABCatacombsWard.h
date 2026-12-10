#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABCatacombsWard.generated.h"

class AABExplorer;
class AABPlayerController;
class UBoxComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class EABWardPhase : uint8
{
    Dormant,
    Watching,
    Windup,
    Recovery,
    Defeated,
    Victory
};

UENUM(BlueprintType)
enum class EABWardImpact : uint8
{
    None,
    Missed,
    Dodged,
    Hit
};

UCLASS()
class AETHERBOUND_API AABCatacombsWard : public AActor
{
    GENERATED_BODY()

public:
    AABCatacombsWard();
    virtual void Tick(float DeltaSeconds) override;

    void BeginEncounter(AABPlayerController& Controller);
    void Strike(AABExplorer& Explorer);
    void RestoreCleared();
    bool IsFighting() const;
    bool IsReadyToStrike(const AABExplorer* Explorer) const;
    FText GetPrompt(const AABExplorer* Explorer) const;

    UFUNCTION(BlueprintPure, Category="Catacombs")
    EABWardPhase GetPhase() const { return Phase; }

    UFUNCTION(BlueprintPure, Category="Catacombs")
    EABWardImpact GetLastImpact() const { return LastImpact; }

    UFUNCTION(BlueprintPure, Category="Catacombs")
    double GetWindupRemaining() const;

    UFUNCTION(BlueprintPure, Category="Catacombs")
    int32 GetPlayerHealth() const { return PlayerHealth; }

    UFUNCTION(BlueprintPure, Category="Catacombs")
    int32 GetWardHealth() const { return WardHealth; }

    static constexpr int32 MaxHealth = 3;
    static const FName RetryArrival;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Catacombs")
    TObjectPtr<UBoxComponent> ActivationBounds;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Catacombs")
    TObjectPtr<UStaticMeshComponent> Sentinel;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Catacombs")
    TObjectPtr<UStaticMeshComponent> Telegraph;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Catacombs")
    TObjectPtr<UPointLightComponent> WardLight;

private:
    void SetPhase(EABWardPhase NewPhase, double Duration = 0.0);
    void ResolvePulse(AABExplorer& Explorer);
    bool IsWithin(const AABExplorer& Explorer, double Distance) const;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> TelegraphMaterial;

    TWeakObjectPtr<AABPlayerController> ActivePlayer;
    EABWardPhase Phase = EABWardPhase::Dormant;
    EABWardImpact LastImpact = EABWardImpact::None;
    double PhaseEndsAt = 0.0;
    double ImpactGlowEndsAt = 0.0;
    double StrikeGlowEndsAt = 0.0;
    int32 PlayerHealth = MaxHealth;
    int32 WardHealth = MaxHealth;
    bool bStruckThisOpening = false;
};
