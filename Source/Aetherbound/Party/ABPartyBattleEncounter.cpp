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
    if (IsValid(EnemyVisual))
    {
        EnemyVisual->SetActorHiddenInGame(bCleared || (bRandomEncounter && !bBattlePresentation));
    }
    if (!bCleared && (!bRandomEncounter || bBattlePresentation))
    {
        PlayEnemyIdle();
    }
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

void AABPartyBattleEncounter::PlayEnemyIdle()
{
    if (IsValid(EnemyVisual) && EnemyIdle)
    {
        if (USkeletalMeshComponent* Mesh = EnemyVisual->FindComponentByClass<USkeletalMeshComponent>())
        {
            Mesh->PlayAnimation(EnemyIdle, true);
        }
    }
}

void AABPartyBattleEncounter::SetCleared(bool bNewCleared)
{
    bCleared = bNewCleared;
    Bounds->SetCollisionEnabled(bCleared ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
    if (IsValid(EnemyVisual))
    {
        EnemyVisual->SetActorHiddenInGame(bCleared || (bRandomEncounter && !bBattlePresentation));
    }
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
