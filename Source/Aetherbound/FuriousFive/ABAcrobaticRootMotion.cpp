#include "ABAcrobaticRootMotion.h"

#include "GameFramework/Character.h"

FABAcrobaticRootMotion::FABAcrobaticRootMotion()
{
    Priority = 500;
    AccumulateMode = ERootMotionAccumulateMode::Override;
    // Leave vertical velocity to walking and falling, like animation root motion does.
    Settings.SetFlag(ERootMotionSourceSettingsFlags::IgnoreZAccumulate);
    FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::SetVelocity;
    FinishVelocityParams.SetVelocity = FVector::ZeroVector;
}

FVector FABAcrobaticRootMotion::TravelAt(TConstArrayView<FVector2f> Track, float Length, const FQuat& Rotation,
    float Seconds)
{
    if (Track.Num() < 2 || Length <= UE_SMALL_NUMBER)
    {
        return FVector::ZeroVector;
    }
    const float Position = FMath::Clamp(Seconds / Length, 0.0f, 1.0f) * (Track.Num() - 1);
    const int32 Lower = FMath::Min(FMath::FloorToInt32(Position), Track.Num() - 2);
    const FVector2f Local = FMath::Lerp(Track[Lower], Track[Lower + 1], Position - Lower);
    FVector World = Rotation.RotateVector(FVector(Local.X, Local.Y, 0.0));
    World.Z = 0.0;
    return World;
}

FRootMotionSource* FABAcrobaticRootMotion::Clone() const
{
    return new FABAcrobaticRootMotion(*this);
}

bool FABAcrobaticRootMotion::Matches(const FRootMotionSource* Other) const
{
    if (!FRootMotionSource::Matches(Other))
    {
        return false;
    }
    const FABAcrobaticRootMotion* OtherTake = static_cast<const FABAcrobaticRootMotion*>(Other);
    return StartLocation.Equals(OtherTake->StartLocation, 0.1) && Travel.Num() == OtherTake->Travel.Num();
}

void FABAcrobaticRootMotion::PrepareRootMotion(float SimulationTime, float MovementTickTime,
    const ACharacter& Character, const UCharacterMovementComponent& MoveComponent)
{
    RootMotionParams.Clear();
    if (Duration > UE_SMALL_NUMBER && MovementTickTime > UE_SMALL_NUMBER && Travel.Num() > 1)
    {
        const float From = GetTime();
        const float To = FMath::Min(From + SimulationTime, Duration);
        // Aim for where the take should be at the end of this tick, so small losses to slopes and
        // substeps don't add up. Cap the catch-up so a take that was blocked doesn't lunge afterwards.
        FVector Velocity = StartLocation + TravelAt(To) - Character.GetActorLocation();
        Velocity.Z = 0.0;
        Velocity /= MovementTickTime;
        const double Expected = FVector::Dist2D(TravelAt(To), TravelAt(From)) / MovementTickTime;
        Velocity = Velocity.GetClampedToMaxSize(Expected * 1.5 + 60.0);
        RootMotionParams.Set(FTransform(Velocity));
    }
    SetTime(GetTime() + SimulationTime);
}

bool FABAcrobaticRootMotion::NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess)
{
    if (!FRootMotionSource::NetSerialize(Ar, Map, bOutSuccess))
    {
        return false;
    }
    Ar << StartLocation;
    Ar << MeshRotation;
    Ar << Travel;
    bOutSuccess = true;
    return true;
}

UScriptStruct* FABAcrobaticRootMotion::GetScriptStruct() const
{
    return FABAcrobaticRootMotion::StaticStruct();
}

FString FABAcrobaticRootMotion::ToSimpleString() const
{
    return FString::Printf(TEXT("[ID:%u]FABAcrobaticRootMotion %s"), LocalID, *InstanceName.GetPlainNameString());
}
