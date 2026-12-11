#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABPartyBattleEncounter.generated.h"

class UBoxComponent;
class UCameraComponent;
class UAnimSequence;
class USkeletalMeshComponent;
class UPoseableMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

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
    TObjectPtr<UStaticMesh> Weapon;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Party Battle")
    float WeaponReach = 82.0f;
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

    void SetBattlePresentation(bool bActive);
    bool BeginContactAttack(int32 Attacker, int32 Target, UStaticMesh* Weapon, float Reach,
        FSimpleDelegate Impact, FSimpleDelegate Completed);
    bool HasPartyStage() const { return PartyMarks.Num() == 5; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    FVector GetCombatantPosition(int32 Index) const;

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    float GetLastContactError() const { return LastContactError; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    bool WasLastContactArmed() const { return bLastContactArmed; }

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

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    TObjectPtr<UStaticMesh> EnemyWeapon;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Party Battle")
    float EnemyWeaponReach = 82.0f;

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
    void PrepareContactPose();
    void UpdateContactPose(float Progress, bool bImpact = false);
    void RestoreCombatant(int32 Index);

    enum class EContactBeat : uint8 { Idle, Approach, Swing, Return };
    EContactBeat ContactBeat = EContactBeat::Idle;
    FSimpleDelegate OnContact;
    FSimpleDelegate OnContactComplete;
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
    bool bProceduralRun = false;

    UPROPERTY(Transient)
    TObjectPtr<UPoseableMeshComponent> ContactPose;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> ContactWeapon;

    UPROPERTY(VisibleAnywhere, Category = "Party Battle")
    TArray<TObjectPtr<USkeletalMeshComponent>> PartyMeshes;

    UPROPERTY(VisibleAnywhere, Category = "Party Battle")
    TArray<TObjectPtr<UAnimSequence>> PartyStances;

    UPROPERTY(VisibleAnywhere, Category = "Party Battle")
    TArray<FVector> PartyMarks;

    bool bCleared = false;
    bool bBattlePresentation = false;
    TSet<int32> DefeatedEnemies;
};
