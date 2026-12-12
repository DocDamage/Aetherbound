#include "ABOpeningGathering.h"

#include "../Core/ABPlayerController.h"

#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "../FuriousFive/ABFuriousSoleData.h"
#include "../Movement/ABExplorer.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PawnMovementComponent.h"
#include "GameFramework/PlayerController.h"

#define LOCTEXT_NAMESPACE "ABOpeningGathering"

namespace
{
const FVector OpeningCastMarks[] = {
    FVector(145.0, -5.0, 0.0), FVector(190.0, -325.0, 0.0), FVector(310.0, 365.0, 0.0),
    FVector(-65.0, -440.0, 0.0), FVector(-100.0, 390.0, 0.0)
};
const FVector OpeningCameraStart(1220.0, -850.0, 1060.0);

const TArray<FABPartyDialoguePage>& GetOpeningPages()
{
    static const TArray<FABPartyDialoguePage> Pages = {
        {0, {}, LOCTEXT("WatchBell", "When that bell rang in training, we raced to the fountain. I never thought I'd hear it ring for us.")},
        {3, {}, LOCTEXT("FirstSign", "At first light a dark crescent passed over the sun. The harbor watch saw it too.")},
        {4, {}, LOCTEXT("ThreeDays", "The old records begin with that same sign. Then every planet came into line, and the eclipse lasted three days.")},
        {1, {}, LOCTEXT("FifthGeneration", "Every five generations the calamity returns. They told us that before they taught us to hold a sword.")},
        {2, {}, LOCTEXT("Together", "They raised the five of us to face it together. That's what we'll do.")},
        {3, {}, LOCTEXT("Road", "Elderboom is inland. Someone there might know what happened beyond the coast.")},
        {0, {}, LOCTEXT("Departure", "Then we start there. All five of us. Take the inland road to Elderboom.")}
    };
    return Pages;
}

const TArray<FABFuriousFiveMember>& GetOpeningRoster()
{
    return GetDefault<AABFuriousFiveExplorer>()->Roster;
}

double GetLowestSole(const USkeletalMeshComponent& Component)
{
    const USkeletalMesh* Mesh = Component.GetSkeletalMeshAsset();
    const USkeleton* Skeleton = Mesh->GetSkeleton();
    const TArray<UAssetUserData*>* UserData = Skeleton ? Skeleton->GetAssetUserDataArray() : nullptr;
    const UABFuriousSoleData* Soles = nullptr;
    if (UserData)
    {
        for (const UAssetUserData* Entry : *UserData)
        {
            Soles = Cast<UABFuriousSoleData>(Entry);
            if (Soles)
            {
                break;
            }
        }
    }
    TOptional<double> Lowest;
    if (Soles)
    {
        // Skin the supplied contact points with the pose's live bone transforms.
        for (const FABFuriousSolePoint& Point : Soles->Points)
        {
            double Height = 0.0;
            double TotalWeight = 0.0;
            for (const FABFuriousSoleInfluence& Influence : Point.Influences)
            {
                const int32 Bone = Component.GetBoneIndex(Influence.Bone);
                if (Bone != INDEX_NONE)
                {
                    Height += Component.GetBoneTransform(Bone).TransformPosition(Influence.Offset).Z * Influence.Weight;
                    TotalWeight += Influence.Weight;
                }
            }
            if (TotalWeight > UE_SMALL_NUMBER)
            {
                const double PointHeight = Height / TotalWeight;
                Lowest = Lowest.IsSet() ? FMath::Min(Lowest.GetValue(), PointHeight) : PointHeight;
            }
        }
    }
    const FBoxSphereBounds Bounds = Mesh->GetImportedBounds();
    return Lowest.IsSet() ? Lowest.GetValue()
        : Component.GetComponentLocation().Z + (Bounds.Origin.Z - Bounds.BoxExtent.Z) * Component.GetComponentScale().Z;
}
}

void ABPartyStage::PlaceWarrior(USkeletalMeshComponent& Warrior, UAnimSequence& Stance, FVector Mark)
{
    Warrior.SetRelativeLocation(Mark);
    const double Height = Warrior.GetSkeletalMeshAsset()->GetImportedBounds().BoxExtent.Z * 2.0;
    Warrior.SetRelativeScale3D(FVector(FMath::Min(1.0, 196.0 / FMath::Max(Height, 1.0))));
    Warrior.SetVisibility(true);
    Warrior.PlayAnimation(&Stance, false);
    Warrior.SetPosition(0.0f, false);
    Warrior.Stop();
    Warrior.TickAnimation(0.0f, false);
    Warrior.RefreshBoneTransforms();
    const double Floor = Warrior.GetComponentLocation().Z;
    Warrior.AddWorldOffset(FVector(0.0, 0.0, Floor - GetLowestSole(Warrior)));
}

AABOpeningGathering::AABOpeningGathering()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("GatheringRoot")));

    InteractionBounds = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractionBounds"));
    InteractionBounds->SetupAttachment(GetRootComponent());
    InteractionBounds->InitBoxExtent(FVector(125.0, 170.0, 105.0));
    InteractionBounds->SetRelativeLocation(FVector(440.0, 0.0, 90.0));
    InteractionBounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    InteractionBounds->SetCollisionObjectType(ECC_WorldDynamic);
    InteractionBounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    InteractionBounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
    InteractionBounds->SetCanEverAffectNavigation(false);

    SceneCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("GatheringCamera"));
    SceneCamera->SetupAttachment(GetRootComponent());
    SceneCamera->SetRelativeLocation(OpeningCameraStart);
    SceneCamera->SetRelativeRotation((CameraAim - OpeningCameraStart).Rotation());
    SceneCamera->SetFieldOfView(46.0f);

    for (int32 Index = 0; Index < UE_ARRAY_COUNT(OpeningCastMarks); ++Index)
    {
        const FName Name(*FString::Printf(TEXT("GatheringWarrior%d"), Index + 1));
        USkeletalMeshComponent* Warrior = CreateDefaultSubobject<USkeletalMeshComponent>(Name);
        Warrior->SetupAttachment(GetRootComponent());
        Warrior->SetRelativeLocation(OpeningCastMarks[Index]);
        const double Yaw = (FVector(165.0, 30.0, 0.0) - OpeningCastMarks[Index]).Rotation().Yaw;
        Warrior->SetRelativeRotation(FRotator(0.0, Yaw - 90.0, 0.0));
        Warrior->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Warrior->SetCanEverAffectNavigation(false);
        Warrior->SetVisibility(false);
        Warrior->PrimaryComponentTick.bStartWithTickEnabled = false;
        Warrior->SetForcedLOD(1);
        CastMeshes.Add(Warrior);
    }
}

bool AABOpeningGathering::ConfigureStage(const TArray<FVector>& Marks, FVector Facing,
    FVector CameraAt, FVector Aim, float FieldOfView)
{
    if (Marks.Num() != CastMeshes.Num())
    {
        return false;
    }
    Modify();
    StageMarks = Marks;
    CameraAim = Aim;
    SceneCamera->Modify();
    SceneCamera->SetRelativeLocationAndRotation(CameraAt, (Aim - CameraAt).Rotation());
    SceneCamera->SetFieldOfView(FieldOfView);
    for (int32 Index = 0; Index < CastMeshes.Num(); ++Index)
    {
        USkeletalMeshComponent& Warrior = *CastMeshes[Index];
        const double Yaw = (Facing - Marks[Index]).Rotation().Yaw;
        Warrior.Modify();
        Warrior.SetRelativeLocationAndRotation(Marks[Index], FRotator(0.0, Yaw - 90.0, 0.0));
    }
    return true;
}

bool AABOpeningGathering::ConfigureCast()
{
    const TArray<FABFuriousFiveMember>& Roster = GetOpeningRoster();
    if (Roster.Num() != CastMeshes.Num())
    {
        return false;
    }

    TArray<USkeletalMesh*> Meshes;
    TArray<TObjectPtr<UAnimSequence>> Clips;
    for (const FABFuriousFiveMember& Member : Roster)
    {
        USkeletalMesh* Mesh = Member.Mesh.LoadSynchronous();
        UAnimSequence* Stance = Member.Cartwheel.LoadSynchronous();
        if (!Mesh || !Stance || Mesh->GetSkeleton() != Stance->GetSkeleton())
        {
            return false;
        }
        Meshes.Add(Mesh);
        Clips.Add(Stance);
    }

#if WITH_EDITOR
    const bool bAuthoring = GetWorld() && !GetWorld()->IsGameWorld();
    if (bAuthoring)
    {
        Modify();
    }
#endif
    for (int32 Index = 0; Index < CastMeshes.Num(); ++Index)
    {
#if WITH_EDITOR
        if (bAuthoring)
        {
            CastMeshes[Index]->Modify();
        }
#endif
        CastMeshes[Index]->SetSkeletalMeshAsset(Meshes[Index]);
    }
    Stances = MoveTemp(Clips);
    return true;
}

void AABOpeningGathering::BeginPlay()
{
    Super::BeginPlay();
    auto HaveCast = [this]
    {
        if (Stances.Num() != CastMeshes.Num())
        {
            return false;
        }
        for (int32 Index = 0; Index < CastMeshes.Num(); ++Index)
        {
            if (!CastMeshes[Index]->GetSkeletalMeshAsset() || !Stances[Index])
            {
                return false;
            }
        }
        return true;
    };
    bCastReady = HaveCast() || ConfigureCast();
    if (!bCastReady)
    {
        UE_LOG(LogTemp, Error, TEXT("%s could not load all five opening-scene rigs"), *GetNameSafe(this));
    }
}

FText AABOpeningGathering::GetPrompt() const
{
    if (!bCastReady || bCompleted || Page != INDEX_NONE || GetPages().IsEmpty())
    {
        return FText::GetEmpty();
    }
    return InteractionPrompt.IsEmpty() ? LOCTEXT("FountainPrompt", "E / West   Meet the others at the fountain")
                                       : FText::Format(LOCTEXT("ScenePrompt", "E / West   {0}"), InteractionPrompt);
}

bool AABOpeningGathering::IsOpenFor(const APlayerController* Controller) const
{
    return Controller && Controller == ActiveController.Get() && Page != INDEX_NONE;
}

FText AABOpeningGathering::GetSpeaker() const
{
    const auto& Pages = GetPages();
    if (!Pages.IsValidIndex(Page))
    {
        return FText::GetEmpty();
    }
    const FABPartyDialoguePage& Current = Pages[Page];
    return GetOpeningRoster().IsValidIndex(Current.WarriorIndex)
        ? GetOpeningRoster()[Current.WarriorIndex].DisplayName : Current.GuestSpeaker;
}

FText AABOpeningGathering::GetLine() const
{
    const auto& Pages = GetPages();
    return Pages.IsValidIndex(Page) ? Pages[Page].Line : FText::GetEmpty();
}

const TArray<FABPartyDialoguePage>& AABOpeningGathering::GetPages() const
{
    return StoryDiscovery.IsNone() ? GetOpeningPages() : Dialogue;
}

int32 AABOpeningGathering::GetVisibleCastCount() const
{
    int32 Count = 0;
    for (const USkeletalMeshComponent* Warrior : CastMeshes)
    {
        Count += Warrior->IsVisible() && Warrior->GetSkeletalMeshAsset() ? 1 : 0;
    }
    return Count;
}

bool AABOpeningGathering::TryBegin(APlayerController& Controller)
{
    APawn* Pawn = Controller.GetPawn();
    if (GetPrompt().IsEmpty() || !IsValid(Pawn) ||
        !Controller.IsLocalController() || !InteractionBounds->IsOverlappingActor(Pawn))
    {
        return false;
    }

    ActiveController = &Controller;
    FieldPawn = Pawn;
    PreviousViewTarget = Controller.GetViewTarget();
    bFieldPawnWasHidden = Pawn->IsHidden();
    Controller.StopMovement();
    Controller.SetIgnoreMoveInput(true);
    Controller.SetIgnoreLookInput(true);
    if (UPawnMovementComponent* Movement = Pawn->GetMovementComponent())
    {
        Movement->StopMovementImmediately();
    }
    if (AABExplorer* Explorer = Cast<AABExplorer>(Pawn))
    {
        Explorer->ReleaseMove();
        Explorer->StopJumping();
    }
    Pawn->SetActorHiddenInGame(true);

    for (int32 Index = 0; Index < CastMeshes.Num(); ++Index)
    {
        const FVector& Mark = StageMarks.IsValidIndex(Index) ? StageMarks[Index] : OpeningCastMarks[Index];
        ABPartyStage::PlaceWarrior(*CastMeshes[Index], *Stances[Index], Mark);
    }
    Page = 0;
    if (auto* Player = Cast<AABPlayerController>(&Controller))
    {
        Player->RecordDialogueLine(GetSpeaker(), GetLine());
    }
    SceneCamera->SetRelativeRotation((CameraAim - SceneCamera->GetRelativeLocation()).Rotation());
    Controller.SetViewTarget(this);
    SetActorTickEnabled(true);
    return true;
}

bool AABOpeningGathering::Advance(APlayerController& Controller)
{
    if (!IsOpenFor(&Controller))
    {
        return false;
    }
    if (Page + 1 == GetPages().Num())
    {
        return true;
    }
    ++Page;
    if (auto* Player = Cast<AABPlayerController>(&Controller))
    {
        Player->RecordDialogueLine(GetSpeaker(), GetLine());
    }
    return false;
}

void AABOpeningGathering::SetCompleted(bool bInCompleted)
{
    bCompleted = bInCompleted;
    InteractionBounds->SetCollisionEnabled(bCompleted ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
    if (bCompleted)
    {
        EndPresentation();
    }
}

void AABOpeningGathering::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!ActiveController.IsValid() || !FieldPawn.IsValid())
    {
        EndPresentation();
        return;
    }
    const int32 Speaker = GetPages()[Page].WarriorIndex;
    FVector Focus = CameraAim;
    if (CastMeshes.IsValidIndex(Speaker))
    {
        const FVector& Mark = StageMarks.IsValidIndex(Speaker) ? StageMarks[Speaker] : OpeningCastMarks[Speaker];
        Focus += Mark * 0.08;
    }
    const FRotator Desired = (Focus - SceneCamera->GetRelativeLocation()).Rotation();
    SceneCamera->SetRelativeRotation(
        FMath::RInterpTo(SceneCamera->GetRelativeRotation(), Desired, DeltaSeconds, 1.8f));
}

void AABOpeningGathering::EndPresentation()
{
    if (Page == INDEX_NONE)
    {
        return;
    }
    Page = INDEX_NONE;
    SetActorTickEnabled(false);
    for (USkeletalMeshComponent* Warrior : CastMeshes)
    {
        Warrior->SetVisibility(false);
    }
    APawn* Pawn = FieldPawn.Get();
    if (Pawn)
    {
        Pawn->SetActorHiddenInGame(bFieldPawnWasHidden);
    }
    if (APlayerController* Controller = ActiveController.Get())
    {
        if (Controller->GetViewTarget() == this && Pawn)
        {
            AActor* View = PreviousViewTarget.Get();
            Controller->SetViewTarget(View ? View : Pawn);
        }
        Controller->SetIgnoreMoveInput(false);
        Controller->SetIgnoreLookInput(false);
    }
    ActiveController.Reset();
    FieldPawn.Reset();
    PreviousViewTarget.Reset();
}

void AABOpeningGathering::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    EndPresentation();
    Super::EndPlay(EndPlayReason);
}

#undef LOCTEXT_NAMESPACE
