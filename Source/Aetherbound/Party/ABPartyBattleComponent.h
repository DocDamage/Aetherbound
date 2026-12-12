#pragma once

#include "CoreMinimal.h"
#include "ABPartyGear.h"
#include "Components/ActorComponent.h"
#include "ABPartyBattleComponent.generated.h"

class AABPartyBattleEncounter;
class APawn;
class UCanvas;

UENUM(BlueprintType)
enum class EABPartyBattleOutcome : uint8
{
    None,
    Victory,
    Defeat
};

UENUM(BlueprintType)
enum class EABPartyBattlePhase : uint8
{
    Closed,
    PartyTurn,
    EnemyTurn,
    Result,
    ExecutingAttack,
    ChoosingTarget
};

UENUM(BlueprintType)
enum class EABPartyBattleCommand : uint8
{
    Strike,
    Guard,
    Mend,
    Technique,
    Jump
};

DECLARE_MULTICAST_DELEGATE_TwoParams(FABPartyBattleFinished, EABPartyBattleOutcome, AABPartyBattleEncounter*);

/** Runs a fixed five-member turn roster independently of the exploration pawn's appearance. */
UCLASS(ClassGroup = (Aetherbound), meta = (BlueprintSpawnableComponent))
class AETHERBOUND_API UABPartyBattleComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category = "Party Battle")
    bool StartBattle();

    UFUNCTION(BlueprintCallable, Category = "Party Battle")
    bool StartEncounter(AABPartyBattleEncounter* Encounter);

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    bool IsBattleOpen() const { return Phase != EABPartyBattlePhase::Closed; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    EABPartyBattlePhase GetPhase() const { return Phase; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    EABPartyBattleOutcome GetLastOutcome() const { return LastOutcome; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    EABPartyBattleCommand GetSelectedCommand() const { return SelectedCommand; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetActingMember() const { return ActingMember; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetMemberHealth(int32 Index) const;

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetMemberMaxHealth(int32 Index) const;

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetVisiblePartyCount() const;

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetEnemyHealth() const { return GetEnemyHealthAt(0); }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetEnemyCount() const { return Enemies.Num(); }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetEnemyHealthAt(int32 Index) const;

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetTargetEnemy() const { return TargetEnemy; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    bool HasTechniqueCharge(int32 Warrior) const;

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    bool IsMemberAirborne(int32 Index) const;

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetSalves() const { return Salves; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetRound() const { return Round; }

    UFUNCTION(BlueprintCallable, Category = "Party Battle")
    void MoveSelection(int32 Direction);

    UFUNCTION(BlueprintCallable, Category = "Party Battle")
    void ConfirmSelection();

    UFUNCTION(BlueprintCallable, Category = "Party Battle")
    void CancelTargetSelection();

    void BeginAnalyze();
    bool CanSeeEnemyHealth(int32 Index) const;

    static FText DescribeMemberTechnique(FName Member);
    static FText DescribeMemberStats(FName Member, const FABGearStats& Gear);

    void DrawBattle(UCanvas& Canvas) const;

    FABPartyBattleFinished OnBattleFinished;

protected:
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    static constexpr int32 RosterSize = 5;

    struct FEnemyState
    {
        FText Name;
        FText FocusedAttackName;
        FText PartyAttackName;
        int32 Health = 1;
        int32 MaxHealth = 1;
        int32 Power = 1;
        FABGearStats RangedGear;
        int32 Focus = INDEX_NONE;
        bool bAnalyzed = false;
        bool bStaggered = false;
        bool bCanGuard = false;
        bool bCanCast = false;
        bool bGuarding = false;
    };

    bool Open(AABPartyBattleEncounter* Encounter);
    const AABPartyBattleEncounter& EncounterProfile() const;
    void StartRound();
    void AdvanceMember();
    void ResolveEnemyTurn();
    void SelectOffensiveTarget();
    void CommitOffensiveTarget();
    FText DescribeUpcomingTurns() const;
    bool bAnalyzingTarget = false;
    void LaunchJump(int32 Target);
    void QueuePartyStrike(int32 Warrior, int32 Target, EABPartyBattleCommand Command);
    void ApplyPartyStrike(int32 Warrior, int32 Target, EABPartyBattleCommand Command);
    void ShowStrikeMiss(FText Attacker, FText Target);
    int32 DamageEnemy(int32 Warrior, int32 Target, int32 Power);
    void UseSupportTechnique(int32 Warrior);
    void FinishPartyStrike();
    void ContinueEnemyStrikes();
    void ApplyEnemyStrike(int32 Enemy, int32 Target, bool bSpell);
    void ApplyEnemyCast(int32 Enemy);
    void FinishEnemyTurn();
    bool IsSurgeRound(int32 Enemy) const;
    bool IsRecoveryRound(int32 Enemy) const;
    bool IsEnemyGuardRound(int32 Enemy) const;
    bool IsEnemyCastRound(int32 Enemy) const;
    int32 GetStrikePower(int32 Warrior, int32 Enemy) const;
    void CloseResult();
    void RestoreView();
    int32 FindMendTarget() const;
    int32 FindEnemyFocus(bool bIncludeAirborne = false) const;
    bool CanEnemyTarget(int32 Warrior) const;
    int32 FindLivingEnemy(int32 From, int32 Direction) const;
    bool CanMend() const;
    bool CanUseTechnique(int32 Warrior) const;
    int32 GetCommandCount() const;
    EABPartyBattleCommand GetCommandAt(int32 Index) const;
    FText GetCommandLabel(EABPartyBattleCommand Command) const;
    bool IsCommandAvailable(EABPartyBattleCommand Command) const;
    FText DescribeIntent(int32 Enemy) const;
    FText DescribeCommand() const;
    void DrawStagedBattle(UCanvas& Canvas) const;

    TWeakObjectPtr<AABPartyBattleEncounter> ActiveEncounter;
    TWeakObjectPtr<AActor> PreviousView;
    TWeakObjectPtr<APawn> FieldPawn;
    EABPartyBattlePhase Phase = EABPartyBattlePhase::Closed;
    EABPartyBattleOutcome LastOutcome = EABPartyBattleOutcome::None;
    EABPartyBattleCommand SelectedCommand = EABPartyBattleCommand::Strike;
    TArray<FEnemyState> Enemies;
    FText BattleMessage;
    int32 MemberHealth[RosterSize] = {};
    int32 MemberMaxHealth[RosterSize] = {};
    int32 MemberPower[RosterSize] = {};
    FABGearStats MemberGear[RosterSize] = {};
    bool Guarding[RosterSize] = {};
    bool TechniqueUsed[RosterSize] = {};
    int32 ActingMember = INDEX_NONE;
    int32 TargetEnemy = INDEX_NONE;
    int32 JumpTarget = INDEX_NONE;
    int32 NextEnemy = 0;
    int32 NextEnemyTarget = 0;
    int32 Round = 0;
    int32 Salves = 0;
    bool bUsingBattleView = false;
    bool bPreviousFieldHidden = false;
};
