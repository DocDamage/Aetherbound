#pragma once

#include "CoreMinimal.h"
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
    ExecutingAttack
};

UENUM(BlueprintType)
enum class EABPartyBattleCommand : uint8
{
    Strike,
    Guard,
    Mend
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
    int32 GetEnemyHealth() const { return EnemyHealth; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetSalves() const { return Salves; }

    UFUNCTION(BlueprintPure, Category = "Party Battle")
    int32 GetRound() const { return Round; }

    UFUNCTION(BlueprintCallable, Category = "Party Battle")
    void MoveSelection(int32 Direction);

    UFUNCTION(BlueprintCallable, Category = "Party Battle")
    void ConfirmSelection();

    void DrawBattle(UCanvas& Canvas) const;

    FABPartyBattleFinished OnBattleFinished;

protected:
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    static constexpr int32 RosterSize = 5;

    bool Open(AABPartyBattleEncounter* Encounter);
    const AABPartyBattleEncounter& EncounterProfile() const;
    void StartRound();
    void AdvanceMember();
    void ResolveEnemyTurn();
    void QueuePartyStrike(int32 Warrior);
    void ApplyPartyStrike(int32 Warrior);
    void FinishPartyStrike();
    void ContinueEnemyStrikes();
    void ApplyEnemyStrike(int32 Target);
    void FinishEnemyTurn();
    bool IsSurgeRound() const;
    bool IsRecoveryRound() const;
    int32 GetStrikePower(int32 Warrior) const;
    void CloseResult();
    void RestoreView();
    int32 FindMendTarget() const;
    int32 FindEnemyFocus() const;
    bool CanMend() const;
    FText DescribeIntent() const;
    FText DescribeCommand() const;
    void DrawStagedBattle(UCanvas& Canvas) const;

    TWeakObjectPtr<AABPartyBattleEncounter> ActiveEncounter;
    TWeakObjectPtr<AActor> PreviousView;
    TWeakObjectPtr<APawn> FieldPawn;
    EABPartyBattlePhase Phase = EABPartyBattlePhase::Closed;
    EABPartyBattleOutcome LastOutcome = EABPartyBattleOutcome::None;
    EABPartyBattleCommand SelectedCommand = EABPartyBattleCommand::Strike;
    FText EnemyName;
    FText BattleMessage;
    int32 MemberHealth[RosterSize] = {};
    int32 MemberMaxHealth[RosterSize] = {};
    int32 MemberPower[RosterSize] = {};
    int32 MemberArmor[RosterSize] = {};
    bool Guarding[RosterSize] = {};
    int32 EnemyHealth = 0;
    int32 EnemyMaxHealth = 1;
    int32 EnemyPower = 11;
    int32 ActingMember = INDEX_NONE;
    int32 EnemyFocus = INDEX_NONE;
    int32 NextEnemyTarget = 0;
    int32 Round = 0;
    int32 Salves = 0;
    bool bUsingBattleView = false;
    bool bPreviousFieldHidden = false;
};
