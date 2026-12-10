#include "ABFuriousBodyData.h"

#include "Animation/Skeleton.h"
#include "AnimationRuntime.h"
#include "BoneContainer.h"
#include "Engine/SkeletalMesh.h"
#include "TwoBoneIK.h"

#if WITH_EDITOR
#include "Animation/AnimationPoseData.h"
#include "Animation/AnimSequence.h"
#include "Animation/AttributesRuntime.h"
#include "Components/PoseableMeshComponent.h"
#include "GameFramework/Actor.h"
#include "Rendering/SkeletalMeshRenderData.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogFuriousBody, Log, All);

namespace
{
/** A hand is moved this far outside the skin, in centimetres, so it rests on it rather than in it. */
constexpr double FuriousHandMargin = 0.5;
/** A hand whose lowest point is within this many centimetres of the floor is planted and left where it is. */
constexpr double FuriousHandPlanted = 3.0;
/** Above this height the hand is moved fully; between the two heights the move fades in. */
constexpr double FuriousHandFree = 10.0;
/** Times the hand is moved out of whichever shell it is deepest in, for a hand inside two at once. */
constexpr int32 FuriousClearancePasses = 6;
/**
 * The hand moves away from the shell's axis through its middle once its middle is this many centimetres off the
 * axis; nearer than that, it moves the way its deepest point is nearest the skin.
 */
constexpr double FuriousHandOffAxis = 2.0;
/** Times the arm is solved, measuring the hand again each time, since a straight arm can fall short of the target. */
constexpr int32 FuriousClearanceRounds = 6;

/** Each body shell's bone and the bone its axis points to. */
const TCHAR* const FuriousBodyBones[][2] = {
    {TEXT("Hips"), TEXT("Spine")},
    {TEXT("Spine"), TEXT("Spine1")},
    {TEXT("Spine1"), TEXT("Spine2")},
    {TEXT("Spine2"), TEXT("Neck")},
    {TEXT("LeftUpLeg"), TEXT("LeftLeg")},
    {TEXT("RightUpLeg"), TEXT("RightLeg")},
};
const TCHAR* const FuriousHandBones[] = {TEXT("LeftHand"), TEXT("RightHand")};

/** The bone named Suffix after a rig prefix such as "mixamorig_", or INDEX_NONE. */
int32 FindFuriousBone(const FReferenceSkeleton& Bones, const TCHAR* Suffix)
{
    const int32 Length = FCString::Strlen(Suffix);
    for (int32 Bone = 0; Bone < Bones.GetNum(); ++Bone)
    {
        const FString Name = Bones.GetBoneName(Bone).ToString();
        if (Name.EndsWith(Suffix, ESearchCase::CaseSensitive)
            && (Name.Len() == Length || !FChar::IsAlnum(Name[Name.Len() - Length - 1])))
        {
            return Bone;
        }
    }
    return INDEX_NONE;
}

#if WITH_EDITOR
/** 1 for the left hand and the bones under it, 2 for the right, 0 for the rest. */
TArray<uint8> FuriousHandSides(const FReferenceSkeleton& Bones)
{
    const int32 Hands[2] = {FindFuriousBone(Bones, FuriousHandBones[0]), FindFuriousBone(Bones, FuriousHandBones[1])};
    TArray<uint8> Sides;
    Sides.SetNumZeroed(Bones.GetNum());
    for (int32 Bone = 0; Bone < Bones.GetNum(); ++Bone)
    {
        const int32 Parent = Bones.GetParentIndex(Bone);
        Sides[Bone] = Bone == Hands[0] ? 1 : Bone == Hands[1] ? 2 : Parent != INDEX_NONE ? Sides[Parent] : 0;
    }
    return Sides;
}

/** Every bone of the mesh, to evaluate its animations outside an anim instance. */
TArray<FBoneIndexType> FuriousEveryBone(const FReferenceSkeleton& Bones)
{
    TArray<FBoneIndexType> Every;
    for (int32 Bone = 0; Bone < Bones.GetNum(); ++Bone)
    {
        Every.Add(static_cast<FBoneIndexType>(Bone));
    }
    return Every;
}

/** Where a ray meets a triangle, as a distance along the ray (Moller-Trumbore). */
bool FuriousRayHit(const FVector& Origin, const FVector& Direction, const FVector& A, const FVector& B, const FVector& C,
    double& OutDistance)
{
    const FVector EdgeB = B - A;
    const FVector EdgeC = C - A;
    const FVector Cross = Direction ^ EdgeC;
    const double Determinant = EdgeB | Cross;
    if (FMath::Abs(Determinant) < UE_DOUBLE_SMALL_NUMBER)
    {
        return false;
    }
    const FVector FromA = Origin - A;
    const double U = (FromA | Cross) / Determinant;
    if (U < 0.0 || U > 1.0)
    {
        return false;
    }
    const FVector Back = FromA ^ EdgeB;
    const double V = (Direction | Back) / Determinant;
    if (V < 0.0 || U + V > 1.0)
    {
        return false;
    }
    OutDistance = (EdgeC | Back) / Determinant;
    return OutDistance > UE_KINDA_SMALL_NUMBER;
}

/** Turns of the circle, from 0 up to 1. */
double FuriousTurns(double Radians)
{
    const double Turns = Radians / UE_DOUBLE_TWO_PI;
    return Turns - FMath::FloorToDouble(Turns);
}
#endif
}

void FABFuriousHandClearance::Init(const FBoneContainer& Bones)
{
    Shells.Reset();
    Hands.Reset();
    const USkeleton* Skeleton = Bones.GetSkeletonAsset();
    const TArray<UAssetUserData*>* UserData = Skeleton ? Skeleton->GetAssetUserDataArray() : nullptr;
    const UABFuriousBodyData* Body = nullptr;
    for (const UAssetUserData* Entry : UserData ? *UserData : TArray<UAssetUserData*>())
    {
        Body = Body ? Body : Cast<UABFuriousBodyData>(Entry);
    }
    if (!Body)
    {
        return;
    }

    auto Compact = [&Bones](const FName Name)
    {
        const int32 MeshBone = Bones.GetPoseBoneIndexForBoneName(Name);
        return MeshBone == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshBone));
    };
    for (const FABFuriousBodyShell& Source : Body->Shells)
    {
        FShell Shell;
        Shell.Name = Source.Bone;
        Shell.Bone = Compact(Source.Bone);
        Shell.Sectors = Source.Sectors;
        Shell.Segments = Source.Sectors > 0 ? Source.Radii.Num() / Source.Sectors : 0;
        if (!Shell.Bone.IsValid() || Shell.Segments <= 0 || Source.End <= Source.Start
            || Source.Radii.Num() != Shell.Segments * Shell.Sectors)
        {
            continue;
        }
        Shell.Axis = Source.Axis.GetSafeNormal();
        Shell.Across = Source.Across.GetSafeNormal();
        Shell.Around = Shell.Axis ^ Shell.Across;
        Shell.Start = Source.Start;
        Shell.End = Source.End;
        Shell.Radii = Source.Radii;
        for (const float Radius : Shell.Radii)
        {
            Shell.Widest = FMath::Max(Shell.Widest, static_cast<double>(Radius));
        }
        Shells.Add(MoveTemp(Shell));
        if (Shells.Num() == 32)
        {
            break;
        }
    }

    // The hips and spine shells follow one another up the body, so the hand passes from one into the next where
    // they meet. The other ends, at the neck, crotch and knees, are open.
    const FReferenceSkeleton& RefSkeleton = Bones.GetReferenceSkeleton();
    TArray<int32> ShellBones;
    TArray<int32> AxisBones;
    for (const FShell& Shell : Shells)
    {
        const int32 Bone = RefSkeleton.FindBoneIndex(Shell.Name);
        int32 Axis = INDEX_NONE;
        for (const auto& Pair : FuriousBodyBones)
        {
            Axis = Axis == INDEX_NONE && FindFuriousBone(RefSkeleton, Pair[0]) == Bone ? FindFuriousBone(RefSkeleton, Pair[1]) : Axis;
        }
        ShellBones.Add(Bone);
        AxisBones.Add(Axis);
    }
    for (int32 Index = 0; Index < Shells.Num(); ++Index)
    {
        Shells[Index].bOpenStart = !AxisBones.Contains(ShellBones[Index]);
        Shells[Index].bOpenEnd = AxisBones[Index] == INDEX_NONE || !ShellBones.Contains(AxisBones[Index]);
    }

    for (int32 Side = 0; Side < 2; ++Side)
    {
        // The arm chain of these rigs is Arm, ForeArm, Hand, each the parent of the next.
        const int32 HandBone = FindFuriousBone(RefSkeleton, FuriousHandBones[Side]);
        const int32 ForeArmBone = HandBone == INDEX_NONE ? INDEX_NONE : RefSkeleton.GetParentIndex(HandBone);
        const int32 ArmBone = ForeArmBone == INDEX_NONE ? INDEX_NONE : RefSkeleton.GetParentIndex(ForeArmBone);
        if (ArmBone == INDEX_NONE)
        {
            continue;
        }
        FHand Hand;
        Hand.Arm = Compact(RefSkeleton.GetBoneName(ArmBone));
        Hand.ForeArm = Compact(RefSkeleton.GetBoneName(ForeArmBone));
        Hand.Hand = Compact(RefSkeleton.GetBoneName(HandBone));
        for (const FABFuriousSolePoint& Source : Side == 0 ? Body->LeftHand : Body->RightHand)
        {
            FPoint Point;
            float Total = 0.0f;
            for (const FABFuriousSoleInfluence& Influence : Source.Influences)
            {
                // A level of detail without the bone, a finger say, moves its skin with the nearest bone it keeps.
                int32 Kept = RefSkeleton.FindBoneIndex(Influence.Bone);
                while (Kept != INDEX_NONE && !Compact(RefSkeleton.GetBoneName(Kept)).IsValid())
                {
                    Kept = RefSkeleton.GetParentIndex(Kept);
                }
                if (Kept == INDEX_NONE || Influence.Weight <= 0.0f)
                {
                    continue;
                }
                const FVector Rest = FAnimationRuntime::GetComponentSpaceTransformRefPose(RefSkeleton,
                    RefSkeleton.FindBoneIndex(Influence.Bone)).TransformPosition(Influence.Offset);
                const FVector Offset = FAnimationRuntime::GetComponentSpaceTransformRefPose(RefSkeleton, Kept).InverseTransformPosition(Rest);
                Point.Add({Compact(RefSkeleton.GetBoneName(Kept)), Offset, Influence.Weight});
                Total += Influence.Weight;
            }
            for (FInfluence& Influence : Point)
            {
                Influence.Weight /= Total;
            }
            if (!Point.IsEmpty())
            {
                Hand.Points.Add(MoveTemp(Point));
            }
        }
        if (Hand.Arm.IsValid() && Hand.ForeArm.IsValid() && Hand.Hand.IsValid() && !Hand.Points.IsEmpty())
        {
            Hands.Add(MoveTemp(Hand));
        }
    }
    Floor = Body->Floor;
}

double FABFuriousHandClearance::FShell::Radius(double Along, double Angle) const
{
    // Each radius is the skin at the middle of its segment and sector; between them it is interpolated.
    const double Segment = FMath::Clamp((Along - Start) / (End - Start) * Segments - 0.5, 0.0, Segments - 1.0);
    double Sector = Angle / UE_DOUBLE_TWO_PI * Sectors - 0.5;
    Sector -= FMath::FloorToDouble(Sector / Sectors) * Sectors;
    const int32 Lower = FMath::FloorToInt32(Segment);
    const int32 Upper = FMath::Min(Lower + 1, Segments - 1);
    const int32 First = FMath::FloorToInt32(Sector) % Sectors;
    const int32 Second = (First + 1) % Sectors;
    const double AlongBlend = Segment - Lower;
    const double AroundBlend = Sector - FMath::FloorToDouble(Sector);
    auto At = [this](int32 InSegment, int32 InSector) { return static_cast<double>(Radii[InSegment * Sectors + InSector]); };
    return FMath::Lerp(FMath::Lerp(At(Lower, First), At(Lower, Second), AroundBlend),
        FMath::Lerp(At(Upper, First), At(Upper, Second), AroundBlend), AlongBlend);
}

void FABFuriousHandClearance::GetFrames(FCSPose<FCompactPose>& Space, FFrames& OutFrames) const
{
    OutFrames.Reset();
    for (const FShell& Shell : Shells)
    {
        OutFrames.Add(Space.GetComponentSpaceTransform(Shell.Bone));
    }
}

uint32 FABFuriousHandClearance::Near(const FFrames& Frames, const FVector& Center, double Radius, double Margin) const
{
    uint32 Candidates = 0;
    for (int32 Index = 0; Index < Shells.Num(); ++Index)
    {
        const FShell& Shell = Shells[Index];
        const FVector Local = Frames[Index].InverseTransformPositionNoScale(Center);
        const double Along = Local | Shell.Axis;
        if (Along < Shell.Start - Radius || Along > Shell.End + Radius
            || (Local - Shell.Axis * Along).Size() - Radius > Shell.Widest + Margin)
        {
            continue;
        }
        Candidates |= 1u << Index;
    }
    return Candidates;
}

float FABFuriousHandClearance::Depth(FCSPose<FCompactPose>& Space, const FVector& Point, double Margin,
    FVector* OutDirection, int32* OutShell) const
{
    FFrames Frames;
    GetFrames(Space, Frames);
    return DepthAmong(Frames, Near(Frames, Point, 0.0, Margin), Point, Margin, OutDirection, OutShell);
}

float FABFuriousHandClearance::DepthAmong(const FFrames& Frames, uint32 Candidates, const FVector& Point,
    double Margin, FVector* OutDirection, int32* OutShell) const
{
    double Deepest = 0.0;
    for (int32 Index = 0; Index < Shells.Num(); ++Index)
    {
        if (!(Candidates & (1u << Index)))
        {
            continue;
        }
        const FShell& Shell = Shells[Index];
        const FTransform& Frame = Frames[Index];
        const FVector Local = Frame.InverseTransformPositionNoScale(Point);
        const double Along = Local | Shell.Axis;
        if (Along < Shell.Start || Along > Shell.End)
        {
            continue;
        }
        const FVector Radial = Local - Shell.Axis * Along;
        const double X = Radial | Shell.Across;
        const double Y = Radial | Shell.Around;
        const double Distance = FMath::Sqrt(X * X + Y * Y);
        if (Distance >= Shell.Widest + Margin + Deepest)
        {
            continue;
        }
        const double Skin = Shell.Radius(Along, FMath::Atan2(Y, X));
        // Near an open end, a point counts as no deeper than it is in from that end, which bevels the end at 45
        // degrees. A hand coming in over the end then glides out rather than jumping out by the full depth.
        double PointDepth = Skin + Margin - Distance;
        PointDepth = Shell.bOpenStart ? FMath::Min(PointDepth, Along - Shell.Start) : PointDepth;
        PointDepth = Shell.bOpenEnd ? FMath::Min(PointDepth, Shell.End - Along) : PointDepth;
        if (Skin <= 0.0 || PointDepth <= Deepest)
        {
            continue;
        }
        Deepest = PointDepth;
        if (OutDirection)
        {
            *OutDirection = Frame.TransformVectorNoScale(Distance > UE_KINDA_SMALL_NUMBER ? Radial / Distance : Shell.Across);
        }
        if (OutShell)
        {
            *OutShell = Index;
        }
    }
    return static_cast<float>(Deepest);
}

float FABFuriousHandClearance::Apply(FCompactPose& Pose) const
{
    if (Shells.IsEmpty() || Hands.IsEmpty())
    {
        return 0.0f;
    }
    FCSPose<FCompactPose> Space;
    Space.InitPose(Pose);
    // The arms are the only bones the pass moves, so the shells stay where they are.
    FFrames Frames;
    GetFrames(Space, Frames);
    double Moved[2] = {0.0, 0.0};
    TArray<FVector, TInlineAllocator<128>> Points;
    TArray<FBoneTransform, TInlineAllocator<3>> Arm;
    bool bMoving = true;
    for (int32 Round = 0; Round < FuriousClearanceRounds && bMoving; ++Round)
    {
        bMoving = false;
        for (int32 Side = 0; Side < Hands.Num(); ++Side)
        {
            const FHand& Hand = Hands[Side];
            Points.Reset();
            double Lowest = TNumericLimits<double>::Max();
            FVector Center = FVector::ZeroVector;
            for (const FPoint& Point : Hand.Points)
            {
                FVector Position = FVector::ZeroVector;
                for (const FInfluence& Influence : Point)
                {
                    Position += Space.GetComponentSpaceTransform(Influence.Bone).TransformPosition(Influence.Offset) * Influence.Weight;
                }
                Points.Add(Position);
                Lowest = FMath::Min(Lowest, Position.Z);
                Center += Position;
            }
            Center /= Points.Num();
            double Spread = 0.0;
            for (const FVector& Position : Points)
            {
                Spread = FMath::Max(Spread, FVector::DistSquared(Position, Center));
            }
            Spread = FMath::Sqrt(Spread);
            const double Height = Lowest - Floor;
            const double Free = FMath::Clamp((Height - FuriousHandPlanted) / (FuriousHandFree - FuriousHandPlanted), 0.0, 1.0);
            if (Free <= 0.0)
            {
                continue;
            }

            // The hand moves as one piece, so move it out of whichever shell its deepest point is in, and again
            // if that leaves it inside another. It moves straight away from that shell's axis through the middle
            // of the hand: the way out from the deepest point alone turns about as a fingertip passes near the
            // axis, and the hand would pop from one side of a thigh to the other.
            FVector Push = FVector::ZeroVector;
            for (int32 Pass = 0; Pass < FuriousClearancePasses; ++Pass)
            {
                // Most of the time the hand is nowhere near the body and no point needs measuring.
                const uint32 Candidates = Near(Frames, Center + Push, Spread, FuriousHandMargin);
                if (!Candidates)
                {
                    break;
                }
                double Deepest = 0.0;
                FVector Out = FVector::ZeroVector;
                int32 Inside = INDEX_NONE;
                for (const FVector& Position : Points)
                {
                    FVector Direction;
                    int32 Shell = INDEX_NONE;
                    const double PointDepth = DepthAmong(Frames, Candidates, Position + Push, FuriousHandMargin, &Direction, &Shell);
                    if (PointDepth > Deepest)
                    {
                        Deepest = PointDepth;
                        Out = Direction;
                        Inside = Shell;
                    }
                }
                if (Deepest <= UE_KINDA_SMALL_NUMBER)
                {
                    break;
                }
                const FShell& Shell = Shells[Inside];
                const FVector Local = Frames[Inside].InverseTransformPositionNoScale(Center + Push);
                const FVector Radial = Local - Shell.Axis * (Local | Shell.Axis);
                if (Radial.Size() > FuriousHandOffAxis)
                {
                    Out = Frames[Inside].TransformVectorNoScale(Radial.GetUnsafeNormal());
                }
                Push += Out * Deepest;
            }
            Push *= Free;
            // Never down through the floor.
            Push.Z = FMath::Max(Push.Z, -Height);
            if (Push.SizeSquared() < FMath::Square(0.01))
            {
                continue;
            }

            FTransform Root = Space.GetComponentSpaceTransform(Hand.Arm);
            FTransform Joint = Space.GetComponentSpaceTransform(Hand.ForeArm);
            FTransform End = Space.GetComponentSpaceTransform(Hand.Hand);
            // Aiming the elbow at where it already is keeps the arm bending in the plane it bends in. The hand
            // keeps its component-space rotation, so the fingers move with it.
            AnimationCore::SolveTwoBoneIK(Root, Joint, End, Joint.GetLocation(), End.GetLocation() + Push, false, 1.0, 1.0);
            Arm.Reset();
            Arm.Emplace(Hand.Arm, Root);
            Arm.Emplace(Hand.ForeArm, Joint);
            Arm.Emplace(Hand.Hand, End);
            Space.SafeSetCSBoneTransforms(Arm);
            Moved[Side] += Push.Size();
            bMoving = true;
        }
    }
    if (Moved[0] + Moved[1] > 0.0)
    {
        FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(Space), Pose);
    }
    return static_cast<float>(FMath::Max(Moved[0], Moved[1]));
}

#if WITH_EDITOR
int32 UABFuriousBodyData::Build(USkeletalMesh* Mesh)
{
    constexpr int32 Sectors = 16;
    // Shells are cut into segments about this long along their axis, in centimetres.
    constexpr double SegmentLength = 6.0;
    constexpr int32 MaxSegments = 16;
    // Points spread over each hand's skin for the pass to measure. With fewer, a claw or fingertip between two
    // points can stay a few centimetres inside a thigh.
    constexpr int32 HandPoints = 384;
    constexpr int32 MaxInfluences = 4;
    // Skin further from a shell's axis than this many times its median distance is something attached, not body.
    constexpr double AttachmentRatio = 3.0;
    // Share of a shell's vertices left past each end.
    constexpr double EndShare = 0.01;
    // Rays from a shell's axis look for the skin this many times the shell's median distance out.
    constexpr double RayReach = 4.0;

    USkeleton* Skeleton = Mesh ? Mesh->GetSkeleton() : nullptr;
    const FSkeletalMeshRenderData* Data = Mesh ? Mesh->GetResourceForRendering() : nullptr;
    if (!Skeleton || !Data || Data->LODRenderData.IsEmpty())
    {
        return 0;
    }
    const FSkeletalMeshLODRenderData& LOD = Data->LODRenderData[0];
    const FReferenceSkeleton& Bones = Mesh->GetRefSkeleton();
    const FPositionVertexBuffer& Positions = LOD.StaticVertexBuffers.PositionVertexBuffer;
    const FSkinWeightVertexBuffer& Weights = LOD.SkinWeightVertexBuffer;

    constexpr int32 ShellCount = UE_ARRAY_COUNT(FuriousBodyBones);
    int32 ShellBones[ShellCount];
    int32 AxisBones[ShellCount];
    TArray<int32> ShellOf;
    ShellOf.Init(INDEX_NONE, Bones.GetNum());
    for (int32 Shell = 0; Shell < ShellCount; ++Shell)
    {
        ShellBones[Shell] = FindFuriousBone(Bones, FuriousBodyBones[Shell][0]);
        AxisBones[Shell] = FindFuriousBone(Bones, FuriousBodyBones[Shell][1]);
        if (ShellBones[Shell] == INDEX_NONE || AxisBones[Shell] == INDEX_NONE)
        {
            UE_LOG(LogFuriousBody, Warning, TEXT("%s has no %s or %s bone"), *Mesh->GetName(), FuriousBodyBones[Shell][0], FuriousBodyBones[Shell][1]);
            return 0;
        }
        ShellOf[ShellBones[Shell]] = Shell;
    }
    const TArray<uint8> Sides = FuriousHandSides(Bones);
    if (!Sides.Contains(1) || !Sides.Contains(2))
    {
        return 0;
    }
    // The *_Floor and *_CuffFloor helpers lift skin off the floor per take and otherwise follow their parents, so
    // their skin is their parent's.
    TArray<int32> Owner;
    Owner.SetNum(Bones.GetNum());
    for (int32 Bone = 0; Bone < Bones.GetNum(); ++Bone)
    {
        const int32 Parent = Bones.GetParentIndex(Bone);
        Owner[Bone] = Parent != INDEX_NONE && Bones.GetBoneName(Bone).ToString().Contains(TEXT("Floor")) ? Owner[Parent] : Bone;
    }

    struct FHandVertex
    {
        FVector Position;
        TArray<TPair<int32, float>, TInlineAllocator<8>> Influences;
    };
    TArray<FVector> ShellSkin[ShellCount];
    TArray<FHandVertex> HandSkin[2];
    double Bottom = TNumericLimits<double>::Max();
    for (const FSkelMeshRenderSection& Section : LOD.RenderSections)
    {
        for (uint32 Vertex = Section.BaseVertexIndex; Vertex < Section.BaseVertexIndex + Section.NumVertices; ++Vertex)
        {
            const FVector Position(Positions.VertexPosition(Vertex));
            Bottom = FMath::Min(Bottom, Position.Z);
            uint32 Offset = 0;
            uint32 Count = 0;
            Weights.GetVertexInfluenceOffsetCount(Vertex, Offset, Count);
            TMap<int32, uint32> ByBone;
            TMap<int32, uint32> ByOwner;
            uint32 Total = 0;
            uint32 SideWeight[3] = {0, 0, 0};
            for (uint32 Index = 0; Index < Count; ++Index)
            {
                const uint32 Weight = Weights.GetBoneWeight(Vertex, Index);
                const uint32 MapIndex = Weights.GetBoneIndex(Vertex, Index);
                if (!Weight || !Section.BoneMap.IsValidIndex(MapIndex))
                {
                    continue;
                }
                const int32 Bone = Section.BoneMap[MapIndex];
                ByBone.FindOrAdd(Bone) += Weight;
                ByOwner.FindOrAdd(Owner[Bone]) += Weight;
                SideWeight[Sides[Bone]] += Weight;
                Total += Weight;
            }
            if (!Total)
            {
                continue;
            }
            const int32 Side = SideWeight[1] * 2 >= Total ? 0 : SideWeight[2] * 2 >= Total ? 1 : INDEX_NONE;
            if (Side != INDEX_NONE)
            {
                ByBone.ValueSort([](uint32 A, uint32 B) { return A > B; });
                FHandVertex& Entry = HandSkin[Side].AddDefaulted_GetRef();
                Entry.Position = Position;
                for (const TPair<int32, uint32>& Influence : ByBone)
                {
                    if (Entry.Influences.Num() < MaxInfluences)
                    {
                        Entry.Influences.Emplace(Influence.Key, static_cast<float>(Influence.Value));
                    }
                }
                continue;
            }
            ByOwner.ValueSort([](uint32 A, uint32 B) { return A > B; });
            const int32 Shell = ShellOf[ByOwner.CreateConstIterator()->Key];
            if (Shell != INDEX_NONE)
            {
                ShellSkin[Shell].Add(Position);
            }
        }
    }

    // Every triangle of the mesh in the reference pose, with the way its skin faces.
    struct FTriangle
    {
        FVector A;
        FVector B;
        FVector C;
        FVector Normal;
    };
    TArray<FTriangle> Triangles;
    {
        TArray<uint32> Indices;
        LOD.MultiSizeIndexContainer.GetIndexBuffer(Indices);
        const FStaticMeshVertexBuffer& Tangents = LOD.StaticVertexBuffers.StaticMeshVertexBuffer;
        for (const FSkelMeshRenderSection& Section : LOD.RenderSections)
        {
            for (uint32 Triangle = 0; Triangle < Section.NumTriangles; ++Triangle)
            {
                const int32 First = static_cast<int32>(Section.BaseIndex + Triangle * 3);
                if (First + 2 >= Indices.Num())
                {
                    break;
                }
                FTriangle& Entry = Triangles.AddDefaulted_GetRef();
                FVector* Corners[3] = {&Entry.A, &Entry.B, &Entry.C};
                FVector Normal = FVector::ZeroVector;
                for (int32 Corner = 0; Corner < 3; ++Corner)
                {
                    const uint32 Vertex = Indices[First + Corner];
                    *Corners[Corner] = FVector(Positions.VertexPosition(Vertex));
                    const FVector4f Facing = Tangents.VertexTangentZ(Vertex);
                    Normal += FVector(Facing.X, Facing.Y, Facing.Z);
                }
                Entry.Normal = Normal.GetSafeNormal();
            }
        }
    }
    if (Triangles.IsEmpty())
    {
        UE_LOG(LogFuriousBody, Warning, TEXT("%s: the mesh's triangles are not readable"), *Mesh->GetName());
        return 0;
    }

    UABFuriousBodyData* Body = NewObject<UABFuriousBodyData>(Skeleton, NAME_None, RF_Transactional);
    Body->Floor = static_cast<float>(Bottom);
    for (int32 Index = 0; Index < ShellCount; ++Index)
    {
        const FTransform Frame = FAnimationRuntime::GetComponentSpaceTransformRefPose(Bones, ShellBones[Index]);
        const FVector Next = FAnimationRuntime::GetComponentSpaceTransformRefPose(Bones, AxisBones[Index]).GetLocation();
        const FVector Axis = (Next - Frame.GetLocation()).GetSafeNormal();
        // Sectors start facing forward, which is +Y on these rigs.
        FVector Across = FVector::VectorPlaneProject(FVector::YAxisVector, Axis).GetSafeNormal();
        Across = Across.IsNearlyZero() ? FVector::VectorPlaneProject(FVector::XAxisVector, Axis).GetSafeNormal() : Across;
        if (Axis.IsNearlyZero() || Across.IsNearlyZero())
        {
            continue;
        }
        FABFuriousBodyShell Shell;
        Shell.Bone = Bones.GetBoneName(ShellBones[Index]);
        Shell.Axis = Frame.InverseTransformVectorNoScale(Axis);
        Shell.Across = Frame.InverseTransformVectorNoScale(Across);
        Shell.Sectors = Sectors;
        const FVector Around = Shell.Axis ^ Shell.Across;

        struct FCylindrical
        {
            double Along;
            double Turns;
            double Distance;
        };
        TArray<FCylindrical> Skin;
        for (const FVector& Position : ShellSkin[Index])
        {
            const FVector Local = Frame.InverseTransformPositionNoScale(Position);
            const double Along = Local | Shell.Axis;
            const FVector Radial = Local - Shell.Axis * Along;
            const double X = Radial | Shell.Across;
            const double Y = Radial | Around;
            Skin.Add({Along, FuriousTurns(FMath::Atan2(Y, X)), FMath::Sqrt(X * X + Y * Y)});
        }
        if (Skin.Num() < Sectors * 2)
        {
            UE_LOG(LogFuriousBody, Warning, TEXT("%s: only %d vertices around %s"), *Mesh->GetName(), Skin.Num(), *Shell.Bone.ToString());
            continue;
        }
        Skin.Sort([](const FCylindrical& A, const FCylindrical& B) { return A.Distance < B.Distance; });
        const double Median = Skin[Skin.Num() / 2].Distance;
        const double Attached = Median * AttachmentRatio;
        const int32 Fitted = Skin.Num();
        Skin.RemoveAll([Attached](const FCylindrical& Entry) { return Entry.Distance > Attached; });

        // The ends of the shell leave out the last few vertices along it, a stray tassel or hem.
        TArray<double> Alongs;
        for (const FCylindrical& Entry : Skin)
        {
            Alongs.Add(Entry.Along);
        }
        Alongs.Sort();
        const double Start = Alongs[FMath::FloorToInt32((Alongs.Num() - 1) * EndShare)];
        const double End = Alongs[FMath::CeilToInt32((Alongs.Num() - 1) * (1.0 - EndShare))];
        if (End - Start < 1.0)
        {
            continue;
        }
        const int32 Segments = FMath::Clamp(FMath::RoundToInt32((End - Start) / SegmentLength), 1, MaxSegments);
        // The outermost skin of the bone's own vertices in each segment and sector.
        TArray<float> Outermost;
        Outermost.Init(-1.0f, Segments * Sectors);
        for (const FCylindrical& Entry : Skin)
        {
            if (Entry.Along >= Start && Entry.Along <= End)
            {
                const int32 Segment = FMath::Clamp(FMath::FloorToInt32((Entry.Along - Start) / (End - Start) * Segments), 0, Segments - 1);
                const int32 Sector = FMath::Clamp(FMath::FloorToInt32(Entry.Turns * Sectors), 0, Sectors - 1);
                float& Radius = Outermost[Segment * Sectors + Sector];
                Radius = FMath::Max(Radius, static_cast<float>(Entry.Distance));
            }
        }
        float OutermostOfAll = 0.0f;
        for (const float Radius : Outermost)
        {
            OutermostOfAll = FMath::Max(OutermostOfAll, Radius);
        }

        // Each radius is where a ray from the axis, through the middle of its segment and sector, first meets the
        // skin. That is the body even under a carapace rim, collar or robe flap that stands out further. Where the
        // skin it meets faces back along the ray, the ray started outside the body, between the legs say, and
        // there is no body there. A ray into an arm or the other leg runs inside it to its far side, so the
        // radius is never more than the bone's own outermost skin there.
        struct FLocalTriangle
        {
            FVector A;
            FVector B;
            FVector C;
            FVector Normal;
        };
        TArray<FLocalTriangle> Nearby;
        for (const FTriangle& Triangle : Triangles)
        {
            const FVector A = Frame.InverseTransformPositionNoScale(Triangle.A);
            const FVector B = Frame.InverseTransformPositionNoScale(Triangle.B);
            const FVector C = Frame.InverseTransformPositionNoScale(Triangle.C);
            const double Lowest = FMath::Min3(A | Shell.Axis, B | Shell.Axis, C | Shell.Axis);
            const double Highest = FMath::Max3(A | Shell.Axis, B | Shell.Axis, C | Shell.Axis);
            if (Highest >= Start && Lowest <= End)
            {
                Nearby.Add({A, B, C, Frame.InverseTransformVectorNoScale(Triangle.Normal)});
            }
        }
        const double Reach = Median * RayReach;
        TArray<float> Radii;
        Radii.Init(-1.0f, Segments * Sectors);
        for (int32 Segment = 0; Segment < Segments; ++Segment)
        {
            for (int32 Sector = 0; Sector < Sectors; ++Sector)
            {
                const double Along = Start + (Segment + 0.5) / Segments * (End - Start);
                const double Angle = (Sector + 0.5) / Sectors * UE_DOUBLE_TWO_PI;
                const FVector Origin = Shell.Axis * Along;
                const FVector Direction = Shell.Across * FMath::Cos(Angle) + Around * FMath::Sin(Angle);
                double Nearest = Reach;
                const FLocalTriangle* Met = nullptr;
                for (const FLocalTriangle& Triangle : Nearby)
                {
                    double Distance = 0.0;
                    if (FuriousRayHit(Origin, Direction, Triangle.A, Triangle.B, Triangle.C, Distance) && Distance < Nearest)
                    {
                        Nearest = Distance;
                        Met = &Triangle;
                    }
                }
                const float Own = Outermost[Segment * Sectors + Sector];
                if (Met && (Met->Normal | Direction) <= 0.0)
                {
                    Radii[Segment * Sectors + Sector] = 0.0f;
                }
                else if (Met)
                {
                    Radii[Segment * Sectors + Sector] = FMath::Min(static_cast<float>(Nearest), Own >= 0.0f ? Own : OutermostOfAll);
                }
            }
        }
        // A bin no vertex fell in takes the average of the bins beside it, around and along.
        for (int32 Pass = 0; Pass < Sectors && Radii.Contains(-1.0f); ++Pass)
        {
            TArray<float> Filled = Radii;
            for (int32 Segment = 0; Segment < Segments; ++Segment)
            {
                for (int32 Sector = 0; Sector < Sectors; ++Sector)
                {
                    if (Radii[Segment * Sectors + Sector] >= 0.0f)
                    {
                        continue;
                    }
                    const int32 Neighbours[4][2] = {{Segment, (Sector + 1) % Sectors}, {Segment, (Sector + Sectors - 1) % Sectors},
                        {Segment - 1, Sector}, {Segment + 1, Sector}};
                    float Sum = 0.0f;
                    int32 Found = 0;
                    for (const int32* Neighbour : Neighbours)
                    {
                        const float Radius = Neighbour[0] >= 0 && Neighbour[0] < Segments ? Radii[Neighbour[0] * Sectors + Neighbour[1]] : -1.0f;
                        Sum += Radius >= 0.0f ? Radius : 0.0f;
                        Found += Radius >= 0.0f ? 1 : 0;
                    }
                    Filled[Segment * Sectors + Sector] = Found ? Sum / Found : -1.0f;
                }
            }
            Radii = MoveTemp(Filled);
        }
        float Thinnest = TNumericLimits<float>::Max();
        float Widest = 0.0f;
        for (float& Radius : Radii)
        {
            Radius = FMath::Max(Radius, 0.0f);
            Thinnest = FMath::Min(Thinnest, Radius);
            Widest = FMath::Max(Widest, Radius);
        }
        Shell.Start = static_cast<float>(Start);
        Shell.End = static_cast<float>(End);
        Shell.Radii = MoveTemp(Radii);
        UE_LOG(LogFuriousBody, Display, TEXT("%s: %s shell from %.1f to %.1f cm, %d segments, radius %.1f-%.1f cm, %d of %d vertices"),
            *Mesh->GetName(), *Shell.Bone.ToString(), Start, End, Segments, Thinnest, Widest, Skin.Num(), Fitted);
        Body->Shells.Add(MoveTemp(Shell));
    }

    for (int32 Side = 0; Side < 2; ++Side)
    {
        // Spread the points over the hand: the vertex furthest from the wrist, then each time the vertex furthest
        // from the points already taken.
        TArray<FHandVertex>& Skin = HandSkin[Side];
        if (Skin.IsEmpty())
        {
            return 0;
        }
        const int32 HandBone = FindFuriousBone(Bones, FuriousHandBones[Side]);
        const FVector Wrist = FAnimationRuntime::GetComponentSpaceTransformRefPose(Bones, HandBone).GetLocation();
        TArray<double> Nearest;
        Nearest.Init(TNumericLimits<double>::Max(), Skin.Num());
        int32 Pick = 0;
        double Reach = 0.0;
        for (int32 Index = 0; Index < Skin.Num(); ++Index)
        {
            const double Distance = FVector::Dist(Skin[Index].Position, Wrist);
            Pick = Distance > Reach ? Index : Pick;
            Reach = FMath::Max(Reach, Distance);
        }
        TArray<FABFuriousSolePoint>& Points = Side == 0 ? Body->LeftHand : Body->RightHand;
        while (Points.Num() < HandPoints)
        {
            const FHandVertex& Vertex = Skin[Pick];
            float Total = 0.0f;
            for (const TPair<int32, float>& Influence : Vertex.Influences)
            {
                Total += Influence.Value;
            }
            FABFuriousSolePoint& Point = Points.AddDefaulted_GetRef();
            for (const auto& [Bone, Weight] : Vertex.Influences)
            {
                FABFuriousSoleInfluence& Influence = Point.Influences.AddDefaulted_GetRef();
                Influence.Bone = Bones.GetBoneName(Bone);
                Influence.Offset = FAnimationRuntime::GetComponentSpaceTransformRefPose(Bones, Bone).InverseTransformPosition(Vertex.Position);
                Influence.Weight = Weight / Total;
            }
            double Furthest = 0.0;
            for (int32 Index = 0; Index < Skin.Num(); ++Index)
            {
                Nearest[Index] = FMath::Min(Nearest[Index], FVector::Dist(Skin[Index].Position, Vertex.Position));
                Pick = Nearest[Index] > Furthest ? Index : Pick;
                Furthest = FMath::Max(Furthest, Nearest[Index]);
            }
            if (Furthest < 0.05)
            {
                break;
            }
        }
        UE_LOG(LogFuriousBody, Display, TEXT("%s: %s has %d skin vertices reaching %.1f cm from the wrist, %d points"),
            *Mesh->GetName(), FuriousHandBones[Side], Skin.Num(), Reach, Points.Num());
    }

    Skeleton->Modify();
    Skeleton->RemoveUserDataOfClass(UABFuriousBodyData::StaticClass());
    Skeleton->AddAssetUserData(Body);
    Skeleton->MarkPackageDirty();
    return Body->Shells.Num();
}

FABFuriousHandAudit UABFuriousBodyData::Audit(USkeletalMesh* Mesh, UAnimSequence* Animation, int32 SamplesPerSecond)
{
    // A hand deeper than this, in centimetres, counts as clipping.
    constexpr double Clipping = 1.0;

    FABFuriousHandAudit Report;
    const FSkeletalMeshRenderData* Data = Mesh ? Mesh->GetResourceForRendering() : nullptr;
    if (!Data || Data->LODRenderData.IsEmpty() || !Animation || Animation->GetSkeleton() != Mesh->GetSkeleton()
        || SamplesPerSecond < 1)
    {
        return Report;
    }
    // Poses allocate on the memory stack, which the animation threads mark for themselves but Python's call doesn't.
    FMemMark Mark(FMemStack::Get());
    const FReferenceSkeleton& RefSkeleton = Mesh->GetRefSkeleton();
    FBoneContainer Bones(FuriousEveryBone(RefSkeleton), UE::Anim::FCurveFilterSettings(), *Mesh);
    FABFuriousHandClearance Clearance;
    Clearance.Init(Bones);
    if (Clearance.IsEmpty())
    {
        return Report;
    }

    // Every hand vertex, skinned by all of its bones, rather than the sample points the pass moves.
    const FSkeletalMeshLODRenderData& LOD = Data->LODRenderData[0];
    const FPositionVertexBuffer& Positions = LOD.StaticVertexBuffers.PositionVertexBuffer;
    const FSkinWeightVertexBuffer& Weights = LOD.SkinWeightVertexBuffer;
    const TArray<uint8> Sides = FuriousHandSides(RefSkeleton);
    struct FAuditVertex
    {
        FVector Position;
        int32 First;
        int32 Count;
        int32 Side;
    };
    TArray<FAuditVertex> Vertices;
    TArray<TPair<FCompactPoseBoneIndex, float>> Influences;
    for (const FSkelMeshRenderSection& Section : LOD.RenderSections)
    {
        for (uint32 Vertex = Section.BaseVertexIndex; Vertex < Section.BaseVertexIndex + Section.NumVertices; ++Vertex)
        {
            uint32 Offset = 0;
            uint32 Count = 0;
            Weights.GetVertexInfluenceOffsetCount(Vertex, Offset, Count);
            const int32 First = Influences.Num();
            uint32 Total = 0;
            uint32 HandWeight = 0;
            int32 Side = 0;
            for (uint32 Index = 0; Index < Count; ++Index)
            {
                const uint32 Weight = Weights.GetBoneWeight(Vertex, Index);
                const uint32 MapIndex = Weights.GetBoneIndex(Vertex, Index);
                if (!Weight || !Section.BoneMap.IsValidIndex(MapIndex))
                {
                    continue;
                }
                const int32 Bone = Section.BoneMap[MapIndex];
                Influences.Emplace(Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Bone)), static_cast<float>(Weight));
                Total += Weight;
                HandWeight += Sides[Bone] ? Weight : 0;
                Side = Side ? Side : Sides[Bone];
            }
            if (!Total || HandWeight * 2 < Total)
            {
                Influences.SetNum(First);
                continue;
            }
            for (int32 Index = First; Index < Influences.Num(); ++Index)
            {
                Influences[Index].Value /= Total;
            }
            Vertices.Add({FVector(Positions.VertexPosition(Vertex)), First, Influences.Num() - First, Side - 1});
        }
    }
    TArray<FTransform> InverseRest;
    InverseRest.SetNum(Bones.GetCompactPoseNumBones());
    for (int32 Bone = 0; Bone < InverseRest.Num(); ++Bone)
    {
        const int32 MeshBone = Bones.MakeMeshPoseIndex(FCompactPoseBoneIndex(Bone)).GetInt();
        InverseRest[Bone] = FAnimationRuntime::GetComponentSpaceTransformRefPose(RefSkeleton, MeshBone).Inverse();
    }

    // How deep each hand is, which shell it is deepest in, and how high its lowest vertex is above the floor.
    struct FHandDepth
    {
        double Depth = 0.0;
        int32 Shell = INDEX_NONE;
        double Height = TNumericLimits<double>::Max();
    };
    TArray<FTransform> Skinning;
    auto Measure = [&](const FCompactPose& Sample, FHandDepth (&OutHands)[2])
    {
        FCSPose<FCompactPose> Space;
        Space.InitPose(Sample);
        Skinning.SetNum(InverseRest.Num());
        for (int32 Bone = 0; Bone < Skinning.Num(); ++Bone)
        {
            Skinning[Bone] = InverseRest[Bone] * Space.GetComponentSpaceTransform(FCompactPoseBoneIndex(Bone));
        }
        OutHands[0] = OutHands[1] = FHandDepth();
        for (const FAuditVertex& Vertex : Vertices)
        {
            FVector Position = FVector::ZeroVector;
            for (int32 Index = Vertex.First; Index < Vertex.First + Vertex.Count; ++Index)
            {
                Position += Skinning[Influences[Index].Key.GetInt()].TransformPosition(Vertex.Position) * Influences[Index].Value;
            }
            FHandDepth& Hand = OutHands[Vertex.Side];
            Hand.Height = FMath::Min(Hand.Height, Position.Z - Clearance.GetFloor());
            int32 Shell = INDEX_NONE;
            const double VertexDepth = Clearance.Depth(Space, Position, 0.0, nullptr, &Shell);
            if (VertexDepth > Hand.Depth)
            {
                Hand.Depth = VertexDepth;
                Hand.Shell = Shell;
            }
        }
    };

    FCompactPoseBoneIndex HandBones[2];
    for (int32 Side = 0; Side < 2; ++Side)
    {
        HandBones[Side] = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(FindFuriousBone(RefSkeleton, FuriousHandBones[Side])));
    }
    auto HandsOf = [&HandBones](const FCompactPose& Sample, FVector (&OutHands)[2])
    {
        FCSPose<FCompactPose> Space;
        Space.InitPose(Sample);
        for (int32 Side = 0; Side < 2; ++Side)
        {
            OutHands[Side] = Space.GetComponentSpaceTransform(HandBones[Side]).GetLocation();
        }
    };
    FVector LastBefore[2];
    FVector LastAfter[2];

    FCompactPose Pose;
    Pose.SetBoneContainer(&Bones);
    FBlendedCurve Curve;
    Curve.InitFrom(Bones);
    UE::Anim::FStackAttributeContainer Attributes;
    const double Duration = Animation->GetPlayLength();
    const int32 Steps = FMath::Max(1, FMath::RoundToInt32(Duration * SamplesPerSecond));
    double Spent = 0.0;
    for (int32 Step = 0; Step <= Steps; ++Step)
    {
        const double Seconds = Duration * Step / Steps;
        FAnimationPoseData PoseData(Pose, Curve, Attributes);
        Animation->GetAnimationPose(PoseData, FAnimExtractContext(Seconds));
        FHandDepth Before[2];
        Measure(Pose, Before);
        FVector HandsBefore[2];
        HandsOf(Pose, HandsBefore);
        const double Started = FPlatformTime::Seconds();
        Report.LargestMoveCm = FMath::Max(Report.LargestMoveCm, Clearance.Apply(Pose));
        Spent += FPlatformTime::Seconds() - Started;
        FHandDepth After[2];
        Measure(Pose, After);
        FVector HandsAfter[2];
        HandsOf(Pose, HandsAfter);
        for (int32 Side = 0; Side < 2; ++Side)
        {
            // How much faster the pass moved the hand than the clip did.
            const double Pop = Step > 0
                ? FVector::Dist(HandsAfter[Side], LastAfter[Side]) - FVector::Dist(HandsBefore[Side], LastBefore[Side]) : 0.0;
            if (Pop > Report.LargestPopCm)
            {
                Report.LargestPopCm = static_cast<float>(Pop);
                Report.LargestPopTime = static_cast<float>(Seconds);
            }
            LastBefore[Side] = HandsBefore[Side];
            LastAfter[Side] = HandsAfter[Side];
        }

        double DeepestBefore = 0.0;
        double DeepestAfter = 0.0;
        double DeepestPlanted = 0.0;
        for (int32 Side = 0; Side < 2; ++Side)
        {
            if (Before[Side].Depth > Report.DeepestBeforeCm)
            {
                Report.DeepestBeforeCm = static_cast<float>(Before[Side].Depth);
                Report.DeepestBeforeTime = static_cast<float>(Seconds);
                Report.DeepestBeforeBone = Clearance.GetShellBone(Before[Side].Shell);
            }
            DeepestBefore = FMath::Max(DeepestBefore, Before[Side].Depth);
            // The pass leaves a hand near the floor where the clip put it, so the hand still holds the floor.
            if (Before[Side].Height < FuriousHandFree)
            {
                DeepestPlanted = FMath::Max(DeepestPlanted, After[Side].Depth);
                continue;
            }
            if (After[Side].Depth > Report.DeepestAfterCm)
            {
                Report.DeepestAfterCm = static_cast<float>(After[Side].Depth);
                Report.DeepestAfterTime = static_cast<float>(Seconds);
                Report.DeepestAfterBone = Clearance.GetShellBone(After[Side].Shell);
            }
            DeepestAfter = FMath::Max(DeepestAfter, After[Side].Depth);
        }
        Report.ClippingBefore += DeepestBefore > Clipping ? 1 : 0;
        Report.ClippingAfter += DeepestAfter > Clipping ? 1 : 0;
        Report.PlantedClipping += DeepestPlanted > Clipping ? 1 : 0;
        Report.DeepestPlantedCm = FMath::Max(Report.DeepestPlantedCm, static_cast<float>(DeepestPlanted));
    }
    Report.Samples = Steps + 1;
    Report.PassMicroseconds = static_cast<float>(Spent / Report.Samples * 1.0e6);
    return Report;
}

bool UABFuriousBodyData::ShowPose(AActor* Actor, USkeletalMesh* Mesh, UAnimSequence* Animation, float Seconds, bool bClearHands)
{
    if (!Actor || !Mesh || !Animation || Animation->GetSkeleton() != Mesh->GetSkeleton())
    {
        return false;
    }
    UPoseableMeshComponent* Poseable = Actor->FindComponentByClass<UPoseableMeshComponent>();
    if (!Poseable)
    {
        Poseable = NewObject<UPoseableMeshComponent>(Actor, TEXT("FuriousPose"));
        Actor->SetRootComponent(Poseable);
        Actor->AddInstanceComponent(Poseable);
        Poseable->RegisterComponent();
    }
    if (Poseable->GetSkinnedAsset() != Mesh)
    {
        Poseable->SetSkinnedAssetAndUpdate(Mesh);
    }

    FMemMark Mark(FMemStack::Get());
    const FReferenceSkeleton& RefSkeleton = Mesh->GetRefSkeleton();
    FBoneContainer Bones(FuriousEveryBone(RefSkeleton), UE::Anim::FCurveFilterSettings(), *Mesh);
    FCompactPose Pose;
    Pose.SetBoneContainer(&Bones);
    FBlendedCurve Curve;
    Curve.InitFrom(Bones);
    UE::Anim::FStackAttributeContainer Attributes;
    FAnimationPoseData PoseData(Pose, Curve, Attributes);
    Animation->GetAnimationPose(PoseData, FAnimExtractContext(static_cast<double>(Seconds)));
    // Hold the hips over the spot they rest at, as the party animation does while the capsule travels.
    FTransform& Hips = Pose[FCompactPoseBoneIndex(0)];
    const FVector Rest = RefSkeleton.GetRefBonePose()[Bones.MakeMeshPoseIndex(FCompactPoseBoneIndex(0)).GetInt()].GetTranslation();
    Hips.SetTranslation(FVector(Rest.X, Rest.Y, Hips.GetTranslation().Z));
    if (bClearHands)
    {
        FABFuriousHandClearance Clearance;
        Clearance.Init(Bones);
        Clearance.Apply(Pose);
    }
    if (Poseable->BoneSpaceTransforms.Num() != RefSkeleton.GetNum())
    {
        return false;
    }
    for (const FCompactPoseBoneIndex Index : Pose.ForEachBoneIndex())
    {
        Poseable->BoneSpaceTransforms[Bones.MakeMeshPoseIndex(Index).GetInt()] = Pose[Index];
    }
    Poseable->RefreshBoneTransforms();
    Poseable->UpdateBounds();
    Poseable->MarkRenderTransformDirty();
    return true;
}
#endif
