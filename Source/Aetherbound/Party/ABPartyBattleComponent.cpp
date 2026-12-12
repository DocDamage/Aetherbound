#include "ABPartyBattleComponent.h"

#include "ABPartyBattleEffects.h"
#include "ABBattleRewards.h"

#include "ABPartyBattleEncounter.h"
#include "ABGearAppearance.h"
#include "ABPartyGear.h"
#include "../Audio/ABAudioSubsystem.h"
#include "../Core/ABPlayerController.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

#define LOCTEXT_NAMESPACE "ABPartyBattle"

namespace ABPartyBattle
{
enum class ETechnique : uint8 { PiercingThrust, ShieldWall, HammerBreak, SweepingBlade, Rally };

struct FWarrior
{
    FName Id;
    FText Name;
    int32 MaxHealth;
    int32 Power;
    ETechnique Technique;
    FText TechniqueName;
    FText TechniqueHelp;
};

const TArray<FWarrior>& Warriors()
{
    static const TArray<FWarrior> Party = {
        { TEXT("DragonMaster"), LOCTEXT("DragonMaster", "Ren Vael"), 28, 8, ETechnique::PiercingThrust,
            LOCTEXT("PiercingThrust", "Piercing Thrust"), LOCTEXT("ThrustHelp", "Strike one foe for double damage.") },
        { TEXT("ArmedTurtle"), LOCTEXT("ArmedTurtle", "Brask"), 34, 6, ETechnique::ShieldWall,
            LOCTEXT("ShieldWall", "Shield Wall"), LOCTEXT("ShieldWallHelp", "Guard all conscious warriors for this round.") },
        { TEXT("GalanMonster"), LOCTEXT("GalanMonster", "Vesk"), 32, 9, ETechnique::HammerBreak,
            LOCTEXT("HammerBreak", "Hammer Break"), LOCTEXT("HammerHelp", "Strike one foe and interrupt its next move.") },
        { TEXT("Panda"), LOCTEXT("Panda", "Tamsin"), 26, 7, ETechnique::SweepingBlade,
            LOCTEXT("SweepingBlade", "Sweeping Blade"), LOCTEXT("SweepHelp", "Strike one foe harder and graze every other foe.") },
        { TEXT("GodBeing"), LOCTEXT("GodBeing", "Aurel"), 24, 6, ETechnique::Rally,
            LOCTEXT("Rally", "Rally"), LOCTEXT("RallyHelp", "Restore 7 HP to the party and revive one fallen warrior.") },
    };
    return Party;
}

const TArray<FText>& CommandNames()
{
    static const TArray<FText> Names = {
        LOCTEXT("Strike", "Strike"), LOCTEXT("Guard", "Guard"), LOCTEXT("Mend", "Mend")
    };
    return Names;
}

constexpr int32 SalveHeal = 10;
constexpr int32 StartingSalves = 3;
constexpr int32 RallyHeal = 7;
constexpr int32 DragonMaster = 0;

bool IsSupportTechnique(int32 Warrior)
{
    const ETechnique Technique = Warriors()[Warrior].Technique;
    return Technique == ETechnique::ShieldWall || Technique == ETechnique::Rally;
}

}

FText UABPartyBattleComponent::DescribeMemberTechnique(FName Member)
{
    const auto* Warrior = ABPartyBattle::Warriors().FindByPredicate(
        [Member](const ABPartyBattle::FWarrior& Entry) { return Entry.Id == Member; });
    return Warrior ? FText::Format(LOCTEXT("TechniqueSummary", "{0}\n{1}\nOnce per battle."),
        Warrior->TechniqueName, Warrior->TechniqueHelp) : FText::GetEmpty();
}

FText UABPartyBattleComponent::DescribeMemberStats(FName Member, const FABGearStats& Gear)
{
    const auto* Warrior = ABPartyBattle::Warriors().FindByPredicate(
        [Member](const ABPartyBattle::FWarrior& Entry) { return Entry.Id == Member; });
    return Warrior ? FText::Format(LOCTEXT("MemberStats", "Max HP {0}   Power {1}   Armor {2}"),
        Warrior->MaxHealth + Gear.Health, Warrior->Power + Gear.Power, Gear.Armor) : FText::GetEmpty();
}

bool UABPartyBattleComponent::StartBattle()
{
    return Open(nullptr);
}

bool UABPartyBattleComponent::StartEncounter(AABPartyBattleEncounter* Encounter)
{
    return IsValid(Encounter) && !Encounter->IsCleared() && Open(Encounter);
}

bool UABPartyBattleComponent::Open(AABPartyBattleEncounter* Encounter)
{
    if (IsBattleOpen())
    {
        return false;
    }

    ActiveEncounter = Encounter;
    bAnalyzingTarget = false;
    LastOutcome = EABPartyBattleOutcome::None;
    const AABPartyBattleEncounter& Profile = EncounterProfile();
    Enemies.Reset(Profile.GetEnemyCount());
    for (int32 Slot = 0; Slot < Profile.GetEnemyCount(); ++Slot)
    {
        const FABPartyEnemy Source = Profile.GetEnemyProfile(Slot);
        FEnemyState& Enemy = Enemies.AddDefaulted_GetRef();
        Enemy.Name = Source.Name;
        if (Enemy.Name.IsEmpty())
        {
            Enemy.Name = Slot == 0 ? GetDefault<AABPartyBattleEncounter>()->EnemyName :
                FText::Format(LOCTEXT("FallbackEnemyName", "Foe {0}"), Slot + 1);
        }
        Enemy.FocusedAttackName = Source.FocusedAttackName.IsEmpty() ? LOCTEXT("FallbackFocused", "Strike") : Source.FocusedAttackName;
        Enemy.PartyAttackName = Source.PartyAttackName.IsEmpty() ? LOCTEXT("FallbackSweep", "Sweep") : Source.PartyAttackName;
        Enemy.MaxHealth = FMath::Clamp(Source.Health, 1, 999);
        Enemy.Health = Enemy.MaxHealth;
        Enemy.Power = FMath::Clamp(Source.Power, 1, 999);
        if (const FABGearItem* Gear = ABPartyGear::Find(Source.RangedAttack.Gear);
            Source.RangedAttack.Projectile && Gear && Gear->bEnemyOnly)
        {
            Enemy.RangedGear = Gear->Stats;
        }
        Enemy.bCanGuard = Source.Guard != nullptr;
        Enemy.bCanCast = Source.Cast != nullptr;
    }
    TargetEnemy = INDEX_NONE;
    JumpTarget = INDEX_NONE;
    Salves = ABPartyBattle::StartingSalves;
    Round = 1;

    const auto& Party = ABPartyBattle::Warriors();
    const AABPlayerController* Player = Cast<AABPlayerController>(GetOwner());
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        FABGearStats& Gear = MemberGear[Index];
        Gear = Player ? Player->GetBattleGear(Party[Index].Id) : FABGearStats{};
        MemberMaxHealth[Index] = Party[Index].MaxHealth + Gear.Health;
        MemberHealth[Index] = MemberMaxHealth[Index];
        MemberPower[Index] = Party[Index].Power + Gear.Power;
        Guarding[Index] = false;
        TechniqueUsed[Index] = false;
    }

    if (Encounter && Encounter->bUseBattleCamera)
    {
        if (APlayerController* Controller = Cast<APlayerController>(GetOwner()))
        {
            PreviousView = Controller->GetViewTarget();
            Controller->SetViewTarget(Encounter);
            bUsingBattleView = true;
            if (Encounter->HasPartyStage())
            {
                if (APawn* Pawn = Controller->GetPawn())
                {
                    FieldPawn = Pawn;
                    bPreviousFieldHidden = Pawn->IsHidden();
                    Pawn->SetActorHiddenInGame(true);
                }
            }
        }
    }
    if (Encounter)
    {
        TArray<int32> Slots;
        if (Player)
        {
            const TArray<FName> Order = Player->GetBattlePositionOrder();
            for (const auto& Warrior : Party)
            {
                Slots.Add(Order.IndexOfByKey(Warrior.Id));
            }
        }
        Encounter->SetBattlePositionSlots(Slots);
        Encounter->SetBattlePresentation(true);
        for (int32 Index = 0; Index < RosterSize; ++Index)
        {
            const FName Warrior = Party[Index].Id;
            Encounter->SetWarriorGear(Index, Warrior, Player ? Player->GetGearLoadout(Warrior) : FABGearLoadout{});
        }
    }

    const bool bAmbush = Encounter && Encounter->bRandomEncounter;
    if (Enemies.Num() > 1)
    {
        BattleMessage = bAmbush ? LOCTEXT("FormationAmbush", "A group of foes ambushes the party.") :
            LOCTEXT("FormationOpen", "A group of foes bars the path.");
    }
    else
    {
        BattleMessage = bAmbush ? FText::Format(LOCTEXT("AmbushOpen", "{0} ambushes the party."), Enemies[0].Name) :
            FText::Format(LOCTEXT("BattleOpen", "{0} bars the path."), Enemies[0].Name);
    }
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(GetOwner()))
    {
        Audio->StartBattleMusic(Encounter ? Encounter->EncounterId : NAME_None, bAmbush);
    }
    StartRound();
    return true;
}

const AABPartyBattleEncounter& UABPartyBattleComponent::EncounterProfile() const
{
    const AABPartyBattleEncounter* Encounter = ActiveEncounter.Get();
    return Encounter ? *Encounter : *GetDefault<AABPartyBattleEncounter>();
}

int32 UABPartyBattleComponent::GetMemberHealth(int32 Index) const
{
    return Index >= 0 && Index < RosterSize ? MemberHealth[Index] : 0;
}

int32 UABPartyBattleComponent::GetMemberMaxHealth(int32 Index) const
{
    return Index >= 0 && Index < RosterSize ? MemberMaxHealth[Index] : 0;
}

int32 UABPartyBattleComponent::GetVisiblePartyCount() const
{
    const AABPartyBattleEncounter* Encounter = ActiveEncounter.Get();
    return Encounter ? Encounter->GetVisiblePartyCount() : 0;
}

int32 UABPartyBattleComponent::GetEnemyHealthAt(int32 Index) const
{
    return Enemies.IsValidIndex(Index) ? Enemies[Index].Health : 0;
}

bool UABPartyBattleComponent::HasTechniqueCharge(int32 Warrior) const
{
    return EncounterProfile().bEnableTechniques && Warrior >= 0 && Warrior < RosterSize && !TechniqueUsed[Warrior];
}

bool UABPartyBattleComponent::IsMemberAirborne(int32 Index) const
{
    return Index == ABPartyBattle::DragonMaster && JumpTarget != INDEX_NONE;
}

void UABPartyBattleComponent::StartRound()
{
    Phase = EABPartyBattlePhase::PartyTurn;
    const int32 Focus = FindEnemyFocus(true);
    for (int32 Index = 0; Index < Enemies.Num(); ++Index)
    {
        const bool bUsesSurge = Index == 0 && EncounterProfile().bUseSurgeCycle;
        const bool bFocused = bUsesSurge ? Round % 3 == 1 : Round % 2 != 0;
        Enemies[Index].Focus = bFocused ? Focus : INDEX_NONE;
        Enemies[Index].bStaggered = false;
    }
    ActingMember = INDEX_NONE;
    AdvanceMember();
}

void UABPartyBattleComponent::AdvanceMember()
{
    TargetEnemy = INDEX_NONE;
    for (++ActingMember; ActingMember < RosterSize; ++ActingMember)
    {
        if (MemberHealth[ActingMember] > 0)
        {
            SelectedCommand = EABPartyBattleCommand::Strike;
            if (IsMemberAirborne(ActingMember))
            {
                const int32 Target = Enemies[JumpTarget].Health > 0 ? JumpTarget : FindLivingEnemy(JumpTarget, 1);
                JumpTarget = INDEX_NONE;
                QueuePartyStrike(ActingMember, Target, EABPartyBattleCommand::Jump);
            }
            return;
        }
    }
    ActingMember = INDEX_NONE;
    Phase = EABPartyBattlePhase::EnemyTurn;
}

void UABPartyBattleComponent::MoveSelection(int32 Direction)
{
    if (Direction == 0)
    {
        return;
    }
    if (Phase == EABPartyBattlePhase::ChoosingTarget)
    {
        TargetEnemy = FindLivingEnemy(TargetEnemy, FMath::Sign(Direction));
        return;
    }
    if (Phase != EABPartyBattlePhase::PartyTurn)
    {
        return;
    }
    const int32 Count = GetCommandCount();
    for (int32 Index = 0; Index < Count; ++Index)
    {
        if (GetCommandAt(Index) == SelectedCommand)
        {
            SelectedCommand = GetCommandAt((Index + FMath::Sign(Direction) + Count) % Count);
            return;
        }
    }
}

void UABPartyBattleComponent::ConfirmSelection()
{
    switch (Phase)
    {
        case EABPartyBattlePhase::Closed:
        case EABPartyBattlePhase::ExecutingAttack:
            return;
        case EABPartyBattlePhase::Result:
            CloseResult();
            return;
        case EABPartyBattlePhase::EnemyTurn:
            ResolveEnemyTurn();
            return;
        case EABPartyBattlePhase::ChoosingTarget:
            CommitOffensiveTarget();
            return;
        case EABPartyBattlePhase::PartyTurn:
            break;
    }

    const auto& Party = ABPartyBattle::Warriors();
    const ABPartyBattle::FWarrior& Warrior = Party[ActingMember];
    switch (SelectedCommand)
    {
        case EABPartyBattleCommand::Strike:
        case EABPartyBattleCommand::Jump:
            SelectOffensiveTarget();
            return;
        case EABPartyBattleCommand::Guard:
            Guarding[ActingMember] = true;
            if (AABPartyBattleEncounter* Encounter = ActiveEncounter.Get())
            {
                Encounter->SetWarriorGuarding(ActingMember, true);
            }
            BattleMessage = FText::Format(LOCTEXT("GuardMessage", "{0} braces for the next attack."), Warrior.Name);
            break;
        case EABPartyBattleCommand::Mend:
        {
            const int32 Target = FindMendTarget();
            if (Target == INDEX_NONE || Salves == 0)
            {
                return;
            }
            const int32 Restored = FMath::Min(ABPartyBattle::SalveHeal + MemberGear[ActingMember].Healing + MemberGear[Target].HealingReceived,
                MemberMaxHealth[Target] - MemberHealth[Target]);
            MemberHealth[Target] += Restored;
            --Salves;
            if (AABPartyBattleEncounter* Encounter = ActiveEncounter.Get())
            {
                Encounter->ShowSpellCircle(Target, FLinearColor(0.19f, 1.45f, 0.55f), 0.83f);
            }
            if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(GetOwner()))
            {
                Audio->PlayEffect(TEXT("Item"), TEXT("consuming_potion"), {}, 0.53f);
            }
            BattleMessage = FText::Format(LOCTEXT("MendMessage", "{0} mends {1} for {2} HP."), Warrior.Name, Party[Target].Name, Restored);
            break;
        }
        case EABPartyBattleCommand::Technique:
            if (!CanUseTechnique(ActingMember))
            {
                return;
            }
            if (!ABPartyBattle::IsSupportTechnique(ActingMember))
            {
                SelectOffensiveTarget();
                return;
            }
            UseSupportTechnique(ActingMember);
            break;
    }
    AdvanceMember();
}

void UABPartyBattleComponent::CancelTargetSelection()
{
    if (Phase == EABPartyBattlePhase::ChoosingTarget)
    {
        TargetEnemy = INDEX_NONE;
        bAnalyzingTarget = false;
        Phase = EABPartyBattlePhase::PartyTurn;
    }
}

bool UABPartyBattleComponent::CanSeeEnemyHealth(int32 Index) const
{
    if (!Enemies.IsValidIndex(Index))
    {
        return false;
    }
    const AABPartyBattleEncounter& Profile = EncounterProfile();
    return Enemies[Index].bAnalyzed ||
        (Index == 0 && !Profile.bRandomEncounter && Profile.bUseSurgeCycle);
}

void UABPartyBattleComponent::BeginAnalyze()
{
    if (Phase == EABPartyBattlePhase::PartyTurn)
    {
        TargetEnemy = FindLivingEnemy(INDEX_NONE, 1);
        if (TargetEnemy != INDEX_NONE)
        {
            bAnalyzingTarget = true;
            Phase = EABPartyBattlePhase::ChoosingTarget;
        }
    }
}

FText UABPartyBattleComponent::DescribeUpcomingTurns() const
{
    if (Phase == EABPartyBattlePhase::EnemyTurn)
    {
        return LOCTEXT("ForecastEnemyTurn", "Enemy turn");
    }
    if (Phase != EABPartyBattlePhase::PartyTurn && Phase != EABPartyBattlePhase::ChoosingTarget)
    {
        return FText::GetEmpty();
    }
    const auto& Party = ABPartyBattle::Warriors();
    TArray<FText> Names;
    for (int32 Index = ActingMember; Index >= 0 && Index < RosterSize && Names.Num() < 3; ++Index)
    {
        if (MemberHealth[Index] > 0)
        {
            Names.Add(Party[Index].Name);
        }
    }
    if (Names.Num() < 3)
    {
        Names.Add(LOCTEXT("ForecastEnemies", "Enemies"));
    }
    return FText::Format(LOCTEXT("Forecast", "Turn order: {0}"),
        FText::Join(LOCTEXT("ForecastSeparator", "  >  "), Names));
}

int32 UABPartyBattleComponent::FindLivingEnemy(int32 From, int32 Direction) const
{
    const int32 Count = Enemies.Num();
    for (int32 Offset = 1; Offset <= Count; ++Offset)
    {
        const int32 Index = (From + Offset * Direction + 2 * Count) % Count;
        if (Enemies[Index].Health > 0)
        {
            return Index;
        }
    }
    return INDEX_NONE;
}

void UABPartyBattleComponent::SelectOffensiveTarget()
{
    TargetEnemy = FindLivingEnemy(INDEX_NONE, 1);
    if (TargetEnemy == INDEX_NONE)
    {
        return;
    }
    if (FindLivingEnemy(TargetEnemy, 1) != TargetEnemy)
    {
        Phase = EABPartyBattlePhase::ChoosingTarget;
        return;
    }
    CommitOffensiveTarget();
}

void UABPartyBattleComponent::CommitOffensiveTarget()
{
    if (bAnalyzingTarget)
    {
        bAnalyzingTarget = false;
        Phase = EABPartyBattlePhase::PartyTurn;
        if (!Enemies.IsValidIndex(TargetEnemy) || Enemies[TargetEnemy].Health <= 0)
        {
            TargetEnemy = INDEX_NONE;
            return;
        }
        FEnemyState& Enemy = Enemies[TargetEnemy];
        if (CanSeeEnemyHealth(TargetEnemy))
        {
            BattleMessage = FText::Format(LOCTEXT("AlreadyAnalyzed", "{0}'s HP is already visible."), Enemy.Name);
            TargetEnemy = INDEX_NONE;
            return;
        }
        Enemy.bAnalyzed = true;
        BattleMessage = FText::Format(LOCTEXT("Analyzed", "{0}'s HP is now visible."), Enemy.Name);
        AdvanceMember();
        return;
    }
    if (SelectedCommand == EABPartyBattleCommand::Jump)
    {
        LaunchJump(TargetEnemy);
        return;
    }
    QueuePartyStrike(ActingMember, TargetEnemy, SelectedCommand);
}

void UABPartyBattleComponent::LaunchJump(int32 Target)
{
    JumpTarget = Target;
    TargetEnemy = INDEX_NONE;
    BattleMessage = FText::Format(LOCTEXT("JumpLaunch", "{0} leaps out of reach."), ABPartyBattle::Warriors()[ActingMember].Name);
    if (AABPartyBattleEncounter* Encounter = ActiveEncounter.Get(); Encounter &&
        Encounter->BeginJump(ActingMember, FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::FinishPartyStrike)))
    {
        Phase = EABPartyBattlePhase::ExecutingAttack;
        return;
    }
    FinishPartyStrike();
}

void UABPartyBattleComponent::QueuePartyStrike(int32 Warrior, int32 Target, EABPartyBattleCommand Command)
{
    const auto& Member = ABPartyBattle::Warriors()[Warrior];
    const bool bLanding = Command == EABPartyBattleCommand::Jump;
    Phase = EABPartyBattlePhase::ExecutingAttack;
    if (Command == EABPartyBattleCommand::Technique)
    {
        TechniqueUsed[Warrior] = true;
    }
    BattleMessage = bLanding ?
        FText::Format(LOCTEXT("JumpDescent", "{0} descends toward {1}."), Member.Name, Enemies[Target].Name) :
        FText::Format(LOCTEXT("ApproachEnemy", "{0} rushes toward {1}."), Member.Name, Enemies[Target].Name);
    if (AABPartyBattleEncounter* Encounter = ActiveEncounter.Get(); Encounter && Encounter->HasPartyStage())
    {
        const AABPlayerController* Player = Cast<AABPlayerController>(GetOwner());
        const FABWeaponVisual Weapon = ABGearAppearance::Primary(Member.Id,
            Player ? Player->GetEquippedGear(Member.Id, true) : NAME_None);
        if (Encounter->BeginContactAttack(Warrior, AABPartyBattleEncounter::EnemyCombatantId(Target),
                Weapon.Mesh, Weapon.Length,
                FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::ApplyPartyStrike, Warrior, Target, Command),
                FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::FinishPartyStrike),
                bLanding, Weapon.Grip == EABGearGrip::TwoHanded,
                FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::ShowStrikeMiss, Member.Name, Enemies[Target].Name)))
        {
            return;
        }
    }
    ApplyPartyStrike(Warrior, Target, Command);
    FinishPartyStrike();
}

void UABPartyBattleComponent::ShowStrikeMiss(FText Attacker, FText Target)
{
    BattleMessage = FText::Format(LOCTEXT("StrikeMisses", "{0} misses {1}."), Attacker, Target);
}

int32 UABPartyBattleComponent::DamageEnemy(int32 Warrior, int32 Target, int32 Power)
{
    FEnemyState& Enemy = Enemies[Target];
    const FABGearStats& Gear = MemberGear[Warrior];
    const int32 Hit = Power + ((Enemy.bStaggered || IsRecoveryRound(Target)) ? Gear.FollowUpDamage : 0);
    const int32 Damage = FMath::Min(Enemy.Health, Enemy.bGuarding ? Gear.AgainstEnemyGuard(Hit) : Hit);
    Enemy.Health -= Damage;
    return Damage;
}

void UABPartyBattleComponent::ApplyPartyStrike(int32 Warrior, int32 Target, EABPartyBattleCommand Command)
{
    const auto& Member = ABPartyBattle::Warriors()[Warrior];
    const int32 Power = GetStrikePower(Warrior, Target);
    const int32 TechniquePower = MemberGear[Warrior].TechniquePower;
    AABPartyBattleEncounter* Encounter = ActiveEncounter.Get();
    const int32 Defender = AABPartyBattleEncounter::EnemyCombatantId(Target);
    if (Encounter && Enemies[Target].bGuarding)
    {
        Encounter->ShowGuardEffect(Defender);
    }
    if (Command == EABPartyBattleCommand::Jump)
    {
        if (Encounter)
        {
            Encounter->ShowTechniqueEffect(EABBattleEffect::JumpImpact, Warrior, Defender);
        }
        const int32 Damage = DamageEnemy(Warrior, Target, Power * 2 + Power / 2 + TechniquePower + MemberGear[Warrior].JumpPower);
        BattleMessage = FText::Format(LOCTEXT("JumpImpact", "DragonMaster lands on {0} for {1} damage."),
            Enemies[Target].Name, Damage);
        return;
    }
    if (Command == EABPartyBattleCommand::Strike)
    {
        const int32 Damage = DamageEnemy(Warrior, Target, Power);
        BattleMessage = FText::Format(LOCTEXT("StrikeMessage", "{0} strikes {1} for {2} damage."),
            Member.Name, Enemies[Target].Name, Damage);
        return;
    }

    using ABPartyBattle::ETechnique;
    if (Member.Technique == ETechnique::PiercingThrust)
    {
        const int32 Damage = DamageEnemy(Warrior, Target, Power * 2 + TechniquePower);
        BattleMessage = FText::Format(LOCTEXT("PiercingResult", "Piercing Thrust deals {0} damage to {1}."), Damage, Enemies[Target].Name);
    }
    else if (Member.Technique == ETechnique::HammerBreak)
    {
        if (Encounter)
        {
            Encounter->ShowTechniqueEffect(EABBattleEffect::HammerImpact, Warrior, Defender);
        }
        const int32 Damage = DamageEnemy(Warrior, Target, Power + TechniquePower);
        Enemies[Target].bStaggered = Enemies[Target].Health > 0 && !IsRecoveryRound(Target);
        BattleMessage = Enemies[Target].bStaggered ?
            FText::Format(LOCTEXT("HammerInterrupted", "Hammer Break deals {0} damage and interrupts {1}."), Damage, Enemies[Target].Name) :
            FText::Format(LOCTEXT("HammerDamage", "Hammer Break deals {0} damage to {1}."), Damage, Enemies[Target].Name);
    }
    else if (Member.Technique == ETechnique::SweepingBlade)
    {
        if (Encounter)
        {
            Encounter->ShowTechniqueEffect(EABBattleEffect::SwordSweep, Warrior, Defender);
        }
        const int32 Damage = DamageEnemy(Warrior, Target, Power + Power / 2 + TechniquePower);
        int32 Splash = 0;
        for (int32 Index = 0; Index < Enemies.Num(); ++Index)
        {
            if (Index != Target)
            {
                Splash += DamageEnemy(Warrior, Index, FMath::Max(1, GetStrikePower(Warrior, Index) / 2));
            }
        }
        BattleMessage = Splash > 0 ?
            FText::Format(LOCTEXT("SplashResult", "Sweeping Blade deals {0} damage to {1} and {2} to other foes."),
                Damage, Enemies[Target].Name, Splash) :
            FText::Format(LOCTEXT("BladeResult", "Sweeping Blade deals {0} damage to {1}."), Damage, Enemies[Target].Name);
    }
}

void UABPartyBattleComponent::UseSupportTechnique(int32 Warrior)
{
    TechniqueUsed[Warrior] = true;
    if (ABPartyBattle::Warriors()[Warrior].Technique == ABPartyBattle::ETechnique::ShieldWall)
    {
        AABPartyBattleEncounter* Encounter = ActiveEncounter.Get();
        for (int32 Index = 0; Index < RosterSize; ++Index)
        {
            Guarding[Index] = MemberHealth[Index] > 0;
            if (Encounter && Guarding[Index])
            {
                Encounter->SetWarriorGuarding(Index, true);
            }
        }
        if (Encounter)
        {
            Encounter->ShowSpellCircle(Warrior, FLinearColor(0.23f, 0.79f, 1.67f), 1.02f);
            Encounter->ShowGuardEffect(Warrior, false);
            if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(GetOwner()))
            {
                Audio->PlayEffect(TEXT("Effect"), TEXT("energy_shield_generate"),
                    Encounter->GetCombatantPosition(Warrior), 0.49f);
            }
        }
        BattleMessage = LOCTEXT("ShieldWallResult", "Armed Turtle shields the party this round.");
        return;
    }

    int32 Revived = INDEX_NONE;
    int32 Restored = 0;
    AABPartyBattleEncounter* Encounter = ActiveEncounter.Get();
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        if (MemberHealth[Index] == 0)
        {
            if (Revived != INDEX_NONE)
            {
                continue;
            }
            Revived = Index;
        }
        const int32 Heal = FMath::Min(MemberMaxHealth[Index] - MemberHealth[Index],
            ABPartyBattle::RallyHeal + MemberGear[Warrior].Healing + MemberGear[Index].HealingReceived);
        MemberHealth[Index] += Heal;
        Restored += Heal;
        if (Encounter && Heal > 0)
        {
            Encounter->ShowSpellCircle(Index, FLinearColor(1.5f, 0.93f, 0.27f), 1.12f);
        }
    }
    BattleMessage = Revived == INDEX_NONE ?
        FText::Format(LOCTEXT("RallyResult", "Rally restores {0} HP across the party."), Restored) :
        FText::Format(LOCTEXT("RallyRevived", "Rally restores {0} HP across the party and revives {1}."),
            Restored, ABPartyBattle::Warriors()[Revived].Name);
}

void UABPartyBattleComponent::FinishPartyStrike()
{
    if (AABPartyBattleEncounter* Encounter = ActiveEncounter.Get())
    {
        for (int32 Index = 0; Index < Enemies.Num(); ++Index)
        {
            if (Enemies[Index].Health == 0)
            {
                Encounter->SetEnemyDefeated(Index);
            }
        }
    }
    if (FindLivingEnemy(INDEX_NONE, 1) == INDEX_NONE)
    {
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(GetOwner()))
        {
            const AABPartyBattleEncounter* Encounter = ActiveEncounter.Get();
            const bool bChapterBoss = Encounter && Encounter->bUseSurgeCycle && !Encounter->bRandomEncounter;
            Audio->PlayEffect(bChapterBoss ? TEXT("Effect") : TEXT("UI"),
                bChapterBoss ? TEXT("_boss_defeated_") : TEXT("confirm_long"), {}, 0.55f);
            if (bChapterBoss)
            {
                Audio->PlayBattleVictory(Encounter->EncounterId);
            }
        }
        LastOutcome = EABPartyBattleOutcome::Victory;
        Phase = EABPartyBattlePhase::Result;
        ActingMember = INDEX_NONE;
        TargetEnemy = INDEX_NONE;
        return;
    }
    Phase = EABPartyBattlePhase::PartyTurn;
    AdvanceMember();
}

int32 UABPartyBattleComponent::FindEnemyFocus(bool bIncludeAirborne) const
{
    int32 Target = INDEX_NONE;
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        if (MemberHealth[Index] > 0 && (bIncludeAirborne || !IsMemberAirborne(Index)) &&
            (Target == INDEX_NONE || MemberHealth[Index] < MemberHealth[Target]))
        {
            Target = Index;
        }
    }
    return Target;
}

bool UABPartyBattleComponent::CanEnemyTarget(int32 Warrior) const
{
    return MemberHealth[Warrior] > 0 && !IsMemberAirborne(Warrior);
}

int32 UABPartyBattleComponent::FindMendTarget() const
{
    int32 Target = INDEX_NONE;
    int32 MostMissing = 0;
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        const int32 Missing = MemberMaxHealth[Index] - MemberHealth[Index];
        if (MemberHealth[Index] > 0 && Missing > MostMissing)
        {
            Target = Index;
            MostMissing = Missing;
        }
    }
    return Target;
}

bool UABPartyBattleComponent::CanMend() const
{
    return Salves > 0 && FindMendTarget() != INDEX_NONE;
}

void UABPartyBattleComponent::ResolveEnemyTurn()
{
    NextEnemy = 0;
    NextEnemyTarget = 0;
    Phase = EABPartyBattlePhase::ExecutingAttack;
    ContinueEnemyStrikes();
}

void UABPartyBattleComponent::ContinueEnemyStrikes()
{
    while (Enemies.IsValidIndex(NextEnemy) && FindEnemyFocus() != INDEX_NONE)
    {
        FEnemyState& Enemy = Enemies[NextEnemy];
        AABPartyBattleEncounter* Encounter = ActiveEncounter.Get();
        if (Enemy.bGuarding && NextEnemyTarget == 0)
        {
            Enemy.bGuarding = false;
            if (Encounter && Enemy.Health > 0)
            {
                Encounter->SetEnemyGuarding(NextEnemy, false);
            }
        }
        if (Enemy.Health == 0 || NextEnemyTarget == RosterSize || Enemy.bStaggered || IsRecoveryRound(NextEnemy))
        {
            if (Enemy.Health > 0 && (Enemy.bStaggered || IsRecoveryRound(NextEnemy)))
            {
                BattleMessage = Enemy.bStaggered ?
                    FText::Format(LOCTEXT("StaggeredSkip", "{0} loses its turn."), Enemy.Name) :
                    FText::Format(LOCTEXT("SurgeRecovery", "{0} regains its footing."), Enemy.Name);
            }
            ++NextEnemy;
            NextEnemyTarget = 0;
            continue;
        }
        if (NextEnemyTarget == 0 && IsEnemyGuardRound(NextEnemy))
        {
            Enemy.bGuarding = true;
            if (Encounter)
            {
                Encounter->SetEnemyGuarding(NextEnemy, true);
            }
            BattleMessage = FText::Format(LOCTEXT("EnemyBraces", "{0} braces against your next attacks."), Enemy.Name);
            ++NextEnemy;
            continue;
        }
        if (NextEnemyTarget == 0 && IsEnemyCastRound(NextEnemy))
        {
            NextEnemyTarget = RosterSize;
            Enemy.Focus = INDEX_NONE;
            BattleMessage = FText::Format(LOCTEXT("EnemyStartsCast", "{0} prepares {1}."), Enemy.Name, Enemy.PartyAttackName);
            if (Encounter && Encounter->BeginEnemyCast(NextEnemy, FindEnemyFocus(),
                FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::ApplyEnemyCast, NextEnemy),
                FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::ContinueEnemyStrikes)))
            {
                return;
            }
            ApplyEnemyCast(NextEnemy);
            continue;
        }
        if (NextEnemyTarget == 0 && Enemy.Focus != INDEX_NONE && !CanEnemyTarget(Enemy.Focus))
        {
            Enemy.Focus = FindEnemyFocus();
        }
        const int32 Target = NextEnemyTarget++;
        if (!CanEnemyTarget(Target) || (Enemy.Focus != INDEX_NONE && Enemy.Focus != Target))
        {
            continue;
        }
        if (Enemy.Focus != INDEX_NONE)
        {
            NextEnemyTarget = RosterSize;
        }
        if (Encounter)
        {
            const FABPartyEnemy Profile = Encounter->GetEnemyProfile(NextEnemy);
            const bool bRanged = Profile.RangedAttack.Projectile != nullptr;
            BattleMessage = FText::Format(bRanged ? LOCTEXT("AimAtWarrior", "{0} takes aim at {1}.") :
                LOCTEXT("ApproachWarrior", "{0} closes in on {1}."), Enemy.Name, ABPartyBattle::Warriors()[Target].Name);
            FSimpleDelegate Impact = FSimpleDelegate::CreateUObject(
                this, &UABPartyBattleComponent::ApplyEnemyStrike, NextEnemy, Target, false);
            FSimpleDelegate Continue = FSimpleDelegate::CreateUObject(
                this, &UABPartyBattleComponent::ContinueEnemyStrikes);
            const bool bStarted = bRanged ?
                Encounter->BeginEnemyShot(NextEnemy, Target, Profile.RangedAttack, MoveTemp(Impact), MoveTemp(Continue)) :
                Encounter->BeginContactAttack(AABPartyBattleEncounter::EnemyCombatantId(NextEnemy), Target,
                    Profile.Weapon, Profile.WeaponReach, MoveTemp(Impact), MoveTemp(Continue), false, false,
                    FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::ShowStrikeMiss,
                        Enemy.Name, ABPartyBattle::Warriors()[Target].Name));
            if (bStarted)
            {
                return;
            }
        }
        ApplyEnemyStrike(NextEnemy, Target, false);
    }
    FinishEnemyTurn();
}

void UABPartyBattleComponent::ApplyEnemyCast(int32 Enemy)
{
    AABPartyBattleEncounter* Encounter = ActiveEncounter.Get();
    bool bPlaySound = true;
    for (int32 Target = 0; Target < RosterSize; ++Target)
    {
        if (CanEnemyTarget(Target))
        {
            if (Encounter)
            {
                Encounter->ShowSpellImpact(Enemy, Target, bPlaySound);
                bPlaySound = false;
            }
            ApplyEnemyStrike(Enemy, Target, true);
        }
    }
    const FEnemyState& Attacker = Enemies[Enemy];
    BattleMessage = FText::Format(LOCTEXT("EnemyCastLands", "{0} casts {1} on the party."), Attacker.Name, Attacker.PartyAttackName);
}

void UABPartyBattleComponent::ApplyEnemyStrike(int32 Enemy, int32 Target, bool bSpell)
{
    const FEnemyState& Attacker = Enemies[Enemy];
    const bool bSweep = Attacker.Focus == INDEX_NONE;
    const bool bSurge = IsSurgeRound(Enemy);
    const int32 Power = Attacker.Power + (bSpell ? 0 : Attacker.RangedGear.Power);
    const int32 AttackPower = bSurge ? Power + 6 : Power - (bSweep ? 3 : 0);
    const bool bGuarding = Guarding[Target];
    const FABGearStats& Gear = MemberGear[Target];
    if (AABPartyBattleEncounter* Encounter = ActiveEncounter.Get())
    {
        if ((bSpell && Gear.SpellArmor > 0) || (!bSpell && bSurge && Gear.SurgeArmor > 0))
        {
            Encounter->ShowGearWard(Target, bSpell);
        }
        else if (bGuarding)
        {
            Encounter->ShowGuardEffect(Target, !bSpell);
        }
    }
    const int32 Damage = Gear.AgainstIncomingHit(AttackPower, bGuarding, bSpell, bSurge,
        bSpell ? 0 : Attacker.RangedGear.GuardPiercing);
    const int32 Loss = FMath::Min(MemberHealth[Target], Damage);
    MemberHealth[Target] -= Loss;
    BattleMessage = FText::Format(LOCTEXT("EnemyContactDamage", "{0} takes {1} damage from {2}."),
        ABPartyBattle::Warriors()[Target].Name, Loss,
        bSweep ? Attacker.PartyAttackName : Attacker.FocusedAttackName);
}

void UABPartyBattleComponent::FinishEnemyTurn()
{
    AABPartyBattleEncounter* Encounter = ActiveEncounter.Get();
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        if (Encounter && Guarding[Index])
        {
            Encounter->SetWarriorGuarding(Index, false);
        }
        Guarding[Index] = false;
    }

    if (FindEnemyFocus() == INDEX_NONE && !IsMemberAirborne(ABPartyBattle::DragonMaster))
    {
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(GetOwner()))
        {
            Audio->SetMusic(EABMusic::Defeat);
        }
        LastOutcome = EABPartyBattleOutcome::Defeat;
        Phase = EABPartyBattlePhase::Result;
        return;
    }
    ++Round;
    StartRound();
}

void UABPartyBattleComponent::RestoreView()
{
    JumpTarget = INDEX_NONE;
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(GetOwner()))
    {
        Audio->SetMusic(EABMusic::Explore);
    }
    if (AABPartyBattleEncounter* Encounter = ActiveEncounter.Get())
    {
        Encounter->SetBattlePresentation(false);
    }
    if (APawn* Pawn = FieldPawn.Get())
    {
        Pawn->SetActorHiddenInGame(bPreviousFieldHidden);
    }
    FieldPawn.Reset();
    if (!bUsingBattleView)
    {
        return;
    }
    if (APlayerController* Controller = Cast<APlayerController>(GetOwner()))
    {
        if (Controller->GetViewTarget() == ActiveEncounter.Get())
        {
            if (AActor* View = PreviousView.IsValid() ? PreviousView.Get() : Controller->GetPawn())
            {
                Controller->SetViewTarget(View);
            }
        }
    }
    PreviousView.Reset();
    bUsingBattleView = false;
}

void UABPartyBattleComponent::CloseResult()
{
    RestoreView();
    AABPartyBattleEncounter* CompletedEncounter = ActiveEncounter.Get();
    ActiveEncounter.Reset();
    Phase = EABPartyBattlePhase::Closed;
    OnBattleFinished.Broadcast(LastOutcome, CompletedEncounter);
}

void UABPartyBattleComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    RestoreView();
    Super::EndPlay(EndPlayReason);
}

bool UABPartyBattleComponent::IsSurgeRound(int32 Enemy) const
{
    return Enemy == 0 && EncounterProfile().bUseSurgeCycle && Round % 3 == 2;
}

bool UABPartyBattleComponent::IsRecoveryRound(int32 Enemy) const
{
    return Enemy == 0 && EncounterProfile().bUseSurgeCycle && Round % 3 == 0;
}

int32 UABPartyBattleComponent::GetStrikePower(int32 Warrior, int32 Enemy) const
{
    const int32 Power = MemberPower[Warrior];
    return IsRecoveryRound(Enemy) ? Power + Power / 2 : Power;
}

bool UABPartyBattleComponent::IsEnemyGuardRound(int32 Enemy) const
{
    return Enemies[Enemy].bCanGuard && !IsSurgeRound(Enemy) && Round % 3 == 1;
}

bool UABPartyBattleComponent::IsEnemyCastRound(int32 Enemy) const
{
    return Enemies[Enemy].bCanCast && Round % 2 == 0 && !IsEnemyGuardRound(Enemy);
}

FText UABPartyBattleComponent::DescribeIntent(int32 Enemy) const
{
    const FEnemyState& Attacker = Enemies[Enemy];
    if (Attacker.Health == 0)
    {
        return LOCTEXT("DefeatedIntent", "Defeated");
    }
    if (Attacker.bStaggered)
    {
        return LOCTEXT("StaggeredIntent", "Staggered. Skips its next move.");
    }
    if (IsRecoveryRound(Enemy))
    {
        return LOCTEXT("RecoveryIntent", "Recovering. Strikes deal 50% more damage.");
    }
    if (IsSurgeRound(Enemy))
    {
        return FText::Format(LOCTEXT("SurgeIntent", "{0} hits everyone. Guard now."),
            Attacker.PartyAttackName);
    }
    if (IsEnemyGuardRound(Enemy))
    {
        return LOCTEXT("EnemyGuardIntent", "Will brace against attacks next round.");
    }
    if (IsEnemyCastRound(Enemy))
    {
        return FText::Format(LOCTEXT("EnemyCastIntent", "{0} is a spell that hits all grounded warriors."), Attacker.PartyAttackName);
    }
    if (Attacker.Focus != INDEX_NONE)
    {
        return FText::Format(LOCTEXT("FocusedAttackIntent", "{0} targets {1}. Guard to reduce the hit."),
            Attacker.FocusedAttackName, ABPartyBattle::Warriors()[Attacker.Focus].Name);
    }
    return FText::Format(LOCTEXT("PartyAttackIntent", "{0} hits all warriors on the ground."), Attacker.PartyAttackName);
}

bool UABPartyBattleComponent::CanUseTechnique(int32 Warrior) const
{
    if (!HasTechniqueCharge(Warrior))
    {
        return false;
    }
    if (ABPartyBattle::Warriors()[Warrior].Technique != ABPartyBattle::ETechnique::Rally)
    {
        return true;
    }
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        if (MemberHealth[Index] < MemberMaxHealth[Index])
        {
            return true;
        }
    }
    return false;
}

int32 UABPartyBattleComponent::GetCommandCount() const
{
    const bool bCanJump = ActingMember == ABPartyBattle::DragonMaster && ActiveEncounter.IsValid();
    return ABPartyBattle::CommandNames().Num() + (bCanJump ? 1 : 0) + (EncounterProfile().bEnableTechniques ? 1 : 0);
}

EABPartyBattleCommand UABPartyBattleComponent::GetCommandAt(int32 Index) const
{
    if (Index < ABPartyBattle::CommandNames().Num())
    {
        return static_cast<EABPartyBattleCommand>(Index);
    }
    return Index == GetCommandCount() - 1 && EncounterProfile().bEnableTechniques ?
        EABPartyBattleCommand::Technique : EABPartyBattleCommand::Jump;
}

FText UABPartyBattleComponent::GetCommandLabel(EABPartyBattleCommand Command) const
{
    switch (Command)
    {
        case EABPartyBattleCommand::Technique:
            return LOCTEXT("Technique", "Technique");
        case EABPartyBattleCommand::Jump:
            return LOCTEXT("Jump", "Jump");
        default:
            return ABPartyBattle::CommandNames()[static_cast<int32>(Command)];
    }
}

bool UABPartyBattleComponent::IsCommandAvailable(EABPartyBattleCommand Command) const
{
    return (Command != EABPartyBattleCommand::Mend || CanMend()) &&
        (Command != EABPartyBattleCommand::Technique || CanUseTechnique(ActingMember));
}

FText UABPartyBattleComponent::DescribeCommand() const
{
    switch (SelectedCommand)
    {
        case EABPartyBattleCommand::Strike:
        {
            const int32 Target = FindLivingEnemy(INDEX_NONE, 1);
            return FindLivingEnemy(Target, 1) == Target ?
                FText::Format(LOCTEXT("StrikeHelp", "Deal up to {0} damage to {1}."),
                    GetStrikePower(ActingMember, Target), Enemies[Target].Name) :
                FText::Format(LOCTEXT("FormationStrikeHelp", "Choose a foe. Base damage {0}."), MemberPower[ActingMember]);
        }
        case EABPartyBattleCommand::Guard:
            return LOCTEXT("GuardHelp", "Take half damage from the enemy's next move.");
        case EABPartyBattleCommand::Mend:
            if (!CanMend())
            {
                return Salves == 0 ? LOCTEXT("NoSalves", "The party has no salves left.")
                                   : LOCTEXT("NoWounds", "No conscious warrior needs a salve.");
            }
            return FText::Format(LOCTEXT("MendHelp", "Restore up to {0} HP to {1}."),
                ABPartyBattle::SalveHeal + MemberGear[ActingMember].Healing,
                ABPartyBattle::Warriors()[FindMendTarget()].Name);
        case EABPartyBattleCommand::Technique:
        {
            const auto& Warrior = ABPartyBattle::Warriors()[ActingMember];
            if (!HasTechniqueCharge(ActingMember))
            {
                return FText::Format(LOCTEXT("SpentTechnique", "{0} has been used this battle."), Warrior.TechniqueName);
            }
            if (!CanUseTechnique(ActingMember))
            {
                return LOCTEXT("RallyUnavailable", "Rally is available once a warrior needs healing.");
            }
            return FText::Format(LOCTEXT("TechniqueHelp", "{0} · {1} (once per battle)"), Warrior.TechniqueName, Warrior.TechniqueHelp);
        }
        case EABPartyBattleCommand::Jump:
            return LOCTEXT("JumpHelp", "Evade the enemy turn and land a heavy spear strike next round.");
    }
    return FText::GetEmpty();
}

namespace
{
bool UsesBattleHighContrast(const UActorComponent& Battle)
{
    const auto* Player = Cast<AABPlayerController>(Battle.GetOwner());
    return Player && Player->UsesHighContrastCampaignMenu();
}

FText SelectedBattleLabel(FText Label, bool bSelected)
{
    return bSelected ? FText::Format(LOCTEXT("SelectedBattleLabel", "> {0}"), Label) : Label;
}

FText DescribeBattleRewards(const AABPlayerController* Player, const AABPartyBattleEncounter* Encounter)
{
    const FABBattleRewards Rewards = Player ? GetBattleRewards(*Player, Encounter) : FABBattleRewards{};
    if (Rewards.bOpensWardStair)
    {
        return LOCTEXT("WardVictoryReward", "The Ward Stair will open.");
    }
    const FABGearItem* Item = ABPartyGear::Find(Rewards.Gear);
    if (Item)
    {
        return FText::Format(LOCTEXT("BattleRewardsWithGear", "Rewards: {0} gold   |   {1} XP   |   {2}"),
            Rewards.Gold, Rewards.Experience, Item->Name);
    }
    if (Rewards.Gold > 0 || Rewards.Experience > 0)
    {
        return FText::Format(LOCTEXT("BattleRewards", "Rewards: {0} gold   |   {1} XP"),
            Rewards.Gold, Rewards.Experience);
    }
    return LOCTEXT("VictoryBody", "The path is clear.");
}
}

void UABPartyBattleComponent::DrawBattle(UCanvas& Canvas) const
{
    if (!IsBattleOpen() || !GEngine || Canvas.ClipX <= 0.0f || Canvas.ClipY <= 0.0f)
    {
        return;
    }
    if (bUsingBattleView && EncounterProfile().HasPartyStage())
    {
        DrawStagedBattle(Canvas);
        return;
    }

    const bool bHighContrast = UsesBattleHighContrast(*this);
    const FLinearColor Ink = bHighContrast ? FLinearColor::White : FLinearColor(FColor::FromHex(TEXT("E9DFCA")));
    const FLinearColor Quiet = bHighContrast ? FLinearColor(0.74f, 0.74f, 0.74f) : FLinearColor(FColor::FromHex(TEXT("C7BDAA")));
    const FLinearColor Tide = bHighContrast ? FLinearColor::White : FLinearColor(FColor::FromHex(TEXT("6AC291")));
    const FLinearColor Brass = bHighContrast ? FLinearColor::White : FLinearColor(FColor::FromHex(TEXT("F4CD85")));
    const FLinearColor Panel = bHighContrast ? FLinearColor::Black : FLinearColor(FColor::FromHex(TEXT("242323F5")));
    const FLinearColor Track = bHighContrast ? FLinearColor(0.20f, 0.20f, 0.20f) : FLinearColor(FColor::FromHex(TEXT("382A23")));
    const FLinearColor Selected = bHighContrast ? FLinearColor(0.10f, 0.10f, 0.10f) : FLinearColor(0.12f, 0.29f, 0.27f, 0.96f);
    UFont* Medium = GEngine->GetMediumFont();
    UFont* Small = GEngine->GetSmallFont();

    constexpr float Width = 990.0f;
    constexpr float Height = 550.0f;
    const float Scale = FMath::Min(1.55f, FMath::Min(Canvas.ClipX / (Width + 34.0f), Canvas.ClipY / (Height + 34.0f)));
    const FVector2D Origin((Canvas.ClipX - Scale * Width) / 2.0f, (Canvas.ClipY - Scale * Height) / 2.0f);
    const auto Rect = [&Canvas, Origin, Scale](float X, float Y, float W, float H, const FLinearColor& Color)
    {
        FCanvasTileItem Item(Origin + FVector2D(X, Y) * Scale, FVector2D(W, H) * Scale, Color);
        Item.BlendMode = SE_BLEND_Translucent;
        Canvas.DrawItem(Item);
    };
    const auto Text = [&Canvas, Origin, Scale](float X, float Y, const FText& Value, UFont* Font,
        const FLinearColor& Color, float Size = 1.0f)
    {
        FCanvasTextItem Item(Origin + FVector2D(X, Y) * Scale, Value, Font, Color);
        Item.Scale = FVector2D(Size * Scale);
        Canvas.DrawItem(Item);
    };
    const auto HealthBar = [&Rect, &Track](float X, float Y, float W, int32 HP, int32 MaxHP, const FLinearColor& Color)
    {
        Rect(X, Y, W, 5.0f, Track);
        if (HP > 0)
        {
            Rect(X, Y, W * HP / MaxHP, 5.0f, Color);
        }
    };

    FCanvasTileItem Dim(FVector2D::ZeroVector, FVector2D(Canvas.ClipX, Canvas.ClipY), FLinearColor(0.012f, 0.028f, 0.032f, 0.48f));
    Dim.BlendMode = SE_BLEND_Translucent;
    Canvas.DrawItem(Dim);

    Rect(0.0f, 0.0f, 294.0f, 353.0f, Panel);
    Rect(0.0f, 0.0f, 294.0f, 3.0f, Tide);
    Text(19.0f, 14.0f, LOCTEXT("PartyTitle", "The Fivefold"), Medium, Ink, 1.22f);
    const auto& Party = ABPartyBattle::Warriors();
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        const float Row = 52.0f + Index * 56.0f;
        const bool bActive = ActingMember == Index;
        const bool bDown = MemberHealth[Index] == 0;
        if (bActive)
        {
            Rect(10.0f, Row - 4.0f, 274.0f, 50.0f, Selected);
            Rect(10.0f, Row - 4.0f, 3.0f, 50.0f, Tide);
        }
        Text(21.0f, Row, SelectedBattleLabel(Party[Index].Name, bActive), Medium, bDown ? Quiet : Ink);
        Text(21.0f, Row + 19.0f, FText::Format(LOCTEXT("HealthCount", "{0} / {1} HP"), MemberHealth[Index], MemberMaxHealth[Index]),
            Small, Quiet);
        if (IsMemberAirborne(Index))
        {
            Text(195.0f, Row + 1.0f, LOCTEXT("Airborne", "Airborne"), Small, Brass);
        }
        else if (Guarding[Index] || bDown)
        {
            Text(207.0f, Row + 1.0f, bDown ? LOCTEXT("Down", "Down") : LOCTEXT("Guarding", "Guarding"), Small, Brass);
        }
        HealthBar(21.0f, Row + 36.0f, 249.0f, MemberHealth[Index], MemberMaxHealth[Index], Tide);
    }

    const float EnemyRows = 64.0f * Enemies.Num();
    Rect(610.0f, 0.0f, 380.0f, 32.0f + EnemyRows, Panel);
    Rect(610.0f, 0.0f, 380.0f, 3.0f, Brass);
    Text(629.0f, 12.0f, FText::Format(LOCTEXT("Round", "Round {0}"), Round), Small, Brass, 1.10f);
    for (int32 Index = 0; Index < Enemies.Num(); ++Index)
    {
        const FEnemyState& Enemy = Enemies[Index];
        const float Row = 29.0f + 64.0f * Index;
        if (TargetEnemy == Index)
        {
            Rect(618.0f, Row - 1.0f, 364.0f, 59.0f, Selected);
            Rect(618.0f, Row - 1.0f, 3.0f, 59.0f, Tide);
        }
        Text(629.0f, Row + 3.0f, SelectedBattleLabel(Enemy.Name, TargetEnemy == Index), Medium, Enemy.Health > 0 ? Ink : Quiet);
        if (CanSeeEnemyHealth(Index))
        {
            Text(889.0f, Row + 5.0f, FText::Format(LOCTEXT("EnemyHealth", "{0} / {1} HP"), Enemy.Health, Enemy.MaxHealth), Small, Quiet);
            HealthBar(629.0f, Row + 23.0f, 342.0f, Enemy.Health, Enemy.MaxHealth, Brass);
        }
        else
        {
            Text(629.0f, Row + 21.0f, LOCTEXT("UnknownHealth", "HP unknown"), Small, Quiet);
        }
        Text(629.0f, Row + 34.0f, DescribeIntent(Index), Small, Quiet);
    }

    if (const FText Forecast = DescribeUpcomingTurns(); !Forecast.IsEmpty())
    {
        Rect(302.0f, 0.0f, 300.0f, 34.0f, Panel);
        Text(311.0f, 12.0f, Forecast, Small, Brass);
    }
    Rect(0.0f, 366.0f, Width, 184.0f, Panel);
    Text(20.0f, 380.0f, BattleMessage, Medium, Ink, 1.05f);
    Rect(20.0f, 411.0f, Width - 40.0f, 1.0f, Track);
    if (Phase == EABPartyBattlePhase::ExecutingAttack)
    {
        return;
    }
    if (Phase == EABPartyBattlePhase::PartyTurn)
    {
        for (int32 Index = 0; Index < GetCommandCount(); ++Index)
        {
            const float Y = 421.0f + Index * 25.0f;
            const EABPartyBattleCommand Command = GetCommandAt(Index);
            const bool bSelected = Command == SelectedCommand;
            if (bSelected)
            {
                Rect(20.0f, Y, 168.0f, 24.0f, Selected);
                Rect(20.0f, Y, 3.0f, 24.0f, Tide);
            }
            Text(32.0f, Y + 4.0f, SelectedBattleLabel(GetCommandLabel(Command), bSelected),
                Medium, IsCommandAvailable(Command) ? Ink : Quiet);
        }
        Text(216.0f, 430.0f, DescribeCommand(), Medium, Ink);
        Text(216.0f, 454.0f, FText::Format(LOCTEXT("Salves", "Salves left  {0}"), Salves), Small, Quiet);
        Text(216.0f, 507.0f, LOCTEXT("Navigation", "Up / Down or D-pad    Choose      E / West    Confirm      F / North    Analyze"), Small, Quiet);
        return;
    }
    if (Phase == EABPartyBattlePhase::ChoosingTarget)
    {
        Text(20.0f, 425.0f, FText::Format(bAnalyzingTarget
            ? LOCTEXT("AnalyzeSelectedFoe", "Analyze  •  {0}") : LOCTEXT("SelectedFoe", "Target  •  {0}"),
            Enemies[TargetEnemy].Name), Medium, Brass);
        Text(20.0f, 507.0f, LOCTEXT("TargetNavigation", "Up / Down or D-pad    Choose foe      E / West    Confirm      Esc / East    Back"), Small, Quiet);
        return;
    }
    if (Phase == EABPartyBattlePhase::EnemyTurn)
    {
        Text(20.0f, 425.0f, LOCTEXT("EnemyTurn", "Enemy turn"), Medium, Brass);
        Text(20.0f, 507.0f, LOCTEXT("EnemyContinue", "E / West    Resolve enemy turn"), Small, Quiet);
        return;
    }

    const bool bWon = LastOutcome == EABPartyBattleOutcome::Victory;
    Text(20.0f, 425.0f, bWon ? LOCTEXT("Victory", "Victory") : LOCTEXT("Defeat", "The party fell back"),
        Medium, bWon ? Tide : Brass, 1.35f);
    Text(20.0f, 461.0f, bWon ? DescribeBattleRewards(Cast<AABPlayerController>(GetOwner()), ActiveEncounter.Get()) :
        LOCTEXT("DefeatBody", "Recover and try the encounter again whenever you're ready."), Medium, Ink);
    Text(20.0f, 507.0f, bWon ? LOCTEXT("VictoryContinue", "E / West    Continue") :
        FText::Format(LOCTEXT("DefeatExit", "E / West    {0}"), EncounterProfile().DefeatExitText),
        Small, Quiet);
}

void UABPartyBattleComponent::DrawStagedBattle(UCanvas& Canvas) const
{
    constexpr float Width = 1120.0f;
    const float Scale = FMath::Min(1.4f, FMath::Min(Canvas.ClipX / (Width + 40.0f), Canvas.ClipY / 650.0f));
    const FVector2D Origin((Canvas.ClipX - Width * Scale) / 2.0f, 0);
    const float Footer = Canvas.ClipY / Scale - 151.0f;
    const bool bHighContrast = UsesBattleHighContrast(*this);
    const FLinearColor Panel = bHighContrast ? FLinearColor::Black : FLinearColor(FColor::FromHex(TEXT("242323F5")));
    const FLinearColor Selected = bHighContrast ? FLinearColor(0.10f, 0.10f, 0.10f) : FLinearColor(FColor::FromHex(TEXT("614332FA")));
    const FLinearColor Accent = bHighContrast ? FLinearColor::White : FLinearColor(FColor::FromHex(TEXT("6AC291")));
    const FLinearColor Ink = bHighContrast ? FLinearColor::White : FLinearColor(FColor::FromHex(TEXT("E9DFCA")));
    const FLinearColor Muted = bHighContrast ? FLinearColor(0.74f, 0.74f, 0.74f) : FLinearColor(FColor::FromHex(TEXT("C7BDAA")));
    const FLinearColor Brass = bHighContrast ? FLinearColor::White : FLinearColor(FColor::FromHex(TEXT("F4CD85")));
    const auto Box = [&Canvas, Origin, Scale](float X, float Y, float W, float H, FLinearColor Color)
    {
        FCanvasTileItem Item(Origin + FVector2D(X, Y) * Scale, FVector2D(W, H) * Scale, Color);
        Item.BlendMode = SE_BLEND_Translucent;
        Canvas.DrawItem(Item);
    };
    const auto Label = [&Canvas, Origin, Scale](float X, float Y, const FText& Value, FLinearColor Color,
        bool bHeading = false)
    {
        FCanvasTextItem Item(Origin + FVector2D(X, Y) * Scale, Value,
            bHeading ? GEngine->GetMediumFont() : GEngine->GetSmallFont(), Color);
        Item.Scale = FVector2D((bHeading ? 1.13f : 1.06f) * Scale);
        Canvas.DrawItem(Item);
    };

    constexpr float EnemyWidth = 417.0f;
    constexpr float EnemyLeft = Width - EnemyWidth;
    Box(EnemyLeft, 18, EnemyWidth, 12 + Enemies.Num() * 62, Panel);
    Box(EnemyLeft, 18, EnemyWidth, 2, Brass);
    for (int32 Index = 0; Index < Enemies.Num(); ++Index)
    {
        const FEnemyState& Enemy = Enemies[Index];
        const float Row = 25.0f + 62.0f * Index;
        if (TargetEnemy == Index)
        {
            Box(EnemyLeft + 6, Row, EnemyWidth - 12, 58, Selected);
            Box(EnemyLeft + 6, Row, 3, 58, Accent);
        }
        Label(EnemyLeft + 16, Row + 4, SelectedBattleLabel(Enemy.Name, TargetEnemy == Index), Enemy.Health > 0 ? Ink : Muted, true);
        if (CanSeeEnemyHealth(Index))
        {
            Label(EnemyLeft + 314, Row + 7,
                FText::Format(LOCTEXT("StageEnemyHealth", "{0} / {1} HP"), Enemy.Health, Enemy.MaxHealth), Brass);
            Box(EnemyLeft + 16, Row + 26, EnemyWidth - 32, 4, Selected);
            if (Enemy.Health > 0)
            {
                Box(EnemyLeft + 16, Row + 26, (EnemyWidth - 32) * Enemy.Health / Enemy.MaxHealth, 4, Brass);
            }
        }
        else
        {
            Label(EnemyLeft + 16, Row + 21, LOCTEXT("StageUnknownHealth", "HP unknown"), Muted);
        }
        Label(EnemyLeft + 16, Row + 36, DescribeIntent(Index), Muted);
    }

    if (Phase == EABPartyBattlePhase::PartyTurn || Phase == EABPartyBattlePhase::ChoosingTarget ||
        Phase == EABPartyBattlePhase::EnemyTurn)
    {
        Box(250, 18, EnemyLeft - 260, 30, Panel);
        Label(260, 25, DescribeUpcomingTurns(), Brass);
    }
    Box(0, Footer, Width, 130, Panel);
    Box(0, Footer, Width, 2, Accent);
    const auto& Party = ABPartyBattle::Warriors();
    constexpr float Card = 240.0f;
    Box(0, 18, Card, 12 + RosterSize * 48, Panel);
    Box(0, 18, Card, 2, Brass);
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        const float Row = 25.0f + Index * 48.0f;
        if (Index == ActingMember)
        {
            Box(4, Row, Card - 8, 45, Selected);
            Box(4, Row, 3, 45, Brass);
        }
        Label(15, Row + 3, SelectedBattleLabel(Party[Index].Name, ActingMember == Index),
            MemberHealth[Index] > 0 ? Ink : Muted);
        Label(15, Row + 18, FText::Format(LOCTEXT("StagePartyHealth", "{0} / {1} HP"),
            MemberHealth[Index], MemberMaxHealth[Index]), Muted);
        Box(15, Row + 35, Card - 30, 3, Selected);
        Box(15, Row + 35, (Card - 30) * MemberHealth[Index] / FMath::Max(1, MemberMaxHealth[Index]), 3, Accent);
        if (IsMemberAirborne(Index))
        {
            Label(157, Row + 18, LOCTEXT("StageAirborne", "Airborne"), Brass);
        }
        else if (MemberHealth[Index] == 0 || Guarding[Index])
        {
            Label(157, Row + 18, MemberHealth[Index] == 0 ? LOCTEXT("StageDown", "Down")
                : LOCTEXT("StageGuard", "Guard"), Brass);
        }
    }
    Label(17, Footer + 56, BattleMessage, Ink);
    if (Phase == EABPartyBattlePhase::ExecutingAttack)
    {
        return;
    }
    if (Phase == EABPartyBattlePhase::PartyTurn)
    {
        const float CommandWidth = GetCommandCount() == 5 ? 92.0f : 113.0f;
        for (int32 Index = 0; Index < GetCommandCount(); ++Index)
        {
            const float Left = 14.0f + Index * CommandWidth;
            const EABPartyBattleCommand Command = GetCommandAt(Index);
            if (Command == SelectedCommand)
            {
                Box(Left, Footer + 83, CommandWidth - 7.0f, 30, Selected);
            }
            Label(Left + 8, Footer + 90, SelectedBattleLabel(GetCommandLabel(Command), Command == SelectedCommand),
                IsCommandAvailable(Command) ? Ink : Muted, true);
        }
        Label(484, Footer + 86, DescribeCommand(), Ink);
        Label(484, Footer + 105, LOCTEXT("StageControls", "Up / Down or D-pad   Choose     E / West   Confirm     F / North   Analyze"), Muted);
    }
    else if (Phase == EABPartyBattlePhase::ChoosingTarget)
    {
        Label(16, Footer + 84, FText::Format(bAnalyzingTarget
            ? LOCTEXT("StageAnalyzeSelectedFoe", "Analyze  •  {0}") : LOCTEXT("StageSelectedFoe", "Target  •  {0}"),
            Enemies[TargetEnemy].Name), Brass, true);
        Label(484, Footer + 84, LOCTEXT("StageTargetControls", "Up / Down or D-pad   Choose foe     E / West   Confirm"), Muted);
        Label(484, Footer + 105, LOCTEXT("StageTargetBack", "Esc / East   Back"), Muted);
    }
    else if (Phase == EABPartyBattlePhase::EnemyTurn)
    {
        Label(16, Footer + 88, LOCTEXT("StageEnemyContinue", "E / West   Resolve enemy turn"), Brass);
    }
    else
    {
        const bool bWon = LastOutcome == EABPartyBattleOutcome::Victory;
        const FText Result = bWon ? LOCTEXT("StageVictory", "Victory") : LOCTEXT("StageDefeat", "The party fell back");
        Label(16, Footer + 84, Result, bWon ? Accent : Brass, true);
        if (bWon)
        {
            Label(16, Footer + 107, DescribeBattleRewards(Cast<AABPlayerController>(GetOwner()), ActiveEncounter.Get()), Ink);
        }
        Label(bWon ? 880 : 375, Footer + 86, bWon ? LOCTEXT("StageContinue", "E / West   Continue") :
            FText::Format(LOCTEXT("StageExit", "E / West   {0}"), EncounterProfile().DefeatExitText), Muted);
    }
}

#undef LOCTEXT_NAMESPACE
