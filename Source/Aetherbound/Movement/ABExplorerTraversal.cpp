#include "ABExplorer.h"

#include "../Core/ABPlayerController.h"
#include "../World/ABTraversalLadder.h"
#include "../World/ABTraversalLift.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"

#define LOCTEXT_NAMESPACE "ABExplorerTraversal"

namespace
{
constexpr double ClimbSpeed = 210.0;
constexpr double MantleSpeed = 530.0;
constexpr double MinLedgeRise = 55.0;
constexpr double MaxLedgeRise = 165.0;
constexpr double FloorClearance = 2.4;
constexpr double EndpointTolerance = 1.0;
}

FVector AABExplorer::CapsuleAt(const FVector& Feet) const
{
    return Feet + FVector::UpVector * (GetSimpleCollisionHalfHeight() + FloorClearance);
}

bool AABExplorer::SweepCapsule(const FVector& Start, const FVector& End, FHitResult& Hit) const
{
    const UCapsuleComponent* Capsule = GetCapsuleComponent();
    return GetWorld()->SweepSingleByChannel(Hit, Start, End, FQuat::Identity,
        Capsule->GetCollisionObjectType(), Capsule->GetCollisionShape(),
        FCollisionQueryParams(SCENE_QUERY_STAT(TraversalCapsule), false, this),
        FCollisionResponseParams(Capsule->GetCollisionResponseToChannels()));
}

bool AABExplorer::HasLanding(const FVector& Center) const
{
    FHitResult Ground;
    return SweepCapsule(Center, Center - FVector::UpVector * 16.0, Ground) &&
        GetCharacterMovement()->IsWalkable(Ground);
}

AABTraversalLadder* AABExplorer::FindLadder(bool& bUpper) const
{
    if (!GetCharacterMovement()->IsMovingOnGround())
    {
        return nullptr;
    }

    AABTraversalLadder* Nearest = nullptr;
    double DistanceSquared = FMath::Square(110.0);
    for (AABTraversalLadder* Ladder : TActorRange<AABTraversalLadder>(GetWorld()))
    {
        for (const bool bTop : {false, true})
        {
            const FVector Offset = GetActorLocation() - CapsuleAt(Ladder->Landing(bTop));
            if (FMath::Abs(Offset.Z) <= 25.0 && Offset.SizeSquared2D() < DistanceSquared)
            {
                DistanceSquared = Offset.SizeSquared2D();
                Nearest = Ladder;
                bUpper = bTop;
            }
        }
    }
    return Nearest;
}

FText AABExplorer::GetTraversalPrompt() const
{
    if (IsOnLadder())
    {
        return LOCTEXT("Climb", "W / S or left stick   Climb");
    }
    bool bUpper = false;
    if (FindLadder(bUpper))
    {
        return bUpper ? LOCTEXT("LadderDown", "E / West button   Descend ladder")
                      : LOCTEXT("LadderUp", "E / West button   Climb ladder");
    }
    for (const AABTraversalLift* Lift : TActorRange<AABTraversalLift>(GetWorld()))
    {
        const FText Prompt = Lift->Prompt(*this);
        if (!Prompt.IsEmpty())
        {
            return Prompt;
        }
    }
    return FText::GetEmpty();
}

bool AABExplorer::InteractWithTraversal()
{
    if (IsMantling())
    {
        return true;
    }
    if (const AABTraversalLadder* Ladder = ActiveLadder.Get())
    {
        const bool bUpper = GetActorLocation().Z - Ladder->GetActorLocation().Z > Ladder->Rise * 0.5;
        if (FMath::Abs(GetActorLocation().Z - CapsuleAt(Ladder->ClimbPoint(bUpper)).Z) <= EndpointTolerance)
        {
            Dismount(*Ladder, bUpper);
        }
        return true;
    }

    bool bUpper = false;
    if (AABTraversalLadder* Ladder = FindLadder(bUpper))
    {
        const FVector Mount = CapsuleAt(Ladder->ClimbPoint(bUpper));
        FHitResult Hit;
        if (!SweepCapsule(GetActorLocation(), Mount, Hit))
        {
            BeginTraversal();
            SetActorLocation(Mount, true);
            SetActorRotation(Ladder->GetActorRotation());
            ActiveLadder = Ladder;
        }
        return true;
    }

    for (AABTraversalLift* Lift : TActorRange<AABTraversalLift>(GetWorld()))
    {
        if (Lift->TryUse(*this))
        {
            return true;
        }
    }
    return false;
}

void AABExplorer::BeginTraversal()
{
    ReleaseMove();
    ConsumeMovementInputVector();
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->StopMovementImmediately();
    Movement->SetMovementMode(MOVE_Flying);
}

void AABExplorer::EndTraversal(bool bGrounded)
{
    ActiveLadder.Reset();
    bMantling = false;
    ReleaseMove();
    GetCharacterMovement()->SetMovementMode(bGrounded ? MOVE_Walking : MOVE_Falling);
}

void AABExplorer::Dismount(const AABTraversalLadder& Ladder, bool bUpper)
{
    const FVector Position = CapsuleAt(Ladder.Landing(bUpper));
    FHitResult Hit;
    if (HasLanding(Position) && !SweepCapsule(GetActorLocation(), Position, Hit))
    {
        SetActorLocation(Position, true);
        EndTraversal(true);
    }
}

void AABExplorer::OnJumpStarted()
{
    if (AABPlayerController* Player = Cast<AABPlayerController>(GetController()); Player && Player->ConfirmPartyFromJump())
    {
        return;
    }
    if (!IsOnLadder() && !IsMantling() && !TryMantle())
    {
        Jump();
    }
}

bool AABExplorer::TryMantle()
{
    const UCharacterMovementComponent* Movement = GetCharacterMovement();
    if (!Movement->IsMovingOnGround() && !Movement->IsFalling())
    {
        return false;
    }

    const FVector Forward = GetActorForwardVector().GetSafeNormal2D();
    const FVector Start = GetActorLocation();
    const double HalfHeight = GetSimpleCollisionHalfHeight();
    const double Radius = GetCapsuleComponent()->GetScaledCapsuleRadius();
    const FVector Feet = Start - FVector::UpVector * HalfHeight;
    const FVector Probe = Feet + FVector::UpVector * 42.0;
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(LedgeProbe), false, this);
    FHitResult Face, Top;
    const ECollisionChannel Channel = GetCapsuleComponent()->GetCollisionObjectType();
    if (!GetWorld()->LineTraceSingleByChannel(Face, Probe, Probe + Forward * (Radius + 65.0), Channel, Query) ||
        FVector::DotProduct(Face.ImpactNormal, Forward) > -0.35)
    {
        return false;
    }

    const FVector OverLedge(Face.ImpactPoint.X, Face.ImpactPoint.Y, Feet.Z);
    const FVector Drop = OverLedge + Forward * (Radius + 12.0);
    if (!GetWorld()->LineTraceSingleByChannel(Top, Drop + FVector::UpVector * (MaxLedgeRise + 1.0),
        Drop + FVector::UpVector * MinLedgeRise, Channel, Query) || !Movement->IsWalkable(Top))
    {
        return false;
    }

    const FVector Destination = CapsuleAt(Top.ImpactPoint);
    const FVector Peak(Start.X, Start.Y, Destination.Z);
    FHitResult Clearance;
    if (SweepCapsule(Start, Peak, Clearance) || SweepCapsule(Peak, Destination, Clearance) || !HasLanding(Destination))
    {
        return false;
    }

    BeginTraversal();
    MantlePeak = Peak;
    MantleTarget = Destination;
    bMantling = true;
    return true;
}

void AABExplorer::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (const AABTraversalLadder* Ladder = ActiveLadder.Get())
    {
        const FVector Lower = CapsuleAt(Ladder->ClimbPoint(false));
        const FVector Upper = CapsuleAt(Ladder->ClimbPoint(true));
        FVector Next = GetActorLocation();
        Next.Z = FMath::Clamp(Next.Z + ClimbInput * ClimbSpeed * DeltaSeconds, Lower.Z, Upper.Z);
        SetActorLocation(Next, true);

        const double Height = GetActorLocation().Z;
        if (ClimbInput > 0 && Height >= Upper.Z - EndpointTolerance)
        {
            Dismount(*Ladder, true);
        }
        else if (ClimbInput < 0 && Height <= Lower.Z + EndpointTolerance)
        {
            Dismount(*Ladder, false);
        }
    }
    else if (bMantling)
    {
        const FVector Current = GetActorLocation();
        const FVector Goal = Current.Z < MantlePeak.Z - UE_KINDA_SMALL_NUMBER ? MantlePeak : MantleTarget;
        const FVector Next = FMath::VInterpConstantTo(Current, Goal, DeltaSeconds, MantleSpeed);
        FHitResult Hit;
        SetActorLocation(Next, true, &Hit);
        if (Hit.bBlockingHit || GetActorLocation().Equals(MantleTarget, 0.2))
        {
            EndTraversal(HasLanding(GetActorLocation()));
        }
    }
    else if (ActiveLadder.IsStale())
    {
        EndTraversal(false);
    }
}

#undef LOCTEXT_NAMESPACE
