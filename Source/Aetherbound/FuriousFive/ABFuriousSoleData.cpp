#include "ABFuriousSoleData.h"

#if WITH_EDITOR
#include "Animation/Skeleton.h"
#include "AnimationRuntime.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"

int32 UABFuriousSoleData::Build(USkeletalMesh* Mesh)
{
    // Skin within this many centimetres of a foot's lowest point is its flat sole.
    constexpr double SoleBand = 2.0;
    // Skin higher than this above the sole never reaches the floor on a tipped foot.
    constexpr double TipReach = 15.0;
    constexpr double TipDegrees[] = {15.0, 30.0, 45.0};
    constexpr int32 TipDirections = 16;
    // Vertices closer together than this are one point (the copies along a UV seam).
    constexpr double SameSpot = 0.05;
    constexpr int32 MaxInfluences = 8;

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

    UABFuriousSoleData* Soles = NewObject<UABFuriousSoleData>(Skeleton, NAME_None, RF_Transactional);
    for (const TCHAR* Side : {TEXT("Left"), TEXT("Right")})
    {
        // The shin and everything under it: some members' heels are skinned to the shin.
        int32 Shin = INDEX_NONE;
        for (int32 Bone = 0; Bone < Bones.GetNum() && Shin == INDEX_NONE; ++Bone)
        {
            Shin = Bones.GetBoneName(Bone).ToString().EndsWith(FString(Side) + TEXT("Leg")) ? Bone : INDEX_NONE;
        }
        if (Shin == INDEX_NONE)
        {
            continue;
        }
        TArray<bool> Lower;
        Lower.SetNumZeroed(Bones.GetNum());
        for (int32 Bone = 0; Bone < Bones.GetNum(); ++Bone)
        {
            const int32 Parent = Bones.GetParentIndex(Bone);
            Lower[Bone] = Bone == Shin || (Parent != INDEX_NONE && Lower[Parent]);
        }

        // The foot's skin: vertices carried mostly by the shin and the bones under it.
        struct FFootVertex
        {
            FVector Position;
            TArray<TPair<int32, float>, TInlineAllocator<MaxInfluences>> Influences;
        };
        TArray<FFootVertex> Skin;
        for (const FSkelMeshRenderSection& Section : LOD.RenderSections)
        {
            for (uint32 Vertex = Section.BaseVertexIndex; Vertex < Section.BaseVertexIndex + Section.NumVertices; ++Vertex)
            {
                uint32 Offset = 0;
                uint32 Count = 0;
                Weights.GetVertexInfluenceOffsetCount(Vertex, Offset, Count);
                TMap<int32, uint32> ByBone;
                uint32 Total = 0;
                uint32 LowerWeight = 0;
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
                    Total += Weight;
                    LowerWeight += Lower[Bone] ? Weight : 0;
                }
                if (!Total || LowerWeight * 2 < Total)
                {
                    continue;
                }
                ByBone.ValueSort([](uint32 A, uint32 B) { return A > B; });
                if (!Lower[ByBone.CreateConstIterator()->Key])
                {
                    continue;
                }
                FFootVertex& Entry = Skin.AddDefaulted_GetRef();
                Entry.Position = FVector(Positions.VertexPosition(Vertex));
                for (const TPair<int32, uint32>& Influence : ByBone)
                {
                    if (Entry.Influences.Num() < MaxInfluences)
                    {
                        Entry.Influences.Emplace(Influence.Key, static_cast<float>(Influence.Value));
                    }
                }
            }
        }
        if (Skin.IsEmpty())
        {
            continue;
        }
        double Lowest = TNumericLimits<double>::Max();
        for (const FFootVertex& Vertex : Skin)
        {
            Lowest = FMath::Min(Lowest, Vertex.Position.Z);
        }
        Skin.RemoveAll([Lowest](const FFootVertex& Vertex) { return Vertex.Position.Z > Lowest + TipReach; });

        // Every vertex of the flat sole: a toe bending under a high ball joint drags the skin between joints down,
        // so no sample of the sole is enough. Then the skin that meets the floor first as the foot tips.
        TArray<int32> Picked;
        for (int32 Index = 0; Index < Skin.Num(); ++Index)
        {
            if (Skin[Index].Position.Z <= Lowest + SoleBand)
            {
                Picked.Add(Index);
            }
        }
        for (const double Degrees : TipDegrees)
        {
            for (int32 Turn = 0; Turn < TipDirections; ++Turn)
            {
                const double Tip = FMath::DegreesToRadians(Degrees);
                const double Heading = 2.0 * UE_DOUBLE_PI * Turn / TipDirections;
                const FVector Down(FMath::Sin(Tip) * FMath::Cos(Heading), FMath::Sin(Tip) * FMath::Sin(Heading), -FMath::Cos(Tip));
                int32 Best = 0;
                for (int32 Index = 1; Index < Skin.Num(); ++Index)
                {
                    Best = (Skin[Index].Position | Down) > (Skin[Best].Position | Down) ? Index : Best;
                }
                Picked.AddUnique(Best);
            }
        }

        TArray<FVector> Taken;
        for (const int32 Index : Picked)
        {
            const FFootVertex& Vertex = Skin[Index];
            if (Taken.ContainsByPredicate([&Vertex](const FVector& Spot) { return FVector::Dist(Spot, Vertex.Position) < SameSpot; }))
            {
                continue;
            }
            Taken.Add(Vertex.Position);
            float Total = 0.0f;
            for (const TPair<int32, float>& Influence : Vertex.Influences)
            {
                Total += Influence.Value;
            }
            FABFuriousSolePoint& Point = Soles->Points.AddDefaulted_GetRef();
            for (const auto& [Bone, Weight] : Vertex.Influences)
            {
                FABFuriousSoleInfluence& Influence = Point.Influences.AddDefaulted_GetRef();
                Influence.Bone = Bones.GetBoneName(Bone);
                Influence.Offset = FAnimationRuntime::GetComponentSpaceTransformRefPose(Bones, Bone).InverseTransformPosition(Vertex.Position);
                Influence.Weight = Weight / Total;
            }
        }
    }

    Skeleton->Modify();
    Skeleton->RemoveUserDataOfClass(UABFuriousSoleData::StaticClass());
    Skeleton->AddAssetUserData(Soles);
    Skeleton->MarkPackageDirty();
    return Soles->Points.Num();
}
#endif
