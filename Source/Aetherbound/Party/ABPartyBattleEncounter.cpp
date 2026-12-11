#include "ABPartyBattleEncounter.h"

#include "ABOpeningGathering.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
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
    PartyStances = MoveTemp(Stances);
    for (int32 Index = 0; Index < PartyMeshes.Num(); ++Index)
    {
        USkeletalMeshComponent* Warrior = PartyMeshes[Index];
        Warrior->Modify();
        Warrior->SetSkeletalMeshAsset(Meshes[Index]);
        Warrior->SetRelativeLocationAndRotation(Marks[Index], FRotator(0, (Facing - Marks[Index]).Rotation().Yaw - 90, 0));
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
    SetBattlePresentation(false);
}

void AABPartyBattleEncounter::SetBattlePresentation(bool bActive)
{
    CancelContact();
    bBattlePresentation = bActive;
    DefeatedEnemies.Reset();
    RefreshEnemies();
    for (int32 Index = 0; Index < PartyMeshes.Num(); ++Index)
    {
        USkeletalMeshComponent& Warrior = *PartyMeshes[Index];
        if (bActive && PartyMarks.IsValidIndex(Index) && PartyStances.IsValidIndex(Index) &&
            PartyStances[Index] && Warrior.GetSkeletalMeshAsset())
        {
            ABPartyStage::PlaceWarrior(Warrior, *PartyStances[Index], PartyMarks[Index]);
        }
        else
        {
            Warrior.SetVisibility(false);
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
        Profile.Weapon = EnemyWeapon;
        Profile.WeaponReach = EnemyWeaponReach;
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
    UAnimSequence* Idle = GetEnemyProfile(-Index - 1).Idle;
    if (USkeletalMeshComponent* Mesh = Combatant(Index); Mesh && Idle && Mesh->GetSkeletalMeshAsset() &&
        Idle->GetSkeleton() == Mesh->GetSkeletalMeshAsset()->GetSkeleton())
    {
        Mesh->PlayAnimation(Idle, true);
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
