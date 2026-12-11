#include "ABPartyBattleComponent.h"

#include "ABPartyBattleEncounter.h"
#include "ABPartyGear.h"
#include "../Core/ABPlayerController.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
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
        { TEXT("DragonMaster"), LOCTEXT("DragonMaster", "DragonMaster"), 28, 8, ETechnique::PiercingThrust,
            LOCTEXT("PiercingThrust", "Piercing Thrust"), LOCTEXT("ThrustHelp", "Strike one foe for double damage.") },
        { TEXT("ArmedTurtle"), LOCTEXT("ArmedTurtle", "Armed Turtle"), 34, 6, ETechnique::ShieldWall,
            LOCTEXT("ShieldWall", "Shield Wall"), LOCTEXT("ShieldWallHelp", "Guard all conscious warriors for this round.") },
        { TEXT("GalanMonster"), LOCTEXT("GalanMonster", "Galan Monster"), 32, 9, ETechnique::HammerBreak,
            LOCTEXT("HammerBreak", "Hammer Break"), LOCTEXT("HammerHelp", "Strike one foe and interrupt its next move.") },
        { TEXT("Panda"), LOCTEXT("Panda", "Panda"), 26, 7, ETechnique::SweepingBlade,
            LOCTEXT("SweepingBlade", "Sweeping Blade"), LOCTEXT("SweepHelp", "Strike one foe harder and graze every other foe.") },
        { TEXT("GodBeing"), LOCTEXT("GodBeing", "God Being"), 24, 6, ETechnique::Rally,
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

bool IsSupportTechnique(int32 Warrior)
{
    const ETechnique Technique = Warriors()[Warrior].Technique;
    return Technique == ETechnique::ShieldWall || Technique == ETechnique::Rally;
}

UStaticMesh* EquippedWeapon(FName Item)
{
    static const TMap<FName, FString> Stock = {
        {TEXT("ironreach.rail-spear"), TEXT("RailSpear")},
        {TEXT("ironreach.riveter-axe"), TEXT("RiveterAxe")},
        {TEXT("ironreach.foundry-hammer"), TEXT("FoundryHammer")},
        {TEXT("ironreach.wayfarer-sword"), TEXT("WayfarerSword")},
        {TEXT("ironreach.conductor-staff"), TEXT("ConductorStaff")},
    };
    const FString* Asset = Stock.Find(Item);
    return Asset ? LoadObject<UStaticMesh>(nullptr, *FString::Printf(
        TEXT("/Game/Aetherbound/World/Ironreach/ShopStock/%s/SM_%s.SM_%s"), **Asset, **Asset, **Asset)) : nullptr;
}

float WeaponSize(FName Warrior)
{
    if (Warrior == TEXT("DragonMaster"))
    {
        return 157.0f;
    }
    if (Warrior == TEXT("GodBeing"))
    {
        return 132.0f;
    }
    return Warrior == TEXT("Panda") ? 96.0f : 84.0f;
}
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
    }
    TargetEnemy = INDEX_NONE;
    Salves = ABPartyBattle::StartingSalves;
    Round = 1;

    const auto& Party = ABPartyBattle::Warriors();
    const AABPlayerController* Player = Cast<AABPlayerController>(GetOwner());
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        const FABGearStats Gear = Player ? Player->GetBattleGear(Party[Index].Id) : FABGearStats{};
        MemberMaxHealth[Index] = Party[Index].MaxHealth + Gear.Health;
        MemberHealth[Index] = MemberMaxHealth[Index];
        MemberPower[Index] = Party[Index].Power + Gear.Power;
        MemberArmor[Index] = Gear.Armor;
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
        Encounter->SetBattlePresentation(true);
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

void UABPartyBattleComponent::StartRound()
{
    Phase = EABPartyBattlePhase::PartyTurn;
    const int32 Focus = FindEnemyFocus();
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
    const int32 NewSelection = (static_cast<int32>(SelectedCommand) + FMath::Sign(Direction) + Count) % Count;
    SelectedCommand = static_cast<EABPartyBattleCommand>(NewSelection);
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
            QueuePartyStrike(ActingMember, TargetEnemy, SelectedCommand == EABPartyBattleCommand::Technique);
            return;
        case EABPartyBattlePhase::PartyTurn:
            break;
    }

    const auto& Party = ABPartyBattle::Warriors();
    const ABPartyBattle::FWarrior& Warrior = Party[ActingMember];
    switch (SelectedCommand)
    {
        case EABPartyBattleCommand::Strike:
            SelectOffensiveTarget();
            return;
        case EABPartyBattleCommand::Guard:
            Guarding[ActingMember] = true;
            BattleMessage = FText::Format(LOCTEXT("GuardMessage", "{0} braces for the next attack."), Warrior.Name);
            break;
        case EABPartyBattleCommand::Mend:
        {
            const int32 Target = FindMendTarget();
            if (Target == INDEX_NONE || Salves == 0)
            {
                return;
            }
            const int32 Restored = FMath::Min(ABPartyBattle::SalveHeal, MemberMaxHealth[Target] - MemberHealth[Target]);
            MemberHealth[Target] += Restored;
            --Salves;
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
        Phase = EABPartyBattlePhase::PartyTurn;
    }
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
    QueuePartyStrike(ActingMember, TargetEnemy, SelectedCommand == EABPartyBattleCommand::Technique);
}

void UABPartyBattleComponent::QueuePartyStrike(int32 Warrior, int32 Target, bool bTechnique)
{
    const auto& Member = ABPartyBattle::Warriors()[Warrior];
    const AABPlayerController* Player = Cast<AABPlayerController>(GetOwner());
    UStaticMesh* Weapon = Player ? ABPartyBattle::EquippedWeapon(Player->GetEquippedGear(Member.Id, true)) : nullptr;
    Phase = EABPartyBattlePhase::ExecutingAttack;
    if (bTechnique)
    {
        TechniqueUsed[Warrior] = true;
    }
    BattleMessage = FText::Format(LOCTEXT("ApproachEnemy", "{0} rushes toward {1}."), Member.Name, Enemies[Target].Name);
    if (AABPartyBattleEncounter* Encounter = ActiveEncounter.Get(); Encounter &&
        Encounter->BeginContactAttack(Warrior, AABPartyBattleEncounter::EnemyCombatantId(Target), Weapon,
            ABPartyBattle::WeaponSize(Member.Id),
            FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::ApplyPartyStrike, Warrior, Target, bTechnique),
            FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::FinishPartyStrike)))
    {
        return;
    }
    ApplyPartyStrike(Warrior, Target, bTechnique);
    FinishPartyStrike();
}

int32 UABPartyBattleComponent::DamageEnemy(int32 Target, int32 Power)
{
    FEnemyState& Enemy = Enemies[Target];
    const int32 Damage = FMath::Min(Enemy.Health, Power);
    Enemy.Health -= Damage;
    return Damage;
}

void UABPartyBattleComponent::ApplyPartyStrike(int32 Warrior, int32 Target, bool bTechnique)
{
    const auto& Member = ABPartyBattle::Warriors()[Warrior];
    const int32 Power = GetStrikePower(Warrior, Target);
    if (!bTechnique)
    {
        const int32 Damage = DamageEnemy(Target, Power);
        BattleMessage = FText::Format(LOCTEXT("StrikeMessage", "{0} strikes {1} for {2} damage."),
            Member.Name, Enemies[Target].Name, Damage);
        return;
    }

    using ABPartyBattle::ETechnique;
    if (Member.Technique == ETechnique::PiercingThrust)
    {
        const int32 Damage = DamageEnemy(Target, Power * 2);
        BattleMessage = FText::Format(LOCTEXT("PiercingResult", "Piercing Thrust deals {0} damage to {1}."), Damage, Enemies[Target].Name);
    }
    else if (Member.Technique == ETechnique::HammerBreak)
    {
        const int32 Damage = DamageEnemy(Target, Power);
        Enemies[Target].bStaggered = Enemies[Target].Health > 0 && !IsRecoveryRound(Target);
        BattleMessage = Enemies[Target].bStaggered ?
            FText::Format(LOCTEXT("HammerInterrupted", "Hammer Break deals {0} damage and interrupts {1}."), Damage, Enemies[Target].Name) :
            FText::Format(LOCTEXT("HammerDamage", "Hammer Break deals {0} damage to {1}."), Damage, Enemies[Target].Name);
    }
    else if (Member.Technique == ETechnique::SweepingBlade)
    {
        const int32 Damage = DamageEnemy(Target, Power + Power / 2);
        int32 Splash = 0;
        for (int32 Index = 0; Index < Enemies.Num(); ++Index)
        {
            if (Index != Target)
            {
                Splash += DamageEnemy(Index, FMath::Max(1, GetStrikePower(Warrior, Index) / 2));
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
        for (int32 Index = 0; Index < RosterSize; ++Index)
        {
            Guarding[Index] = MemberHealth[Index] > 0;
        }
        BattleMessage = LOCTEXT("ShieldWallResult", "Armed Turtle shields the party this round.");
        return;
    }

    int32 Revived = INDEX_NONE;
    int32 Restored = 0;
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
        const int32 Heal = FMath::Min(MemberMaxHealth[Index] - MemberHealth[Index], ABPartyBattle::RallyHeal);
        MemberHealth[Index] += Heal;
        Restored += Heal;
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
        LastOutcome = EABPartyBattleOutcome::Victory;
        Phase = EABPartyBattlePhase::Result;
        ActingMember = INDEX_NONE;
        TargetEnemy = INDEX_NONE;
        return;
    }
    Phase = EABPartyBattlePhase::PartyTurn;
    AdvanceMember();
}

int32 UABPartyBattleComponent::FindEnemyFocus() const
{
    int32 Target = INDEX_NONE;
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        if (MemberHealth[Index] > 0 && (Target == INDEX_NONE || MemberHealth[Index] < MemberHealth[Target]))
        {
            Target = Index;
        }
    }
    return Target;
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
        if (NextEnemyTarget == 0 && Enemy.Focus != INDEX_NONE && MemberHealth[Enemy.Focus] == 0)
        {
            Enemy.Focus = FindEnemyFocus();
        }
        const int32 Target = NextEnemyTarget++;
        if (MemberHealth[Target] <= 0 || (Enemy.Focus != INDEX_NONE && Enemy.Focus != Target))
        {
            continue;
        }
        if (Enemy.Focus != INDEX_NONE)
        {
            NextEnemyTarget = RosterSize;
        }
        BattleMessage = FText::Format(LOCTEXT("ApproachWarrior", "{0} closes in on {1}."),
            Enemy.Name, ABPartyBattle::Warriors()[Target].Name);
        if (AABPartyBattleEncounter* Encounter = ActiveEncounter.Get())
        {
            const FABPartyEnemy Profile = Encounter->GetEnemyProfile(NextEnemy);
            if (Encounter->BeginContactAttack(AABPartyBattleEncounter::EnemyCombatantId(NextEnemy), Target,
                Profile.Weapon, Profile.WeaponReach,
                FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::ApplyEnemyStrike, NextEnemy, Target),
                FSimpleDelegate::CreateUObject(this, &UABPartyBattleComponent::ContinueEnemyStrikes)))
            {
                return;
            }
        }
        ApplyEnemyStrike(NextEnemy, Target);
    }
    FinishEnemyTurn();
}

void UABPartyBattleComponent::ApplyEnemyStrike(int32 Enemy, int32 Target)
{
    const FEnemyState& Attacker = Enemies[Enemy];
    const bool bSweep = Attacker.Focus == INDEX_NONE;
    const int32 AttackPower = IsSurgeRound(Enemy) ? Attacker.Power + 6 : Attacker.Power - (bSweep ? 3 : 0);
    int32 Damage = FMath::Max(1, AttackPower - MemberArmor[Target]);
    if (Guarding[Target])
    {
        Damage = FMath::Max(1, Damage / 2);
    }
    const int32 Loss = FMath::Min(MemberHealth[Target], Damage);
    MemberHealth[Target] -= Loss;
    BattleMessage = FText::Format(LOCTEXT("EnemyContactDamage", "{0} takes {1} damage from {2}."),
        ABPartyBattle::Warriors()[Target].Name, Loss,
        bSweep ? Attacker.PartyAttackName : Attacker.FocusedAttackName);
}

void UABPartyBattleComponent::FinishEnemyTurn()
{
    for (bool& bGuard : Guarding)
    {
        bGuard = false;
    }

    if (FindEnemyFocus() == INDEX_NONE)
    {
        LastOutcome = EABPartyBattleOutcome::Defeat;
        Phase = EABPartyBattlePhase::Result;
        return;
    }
    ++Round;
    StartRound();
}

void UABPartyBattleComponent::RestoreView()
{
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
    if (Attacker.Focus != INDEX_NONE)
    {
        return FText::Format(LOCTEXT("FocusedAttackIntent", "{0} targets {1}. Guard to reduce the hit."),
            Attacker.FocusedAttackName, ABPartyBattle::Warriors()[Attacker.Focus].Name);
    }
    return FText::Format(LOCTEXT("PartyAttackIntent", "{0} hits every conscious warrior."), Attacker.PartyAttackName);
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
    return ABPartyBattle::CommandNames().Num() + (EncounterProfile().bEnableTechniques ? 1 : 0);
}

FText UABPartyBattleComponent::GetCommandLabel(int32 Index) const
{
    return Index == static_cast<int32>(EABPartyBattleCommand::Technique) ?
        LOCTEXT("Technique", "Technique") : ABPartyBattle::CommandNames()[Index];
}

bool UABPartyBattleComponent::IsCommandAvailable(int32 Index) const
{
    const auto Command = static_cast<EABPartyBattleCommand>(Index);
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
                ABPartyBattle::SalveHeal, ABPartyBattle::Warriors()[FindMendTarget()].Name);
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
    }
    return FText::GetEmpty();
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

    const FLinearColor Ink(0.95f, 0.95f, 0.89f);
    const FLinearColor Quiet(0.72f, 0.80f, 0.79f);
    const FLinearColor Tide(0.41f, 0.81f, 0.73f);
    const FLinearColor Brass(0.99f, 0.78f, 0.44f);
    const FLinearColor Panel(0.033f, 0.076f, 0.086f, 0.96f);
    const FLinearColor Track(0.12f, 0.19f, 0.20f);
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
    Text(19.0f, 14.0f, LOCTEXT("PartyTitle", "Furious Five"), Medium, Ink, 1.22f);
    const auto& Party = ABPartyBattle::Warriors();
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        const float Row = 52.0f + Index * 56.0f;
        const bool bActive = ActingMember == Index;
        const bool bDown = MemberHealth[Index] == 0;
        if (bActive)
        {
            Rect(10.0f, Row - 4.0f, 274.0f, 50.0f, FLinearColor(0.10f, 0.24f, 0.23f, 0.94f));
            Rect(10.0f, Row - 4.0f, 3.0f, 50.0f, Tide);
        }
        Text(21.0f, Row, Party[Index].Name, Medium, bDown ? Quiet : Ink);
        Text(21.0f, Row + 19.0f, FText::Format(LOCTEXT("HealthCount", "{0} / {1} HP"), MemberHealth[Index], MemberMaxHealth[Index]),
            Small, Quiet);
        if (Guarding[Index] || bDown)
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
            Rect(618.0f, Row - 1.0f, 364.0f, 59.0f, FLinearColor(0.12f, 0.29f, 0.27f, 0.96f));
            Rect(618.0f, Row - 1.0f, 3.0f, 59.0f, Tide);
        }
        Text(629.0f, Row + 3.0f, Enemy.Name, Medium, Enemy.Health > 0 ? Ink : Quiet);
        Text(889.0f, Row + 5.0f, FText::Format(LOCTEXT("EnemyHealth", "{0} / {1} HP"), Enemy.Health, Enemy.MaxHealth), Small, Quiet);
        HealthBar(629.0f, Row + 23.0f, 342.0f, Enemy.Health, Enemy.MaxHealth, Brass);
        Text(629.0f, Row + 34.0f, DescribeIntent(Index), Small, Quiet);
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
            const float Y = 421.0f + Index * 29.0f;
            const bool bSelected = Index == static_cast<int32>(SelectedCommand);
            if (bSelected)
            {
                Rect(20.0f, Y, 168.0f, 24.0f, FLinearColor(0.12f, 0.29f, 0.27f, 0.96f));
                Rect(20.0f, Y, 3.0f, 24.0f, Tide);
            }
            Text(32.0f, Y + 4.0f, GetCommandLabel(Index), Medium, IsCommandAvailable(Index) ? Ink : Quiet);
        }
        Text(216.0f, 430.0f, DescribeCommand(), Medium, Ink);
        Text(216.0f, 454.0f, FText::Format(LOCTEXT("Salves", "Salves left  {0}"), Salves), Small, Quiet);
        Text(216.0f, 507.0f, LOCTEXT("Navigation", "Up / Down or D-pad    Choose      E / West    Confirm"), Small, Quiet);
        return;
    }
    if (Phase == EABPartyBattlePhase::ChoosingTarget)
    {
        Text(20.0f, 425.0f, FText::Format(LOCTEXT("SelectedFoe", "Target  •  {0}"), Enemies[TargetEnemy].Name), Medium, Brass);
        Text(20.0f, 507.0f, LOCTEXT("TargetNavigation", "Up / Down or D-pad    Choose foe      E / West    Attack      Esc / East    Back"), Small, Quiet);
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
    Text(20.0f, 461.0f, bWon ? LOCTEXT("VictoryBody", "The path is clear.") :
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
    const FLinearColor Panel(0.018f, 0.039f, 0.049f, 0.96f);
    const FLinearColor Selected(0.10f, 0.26f, 0.24f, 0.98f);
    const FLinearColor Accent(0.54f, 0.87f, 0.76f);
    const FLinearColor Ink(0.97f, 0.94f, 0.85f);
    const FLinearColor Muted(0.71f, 0.78f, 0.76f);
    const FLinearColor Brass(0.99f, 0.79f, 0.49f);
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
        Label(EnemyLeft + 16, Row + 4, Enemy.Name, Enemy.Health > 0 ? Ink : Muted, true);
        Label(EnemyLeft + 314, Row + 7,
            FText::Format(LOCTEXT("StageEnemyHealth", "{0} / {1} HP"), Enemy.Health, Enemy.MaxHealth), Brass);
        Box(EnemyLeft + 16, Row + 26, EnemyWidth - 32, 4, Selected);
        if (Enemy.Health > 0)
        {
            Box(EnemyLeft + 16, Row + 26, (EnemyWidth - 32) * Enemy.Health / Enemy.MaxHealth, 4, Brass);
        }
        Label(EnemyLeft + 16, Row + 36, DescribeIntent(Index), Muted);
    }

    Box(0, Footer, Width, 130, Panel);
    Box(0, Footer, Width, 2, Accent);
    const auto& Party = ABPartyBattle::Warriors();
    constexpr float Card = Width / RosterSize;
    for (int32 Index = 0; Index < RosterSize; ++Index)
    {
        const float Left = Index * Card;
        if (Index == ActingMember)
        {
            Box(Left + 4, Footer + 4, Card - 8, 45, Selected);
        }
        Label(Left + 15, Footer + 10, Party[Index].Name, MemberHealth[Index] > 0 ? Ink : Muted);
        Label(Left + 15, Footer + 28, FText::Format(LOCTEXT("StagePartyHealth", "{0} / {1} HP"),
            MemberHealth[Index], MemberMaxHealth[Index]), Muted);
        if (Guarding[Index])
        {
            Label(Left + 148, Footer + 28, LOCTEXT("StageGuard", "Guard"), Brass);
        }
    }
    Label(17, Footer + 56, BattleMessage, Ink);
    if (Phase == EABPartyBattlePhase::ExecutingAttack)
    {
        return;
    }
    if (Phase == EABPartyBattlePhase::PartyTurn)
    {
        for (int32 Index = 0; Index < GetCommandCount(); ++Index)
        {
            const float Left = 14.0f + Index * 113.0f;
            if (Index == static_cast<int32>(SelectedCommand))
            {
                Box(Left, Footer + 83, 103, 30, Selected);
            }
            Label(Left + 13, Footer + 90, GetCommandLabel(Index), IsCommandAvailable(Index) ? Ink : Muted, true);
        }
        Label(484, Footer + 86, DescribeCommand(), Ink);
        Label(484, Footer + 105, LOCTEXT("StageControls", "Up / Down or D-pad   Choose     E / West   Confirm"), Muted);
    }
    else if (Phase == EABPartyBattlePhase::ChoosingTarget)
    {
        Label(16, Footer + 84, FText::Format(LOCTEXT("StageSelectedFoe", "Target  •  {0}"), Enemies[TargetEnemy].Name), Brass, true);
        Label(484, Footer + 84, LOCTEXT("StageTargetControls", "Up / Down or D-pad   Choose foe     E / West   Attack"), Muted);
        Label(484, Footer + 105, LOCTEXT("StageTargetBack", "Esc / East   Back"), Muted);
    }
    else if (Phase == EABPartyBattlePhase::EnemyTurn)
    {
        Label(16, Footer + 88, LOCTEXT("StageEnemyContinue", "E / West   Resolve enemy turn"), Brass);
    }
    else
    {
        const bool bWon = LastOutcome == EABPartyBattleOutcome::Victory;
        const int32 Gold = EncounterProfile().GoldReward;
        const FText Result = bWon ? FText::Format(LOCTEXT("StageVictory", "Victory   •   {0} gold"), Gold) :
            LOCTEXT("StageDefeat", "The party fell back");
        Label(16, Footer + 87, Result, bWon ? Accent : Brass, true);
        Label(375, Footer + 90, bWon ? LOCTEXT("StageContinue", "E / West   Continue") :
            FText::Format(LOCTEXT("StageExit", "E / West   {0}"), EncounterProfile().DefeatExitText), Muted);
    }
}

#undef LOCTEXT_NAMESPACE
