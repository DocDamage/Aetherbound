#pragma once

#include "CoreMinimal.h"
#include "GameFramework/RootMotionSource.h"
#include "ABAcrobaticRootMotion.generated.h"

/**
 * Carries the capsule along a Furious Five acrobatic take.
 *
 * The takes move the hips bone, which is the root of the rig, so Unreal has no root motion to extract.
 * The party member's anim instance plays each take with the hips held in place horizontally, and this
 * source moves the capsule by the same horizontal travel. The pose therefore stays over the capsule
 * while the character covers the distance the take was animated with.
 */
USTRUCT()
struct AETHERBOUND_API FABAcrobaticRootMotion : public FRootMotionSource
{
    GENERATED_BODY()

    FABAcrobaticRootMotion();
    virtual ~FABAcrobaticRootMotion() override = default;

    /** Capsule location when the take started. */
    UPROPERTY()
    FVector StartLocation = FVector::ZeroVector;

    /** Rotation from the mesh's component space to world space when the take started. */
    UPROPERTY()
    FQuat MeshRotation = FQuat::Identity;

    /** Horizontal hips travel in component space, sampled evenly from the first frame to the last. */
    TArray<FVector2f> Travel;

    /** World-space offset from StartLocation that the take has reached at Seconds. */
    FVector TravelAt(float Seconds) const { return TravelAt(Travel, Duration, MeshRotation, Seconds); }

    /** Interpolates an evenly sampled component-space travel track and turns it into world space. */
    static FVector TravelAt(TConstArrayView<FVector2f> Track, float Length, const FQuat& Rotation, float Seconds);

    virtual FRootMotionSource* Clone() const override;
    virtual bool Matches(const FRootMotionSource* Other) const override;
    virtual void PrepareRootMotion(float SimulationTime, float MovementTickTime, const ACharacter& Character,
        const UCharacterMovementComponent& MoveComponent) override;
    virtual bool NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess) override;
    virtual UScriptStruct* GetScriptStruct() const override;
    virtual FString ToSimpleString() const override;
};

template<>
struct TStructOpsTypeTraits<FABAcrobaticRootMotion> : public TStructOpsTypeTraitsBase2<FABAcrobaticRootMotion>
{
    enum
    {
        WithNetSerializer = true,
        WithCopy = true
    };
};
