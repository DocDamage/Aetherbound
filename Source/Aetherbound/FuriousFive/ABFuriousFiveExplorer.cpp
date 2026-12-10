#include "ABFuriousFiveExplorer.h"

#include "ABAcrobaticRootMotion.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AnimSequence.h"
#include "Animation/AttributesRuntime.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputAction.h"
#include "InputMappingContext.h"

#define LOCTEXT_NAMESPACE "ABFuriousFiveExplorer"

DEFINE_LOG_CATEGORY_STATIC(LogFuriousFive, Log, All);

namespace
{
constexpr int32 FuriousTakeCount = 3;
constexpr float FuriousTravelSamplesPerSecond = 120.0f;
/** Samples taken across a walk or run cycle to measure it. */
constexpr int32 FuriousCycleSamples = 240;
/** Share of a cycle, lowest first, for which a ball of the foot is certainly down. */
constexpr double FuriousPlantedShare = 0.3;
/** How far a planted step's velocity may differ from the planted estimate, as a share of the estimate. */
constexpr double FuriousPlantedSpread = 0.25;
/** Ground covered in one frame beyond which the member was moved, not walked, in centimetres. */
constexpr double FuriousPhaseTeleport = 300.0;
const TCHAR* const FuriousContentRoot = TEXT("/Game/Aetherbound/Characters/FuriousFive");

FABFuriousFiveMember MakeFuriousMember(const FText& Name, const TCHAR* Folder, const TCHAR* Stem, const TCHAR* CycleStem)
{
    auto Asset = [Folder](const FString& Name)
    {
        return FSoftObjectPath(FString::Printf(TEXT("%s/%s/%s.%s"), FuriousContentRoot, Folder, *Name, *Name));
    };
    FABFuriousFiveMember Member;
    Member.MemberId = FName(Folder);
    Member.DisplayName = Name;
    Member.Mesh = TSoftObjectPtr<USkeletalMesh>(Asset(Stem));
    Member.Cartwheel = TSoftObjectPtr<UAnimSequence>(Asset(FString(Stem) + TEXT("Cartwheel")));
    Member.MacacoSide = TSoftObjectPtr<UAnimSequence>(Asset(FString(Stem) + TEXT("MacacoSide")));
    Member.AuToRole = TSoftObjectPtr<UAnimSequence>(Asset(FString(Stem) + TEXT("AuToRole")));
    Member.Walk = TSoftObjectPtr<UAnimSequence>(Asset(FString(CycleStem) + TEXT("Walk")));
    Member.Run = TSoftObjectPtr<UAnimSequence>(Asset(FString(CycleStem) + TEXT("Run")));
    return Member;
}

struct FFuriousCycleShape
{
    float Speed = 0.0f;
    float LeftReach = 0.0f;
    FVector Forward = FVector::ZeroVector;
};

/**
 * Measures an in-place cycle from its balls of the feet, in the mesh's component space. While a ball is down
 * it moves back at exactly the speed the cycle walks at, so its movement gives the speed and direction. The left
 * ball's furthest-forward moment gives a phase that the walk and run share.
 */
TOptional<FFuriousCycleShape> MeasureFuriousCycle(const UAnimSequence& Cycle, USkeletalMesh& Mesh)
{
    const FReferenceSkeleton& Skeleton = Mesh.GetRefSkeleton();
    int32 Balls[2] = {INDEX_NONE, INDEX_NONE};
    for (int32 Bone = 0; Bone < Skeleton.GetNum(); ++Bone)
    {
        const FString Name = Skeleton.GetBoneName(Bone).ToString();
        if (Name.EndsWith(TEXT("LeftToeBase")))
        {
            Balls[0] = Bone;
        }
        else if (Name.EndsWith(TEXT("RightToeBase")))
        {
            Balls[1] = Bone;
        }
    }
    const double Length = Cycle.GetPlayLength();
    if (Balls[0] == INDEX_NONE || Balls[1] == INDEX_NONE || Length <= 0.0)
    {
        return {};
    }

    FMemMark Mark(FMemStack::Get());
    TArray<FBoneIndexType> Required;
    for (int32 Bone = 0; Bone < Skeleton.GetNum(); ++Bone)
    {
        Required.Add(static_cast<FBoneIndexType>(Bone));
    }
    FBoneContainer Bones(Required, UE::Anim::FCurveFilterSettings(), Mesh);
    const FCompactPoseBoneIndex Compact[2] = {
        Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Balls[0])), Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Balls[1]))};
    TArray<FVector> Track[2];
    for (int32 Sample = 0; Sample < FuriousCycleSamples; ++Sample)
    {
        FCompactPose Pose;
        Pose.SetBoneContainer(&Bones);
        FBlendedCurve Curve;
        Curve.InitFrom(Bones);
        UE::Anim::FStackAttributeContainer Attributes;
        FAnimationPoseData Data(Pose, Curve, Attributes);
        Cycle.GetAnimationPose(Data, FAnimExtractContext(Length * Sample / FuriousCycleSamples));
        FCSPose<FCompactPose> Space;
        Space.InitPose(Pose);
        for (int32 Side = 0; Side < 2; ++Side)
        {
            Track[Side].Add(Space.GetComponentSpaceTransform(Compact[Side]).GetTranslation());
        }
    }

    // A ball is down for at least the lowest part of its track. Those samples give a first, robust (median) estimate
    // of the planted velocity; the speed is then the mean over every step that moves close to it. The mean, because the
    // cycles' keys interpolate in small steps and the median picks the slower ones in between, which reads a little
    // slow and lets a planted foot creep over a stride.
    const double Step = Length / FuriousCycleSamples;
    TArray<FVector> Planted;
    for (const TArray<FVector>& Ball : Track)
    {
        TArray<double> Heights;
        for (const FVector& Point : Ball)
        {
            Heights.Add(Point.Z);
        }
        Heights.Sort();
        const double Down = Heights[FMath::FloorToInt32(FuriousPlantedShare * (Heights.Num() - 1))];
        for (int32 Sample = 0; Sample < FuriousCycleSamples; ++Sample)
        {
            const FVector& From = Ball[Sample];
            const FVector& To = Ball[(Sample + 1) % FuriousCycleSamples];
            if (From.Z <= Down && To.Z <= Down)
            {
                Planted.Add(FVector(To.X - From.X, To.Y - From.Y, 0.0) / Step);
            }
        }
    }
    if (Planted.Num() < 8)
    {
        return {};
    }
    TArray<double> X, Y;
    for (const FVector& Velocity : Planted)
    {
        X.Add(Velocity.X);
        Y.Add(Velocity.Y);
    }
    X.Sort();
    Y.Sort();
    const FVector Estimate(X[X.Num() / 2], Y[Y.Num() / 2], 0.0);
    FVector Sum = FVector::ZeroVector;
    int32 Count = 0;
    for (const FVector& Velocity : Planted)
    {
        if (FVector::Dist(Velocity, Estimate) <= FuriousPlantedSpread * Estimate.Size())
        {
            Sum += Velocity;
            ++Count;
        }
    }
    if (Count < 8)
    {
        return {};
    }
    const FVector Back = Sum / Count;
    FFuriousCycleShape Shape;
    Shape.Speed = static_cast<float>(Back.Size());
    if (Shape.Speed < 1.0f)
    {
        return {};
    }
    Shape.Forward = -Back / Shape.Speed;
    int32 Reach = 0;
    for (int32 Sample = 1; Sample < FuriousCycleSamples; ++Sample)
    {
        if (FVector::DotProduct(Track[0][Sample], Shape.Forward) > FVector::DotProduct(Track[0][Reach], Shape.Forward))
        {
            Reach = Sample;
        }
    }
    Shape.LeftReach = static_cast<float>(Reach) / FuriousCycleSamples;
    return Shape;
}

/** Samples the horizontal position of the rig's root (the hips) evenly across a take. */
void SampleFuriousTravel(const UAnimSequence& Take, FVector2f& OutAnchor, TArray<FVector2f>& OutTravel)
{
    const double Length = Take.GetPlayLength();
    const int32 Count = FMath::Max(2, FMath::CeilToInt32(Length * FuriousTravelSamplesPerSecond) + 1);
    OutTravel.SetNum(Count);
    for (int32 Index = 0; Index < Count; ++Index)
    {
        FTransform Hips;
        Take.GetBoneTransform(Hips, FSkeletonPoseBoneIndex(0),
            FAnimExtractContext(Length * Index / (Count - 1)), false);
        const FVector2f Position(Hips.GetTranslation().X, Hips.GetTranslation().Y);
        if (Index == 0)
        {
            OutAnchor = Position;
        }
        OutTravel[Index] = Position - OutAnchor;
    }
}
}

AABFuriousFiveExplorer::AABFuriousFiveExplorer()
{
    PrimaryActorTick.bCanEverTick = true;
    GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    GetMesh()->SetAnimInstanceClass(UABFuriousFiveAnimInstance::StaticClass());
    GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;

    Roster = {
        MakeFuriousMember(LOCTEXT("DragonMaster", "DragonMaster"), TEXT("DragonMaster"), TEXT("dragon-master-hand-plants"),
            TEXT("dragon-master-locomotion")),
        MakeFuriousMember(LOCTEXT("ArmedTurtle", "Armed Turtle"), TEXT("ArmedTurtle"), TEXT("armed-turtle-hand-plants"),
            TEXT("armed-turtle-locomotion")),
        MakeFuriousMember(LOCTEXT("GalanMonster", "Galan Monster"), TEXT("GalanMonster"), TEXT("galan-monster-hand-plants"),
            TEXT("galan-monster-locomotion")),
        MakeFuriousMember(LOCTEXT("Panda", "Panda"), TEXT("Panda"), TEXT("panda-hand-plants"), TEXT("panda-locomotion")),
        MakeFuriousMember(LOCTEXT("GodBeing", "God Being"), TEXT("GodBeing"), TEXT("god-being-hand-plants"),
            TEXT("god-being-locomotion")),
    };
}

bool AABFuriousFiveExplorer::SampleLocomotionCycle(const UAnimSequence& Sequence, USkeletalMesh& Mesh,
    float& OutSpeed, float& OutLeftReach)
{
    if (Sequence.GetSkeleton() == Mesh.GetSkeleton())
    {
        if (const TOptional<FFuriousCycleShape> Shape = MeasureFuriousCycle(Sequence, Mesh); Shape.IsSet())
        {
            OutSpeed = Shape->Speed;
            OutLeftReach = Shape->LeftReach;
            return true;
        }
    }
    return false;
}

void AABFuriousFiveExplorer::BeginPlay()
{
    GlideSpeed = GetCharacterMovement()->MaxWalkSpeed;
    LoadRoster();
    Super::BeginPlay();
    if (!SelectMember(FMath::Clamp(StartingMember, 0, FMath::Max(0, Loaded.Num() - 1))))
    {
        UE_LOG(LogFuriousFive, Error, TEXT("%s has no playable Furious Five member"), *GetName());
    }
}

void AABFuriousFiveExplorer::LoadRoster()
{
    Loaded.Reset();
    LoadedAssets.Reset();
    for (const FABFuriousFiveMember& Entry : Roster)
    {
        FLoadedMember Member;
        Member.Name = Entry.DisplayName;
        Member.Mesh = Entry.Mesh.LoadSynchronous();
        const TSoftObjectPtr<UAnimSequence>* Sources[FuriousTakeCount] = {&Entry.Cartwheel, &Entry.MacacoSide, &Entry.AuToRole};
        bool bComplete = Member.Mesh != nullptr;
        for (int32 Take = 0; Take < FuriousTakeCount && bComplete; ++Take)
        {
            Member.Takes[Take] = Sources[Take]->LoadSynchronous();
            bComplete = Member.Takes[Take] && Member.Takes[Take]->GetSkeleton() == Member.Mesh->GetSkeleton();
        }
        if (!bComplete)
        {
            UE_LOG(LogFuriousFive, Warning, TEXT("Skipping %s: its mesh or one of its takes is missing or uses another skeleton"),
                *Entry.DisplayName.ToString());
            continue;
        }

        const FReferenceSkeleton& Skeleton = Member.Mesh->GetRefSkeleton();
        if (!Skeleton.GetBoneName(0).ToString().EndsWith(TEXT("Hips")))
        {
            UE_LOG(LogFuriousFive, Warning, TEXT("%s's root bone is %s; takes travel with it as if it were the hips"),
                *Entry.DisplayName.ToString(), *Skeleton.GetBoneName(0).ToString());
        }
        for (int32 Take = 0; Take < FuriousTakeCount; ++Take)
        {
            SampleFuriousTravel(*Member.Takes[Take], Member.Anchors[Take], Member.Travel[Take]);
            LoadedAssets.Add(Member.Takes[Take]);
        }
        const TSoftObjectPtr<UAnimSequence>* CycleSources[2] = {&Entry.Walk, &Entry.Run};
        for (int32 Index = 0; Index < 2; ++Index)
        {
            FLocomotionCycle& Cycle = Member.Cycles[Index];
            Cycle.Sequence = CycleSources[Index]->LoadSynchronous();
            const TOptional<FFuriousCycleShape> Shape = Cycle.Sequence && Cycle.Sequence->GetSkeleton() == Member.Mesh->GetSkeleton()
                ? MeasureFuriousCycle(*Cycle.Sequence, *Member.Mesh) : TOptional<FFuriousCycleShape>();
            if (!Shape.IsSet())
            {
                UE_LOG(LogFuriousFive, Warning, TEXT("%s has no usable %s cycle; the member glides in the stance"),
                    *Entry.DisplayName.ToString(), Index == 0 ? TEXT("walk") : TEXT("run"));
                Member.Cycles[0] = Member.Cycles[1] = FLocomotionCycle();
                break;
            }
            Cycle.Speed = Shape->Speed;
            Cycle.Stride = Shape->Speed * Cycle.Sequence->GetPlayLength();
            Cycle.LeftReach = Shape->LeftReach;
            Cycle.Forward = Shape->Forward;
            LoadedAssets.Add(Cycle.Sequence);
        }
        if (Member.Cycles[0].Sequence)
        {
            UE_LOG(LogFuriousFive, Log, TEXT("%s walks at %.0f cm/s and runs at %.0f cm/s towards %s"),
                *Entry.DisplayName.ToString(), Member.Cycles[0].Speed, Member.Cycles[1].Speed, *Member.Cycles[0].Forward.ToString());
        }
        const FBoxSphereBounds Bounds = Member.Mesh->GetImportedBounds();
        Member.Bottom = Bounds.Origin.Z - Bounds.BoxExtent.Z;
        Member.Height = Bounds.BoxExtent.Z * 2.0f;
        LoadedAssets.Add(Member.Mesh);
        Loaded.Add(MoveTemp(Member));
    }
}

const AABFuriousFiveExplorer::FLoadedMember* AABFuriousFiveExplorer::GetLoadedMember() const
{
    return Loaded.IsValidIndex(ActiveMember) ? &Loaded[ActiveMember] : nullptr;
}

FText AABFuriousFiveExplorer::GetActiveMemberName() const
{
    const FLoadedMember* Member = GetLoadedMember();
    return Member ? Member->Name : FText::GetEmpty();
}

bool AABFuriousFiveExplorer::SelectMember(int32 Index)
{
    if (!Loaded.IsValidIndex(Index) || IsAcrobaticBusy())
    {
        return false;
    }
    if (Index == ActiveMember)
    {
        return true;
    }
    ActiveMember = Index;
    const FLoadedMember& Member = Loaded[Index];
    GetMesh()->SetSkeletalMeshAsset(Member.Mesh);
    ApplyMemberShape(Member);
    ApplyMemberSpeed();
    return true;
}

bool AABFuriousFiveExplorer::CycleMember(int32 Step)
{
    const int32 Count = Loaded.Num();
    return Count > 0 && SelectMember(((ActiveMember + Step) % Count + Count) % Count);
}

void AABFuriousFiveExplorer::ApplyMemberShape(const FLoadedMember& Member)
{
    // Proportions follow the Explorer's capsule for the 1.8 m mannequin (radius 32, half height 88).
    const float Radius = FMath::Clamp(Member.Height * 0.17f, 28.0f, 70.0f);
    const float HalfHeight = FMath::Max(Member.Height * 0.5f, Radius + 1.0f);
    UCapsuleComponent* Capsule = GetCapsuleComponent();
    const float OldHalfHeight = Capsule->GetUnscaledCapsuleHalfHeight();
    Capsule->SetCapsuleSize(Radius, HalfHeight);
    if (HasActorBegunPlay() || IsActorBeginningPlay())
    {
        // Keep the feet where they were.
        SetActorLocation(GetActorLocation() + FVector(0.0, 0.0, HalfHeight - OldHalfHeight));
    }
    MeshBaseHeight = -HalfHeight - Member.Bottom;
    const FVector MeshLocation(0.0, 0.0, MeshBaseHeight - FloorGap);
    GetMesh()->SetRelativeLocation(MeshLocation);
    CacheInitialMeshOffset(MeshLocation, GetMesh()->GetRelativeRotation());
}

void AABFuriousFiveExplorer::UpdateFloorOffset()
{
    // Walking keeps the capsule about 2 cm above the floor. Lower the mesh by that gap so planted
    // hands and feet touch the ground.
    const UCharacterMovementComponent* Movement = GetCharacterMovement();
    if (Movement->IsMovingOnGround() && Movement->CurrentFloor.IsWalkableFloor())
    {
        FloorGap = Movement->CurrentFloor.GetDistanceToFloor();
    }
    if (ActiveMember != INDEX_NONE)
    {
        GetMesh()->SetRelativeLocation(FVector(0.0, 0.0, MeshBaseHeight - FloorGap));
    }
}

void AABFuriousFiveExplorer::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateFloorOffset();
    UpdateLocomotion(DeltaSeconds);
    if (bPerforming)
    {
        const TSharedPtr<FRootMotionSource> Source = GetCharacterMovement()->GetRootMotionSourceByID(TakeSourceId);
        if (!Source.IsValid() || Source->Status.HasFlag(ERootMotionSourceStatusFlags::Finished))
        {
            FinishAcrobatic();
        }
    }
    else if (RecoveryRemaining > 0.0f)
    {
        RecoveryRemaining = FMath::Max(0.0f, RecoveryRemaining - DeltaSeconds);
    }
}

bool AABFuriousFiveExplorer::HasLocomotionCycles() const
{
    const FLoadedMember* Member = GetLoadedMember();
    return Member && Member->Cycles[0].Sequence && Member->Cycles[1].Sequence;
}

float AABFuriousFiveExplorer::GetCycleSpeed(bool bRunning) const
{
    return HasLocomotionCycles() ? GetLoadedMember()->Cycles[bRunning ? 1 : 0].Speed : 0.0f;
}

FVector AABFuriousFiveExplorer::GetCycleForward() const
{
    return HasLocomotionCycles() ? GetMesh()->GetComponentQuat().RotateVector(GetLoadedMember()->Cycles[0].Forward) : FVector::ZeroVector;
}

void AABFuriousFiveExplorer::ApplyMemberSpeed()
{
    // Walking and running at the cycles' own speeds keeps the planted feet still; the stick scales them down.
    GetCharacterMovement()->MaxWalkSpeed = HasLocomotionCycles() ? GetCycleSpeed(IsRunning()) : GlideSpeed;
}

void AABFuriousFiveExplorer::UpdateLocomotion(float DeltaSeconds)
{
    const UCharacterMovementComponent* Movement = GetCharacterMovement();
    const bool bGrounded = Movement->IsMovingOnGround();
    const float Speed = bGrounded && !bPerforming ? static_cast<float>(GetVelocity().Size2D()) : 0.0f;
    if (bRunToggled && Speed < 1.0f && Movement->GetCurrentAcceleration().IsNearlyZero())
    {
        // Running from the left stick lasts until the member stops.
        bRunToggled = false;
    }
    ApplyMemberSpeed();
    if (!HasLocomotionCycles())
    {
        LocomotionWeight = RunAlpha = 0.0f;
        return;
    }
    const FLocomotionCycle& WalkCycle = GetLoadedMember()->Cycles[0];
    const FLocomotionCycle& RunCycle = GetLoadedMember()->Cycles[1];
    const float TargetAlpha = RunCycle.Speed > WalkCycle.Speed
        ? FMath::Clamp((Speed - WalkCycle.Speed) / (RunCycle.Speed - WalkCycle.Speed), 0.0f, 1.0f) : 0.0f;
    const float TargetWeight = FMath::Clamp(Speed / (CycleStartFraction * WalkCycle.Speed), 0.0f, 1.0f);
    RunAlpha = FMath::FInterpTo(RunAlpha, TargetAlpha, DeltaSeconds, LocomotionBlendRate);
    LocomotionWeight = FMath::FInterpTo(LocomotionWeight, TargetWeight, DeltaSeconds, LocomotionBlendRate);
}

void AABFuriousFiveExplorer::AdvanceLocomotionPhase()
{
    const FVector Here = GetActorLocation();
    const double Covered = PhaseLocation.IsSet() ? FVector::Dist2D(Here, PhaseLocation.GetValue()) : 0.0;
    PhaseLocation = Here;
    // Takes, jumps and teleports don't stride.
    if (!HasLocomotionCycles() || bPerforming || !GetCharacterMovement()->IsMovingOnGround() || Covered > FuriousPhaseTeleport)
    {
        return;
    }
    // The walk and run share the phase: walking slower takes the same strides more slowly.
    const FLoadedMember* Member = GetLoadedMember();
    const float Stride = FMath::Lerp(Member->Cycles[0].Stride, Member->Cycles[1].Stride, RunAlpha);
    if (Stride > UE_KINDA_SMALL_NUMBER)
    {
        LocomotionPhase = FMath::Frac(LocomotionPhase + static_cast<float>(Covered) / Stride);
    }
}

float AABFuriousFiveExplorer::CycleTime(const FLocomotionCycle& Cycle) const
{
    return FMath::Frac(LocomotionPhase + Cycle.LeftReach) * Cycle.Sequence->GetPlayLength();
}

bool AABFuriousFiveExplorer::PerformAcrobatic(EABAcrobatic Move)
{
    const FLoadedMember* Member = GetLoadedMember();
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    if (!Member || IsAcrobaticBusy() || !Movement->IsMovingOnGround())
    {
        return false;
    }

    const int32 Take = static_cast<int32>(Move);
    TSharedPtr<FABAcrobaticRootMotion> Source = MakeShared<FABAcrobaticRootMotion>();
    Source->InstanceName = TEXT("FuriousFiveAcrobatic");
    Source->Duration = Member->Takes[Take]->GetPlayLength();
    Source->StartLocation = GetActorLocation();
    Source->MeshRotation = GetMesh()->GetComponentQuat();
    Source->Travel = Member->Travel[Take];

    Movement->StopMovementImmediately();
    TakeSourceId = Movement->ApplyRootMotionSource(Source);
    if (TakeSourceId == 0)
    {
        return false;
    }
    bRestoreOrientToMovement = Movement->bOrientRotationToMovement;
    Movement->bOrientRotationToMovement = false;
    ReleaseMove();
    CurrentMove = Move;
    bPerforming = true;
    return true;
}

void AABFuriousFiveExplorer::FinishAcrobatic()
{
    bPerforming = false;
    TakeSourceId = 0;
    RecoveryRemaining = BlendOutSeconds;
    GetCharacterMovement()->bOrientRotationToMovement = bRestoreOrientToMovement;
    ++CompletedAcrobatics;
}

float AABFuriousFiveExplorer::GetAcrobaticTime() const
{
    const FLoadedMember* Member = GetLoadedMember();
    if (!Member || !IsAcrobaticBusy())
    {
        return 0.0f;
    }
    const float Length = Member->Takes[static_cast<int32>(CurrentMove)]->GetPlayLength();
    if (bPerforming)
    {
        const TSharedPtr<FRootMotionSource> Source = GetCharacterMovement()->GetRootMotionSourceByID(TakeSourceId);
        return Source.IsValid() ? FMath::Min(Source->GetTime(), Length) : Length;
    }
    return Length;
}

float AABFuriousFiveExplorer::GetAcrobaticLength(EABAcrobatic Move) const
{
    const FLoadedMember* Member = GetLoadedMember();
    return Member ? Member->Takes[static_cast<int32>(Move)]->GetPlayLength() : 0.0f;
}

FVector AABFuriousFiveExplorer::GetAcrobaticTravel(EABAcrobatic Move) const
{
    return GetAcrobaticTravelAt(Move, GetAcrobaticLength(Move));
}

FVector AABFuriousFiveExplorer::GetAcrobaticTravelAt(EABAcrobatic Move, float Seconds) const
{
    const FLoadedMember* Member = GetLoadedMember();
    if (!Member)
    {
        return FVector::ZeroVector;
    }
    const int32 Take = static_cast<int32>(Move);
    return FABAcrobaticRootMotion::TravelAt(Member->Travel[Take], Member->Takes[Take]->GetPlayLength(),
        GetMesh()->GetComponentQuat(), Seconds);
}

FABAcrobaticPose AABFuriousFiveExplorer::GetAcrobaticPose() const
{
    FABAcrobaticPose Pose;
    const FLoadedMember* Member = GetLoadedMember();
    if (!Member)
    {
        return Pose;
    }
    Pose.Stance = Member->Takes[static_cast<int32>(EABAcrobatic::Cartwheel)];
    if (HasLocomotionCycles())
    {
        Pose.Walk = Member->Cycles[0].Sequence;
        Pose.Run = Member->Cycles[1].Sequence;
        Pose.WalkTime = CycleTime(Member->Cycles[0]);
        Pose.RunTime = CycleTime(Member->Cycles[1]);
        Pose.RunAlpha = RunAlpha;
        Pose.LocomotionWeight = LocomotionWeight;
    }
    if (!IsAcrobaticBusy())
    {
        return Pose;
    }
    const int32 Take = static_cast<int32>(CurrentMove);
    Pose.Move = Member->Takes[Take];
    Pose.Anchor = Member->Anchors[Take];
    Pose.MoveTime = GetAcrobaticTime();
    if (bPerforming)
    {
        Pose.MoveWeight = BlendInSeconds > 0.0f ? FMath::Clamp(Pose.MoveTime / BlendInSeconds, 0.0f, 1.0f) : 1.0f;
    }
    else
    {
        Pose.MoveWeight = BlendOutSeconds > 0.0f ? FMath::Clamp(RecoveryRemaining / BlendOutSeconds, 0.0f, 1.0f) : 0.0f;
    }
    return Pose;
}

bool AABFuriousFiveExplorer::CanJumpInternal_Implementation() const
{
    return !bPerforming && Super::CanJumpInternal_Implementation();
}

bool AABFuriousFiveExplorer::IsMoveInputIgnored() const
{
    return bPerforming || Super::IsMoveInputIgnored();
}

void AABFuriousFiveExplorer::BuildPartyMapping()
{
    PartyMapping = NewObject<UInputMappingContext>(this);
    const FKey TakeKeys[FuriousTakeCount][2] = {
        {EKeys::One, EKeys::Gamepad_FaceButton_Right},
        {EKeys::Two, EKeys::Gamepad_FaceButton_Top},
        {EKeys::Three, EKeys::Gamepad_RightTrigger},
    };
    for (int32 Take = 0; Take < FuriousTakeCount; ++Take)
    {
        TakeActions[Take] = NewObject<UInputAction>(this);
        PartyMapping->MapKey(TakeActions[Take], TakeKeys[Take][0]);
        PartyMapping->MapKey(TakeActions[Take], TakeKeys[Take][1]);
    }
    PreviousMemberAction = NewObject<UInputAction>(this);
    NextMemberAction = NewObject<UInputAction>(this);
    PartyMapping->MapKey(PreviousMemberAction, EKeys::Q);
    PartyMapping->MapKey(PreviousMemberAction, EKeys::Gamepad_LeftShoulder);
    PartyMapping->MapKey(NextMemberAction, EKeys::R);
    PartyMapping->MapKey(NextMemberAction, EKeys::Gamepad_RightShoulder);
    RunAction = NewObject<UInputAction>(this);
    PartyMapping->MapKey(RunAction, EKeys::LeftShift);
    PartyMapping->MapKey(RunAction, EKeys::RightShift);
    RunToggleAction = NewObject<UInputAction>(this);
    PartyMapping->MapKey(RunToggleAction, EKeys::Gamepad_LeftThumbstick);
}

void AABFuriousFiveExplorer::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
    Super::SetupPlayerInputComponent(PlayerInputComponent);
    UEnhancedInputComponent* Enhanced = Cast<UEnhancedInputComponent>(PlayerInputComponent);
    APlayerController* Player = Cast<APlayerController>(GetController());
    if (!Enhanced || !Player || !Player->GetLocalPlayer())
    {
        return;
    }
    if (!PartyMapping)
    {
        BuildPartyMapping();
    }
    if (auto* Subsystem = Player->GetLocalPlayer()->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
    {
        if (PartySubsystem.IsValid() && PartySubsystem.Get() != Subsystem)
        {
            PartySubsystem->RemoveMappingContext(PartyMapping);
        }
        Subsystem->AddMappingContext(PartyMapping, 1);
        PartySubsystem = Subsystem;
    }
    Enhanced->BindAction(TakeActions[0], ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnCartwheel);
    Enhanced->BindAction(TakeActions[1], ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnMacacoSide);
    Enhanced->BindAction(TakeActions[2], ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnAuToRole);
    Enhanced->BindAction(PreviousMemberAction, ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnPreviousMember);
    Enhanced->BindAction(NextMemberAction, ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnNextMember);
    Enhanced->BindAction(RunAction, ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnRunPressed);
    Enhanced->BindAction(RunAction, ETriggerEvent::Completed, this, &AABFuriousFiveExplorer::OnRunReleased);
    Enhanced->BindAction(RunAction, ETriggerEvent::Canceled, this, &AABFuriousFiveExplorer::OnRunReleased);
    Enhanced->BindAction(RunToggleAction, ETriggerEvent::Started, this, &AABFuriousFiveExplorer::ToggleRun);
}

void AABFuriousFiveExplorer::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (PartySubsystem.IsValid())
    {
        PartySubsystem->RemoveMappingContext(PartyMapping);
    }
    Super::EndPlay(EndPlayReason);
}

#undef LOCTEXT_NAMESPACE
