#include "ABExplorer.h"

#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerStart.h"
#include "GameFramework/WorldSettings.h"

namespace
{
constexpr double MaxUncontrolledDrop = 700.0;
constexpr double ArrivalFloorSearch = 160.0;
constexpr double SafeJumpDrop = 125.0;
}

void AABExplorer::OnJumped_Implementation()
{
    Super::OnJumped_Implementation();
    if (GetCharacterMovement()->bCanWalkOffLedges == false && !JumpStartHeight.IsSet())
    {
        JumpStartHeight = GetActorLocation().Z;
    }
}

bool AABExplorer::CanSteerJumpToward(const FVector& Direction) const
{
    const UCharacterMovementComponent* Movement = GetCharacterMovement();
    if (!JumpStartHeight.IsSet() || !Movement->IsFalling() || Direction.SizeSquared2D() < UE_KINDA_SMALL_NUMBER)
    {
        return true;
    }

    const double Reach = GetSimpleCollisionRadius() + FMath::Max(24.0, Movement->Velocity.Size2D() * 0.16);
    FVector Probe = GetActorLocation() + Direction.GetSafeNormal2D() * Reach;
    Probe.Z = JumpStartHeight.GetValue();
    FHitResult Floor;
    return SweepCapsule(Probe + FVector::UpVector * Movement->MaxStepHeight,
        Probe - FVector::UpVector * SafeJumpDrop, Floor) && Movement->IsWalkable(Floor);
}

void AABExplorer::UpdateFallRecovery()
{
    if (!IsPlayerControlled() || !HasAuthority())
    {
        return;
    }

    UCharacterMovementComponent* Movement = GetCharacterMovement();
    const double Height = GetActorLocation().Z;
    if (Movement->IsFalling())
    {
        if (!CanSteerJumpToward(Movement->Velocity))
        {
            Movement->Velocity.X = 0;
            Movement->Velocity.Y = 0;
            ConsumeMovementInputVector();
        }
        FallStartHeight = FMath::Max(FallStartHeight.Get(Height), Height);
        if (FallStartHeight.GetValue() - Height >= MaxUncontrolledDrop)
        {
            RecoverFromFall();
        }
        return;
    }

    FallStartHeight.Reset();
    JumpStartHeight.Reset();
    const UPrimitiveComponent* Base = Cast<UPrimitiveComponent>(GetMovementBaseObject());
    if (Movement->IsMovingOnGround() && Movement->CurrentFloor.IsWalkableFloor() &&
        !Movement->CurrentFloor.bLineTrace && Base && Base->Mobility == EComponentMobility::Static)
    {
        SafeGround = GetActorTransform();
    }
}

bool AABExplorer::CheckStillInWorld()
{
    const AWorldSettings* Settings = GetWorld()->GetWorldSettings();
    if (IsPlayerControlled() && HasAuthority() && Settings->AreWorldBoundsChecksEnabled())
    {
        const FBox Bounds = GetCapsuleComponent()->Bounds.GetBox();
        if (GetActorLocation().Z < Settings->KillZ ||
            Bounds.Min.GetAbsMax() > HALF_WORLD_MAX || Bounds.Max.GetAbsMax() > HALF_WORLD_MAX)
        {
            return RecoverFromFall();
        }
    }
    return Super::CheckStillInWorld();
}

void AABExplorer::FellOutOfWorld(const UDamageType& DamageType)
{
    // Kill volumes can call this directly, independently of the movement bounds check.
    if (IsPlayerControlled() && HasAuthority())
    {
        RecoverFromFall();
        return;
    }
    Super::FellOutOfWorld(DamageType);
}

bool AABExplorer::TryRecoveryLocation(const FVector& Location, const FRotator& Rotation)
{
    const UCapsuleComponent* Capsule = GetCapsuleComponent();
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(FallRecovery), false, this);
    const FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());
    const auto IsBlocked = [&](const FVector& Center)
    {
        return GetWorld()->OverlapBlockingTestByChannel(Center, FQuat::Identity,
            Capsule->GetCollisionObjectType(), Capsule->GetCollisionShape(), Query, Response);
    };

    FHitResult Floor;
    if (IsBlocked(Location) ||
        !SweepCapsule(Location, Location - FVector::UpVector * ArrivalFloorSearch, Floor) ||
        !GetCharacterMovement()->IsWalkable(Floor))
    {
        return false;
    }

    const FVector Center = Floor.Location + FVector::UpVector * 2.4;
    if (Center.Z <= GetWorld()->GetWorldSettings()->KillZ || IsBlocked(Center) ||
        !TeleportTo(Center, Rotation, false, true))
    {
        return false;
    }

    EndTraversal(true);
    StopJumping();
    ConsumeMovementInputVector();
    GetCharacterMovement()->StopMovementImmediately();
    FallStartHeight.Reset();
    JumpStartHeight.Reset();
    SafeGround = GetActorTransform();
    UE_LOG(LogTemp, Display, TEXT("AB_FALL_RECOVERED map=%s destination=%s"),
        *GetWorld()->GetMapName(), *Center.ToCompactString());
    return true;
}

bool AABExplorer::RecoverFromFall()
{
    if (SafeGround.IsSet() &&
        TryRecoveryLocation(SafeGround->GetLocation(), SafeGround->Rotator()))
    {
        return true;
    }

    // A bad first spawn or an obstructed checkpoint still has the map's authored arrivals.
    for (const bool bPreferDefault : {true, false})
    {
        for (const APlayerStart* Start : TActorRange<APlayerStart>(GetWorld()))
        {
            if ((Start->PlayerStartTag == TEXT("DefaultArrival")) == bPreferDefault &&
                TryRecoveryLocation(Start->GetActorLocation(), Start->GetActorRotation()))
            {
                return true;
            }
        }
    }
    return false;
}
