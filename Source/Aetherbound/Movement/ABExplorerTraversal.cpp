#include "ABExplorer.h"

#include "../Audio/ABAudioSubsystem.h"
#include "../Core/ABPlayerController.h"
#include "../World/ABClimbableLedge.h"
#include "../World/ABTraversalLadder.h"
#include "../World/ABTraversalLift.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"

#define LOCTEXT_NAMESPACE "ABExplorerTraversal"

namespace
{
constexpr double ClimbSpeed = 143.0;
constexpr double MantleSpeed = 530.0;
constexpr double MinLedgeRise = 55.0;
constexpr double MaxLedgeRise = 165.0;
constexpr double FloorClearance = 2.4;
constexpr double EndpointTolerance = 1.0;
constexpr double LedgeHangBelowLip = 66.0;
constexpr double ShimmyDistance = 52.0;
constexpr double HandSpread = 26.0;
constexpr double EdgeMargin = 40.0;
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
    if (const AABClimbableLedge* Ledge = ActiveLedge.Get())
    {
        if (TraversalStep.Take == EABTraversalTake::LedgeMantle)
        {
            return LOCTEXT("ClimbingLedge", "Climbing ledge");
        }
        FVector Corner, End;
        return FindMantleLanding(*Ledge, Corner, End)
            ? LOCTEXT("HangControls", "A / D Shimmy   W / Space Climb   S / E Drop")
            : LOCTEXT("BlockedLedgeControls", "A / D Shimmy to an opening   S / E Drop");
    }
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
    double Side = 0.0;
    if (FindLedge(Side, bUpper))
    {
        return bUpper ? LOCTEXT("LowerLedge", "E / West button   Lower to ledge")
                      : LOCTEXT("GrabLedge", "E / West button   Grab ledge");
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
    if (IsMantling() || TraversalStep.Take != EABTraversalTake::None)
    {
        return true;
    }
    if (IsOnLedge())
    {
        ReleaseLedge();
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
            SetActorRotation(Ladder->GetActorRotation());
            ActiveLadder = Ladder;
            LastClimbDirection = 0.0;
            StartTraversalStep(bUpper ? EABTraversalTake::LadderMountTop : EABTraversalTake::LadderMountBottom,
                Mount, bUpper ? 0.68 : 0.45);
            PlayTraversalSound(true);
        }
        return true;
    }

    if (TryLedge())
    {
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
    JumpStartHeight.Reset();
    ReleaseMove();
    ConsumeMovementInputVector();
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->StopMovementImmediately();
    Movement->SetMovementMode(MOVE_Flying);
    TraversalClock = 0.0;
    ReleasedTime = 0.0;
}

void AABExplorer::EndTraversal(bool bGrounded)
{
    ActiveLadder.Reset();
    ActiveLedge.Reset();
    TraversalStep = FTraversalStep();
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
        StartTraversalStep(bUpper ? EABTraversalTake::LadderDismountTop : EABTraversalTake::LadderDismountBottom,
            Position, bUpper ? 0.71 : 0.46);
    }
}

void AABExplorer::OnJumpStarted()
{
    if (AABPlayerController* Player = Cast<AABPlayerController>(GetController()); Player && Player->ConfirmPartyFromJump())
    {
        return;
    }
    if (IsOnLedge())
    {
        if (TraversalStep.Take == EABTraversalTake::None)
        {
            ClimbOverLedge();
        }
        return;
    }
    if (!IsTraversing() && !TryMantle())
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

FVector AABExplorer::LedgeHangAt(const AABClimbableLedge& Ledge, double Side) const
{
    return Ledge.Lip(Side) - Ledge.GetActorForwardVector() * (GetCapsuleComponent()->GetScaledCapsuleRadius() + 9.0)
        - FVector::UpVector * LedgeHangBelowLip;
}

const AABClimbableLedge* AABExplorer::FindLedge(double& Side, bool& bUpper) const
{
    const UCharacterMovementComponent* Movement = GetCharacterMovement();
    if (!Movement->IsMovingOnGround() && !Movement->IsFalling())
    {
        return nullptr;
    }
    const FVector Origin = GetActorLocation();
    const double Feet = Origin.Z - GetSimpleCollisionHalfHeight();
    const AABClimbableLedge* Best = nullptr;
    double BestDistance = TNumericLimits<double>::Max();
    for (const AABClimbableLedge* Ledge : TActorRange<AABClimbableLedge>(GetWorld()))
    {
        const FVector Delta = Origin - Ledge->GetActorLocation();
        const double Across = Delta | Ledge->GetActorRightVector();
        const double Depth = Delta | Ledge->GetActorForwardVector();
        const double Rise = Ledge->GetActorLocation().Z - Feet;
        const bool bTop = Movement->IsMovingOnGround() && FMath::Abs(Rise) < 15.0 && Depth >= 36.0 && Depth <= 153.0;
        const bool bBottom = Rise >= 107.0 && Rise <= 242.0 && Depth >= -129.0 && Depth <= -30.0;
        if ((!bTop && !bBottom) || FMath::Abs(Across) > Ledge->HalfWidth - EdgeMargin + 9.0)
        {
            continue;
        }
        const double Distance = FMath::Abs(Depth);
        if (Distance < BestDistance)
        {
            Best = Ledge;
            BestDistance = Distance;
            Side = FMath::Clamp(Across, -Ledge->HalfWidth + EdgeMargin, Ledge->HalfWidth - EdgeMargin);
            bUpper = bTop;
        }
    }
    return Best;
}

bool AABExplorer::TryLedge()
{
    bool bUpper = false;
    double Side = 0.0;
    const AABClimbableLedge* Ledge = FindLedge(Side, bUpper);
    if (!Ledge)
    {
        return false;
    }
    const FVector Hang = LedgeHangAt(*Ledge, Side);
    const FVector Origin = GetActorLocation();
    const FVector Corner(Hang.X, Hang.Y, Origin.Z);
    FHitResult Hit;
    if (SweepCapsule(Origin, Corner, Hit) || SweepCapsule(Corner, Hang, Hit))
    {
        return true;
    }
    // Do not suspend a character from an authored marker whose wall is missing.
    const FVector Toward = Ledge->GetActorForwardVector();
    if (!GetWorld()->LineTraceSingleByChannel(Hit, Hang, Hang + Toward * 82.0,
        GetCapsuleComponent()->GetCollisionObjectType(), FCollisionQueryParams(SCENE_QUERY_STAT(LedgeFace), false, this)) ||
        (Hit.ImpactNormal | Toward) > -0.45)
    {
        return true;
    }
    BeginTraversal();
    SetActorRotation(FRotator(0.0, Toward.Rotation().Yaw, 0.0));
    ActiveLedge = Ledge;
    LedgeSide = Side;
    StartTraversalStep(bUpper ? EABTraversalTake::LedgeLower : EABTraversalTake::LedgeCatch,
        Corner, Hang, bUpper ? 0.93 : 0.53);
    PlayTraversalSound(true);
    return true;
}

bool AABExplorer::FindMantleLanding(const AABClimbableLedge& Ledge, FVector& Corner, FVector& End) const
{
    const FVector Position = GetActorLocation();
    End = CapsuleAt(Ledge.Lip(LedgeSide) + Ledge.GetActorForwardVector() * Ledge.LandingDepth);
    Corner = FVector(Position.X, Position.Y, End.Z);
    FHitResult Hit;
    return HasLanding(End) && !SweepCapsule(Position, Corner, Hit) && !SweepCapsule(Corner, End, Hit);
}

void AABExplorer::ClimbOverLedge()
{
    if (const AABClimbableLedge* Ledge = ActiveLedge.Get())
    {
        FVector Corner, End;
        if (FindMantleLanding(*Ledge, Corner, End))
        {
            StartTraversalStep(EABTraversalTake::LedgeMantle, Corner, End, 1.11);
        }
    }
}

void AABExplorer::ReleaseLedge()
{
    EndTraversal(false);
    ReleasedTime = 0.001;
    PlayTraversalSound(false);
}

void AABExplorer::TickLedge()
{
    const AABClimbableLedge& Ledge = *ActiveLedge.Get();
    if (TraversalInput.Y > 0.50)
    {
        ClimbOverLedge();
        return;
    }
    if (TraversalInput.Y < -0.56)
    {
        ReleaseLedge();
        return;
    }
    if (FMath::Abs(TraversalInput.X) < 0.25)
    {
        return;
    }
    const bool bRight = TraversalInput.X > 0;
    const double Limit = Ledge.HalfWidth - EdgeMargin;
    const double Destination = FMath::Clamp(LedgeSide + (bRight ? ShimmyDistance : -ShimmyDistance), -Limit, Limit);
    const FVector End = LedgeHangAt(Ledge, Destination);
    FHitResult Hit;
    if (FMath::Abs(Destination - LedgeSide) > 1.0 && !SweepCapsule(GetActorLocation(), End, Hit))
    {
        LedgeStepStart = LedgeSide;
        LedgeSide = Destination;
        StartTraversalStep(bRight ? EABTraversalTake::LedgeShimmyRight : EABTraversalTake::LedgeShimmyLeft, End, 0.65);
    }
}

void AABExplorer::StartTraversalStep(EABTraversalTake Take, const FVector& End, double Seconds)
{
    StartTraversalStep(Take, GetActorLocation(), End, Seconds);
}

void AABExplorer::StartTraversalStep(EABTraversalTake Take, const FVector& Corner, const FVector& End, double Seconds)
{
    const FVector Start = GetActorLocation();
    const double ToCorner = FVector::Distance(Start, Corner);
    const double Length = ToCorner + FVector::Distance(Corner, End);
    TraversalStep = {Take, Start, Corner, End, Length > UE_SMALL_NUMBER ? ToCorner / Length : 0.0, Seconds, 0.0};
}

void AABExplorer::TickTraversalStep(float DeltaSeconds)
{
    TraversalStep.Elapsed = FMath::Min(TraversalStep.Elapsed + DeltaSeconds, TraversalStep.Seconds);
    const double Alpha = FMath::SmoothStep(0.0, 1.0, TraversalStep.Elapsed / TraversalStep.Seconds);
    const double Junction = TraversalStep.Junction;
    if (Junction > 0.0 && Junction < 1.0 && Alpha >= Junction)
    {
        // Complete the first leg before moving across the lip, even if a long frame crosses the corner.
        const double PreviousAlpha = FMath::SmoothStep(0.0, 1.0,
            FMath::Clamp((TraversalStep.Elapsed - DeltaSeconds) / TraversalStep.Seconds, 0.0, 1.0));
        if (PreviousAlpha < Junction)
        {
            FHitResult CornerHit;
            SetActorLocation(TraversalStep.Corner, true, &CornerHit);
            if (CornerHit.bBlockingHit)
            {
                EndTraversal(HasLanding(GetActorLocation()));
                return;
            }
        }
    }
    const FVector Next = Alpha < Junction
        ? FMath::Lerp(TraversalStep.Start, TraversalStep.Corner, Alpha / Junction)
        : FMath::Lerp(TraversalStep.Corner, TraversalStep.End, (Alpha - Junction) / FMath::Max(1.0 - Junction, UE_SMALL_NUMBER));
    FHitResult Hit;
    SetActorLocation(Next, true, &Hit);
    if (Hit.bBlockingHit)
    {
        EndTraversal(HasLanding(GetActorLocation()));
        return;
    }
    if (TraversalStep.Elapsed < TraversalStep.Seconds)
    {
        return;
    }
    const EABTraversalTake Finished = TraversalStep.Take;
    TraversalStep = FTraversalStep();
    if (Finished == EABTraversalTake::LedgeMantle || Finished == EABTraversalTake::LadderDismountTop ||
        Finished == EABTraversalTake::LadderDismountBottom)
    {
        EndTraversal(HasLanding(GetActorLocation()));
        PlayTraversalSound(false);
    }
}

void AABExplorer::TickLadder(float DeltaSeconds)
{
    const AABTraversalLadder& Ladder = *ActiveLadder.Get();
    const double Lower = CapsuleAt(Ladder.ClimbPoint(false)).Z;
    const double Upper = CapsuleAt(Ladder.ClimbPoint(true)).Z;
    const double Input = TraversalInput.Y;
    if (FMath::IsNearlyZero(Input))
    {
        LastClimbDirection = 0.0;
        return;
    }
    const double InitialHeight = GetActorLocation().Z;
    FVector Next = GetActorLocation();
    Next.Z = FMath::Clamp(Next.Z + Input * ClimbSpeed * DeltaSeconds, Lower, Upper);
    SetActorLocation(Next, true);
    const double Height = GetActorLocation().Z;
    if (!FMath::IsNearlyEqual(Height, InitialHeight, 0.03))
    {
        LastClimbDirection = FMath::Sign(Input);
        if (FMath::FloorToInt((InitialHeight - Lower) / Ladder.RungSpacing) !=
            FMath::FloorToInt((Height - Lower) / Ladder.RungSpacing))
        {
            PlayTraversalSound(true);
        }
    }
    if (Input > 0 && Height >= Upper - EndpointTolerance)
    {
        Dismount(Ladder, true);
    }
    else if (Input < 0 && Height <= Lower + EndpointTolerance)
    {
        Dismount(Ladder, false);
    }
}

FABTraversalPose AABExplorer::GetTraversalPose() const
{
    FABTraversalPose Pose;
    if (TraversalStep.Take != EABTraversalTake::None)
    {
        Pose.Take = TraversalStep.Take;
        Pose.Phase = static_cast<float>(TraversalStep.Elapsed / TraversalStep.Seconds);
    }
    if (const AABTraversalLadder* Ladder = ActiveLadder.Get())
    {
        if (Pose.Take == EABTraversalTake::None)
        {
            const double Height = GetActorLocation().Z - CapsuleAt(Ladder->ClimbPoint(false)).Z;
            const double Step = LastClimbDirection < 0 ? (Ladder->Rise - Height) / Ladder->RungSpacing
                                                       : Height / Ladder->RungSpacing;
            const bool bLeft = (FMath::FloorToInt(Step) % 2) == 0;
            if (LastClimbDirection == 0.0)
            {
                Pose.Take = EABTraversalTake::LadderIdle;
                Pose.Phase = static_cast<float>(FMath::Frac(TraversalClock / 2.0));
            }
            else
            {
                Pose.Take = LastClimbDirection < 0
                    ? (bLeft ? EABTraversalTake::LadderDownLeft : EABTraversalTake::LadderDownRight)
                    : (bLeft ? EABTraversalTake::LadderUpLeft : EABTraversalTake::LadderUpRight);
                Pose.Phase = static_cast<float>(FMath::Frac(Step));
            }
            Pose.ContactWeight = 1.0f;
        }
        Pose.Toward = Ladder->GetActorForwardVector();
        Pose.Plane = Ladder->GetActorLocation() + Pose.Toward * Ladder->GripDepth + FVector::UpVector * Ladder->FirstRungHeight;
        Pose.RungSpacing = Ladder->RungSpacing;
        Pose.LastRungZ = Pose.Plane.Z + FMath::FloorToDouble((Ladder->Rise - Ladder->FirstRungHeight) /
            Ladder->RungSpacing) * Ladder->RungSpacing;
        Pose.HalfGripWidth = Ladder->HalfGripWidth;
        Pose.UpperHandrailEndZ = Ladder->HandrailExtension > 0.0 ?
            Ladder->ClimbPoint(true).Z + Ladder->HandrailExtension : Pose.LastRungZ;
    }
    else if (const AABClimbableLedge* Ledge = ActiveLedge.Get())
    {
        if (Pose.Take == EABTraversalTake::None)
        {
            Pose.Take = EABTraversalTake::LedgeHang;
            Pose.Phase = static_cast<float>(FMath::Frac(TraversalClock / 4.72));
        }
        const bool bRight = Pose.Take == EABTraversalTake::LedgeShimmyRight;
        const bool bShimmy = bRight || Pose.Take == EABTraversalTake::LedgeShimmyLeft;
        if (bShimmy || Pose.Take == EABTraversalTake::LedgeHang)
        {
            Pose.ContactWeight = 1.0f;
            Pose.Toward = Ledge->GetActorForwardVector();
            for (int32 Hand = 0; Hand < 2; ++Hand)
            {
                const bool bLead = (Hand == 1) == bRight;
                const double HandAlpha = bLead ? FMath::SmoothStep(0.0f, 0.49f, Pose.Phase)
                                                : FMath::SmoothStep(0.46f, 0.97f, Pose.Phase);
                const double Side = bShimmy ? FMath::Lerp(LedgeStepStart, LedgeSide, HandAlpha) : LedgeSide;
                Pose.LedgeHands[Hand] = Ledge->Lip(Side + (Hand == 0 ? -HandSpread : HandSpread));
            }
        }
    }
    else if (ReleasedTime > 0.0)
    {
        Pose.Take = EABTraversalTake::LedgeRelease;
        Pose.Phase = static_cast<float>(FMath::Min(ReleasedTime / 0.68, 1.0));
    }
    return Pose;
}

void AABExplorer::PlayTraversalSound(bool bGrab) const
{
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->PlayEffect(TEXT("Movements"), bGrab ? TEXT("footstep_in_boots") : TEXT("heavy_step"),
            GetActorLocation(), bGrab ? 0.34f : 0.43f);
    }
}

void AABExplorer::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateFallRecovery();
    TraversalClock += DeltaSeconds;
    if (ReleasedTime > 0.0)
    {
        ReleasedTime = GetCharacterMovement()->IsMovingOnGround() ? 0.0 : ReleasedTime + DeltaSeconds;
    }
    if (ActiveLadder.IsStale() || ActiveLedge.IsStale())
    {
        EndTraversal(false);
    }
    else if (TraversalStep.Take != EABTraversalTake::None)
    {
        TickTraversalStep(DeltaSeconds);
    }
    else if (IsOnLadder())
    {
        TickLadder(DeltaSeconds);
    }
    else if (IsOnLedge())
    {
        TickLedge();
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
}

#undef LOCTEXT_NAMESPACE
