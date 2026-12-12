#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABPartyBattleEncounter.generated.h"

class UBoxComponent;
class UCameraComponent;
class UAnimationAsset;
class UAnimSequence;
class USkeletalMeshComponent;
class UPoseableMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UABMeleeTraceSource;
class UActorComponent;
class USkinnedMeshComponent;
class UNiagaraComponent;
struct FABGearLoadout;
enum class EABBattleEffect : uint8;

UENUM(BlueprintType)
enum class EABEnemySpell : uint8
{
    Spectral,
    Fire,
    Stone,
    Frost,
    Glass,
    Lightning
};

UENUM(BlueprintType)
enum class EABEnemyVoice : uint8
{
    None,
    Feline,
    Hound,
    Giant,
    Restless,
    Amphibian,
    Draconic
};

UENUM(BlueprintType)
enum class EABEnemyRangedStyle : uint8
{
    Throw,
    Bow,
    Crossbow
};

USTRUCT(BlueprintType)
struct AETHERBOUND_API FABEnemyRangedAttack
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UStaticMesh> Projectile;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UStaticMesh> Launcher;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UAnimSequence> Animation;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    EABEnemyRangedStyle Style = EABEnemyRangedStyle::Throw;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    FName Gear;

    /** Point in the authored clip where the projectile leaves the hand or launcher. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle", meta = (ClampMin = "0.1", ClampMax = "0.8"))
    float ReleaseFraction = 0.45f;
};

/** One additional opponent in the encounter's authored battle formation. */
USTRUCT(BlueprintType)
struct AETHERBOUND_API FABPartyEnemy
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    FText Name;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    FText FocusedAttackName;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    FText PartyAttackName;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle", meta = (ClampMin = "1", ClampMax = "999"))
    int32 Health = 20;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle", meta = (ClampMin = "1", ClampMax = "999"))
    int32 Power = 4;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<AActor> Visual;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UAnimSequence> Idle;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UAnimSequence> Attack;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UAnimSequence> Run;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UAnimSequence> Hit;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UAnimSequence> Guard;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UAnimSequence> Cast;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    EABEnemySpell Spell = EABEnemySpell::Spectral;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    EABEnemyVoice Voice = EABEnemyVoice::None;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    TObjectPtr<UStaticMesh> Weapon;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    float WeaponReach = 82.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    FABEnemyRangedAttack RangedAttack;

    /** Distance from the attacker origin to the enemy contact point for bites, kicks and baked-in weapons. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle", meta = (ClampMin = "0"))
    float AuthoredStrikeReach = 0.0f;

    /** Optional bone or socket on the reachable part of the opponent's body. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    FName MeleeTarget;
};

/** An optional encounter available to a player standing inside its interaction bounds. */
UCLASS()
class AETHERBOUND_API AABPartyBattleEncounter : public AActor
{
    GENERATED_BODY()

public:
    AABPartyBattleEncounter();

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    bool IsCleared() const { return bCleared; }

    UFUNCTION(BlueprintCallable, Category = "Party Battle")
    void SetCleared(bool bNewCleared);

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    FText GetPrompt() const;

    UFUNCTION(BlueprintCallable, CallInEditor, Category = "Party Battle")
    bool ConfigurePartyStage(const TArray<FVector>& Marks, FVector Facing);

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetVisiblePartyCount() const;

    static constexpr int32 MaxEnemies = 5;
    static int32 EnemyCombatantId(int32 Slot) { return -Slot - 1; }
    int32 GetEnemyCount() const { return FMath::Min(1 + AdditionalEnemies.Num(), MaxEnemies); }
    FABPartyEnemy GetEnemyProfile(int32 Slot) const;
    void SetEnemyDefeated(int32 Slot);
    void SetEnemyGuarding(int32 Slot, bool bGuarding);
    bool BeginEnemyCast(int32 Slot, int32 LeadTarget, FSimpleDelegate Impact, FSimpleDelegate Completed);
    bool BeginEnemyShot(int32 Slot, int32 Target, const FABEnemyRangedAttack& Shot, FSimpleDelegate Impact,
        FSimpleDelegate Completed);
    void ShowSpellImpact(int32 Slot, int32 Defender, bool bPlaySound);
    void ShowGuardEffect(int32 Defender, bool bPlaySound = true);
    void ShowGearWard(int32 Defender, bool bSpell);
    void ShowTechniqueEffect(EABBattleEffect Effect, int32 Attacker, int32 Defender);

    void SetBattlePresentation(bool bActive);
    bool IsPresentingBattle() const { return bBattlePresentation; }
    void ShowSpellCircle(int32 CombatantIndex, FLinearColor Tint, float Seconds);
    void SetWarriorGear(int32 Index, FName Warrior, const FABGearLoadout& Loadout);
    void SetWarriorGuarding(int32 Index, bool bGuarding);
    bool BeginJump(int32 Warrior, FSimpleDelegate Completed);
    bool BeginContactAttack(int32 Attacker, int32 Target, UStaticMesh* Weapon, float Reach,
        FSimpleDelegate Impact, FSimpleDelegate Completed, bool bFromAbove = false, bool bTwoHanded = false,
        FSimpleDelegate Missed = {});
    void SetBattlePositionSlots(const TArray<int32>& Slots);
    bool HasPartyStage() const { return PartyMarks.Num() == 5; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    FVector GetCombatantPosition(int32 Index) const;

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    UAnimationAsset* GetEnemyAnimation(int32 Slot) const;

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    float GetLastContactError() const { return LastContactError; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    bool WasLastContactArmed() const { return bLastContactArmed; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    bool WasLastContactTraced() const { return bLastContactTraced; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    bool DidLastContactTraceHit() const { return bLastContactTraceHit; }

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UBoxComponent> Bounds;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UCameraComponent> BattleCamera;

    /** Stable identifier used to restore a completed encounter from an exploration save. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FName EncounterId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FName RequiredDiscovery;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FText LockedMessage;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FText EnemyName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FText FocusedAttackName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FText PartyAttackName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FText DefeatExitText;

    /** An optional enemy visual that disappears when the encounter clears. */
    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<AActor> EnemyVisual;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UAnimSequence> EnemyIdle;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UAnimSequence> EnemyAttack;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UAnimSequence> EnemyRun;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UAnimSequence> EnemyHit;

    /** When assigned, the opponent braces on its first turn and every third turn thereafter. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UAnimSequence> EnemyGuard;

    /** When assigned, the opponent casts its party attack from its mark on even rounds. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UAnimSequence> EnemyCast;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    EABEnemySpell EnemySpell = EABEnemySpell::Spectral;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    EABEnemyVoice EnemyVoice = EABEnemyVoice::None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UStaticMesh> EnemyWeapon;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    float EnemyWeaponReach = 82.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    FABEnemyRangedAttack EnemyRangedAttack;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle", meta = (ClampMin = "0"))
    float EnemyAuthoredStrikeReach = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FName EnemyMeleeTarget;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<AActor> CompletionGate;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle", meta = (ClampMin = "1", ClampMax = "999"))
    int32 EnemyHealth = 64;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle", meta = (ClampMin = "1", ClampMax = "999"))
    int32 EnemyPower = 11;

    /** Opt in after framing the encounter in its authored location. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    bool bUseBattleCamera = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle", meta = (ClampMin = "0"))
    int32 GoldReward = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle", meta = (ClampMin = "0"))
    int32 ExperienceReward = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FName GearReward;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TArray<FABPartyEnemy> AdditionalEnemies;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    bool bEnableTechniques = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    bool bRandomEncounter = false;

    /** Overlapping profiles with the same group share a distance roll and offer alternate opponents. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    FName RandomGroup;

    /** Telegraph a heavy sweep, then spend a turn recovering with increased damage taken. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    bool bUseSurgeCycle = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle", meta = (ClampMin = "100"))
    float MinimumTravel = 450.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle", meta = (ClampMin = "100"))
    float MaximumTravel = 750.0f;

protected:
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;

private:
    USkeletalMeshComponent* Combatant(int32 Index) const;
    void PlayEnemyIdle(int32 Index);
    void RefreshEnemies();
    void CancelContact();
    void StartRun();
    void UpdateRun(FVector Direction, float Progress);
    void SetPoseOverlay(USkeletalMeshComponent& Source);
    void PlaceContactWeapon(FVector Grip, FVector Direction);
    void PlaceOffHand(const USkinnedMeshComponent& Pose, FVector Direction);
    void SetStowedVisibility(int32 Index, bool bShowPrimary, bool bShowOffHand);
    void PrepareContactPose();
    void UpdateContactPose(float Progress, bool bImpact = false);
    void SampleMeleeTrace(FVector Start, FVector End, FVector Direction, float Progress);
    void EndMeleeTrace();
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    void RestoreCombatant(int32 Index);
    void UpdateSpellFlight();
    void ClearSpellFlight();
    UNiagaraComponent* SpawnBattleEffect(EABBattleEffect Effect, FVector At, FRotator Facing, float Scale,
        bool bInFlight = false);

    enum class EContactBeat : uint8 { Idle, Launch, Approach, Swing, Return, Cast, Shot };
    bool BeginStationaryAttack(int32 Index, int32 Target, UAnimSequence* Animation, EContactBeat Beat,
        FSimpleDelegate Impact, FSimpleDelegate Completed);
    void UpdateShotFlight(const USkeletalMeshComponent& Source);
    bool PlaceShotLauncher(FVector Direction, FVector& Release);
    void ClearShotFlight();

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> ShotProjectile;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> ShotLauncher;

    float ShotReleaseTime = 0.0f;
    EABEnemyRangedStyle ShotStyle = EABEnemyRangedStyle::Throw;
    FName ShotHand;
    FVector ShotOrigin = FVector::ZeroVector;
    FVector ShotDestination = FVector::ZeroVector;
    bool bShotReleased = false;
    EContactBeat ContactBeat = EContactBeat::Idle;
    FSimpleDelegate OnContact;
    FSimpleDelegate OnContactComplete;
    FSimpleDelegate OnContactMiss;
    TArray<TWeakObjectPtr<UNiagaraComponent>> BattleEffects;
    TWeakObjectPtr<UNiagaraComponent> SpellProjectile;
    FVector SpellRelease = FVector::ZeroVector;
    FVector SpellFinish = FVector::ZeroVector;
    bool bSpellReleased = false;
    TWeakObjectPtr<USkeletalMeshComponent> MovingMesh;
    TWeakObjectPtr<USkeletalMeshComponent> TargetMesh;
    TWeakObjectPtr<UAnimSequence> ContactAttack;
    FTransform MovingHome;
    FVector ApproachEnd;
    FVector Aim;
    FVector Forward;
    FName UpperArm;
    FName Forearm;
    FName Hand;
    FName LeftUpperArm;
    FName LeftForearm;
    FName LeftHand;
    TOptional<FTransform> OffHandHome;
    FVector WeaponAxis;
    FVector WeaponGrip;
    float WeaponLength = 0.0f;
    float BeatTime = 0.0f;
    float TravelTime = 0.0f;
    float SwingTime = 0.0f;
    float ImpactTime = 0.0f;
    float LastContactError = -1.0f;
    int32 MovingIndex = INDEX_NONE;
    int32 TargetIndex = INDEX_NONE;
    bool bContactApplied = false;
    bool bLastContactArmed = false;
    bool bLastContactTraced = false;
    bool bLastContactTraceHit = false;
    bool bProceduralRun = false;
    bool bDivingAttack = false;
    bool bHoldingTwoHanded = false;
    bool bAuthoredStrike = false;
    bool bAimAtMeleeTarget = false;

    UPROPERTY(Transient)
    TObjectPtr<UPoseableMeshComponent> ContactPose;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> ContactWeapon;

    UPROPERTY(Transient)
    TObjectPtr<UABMeleeTraceSource> MeleeTraceSource;

    UPROPERTY(Transient)
    TObjectPtr<UActorComponent> MeleeTraceComponent;

    UPROPERTY(Transient)
    TObjectPtr<UBoxComponent> MeleeTraceReceiver;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> PartyWeapons;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> PartyOffHands;

    TBitArray<> HasShield;
    TArray<FTransform> StowedOffHandTransforms;

    UPROPERTY(VisibleAnywhere, Category = "Party Battle")
    TArray<TObjectPtr<USkeletalMeshComponent>> PartyMeshes;

    UPROPERTY(VisibleAnywhere, Category = "Party Battle")
    TArray<TObjectPtr<UAnimSequence>> PartyStances;

    UPROPERTY(VisibleAnywhere, Category = "Party Battle")
    TArray<FVector> PartyMarks;

    TArray<int32> BattlePositionSlots;
    TArray<FRotator> AuthoredPartyRotations;
    FVector GetBattlePartyMark(int32 Member) const;

    bool bCleared = false;
    bool bBattlePresentation = false;
    TSet<int32> DefeatedEnemies;
    TSet<int32> GuardingEnemies;
};
