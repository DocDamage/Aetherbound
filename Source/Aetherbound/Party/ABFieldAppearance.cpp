#include "ABFieldAppearance.h"

#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "../Movement/ABExplorer.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/CharacterMovementComponent.h"

bool UABFieldAppearance::Apply(const FABFuriousFiveMember& Member)
{
    if (MemberId == Member.MemberId && !MemberId.IsNone())
    {
        return true;
    }
    AABExplorer* Explorer = Cast<AABExplorer>(GetOwner());
    USkeletalMesh* Mesh = Member.Mesh.LoadSynchronous();
    UAnimSequence* NewStance = Member.Cartwheel.LoadSynchronous();
    UAnimSequence* NewWalk = Member.Walk.LoadSynchronous();
    UAnimSequence* NewRun = Member.Run.LoadSynchronous();
    if (!Explorer || !Mesh || !NewStance || NewStance->GetSkeleton() != Mesh->GetSkeleton())
    {
        return false;
    }

    const FBoxSphereBounds Bounds = Mesh->GetImportedBounds();
    const float DisplayScale = FMath::Min(1.0f, 196.0f / FMath::Max(static_cast<float>(Bounds.BoxExtent.Z * 2.0), 1.0f));
    const float Bottom = Bounds.Origin.Z - Bounds.BoxExtent.Z;
    USkeletalMeshComponent* Visual = Explorer->GetMesh();
    const FVector Offset(0.0, 0.0, -Explorer->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()
        - Bottom * DisplayScale - 2.2f);
    const FRotator Rotation(0.0, -90.0, 0.0);

    // Match the animation stride to the shared pawn's motion. Different rigs never change the pawn's speed.
    if (NewWalk && NewRun &&
        AABFuriousFiveExplorer::SampleLocomotionCycle(*NewWalk, *Mesh, WalkSpeed, WalkPhaseOffset) &&
        AABFuriousFiveExplorer::SampleLocomotionCycle(*NewRun, *Mesh, RunSpeed, RunPhaseOffset))
    {
        Walk = NewWalk;
        Run = NewRun;
        WalkSpeed *= DisplayScale;
        RunSpeed *= DisplayScale;
    }
    else
    {
        Walk = nullptr;
        Run = nullptr;
    }
    Stance = NewStance;
    Phase = RunAlpha = LocomotionWeight = 0.0f;
    PreviousLocation.Reset();
    MemberId = Member.MemberId;
    Visual->SetSkeletalMeshAsset(Mesh);
    Visual->SetRelativeLocationAndRotation(Offset, Rotation);
    Visual->SetRelativeScale3D(FVector(DisplayScale));
    Explorer->CacheInitialMeshOffset(Offset, Rotation);
    Visual->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    Visual->SetAnimInstanceClass(UABFuriousFiveAnimInstance::StaticClass());
    return true;
}

FABAcrobaticPose UABFieldAppearance::UpdatePose(float DeltaSeconds)
{
    FABAcrobaticPose Pose;
    Pose.Stance = Stance;
    const AABExplorer* Explorer = Cast<AABExplorer>(GetOwner());
    if (!Explorer || !Walk || !Run)
    {
        return Pose;
    }
    const FVector Location = Explorer->GetActorLocation();
    const double Covered = PreviousLocation.IsSet() ? FVector::Dist2D(Location, PreviousLocation.GetValue()) : 0.0;
    PreviousLocation = Location;
    const bool bGrounded = Explorer->GetCharacterMovement()->IsMovingOnGround();
    const float Speed = bGrounded ? static_cast<float>(Explorer->GetVelocity().Size2D()) : 0.0f;
    const float TargetBlend = FMath::Clamp((Speed - WalkSpeed) / FMath::Max(RunSpeed - WalkSpeed, 1.0f), 0.0f, 1.0f);
    const float TargetWeight = FMath::Clamp(Speed / FMath::Max(0.3f * WalkSpeed, 1.0f), 0.0f, 1.0f);
    RunAlpha = FMath::FInterpTo(RunAlpha, TargetBlend, DeltaSeconds, 10.0f);
    LocomotionWeight = FMath::FInterpTo(LocomotionWeight, TargetWeight, DeltaSeconds, 10.0f);
    const float Stride = FMath::Lerp(WalkSpeed * Walk->GetPlayLength(), RunSpeed * Run->GetPlayLength(), RunAlpha);
    if (bGrounded && Covered < 300.0 && Stride > UE_SMALL_NUMBER)
    {
        Phase = FMath::Frac(Phase + static_cast<float>(Covered) / Stride);
    }
    Pose.Walk = Walk;
    Pose.Run = Run;
    Pose.WalkTime = FMath::Frac(Phase + WalkPhaseOffset) * Walk->GetPlayLength();
    Pose.RunTime = FMath::Frac(Phase + RunPhaseOffset) * Run->GetPlayLength();
    Pose.RunAlpha = RunAlpha;
    Pose.LocomotionWeight = LocomotionWeight;
    return Pose;
}
