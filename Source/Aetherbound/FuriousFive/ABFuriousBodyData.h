#pragma once

#include "CoreMinimal.h"
#include "ABFuriousSoleData.h"
#include "BonePose.h"
#include "Engine/AssetUserData.h"
#include "ABFuriousBodyData.generated.h"

class UAnimSequence;
class USkeletalMesh;

/**
 * The skin around one bone of the body, as a radius around the bone's axis that varies along the axis and around
 * it. The panda's belly, the turtle's plastron and a thigh are each wider one way than the other, which one
 * capsule would either overshoot or cut into.
 */
USTRUCT()
struct FABFuriousBodyShell
{
    GENERATED_BODY()

    UPROPERTY()
    FName Bone;

    /** Unit direction along the shell, towards the next bone of the body, in the bone's space. */
    UPROPERTY()
    FVector Axis = FVector::ZAxisVector;

    /** Unit direction across the axis where the first sector starts, in the bone's space. */
    UPROPERTY()
    FVector Across = FVector::YAxisVector;

    /** Where the shell starts and ends along the axis from the bone, in centimetres. */
    UPROPERTY()
    float Start = 0.0f;

    UPROPERTY()
    float End = 0.0f;

    UPROPERTY()
    int32 Sectors = 0;

    /** Distance of the skin from the axis, in centimetres, by segment along the axis and then sector around it. */
    UPROPERTY()
    TArray<float> Radii;
};

/** Hand clipping in one animation, before and after FABFuriousHandClearance, measured on every skinned hand vertex. */
USTRUCT(BlueprintType)
struct FABFuriousHandAudit
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    int32 Samples = 0;

    /** Deepest any hand vertex went inside the body, in centimetres, and when. */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float DeepestBeforeCm = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float DeepestBeforeTime = 0.0f;

    /** The body bone whose shell that vertex was deepest in. */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    FName DeepestBeforeBone;

    /** The same after the pass, for hands clear of the floor, which are the ones it moves. */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float DeepestAfterCm = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float DeepestAfterTime = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    FName DeepestAfterBone;

    /** Samples where a hand was more than a centimetre inside the body, before and after the pass. */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    int32 ClippingBefore = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    int32 ClippingAfter = 0;

    /**
     * A hand within ten centimetres of the floor is planted on it, and the pass leaves it where the clip put it.
     * These are how deep such a hand still was and in how many samples, and are not counted above.
     */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float DeepestPlantedCm = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    int32 PlantedClipping = 0;

    /** Furthest the pass moved a hand, in centimetres. */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float LargestMoveCm = 0.0f;

    /**
     * Most further, in centimetres, that a hand travelled from one sample to the next with the pass than without
     * it, and when. Much more than the clip's own hand travels between two samples close together is a pop.
     */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float LargestPopCm = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float LargestPopTime = 0.0f;

    /** Average time the pass took on one pose, in microseconds, on the editor's thread. */
    UPROPERTY(BlueprintReadOnly, Category = "Furious Five")
    float PassMicroseconds = 0.0f;
};

/**
 * The body of a Furious Five skeleton that its hands must stay out of: shells around the hips, spine and thighs,
 * and points on the skin of each hand. Kept on the skeleton beside UABFuriousSoleData.
 */
UCLASS()
class AETHERBOUND_API UABFuriousBodyData : public UAssetUserData
{
    GENERATED_BODY()

public:
    UPROPERTY()
    TArray<FABFuriousBodyShell> Shells;

    /** Points on the skin of each hand and its fingers, skinned like the sole points. */
    UPROPERTY()
    TArray<FABFuriousSolePoint> LeftHand;

    UPROPERTY()
    TArray<FABFuriousSolePoint> RightHand;

    /** Height of the mesh's lowest vertex in the reference pose, where the floor is in component space. */
    UPROPERTY()
    float Floor = 0.0f;

#if WITH_EDITOR
    /**
     * Replaces the body data on the mesh's skeleton, from the mesh's reference pose. Returns how many shells it
     * fitted, or 0 if the mesh is missing the hips, spine, thighs or hands.
     */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static int32 Build(USkeletalMesh* Mesh);

    /** Samples the animation on the mesh and measures how far its hands go into the body with and without the pass. */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static FABFuriousHandAudit Audit(USkeletalMesh* Mesh, UAnimSequence* Animation, int32 SamplesPerSecond = 120);

    /**
     * Shows the mesh on the actor in the animation's pose at Seconds, with or without the hand pass, for review
     * captures. Gives the actor a poseable mesh the first time.
     */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    static bool ShowPose(AActor* Actor, USkeletalMesh* Mesh, UAnimSequence* Animation, float Seconds, bool bClearHands);
#endif
};

/**
 * Keeps a Furious Five member's hands out of its own body. The cycles and takes were made for slimmer bodies, so a
 * hand can swing into the panda's belly or a thigh, and blending two clips that are each clear can still put a
 * hand inside the hips. After the pose is final, each hand that is inside a body shell is moved out to the skin and
 * its arm is bent to reach it, with the hand keeping its orientation. A hand near the floor is left where it is, so
 * hand plants stay planted.
 */
struct AETHERBOUND_API FABFuriousHandClearance
{
    /** Takes the shells and hand points from the skeleton's UABFuriousBodyData; empty if it has none. */
    void Init(const FBoneContainer& Bones);

    bool IsEmpty() const { return Shells.IsEmpty(); }

    /** Moves any hand inside the body out of it. Returns how far the hands moved, the larger of the two, in cm. */
    float Apply(FCompactPose& Pose) const;

    /**
     * How deep a component-space point is inside the body, in centimetres, the shell it is deepest in and the way
     * out. Margin thickens the skin by that much.
     */
    float Depth(FCSPose<FCompactPose>& Space, const FVector& Point, double Margin, FVector* OutDirection = nullptr,
        int32* OutShell = nullptr) const;

    FName GetShellBone(int32 Shell) const { return Shells.IsValidIndex(Shell) ? Shells[Shell].Name : NAME_None; }

    /** Height of the floor the hands are planted on, in component space. */
    double GetFloor() const { return Floor; }

private:
    struct FShell
    {
        FName Name;
        FCompactPoseBoneIndex Bone = FCompactPoseBoneIndex(INDEX_NONE);
        FVector Axis = FVector::ZAxisVector;
        FVector Across = FVector::YAxisVector;
        FVector Around = FVector::XAxisVector;
        double Start = 0.0;
        double End = 0.0;
        int32 Segments = 0;
        int32 Sectors = 0;
        TArray<float> Radii;
        /** The largest of the radii. */
        double Widest = 0.0;
        /** Whether an end of the shell meets no other shell, and is bevelled. */
        bool bOpenStart = true;
        bool bOpenEnd = true;

        double Radius(double Along, double Angle) const;
    };

    struct FInfluence
    {
        FCompactPoseBoneIndex Bone = FCompactPoseBoneIndex(INDEX_NONE);
        FVector Offset = FVector::ZeroVector;
        float Weight = 1.0f;
    };
    using FPoint = TArray<FInfluence, TInlineAllocator<4>>;

    struct FHand
    {
        FCompactPoseBoneIndex Arm = FCompactPoseBoneIndex(INDEX_NONE);
        FCompactPoseBoneIndex ForeArm = FCompactPoseBoneIndex(INDEX_NONE);
        FCompactPoseBoneIndex Hand = FCompactPoseBoneIndex(INDEX_NONE);
        TArray<FPoint> Points;
    };

    using FFrames = TArray<FTransform, TInlineAllocator<8>>;

    /** Each shell's bone in component space. */
    void GetFrames(FCSPose<FCompactPose>& Space, FFrames& OutFrames) const;

    /** One bit per shell that a sphere could be inside. */
    uint32 Near(const FFrames& Frames, const FVector& Center, double Radius, double Margin) const;

    /** Depth, as Depth gives it, among the shells whose bits are set in Candidates. */
    float DepthAmong(const FFrames& Frames, uint32 Candidates, const FVector& Point, double Margin,
        FVector* OutDirection, int32* OutShell) const;

    TArray<FShell> Shells;
    TArray<FHand, TInlineAllocator<2>> Hands;
    double Floor = 0.0;
};
