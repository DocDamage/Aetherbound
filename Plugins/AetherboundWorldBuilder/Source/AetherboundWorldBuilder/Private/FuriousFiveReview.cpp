#include "FuriousFiveReview.h"

#include "Animation/AnimSequence.h"
#include "AssetCompilingManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GenericPlatform/GenericPlatformInputDeviceMapper.h"
#include "InputKeyEventArgs.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkinWeightVertexBuffer.h"

namespace
{
constexpr uint8 RegionLeft = 1;
constexpr uint8 RegionRight = 2;
constexpr uint8 RegionGarment = 4;

struct FReviewVertex
{
    FVector4f Position;
    int32 FirstInfluence;
    int32 NumInfluences;
    uint8 Regions;
};

struct FReviewInfluence
{
    int32 Bone;
    float Weight;
};

const FSkeletalMeshLODRenderData* GetLOD(const USkeletalMeshComponent* Mesh)
{
    const USkeletalMesh* Asset = Mesh ? Mesh->GetSkeletalMeshAsset() : nullptr;
    const FSkeletalMeshRenderData* Data = Asset ? Asset->GetResourceForRendering() : nullptr;
    return Data && Data->LODRenderData.Num() ? &Data->LODRenderData[0] : nullptr;
}

bool ContainsPhase(const TArray<FVector2D>& Windows, const double Phase)
{
    return Windows.ContainsByPredicate([Phase](const FVector2D& Range)
    {
        return Phase >= Range.X - UE_DOUBLE_SMALL_NUMBER && Phase <= Range.Y + UE_DOUBLE_SMALL_NUMBER;
    });
}

void CacheVertices(const USkeletalMeshComponent& Mesh, const FSkeletalMeshLODRenderData& LOD,
    TArray<FReviewVertex>& Vertices, TArray<FReviewInfluence>& Influences)
{
    const FSkinWeightVertexBuffer* Weights = &LOD.SkinWeightVertexBuffer;
    if (!Weights)
    {
        return;
    }

    const FReferenceSkeleton& Skeleton = Mesh.GetSkeletalMeshAsset()->GetRefSkeleton();
    TArray<uint8> BoneRegions;
    BoneRegions.SetNumZeroed(Skeleton.GetNum());
    for (int32 Bone = 0; Bone < Skeleton.GetNum(); ++Bone)
    {
        const FString Name = Skeleton.GetBoneName(Bone).ToString();
        const int32 Parent = Skeleton.GetParentIndex(Bone);
        if (Parent != INDEX_NONE)
        {
            BoneRegions[Bone] = BoneRegions[Parent];
        }
        if (Name.EndsWith(TEXT("LeftHand")))
        {
            BoneRegions[Bone] |= RegionLeft;
        }
        if (Name.EndsWith(TEXT("RightHand")))
        {
            BoneRegions[Bone] |= RegionRight;
        }
        if (Name.StartsWith(TEXT("Robe")) || Name.StartsWith(TEXT("Loin")) || Name.StartsWith(TEXT("Apron")))
        {
            BoneRegions[Bone] |= RegionGarment;
        }
    }

    const FPositionVertexBuffer& Positions = LOD.StaticVertexBuffers.PositionVertexBuffer;
    Vertices.Reserve(Positions.GetNumVertices());
    Influences.Reserve(Positions.GetNumVertices() * 4);
    for (const FSkelMeshRenderSection& Section : LOD.RenderSections)
    {
        for (uint32 Vertex = Section.BaseVertexIndex; Vertex < Section.BaseVertexIndex + Section.NumVertices; ++Vertex)
        {
            const FVector3f Position = Positions.VertexPosition(Vertex);
            FReviewVertex Entry{FVector4f(Position.X, Position.Y, Position.Z, 1), Influences.Num(), 0, 0};
            uint32 Total = 0;
            uint32 RegionWeight[3] = {0, 0, 0};
            uint32 Offset = 0;
            uint32 InfluenceCount = 0;
            Weights->GetVertexInfluenceOffsetCount(Vertex, Offset, InfluenceCount);
            for (uint32 Index = 0; Index < InfluenceCount; ++Index)
            {
                const uint32 Weight = Weights->GetBoneWeight(Vertex, Index);
                if (!Weight)
                {
                    continue;
                }
                const uint32 MapIndex = Weights->GetBoneIndex(Vertex, Index);
                if (!Section.BoneMap.IsValidIndex(MapIndex))
                {
                    continue;
                }
                const int32 Bone = Section.BoneMap[MapIndex];
                Influences.Add({Bone, static_cast<float>(Weight)});
                Total += Weight;
                for (int32 Region = 0; Region < 3; ++Region)
                {
                    if (BoneRegions[Bone] & (1 << Region))
                    {
                        RegionWeight[Region] += Weight;
                    }
                }
            }
            Entry.NumInfluences = Influences.Num() - Entry.FirstInfluence;
            if (!Total)
            {
                continue;
            }
            for (int32 Index = Entry.FirstInfluence; Index < Influences.Num(); ++Index)
            {
                Influences[Index].Weight /= Total;
            }
            if (RegionWeight[0] * 2 >= Total)
            {
                Entry.Regions |= RegionLeft;
            }
            if (RegionWeight[1] * 2 >= Total)
            {
                Entry.Regions |= RegionRight;
            }
            if (RegionWeight[2] * 10 >= Total * 3)
            {
                Entry.Regions |= RegionGarment;
            }
            Vertices.Add(Entry);
        }
    }
}
}

FFuriousFivePoseHeights UFuriousFiveReview::MeasurePose(USkeletalMeshComponent* Mesh, float FloorZ)
{
    struct FCached
    {
        TArray<FReviewVertex> Vertices;
        TArray<FReviewInfluence> Influences;
    };
    static TMap<TWeakObjectPtr<const USkeletalMesh>, FCached> Cache;

    FFuriousFivePoseHeights Heights;
    const FSkeletalMeshLODRenderData* LOD = GetLOD(Mesh);
    if (!LOD || !Mesh->GetWorld() || Mesh->GetWorld()->WorldType != EWorldType::PIE)
    {
        return Heights;
    }
    FCached& Entry = Cache.FindOrAdd(Mesh->GetSkeletalMeshAsset());
    if (Entry.Vertices.IsEmpty())
    {
        CacheVertices(*Mesh, *LOD, Entry.Vertices, Entry.Influences);
    }
    TArray<FMatrix44f> RefToLocal;
    Mesh->GetCurrentRefToLocalMatrices(RefToLocal, 0);
    if (RefToLocal.IsEmpty() || Entry.Vertices.IsEmpty())
    {
        return Heights;
    }

    const FMatrix44f ToWorld(Mesh->GetComponentTransform().ToMatrixWithScale());
    TArray<FVector4f> HeightRows;
    HeightRows.SetNumUninitialized(RefToLocal.Num());
    for (int32 Index = 0; Index < RefToLocal.Num(); ++Index)
    {
        const FMatrix44f SkinToWorld = RefToLocal[Index] * ToWorld;
        HeightRows[Index] = FVector4f(SkinToWorld.M[0][2], SkinToWorld.M[1][2], SkinToWorld.M[2][2], SkinToWorld.M[3][2]);
    }
    Heights.HandsCm = FVector2D(MAX_flt);
    Heights.GarmentCm = MAX_flt;
    Heights.MeshCm = MAX_flt;
    const FReviewVertex* Lowest = nullptr;
    for (const FReviewVertex& Vertex : Entry.Vertices)
    {
        float Height = -FloorZ;
        for (int32 Index = Vertex.FirstInfluence; Index < Vertex.FirstInfluence + Vertex.NumInfluences; ++Index)
        {
            const FReviewInfluence& Influence = Entry.Influences[Index];
            Height += Dot4(Vertex.Position, HeightRows[Influence.Bone]) * Influence.Weight;
        }
        if (Height < Heights.MeshCm)
        {
            Heights.MeshCm = Height;
            Lowest = &Vertex;
        }
        if (Vertex.Regions & RegionLeft)
        {
            Heights.HandsCm.X = FMath::Min(Heights.HandsCm.X, static_cast<double>(Height));
        }
        if (Vertex.Regions & RegionRight)
        {
            Heights.HandsCm.Y = FMath::Min(Heights.HandsCm.Y, static_cast<double>(Height));
        }
        if (Vertex.Regions & RegionGarment)
        {
            Heights.GarmentCm = FMath::Min(Heights.GarmentCm, Height);
        }
    }
    if (Lowest)
    {
        const FReviewInfluence* Strongest = nullptr;
        for (int32 Index = Lowest->FirstInfluence; Index < Lowest->FirstInfluence + Lowest->NumInfluences; ++Index)
        {
            Strongest = !Strongest || Entry.Influences[Index].Weight > Strongest->Weight ? &Entry.Influences[Index] : Strongest;
        }
        if (Strongest)
        {
            Heights.LowestBone = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton().GetBoneName(Strongest->Bone);
        }
        Heights.LowestRest = FVector(Lowest->Position.X, Lowest->Position.Y, Lowest->Position.Z);
    }
    Heights.bValid = true;
    return Heights;
}

bool UFuriousFiveReview::PressKey(APlayerController* Player, FKey Key, bool bPressed)
{
    if (!Player || !Key.IsValid() || !Player->GetWorld() || Player->GetWorld()->WorldType != EWorldType::PIE)
    {
        return false;
    }
    const FInputKeyEventArgs Args(nullptr, IPlatformInputDeviceMapper::Get().GetDefaultInputDevice(), Key,
        bPressed ? IE_Pressed : IE_Released, 1.0f, false, FPlatformTime::Cycles64());
    return Player->InputKey(Args);
}

void UFuriousFiveReview::FinishCompiling()
{
    FAssetCompilingManager::Get().FinishAllCompilation();
}

float UFuriousFiveReview::BindBottom(const USkeletalMeshComponent* Mesh)
{
    const FSkeletalMeshLODRenderData* LOD = GetLOD(Mesh);
    if (!LOD)
    {
        return 0;
    }
    const FPositionVertexBuffer& Positions = LOD->StaticVertexBuffers.PositionVertexBuffer;
    float Bottom = MAX_flt;
    for (uint32 Index = 0; Index < Positions.GetNumVertices(); ++Index)
    {
        Bottom = FMath::Min(Bottom, Positions.VertexPosition(Index).Z);
    }
    return Bottom;
}

void UFuriousFiveReview::EvaluatePose(USkeletalMeshComponent* Mesh, float Seconds)
{
    if (Mesh)
    {
        Mesh->SetPosition(Seconds, false);
        Mesh->TickAnimation(0, false);
        Mesh->RefreshBoneTransforms();
    }
}

FFuriousFiveFloorReport UFuriousFiveReview::Audit(USkeletalMeshComponent* Mesh, UAnimSequence* Animation,
    const TArray<FVector2D>& LeftPlants, const TArray<FVector2D>& RightPlants, int32 SamplesPerSecond)
{
    FFuriousFiveFloorReport Report;
    const FSkeletalMeshLODRenderData* LOD = GetLOD(Mesh);
    if (!LOD || !Mesh->GetWorld() || Mesh->GetWorld()->WorldType != EWorldType::PIE || !Animation ||
        Animation->GetSkeleton() != Mesh->GetSkeletalMeshAsset()->GetSkeleton() || SamplesPerSecond < 8)
    {
        return Report;
    }

    TArray<FReviewVertex> Vertices;
    TArray<FReviewInfluence> Influences;
    CacheVertices(*Mesh, *LOD, Vertices, Influences);
    TArray<int32> ContactVertices;
    uint8 Regions = 0;
    for (int32 Index = 0; Index < Vertices.Num(); ++Index)
    {
        if (Vertices[Index].Regions)
        {
            ContactVertices.Add(Index);
            Regions |= Vertices[Index].Regions;
        }
    }
    if (Regions != (RegionLeft | RegionRight | RegionGarment))
    {
        return Report;
    }

    Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Mesh->bEnableUpdateRateOptimizations = false;
    Mesh->SetForcedLOD(1);
    Mesh->PlayAnimation(Animation, false);
    Mesh->SetPlayRate(0);
    const float Duration = Animation->GetPlayLength();
    const int32 Steps = FMath::Max(1, FMath::RoundToInt(Duration * SamplesPerSecond));
    const int32 FullMeshStride = FMath::Max(1, SamplesPerSecond / 200);
    const FMatrix44f ToWorld(Mesh->GetComponentTransform().ToMatrixWithScale());
    TArray<FMatrix44f> RefToLocal;
    TArray<FVector4f> HeightRows;

    Report.HandMinimumCm = FVector2D(MAX_flt);
    Report.PlantMaximumCm = FVector2D(-MAX_flt);
    Report.GarmentMinimumCm = MAX_flt;
    Report.MeshMinimumCm = MAX_flt;
    Report.HandPlantCount = LeftPlants.Num() + RightPlants.Num();
    FName TravelBone = Mesh->GetBoneName(0);
    const FReferenceSkeleton& RefSkeleton = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
    for (int32 Index = 0; Index < RefSkeleton.GetNum(); ++Index)
    {
        if (RefSkeleton.GetBoneName(Index).ToString().EndsWith(TEXT("Hips")))
        {
            TravelBone = RefSkeleton.GetBoneName(Index);
            break;
        }
    }
    FVector FirstRoot = FVector::ZeroVector;

    for (int32 Step = 0; Step <= Steps; ++Step)
    {
        const double Phase = static_cast<double>(Step) / Steps;
        const float Seconds = static_cast<float>(Phase * Duration);
        EvaluatePose(Mesh, Seconds);
        Mesh->GetCurrentRefToLocalMatrices(RefToLocal, 0);
        if (RefToLocal.IsEmpty())
        {
            return FFuriousFiveFloorReport();
        }
        HeightRows.SetNumUninitialized(RefToLocal.Num());
        for (int32 Index = 0; Index < RefToLocal.Num(); ++Index)
        {
            const FMatrix44f SkinToWorld = RefToLocal[Index] * ToWorld;
            HeightRows[Index] = FVector4f(SkinToWorld.M[0][2], SkinToWorld.M[1][2],
                SkinToWorld.M[2][2], SkinToWorld.M[3][2]);
        }
        const FVector PoseRoot = Mesh->GetBoneLocation(TravelBone);
        if (Step == 0)
        {
            FirstRoot = PoseRoot;
        }
        else
        {
            Report.RootTravelCm = FMath::Max(Report.RootTravelCm, static_cast<float>(FVector::Dist2D(FirstRoot, PoseRoot)));
        }

        const bool FullMesh = (Step % FullMeshStride) == 0 || Step == Steps;
        const int32 VertexCount = FullMesh ? Vertices.Num() : ContactVertices.Num();
        FVector2D Hands(MAX_flt);
        for (int32 Entry = 0; Entry < VertexCount; ++Entry)
        {
            const FReviewVertex& Vertex = Vertices[FullMesh ? Entry : ContactVertices[Entry]];
            float Height = 0;
            for (int32 Index = Vertex.FirstInfluence; Index < Vertex.FirstInfluence + Vertex.NumInfluences; ++Index)
            {
                const FReviewInfluence& Influence = Influences[Index];
                Height += Dot4(Vertex.Position, HeightRows[Influence.Bone]) * Influence.Weight;
            }
            if (Height < Report.MeshMinimumCm)
            {
                Report.MeshMinimumCm = Height;
                Report.MeshMinimumTime = Seconds;
            }
            if (Vertex.Regions & RegionLeft)
            {
                Hands.X = FMath::Min(Hands.X, static_cast<double>(Height));
            }
            if (Vertex.Regions & RegionRight)
            {
                Hands.Y = FMath::Min(Hands.Y, static_cast<double>(Height));
            }
            if ((Vertex.Regions & RegionGarment) && Height < Report.GarmentMinimumCm)
            {
                Report.GarmentMinimumCm = Height;
                Report.GarmentMinimumTime = Seconds;
            }
        }
        for (int32 Side = 0; Side < 2; ++Side)
        {
            if (Hands[Side] < Report.HandMinimumCm[Side])
            {
                Report.HandMinimumCm[Side] = Hands[Side];
                Report.HandMinimumTime[Side] = Seconds;
            }
            const TArray<FVector2D>& Windows = Side == 0 ? LeftPlants : RightPlants;
            if (ContainsPhase(Windows, Phase) && Hands[Side] > Report.PlantMaximumCm[Side])
            {
                Report.PlantMaximumCm[Side] = Hands[Side];
                Report.PlantMaximumTime[Side] = Seconds;
            }
        }
    }

    Report.Samples = Steps + 1;
    return Report;
}
