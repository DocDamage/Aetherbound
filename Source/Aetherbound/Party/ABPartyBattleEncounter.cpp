#include "ABPartyBattleEncounter.h"

#include "NiagaraComponent.h"

#include "ABGearAppearance.h"
#include "ABOpeningGathering.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"

#define LOCTEXT_NAMESPACE "ABPartyBattleEncounter"

AABPartyBattleEncounter::AABPartyBattleEncounter()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    Bounds = CreateDefaultSubobject<UBoxComponent>(TEXT("Bounds"));
    SetRootComponent(Bounds);
    Bounds->InitBoxExtent(FVector(145.0, 145.0, 110.0));
    Bounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Bounds->SetCollisionObjectType(ECC_WorldDynamic);
    Bounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    Bounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
    Bounds->SetGenerateOverlapEvents(true);
    Bounds->SetCanEverAffectNavigation(false);

    BattleCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("BattleCamera"));
    BattleCamera->SetupAttachment(Bounds);
    BattleCamera->SetRelativeLocationAndRotation(FVector(-520.0, -435.0, 260.0), FRotator(-18.0, 40.0, 0.0));
    BattleCamera->SetFieldOfView(50.0f);
    BattleCamera->bConstrainAspectRatio = false;

    for (int32 Index = 0; Index < 5; ++Index)
    {
        const FName Name(*FString::Printf(TEXT("BattleWarrior%d"), Index + 1));
        USkeletalMeshComponent* Warrior = CreateDefaultSubobject<USkeletalMeshComponent>(Name);
        Warrior->SetupAttachment(Bounds);
        Warrior->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Warrior->SetCanEverAffectNavigation(false);
        Warrior->SetVisibility(false);
        Warrior->PrimaryComponentTick.bStartWithTickEnabled = false;
        Warrior->SetForcedLOD(1);
        PartyMeshes.Add(Warrior);
    }

    EnemyName = LOCTEXT("TideglassSentinel", "Tideglass Sentinel");
    FocusedAttackName = LOCTEXT("BreakwaterLash", "Breakwater Lash");
    PartyAttackName = LOCTEXT("Undertow", "Undertow");
    DefeatExitText = LOCTEXT("ReturnToField", "Return to field");
}

bool AABPartyBattleEncounter::ConfigurePartyStage(const TArray<FVector>& Marks, FVector Facing)
{
    const auto& Roster = GetDefault<AABFuriousFiveExplorer>()->Roster;
    if (Marks.Num() != PartyMeshes.Num() || Roster.Num() != PartyMeshes.Num())
    {
        return false;
    }
    TArray<USkeletalMesh*> Meshes;
    TArray<TObjectPtr<UAnimSequence>> Stances;
    for (const FABFuriousFiveMember& Member : Roster)
    {
        USkeletalMesh* Mesh = Member.Mesh.LoadSynchronous();
        UAnimSequence* Stance = Member.Cartwheel.LoadSynchronous();
        if (!Mesh || !Stance || Stance->GetSkeleton() != Mesh->GetSkeleton())
        {
            return false;
        }
        Meshes.Add(Mesh);
        Stances.Add(Stance);
    }
    Modify();
    PartyMarks = Marks;
    AuthoredPartyRotations.Reset();
    PartyStances = MoveTemp(Stances);
    for (int32 Index = 0; Index < PartyMeshes.Num(); ++Index)
    {
        USkeletalMeshComponent* Warrior = PartyMeshes[Index];
        Warrior->Modify();
        Warrior->SetSkeletalMeshAsset(Meshes[Index]);
        const FRotator Rotation(0, (Facing - Marks[Index]).Rotation().Yaw - 90, 0);
        Warrior->SetRelativeLocationAndRotation(Marks[Index], Rotation);
        AuthoredPartyRotations.Add(Rotation);
    }
    return true;
}

int32 AABPartyBattleEncounter::GetVisiblePartyCount() const
{
    int32 Count = 0;
    for (const USkeletalMeshComponent* Warrior : PartyMeshes)
    {
        if (Warrior->IsVisible() && Warrior->GetSkeletalMeshAsset())
        {
            ++Count;
        }
    }
    return Count;
}

void AABPartyBattleEncounter::BeginPlay()
{
    Super::BeginPlay();
    AuthoredPartyRotations.Reset();
    for (const USkeletalMeshComponent* Warrior : PartyMeshes)
    {
        AuthoredPartyRotations.Add(Warrior->GetRelativeRotation());
    }
    SetBattlePresentation(false);
}

void AABPartyBattleEncounter::SetBattlePositionSlots(const TArray<int32>& Slots)
{
    BattlePositionSlots = Slots;
}

FVector AABPartyBattleEncounter::GetBattlePartyMark(int32 Member) const
{
    const int32 Slot = BattlePositionSlots.IsValidIndex(Member) ? BattlePositionSlots[Member] : Member;
    if (PartyMarks.IsValidIndex(Slot))
    {
        return PartyMarks[Slot];
    }
    return PartyMarks.IsValidIndex(Member) ? PartyMarks[Member] : FVector::ZeroVector;
}

void AABPartyBattleEncounter::SetBattlePresentation(bool bActive)
{
    CancelContact();
    for (const TWeakObjectPtr<UNiagaraComponent>& Effect : BattleEffects)
    {
        if (Effect.IsValid())
        {
            Effect->DestroyComponent();
        }
    }
    BattleEffects.Reset();
    bBattlePresentation = bActive;
    DefeatedEnemies.Reset();
    GuardingEnemies.Reset();
    RefreshEnemies();
    for (int32 Index = 0; Index < PartyMeshes.Num(); ++Index)
    {
        SetStowedVisibility(Index, false, false);
        USkeletalMeshComponent& Warrior = *PartyMeshes[Index];
        if (bActive && PartyMarks.IsValidIndex(Index) && PartyStances.IsValidIndex(Index) &&
            PartyStances[Index] && Warrior.GetSkeletalMeshAsset())
        {
            const int32 Slot = BattlePositionSlots.IsValidIndex(Index) ? BattlePositionSlots[Index] : Index;
            if (AuthoredPartyRotations.IsValidIndex(Slot))
            {
                Warrior.SetRelativeRotation(AuthoredPartyRotations[Slot]);
            }
            ABPartyStage::PlaceWarrior(Warrior, *PartyStances[Index], GetBattlePartyMark(Index));
        }
        else
        {
            Warrior.SetVisibility(false);
        }
    }
}

void AABPartyBattleEncounter::SetWarriorGear(int32 Index, FName Warrior, const FABGearLoadout& Loadout)
{
    if (!bBattlePresentation || !HasPartyStage() || !PartyMeshes.IsValidIndex(Index) || !PartyMeshes[Index]->IsVisible())
    {
        return;
    }
    if (PartyWeapons.IsEmpty())
    {
        PartyWeapons.SetNum(PartyMeshes.Num());
        PartyOffHands.SetNum(PartyMeshes.Num());
        HasShield.Init(false, PartyMeshes.Num());
        StowedOffHandTransforms.SetNum(PartyMeshes.Num());
    }
    USkeletalMeshComponent& Wearer = *PartyMeshes[Index];
    const FABWeaponVisual Secondary = ABGearAppearance::Secondary(Warrior, Loadout.OffHand);
    ABGearAppearance::Stow(Wearer, PartyWeapons[Index], *FString::Printf(TEXT("%sBattleWeapon"), *Warrior.ToString()),
        Warrior, ABGearAppearance::Primary(Warrior, Loadout.Weapon), false, Secondary.Mesh != nullptr);
    ABGearAppearance::Stow(Wearer, PartyOffHands[Index], *FString::Printf(TEXT("%sBattleOffHand"), *Warrior.ToString()),
        Warrior, Secondary, true, Secondary.Mesh != nullptr);
    HasShield[Index] = Secondary.Grip == EABGearGrip::Shield;
    if (PartyOffHands[Index])
    {
        StowedOffHandTransforms[Index] = PartyOffHands[Index]->GetRelativeTransform();
    }
}

void AABPartyBattleEncounter::SetStowedVisibility(int32 Index, bool bShowPrimary, bool bShowOffHand)
{
    if (PartyWeapons.IsValidIndex(Index))
    {
        if (UStaticMeshComponent* Weapon = PartyWeapons[Index].Get())
        {
            Weapon->SetVisibility(bShowPrimary && Weapon->GetStaticMesh());
        }
        if (UStaticMeshComponent* OffHand = PartyOffHands[Index].Get())
        {
            OffHand->SetVisibility(bShowOffHand && OffHand->GetStaticMesh());
        }
    }
}

FABPartyEnemy AABPartyBattleEncounter::GetEnemyProfile(int32 Slot) const
{
    if (Slot > 0 && Slot < GetEnemyCount())
    {
        return AdditionalEnemies[Slot - 1];
    }
    FABPartyEnemy Profile;
    if (Slot == 0)
    {
        Profile.Name = EnemyName;
        Profile.FocusedAttackName = FocusedAttackName;
        Profile.PartyAttackName = PartyAttackName;
        Profile.Health = EnemyHealth;
        Profile.Power = EnemyPower;
        Profile.Visual = EnemyVisual;
        Profile.Idle = EnemyIdle;
        Profile.Attack = EnemyAttack;
        Profile.Run = EnemyRun;
        Profile.Hit = EnemyHit;
        Profile.Guard = EnemyGuard;
        Profile.Cast = EnemyCast;
        Profile.Spell = EnemySpell;
        Profile.Voice = EnemyVoice;
        Profile.Weapon = EnemyWeapon;
        Profile.WeaponReach = EnemyWeaponReach;
        Profile.RangedAttack = EnemyRangedAttack;
        Profile.AuthoredStrikeReach = EnemyAuthoredStrikeReach;
        Profile.MeleeTarget = EnemyMeleeTarget;
    }
    return Profile;
}

void AABPartyBattleEncounter::SetEnemyDefeated(int32 Slot)
{
    DefeatedEnemies.Add(Slot);
    if (AActor* Visual = GetEnemyProfile(Slot).Visual; IsValid(Visual))
    {
        Visual->SetActorHiddenInGame(true);
    }
}

void AABPartyBattleEncounter::SetEnemyGuarding(int32 Slot, bool bGuarding)
{
    if (bGuarding)
    {
        GuardingEnemies.Add(Slot);
    }
    else if (GuardingEnemies.Remove(Slot) == 0)
    {
        return;
    }
    PlayEnemyIdle(EnemyCombatantId(Slot));
}

UAnimationAsset* AABPartyBattleEncounter::GetEnemyAnimation(int32 Slot) const
{
    const USkeletalMeshComponent* Mesh = Slot >= 0 && Slot < GetEnemyCount() ? Combatant(EnemyCombatantId(Slot)) : nullptr;
    UAnimSingleNodeInstance* Player = Mesh ? Mesh->GetSingleNodeInstance() : nullptr;
    return Player ? Player->GetCurrentAsset() : nullptr;
}

void AABPartyBattleEncounter::RefreshEnemies()
{
    for (int32 Slot = 0; Slot < GetEnemyCount(); ++Slot)
    {
        AActor* Visual = GetEnemyProfile(Slot).Visual;
        if (!IsValid(Visual))
        {
            continue;
        }
        const bool bHideFoe = bCleared || (bRandomEncounter && !bBattlePresentation) || DefeatedEnemies.Contains(Slot);
        Visual->SetActorHiddenInGame(bHideFoe);
        if (!bHideFoe)
        {
            PlayEnemyIdle(EnemyCombatantId(Slot));
        }
    }
}

void AABPartyBattleEncounter::PlayEnemyIdle(int32 Index)
{
    const int32 Slot = -Index - 1;
    const FABPartyEnemy Profile = GetEnemyProfile(Slot);
    const bool bGuarding = GuardingEnemies.Contains(Slot) && Profile.Guard;
    UAnimSequence* Stance = bGuarding ? Profile.Guard.Get() : Profile.Idle.Get();
    if (USkeletalMeshComponent* Mesh = Combatant(Index); Mesh && Stance && Mesh->GetSkeletalMeshAsset() &&
        Stance->GetSkeleton() == Mesh->GetSkeletalMeshAsset()->GetSkeleton())
    {
        Mesh->PlayAnimation(Stance, !bGuarding);
    }
}

void AABPartyBattleEncounter::SetCleared(bool bNewCleared)
{
    bCleared = bNewCleared;
    Bounds->SetCollisionEnabled(bCleared ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
    RefreshEnemies();
    if (IsValid(CompletionGate))
    {
        CompletionGate->SetActorHiddenInGame(bCleared);
        CompletionGate->SetActorEnableCollision(!bCleared);
    }
}

FText AABPartyBattleEncounter::GetPrompt() const
{
    if (bCleared || bRandomEncounter)
    {
        return FText::GetEmpty();
    }
    return FText::Format(LOCTEXT("Challenge", "E / West   Face {0}"), EnemyName);
}

#undef LOCTEXT_NAMESPACE
