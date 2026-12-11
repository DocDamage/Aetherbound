#include "WBLevelTools.h"

#include "ActiveSound.h"
#include "Algo/AnyOf.h"
#include "AudioDevice.h"
#include "AudioThread.h"
#include "Animation/AnimSequence.h"
#include "ActorFactories/ActorFactory.h"
#include "Builders/CubeBuilder.h"
#include "Components/BrushComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Level.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GenericPlatform/GenericPlatformInputDeviceMapper.h"
#include "InputKeyEventArgs.h"
#include "NavMesh/RecastNavMesh.h"
#include "NavMesh/NavMeshBoundsVolume.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "PhysicsEngine/BodySetup.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "ScopedTransaction.h"
#include "Sound/SoundCue.h"

#define LOCTEXT_NAMESPACE "AetherboundWorldBuilderNavigation"

bool UWBLevelTools::MeasureSkeletalPose(USkeletalMeshComponent* Mesh, UAnimSequence* Animation, float Seconds,
    FVector& Minimum, FVector& Maximum)
{
    const USkeletalMesh* Asset = Mesh ? Mesh->GetSkeletalMeshAsset() : nullptr;
    const FSkeletalMeshRenderData* Data = Asset ? Asset->GetResourceForRendering() : nullptr;
    if (!Data || !Mesh->IsRegistered() || Data->LODRenderData.IsEmpty() ||
        (Animation && Animation->GetSkeleton() != Asset->GetSkeleton()))
    {
        return false;
    }
    const FSkinWeightVertexBuffer* Skin = Mesh->GetSkinWeightBuffer(0);
    const FSkeletalMeshLODRenderData& LOD = Data->LODRenderData[0];
    if (!Skin || !LOD.GetNumVertices())
    {
        return false;
    }
    if (Animation)
    {
        Mesh->PlayAnimation(Animation, false);
        Mesh->SetPosition(Seconds, false);
        Mesh->TickAnimation(0.0f, false);
        Mesh->RefreshBoneTransforms();
    }
    TArray<FMatrix44f> RefToLocal;
    Mesh->CacheRefToLocalMatrices(RefToLocal);
    if (RefToLocal.IsEmpty())
    {
        return false;
    }
    TArray<FVector3f> Points;
    USkinnedMeshComponent::ComputeSkinnedPositions(Mesh, Points, RefToLocal, LOD, *Skin);
    FBox Bounds(ForceInit);
    const FTransform Transform = Mesh->GetComponentTransform();
    for (const FVector3f Point : Points)
    {
        Bounds += Transform.TransformPosition(FVector(Point));
    }
    if (!Bounds.IsValid)
    {
        return false;
    }
    Minimum = Bounds.Min;
    Maximum = Bounds.Max;
    return true;
}

bool UWBLevelTools::LogActiveSoundCues(UWorld* World, const FString& PackagePrefix)
{
    if (!World || PackagePrefix.IsEmpty())
    {
        return false;
    }
    FAudioDeviceHandle Device = World->GetAudioDevice();
    if (!Device.IsValid())
    {
        return false;
    }
    FAudioThread::RunCommandOnAudioThread([Device, PackagePrefix]()
    {
        for (const FActiveSound* Sound : Device->GetActiveSounds())
        {
            if (const USoundCue* Cue = Sound ? Cast<USoundCue>(Sound->GetSound()) : nullptr)
            {
                const FString Path = Cue->GetPathName();
                if (Path.StartsWith(PackagePrefix))
                {
                    UE_LOG(LogTemp, Display, TEXT("AB_PIE_ACTIVE_SOUND %s"), *Path);
                }
            }
        }
    });
    return true;
}

bool UWBLevelTools::ConfigureNavigationVolume(ANavMeshBoundsVolume* Volume, FVector Size)
{
    if (!IsValid(Volume) || !Volume->GetWorld() || Volume->GetWorld()->IsGameWorld()
        || Size.GetMin() <= 0.0)
    {
        return false;
    }

    const FScopedTransaction Transaction(LOCTEXT("BuildNavBounds", "Configure navigation bounds"));
    Volume->Modify();
    Volume->SetActorScale3D(FVector::OneVector);

    UCubeBuilder* Builder = NewObject<UCubeBuilder>(Volume);
    Builder->X = static_cast<float>(Size.X);
    Builder->Y = static_cast<float>(Size.Y);
    Builder->Z = static_cast<float>(Size.Z);
    UActorFactory::CreateBrushForVolumeActor(Volume, Builder);
    Volume->GetBrushComponent()->UpdateBounds();
    Volume->MarkPackageDirty();

    if (UNavigationSystemV1* Navigation = FNavigationSystem::GetCurrent<UNavigationSystemV1>(Volume->GetWorld()))
    {
        Navigation->OnNavigationBoundsUpdated(Volume);
    }
    return Volume->GetBrushComponent()->Bounds.BoxExtent.GetMin() > 0.0;
}

void UWBLevelTools::SetComponentNavigation(UStaticMeshComponent* Component, bool bRelevant)
{
    if (!IsValid(Component) || !Component->GetWorld() || Component->GetWorld()->IsGameWorld())
    {
        return;
    }

    const UBodySetup* Body = Component->GetBodySetup();
    // Interchange meshes can have an empty custom nav collision cache and valid physics triangles.
    const bool bUsePhysicsGeometry = bRelevant && Body && Body->CollisionTraceFlag == CTF_UseComplexAsSimple
        && Component->HasCustomNavigableGeometry() == EHasCustomNavigableGeometry::Yes;
    const bool bRelevanceChanged = Component->CanEverAffectNavigation() != bRelevant;
    if (!bUsePhysicsGeometry && !bRelevanceChanged)
    {
        return;
    }

    Component->Modify();
    if (bUsePhysicsGeometry)
    {
        Component->SetCustomNavigableGeometry(EHasCustomNavigableGeometry::No);
    }
    if (bRelevanceChanged)
    {
        Component->SetCanEverAffectNavigation(bRelevant);
    }
    else
    {
        FNavigationSystem::UpdateComponentData(*Component);
    }
}

void UWBLevelTools::SetCameraOcclusionTrace(UStaticMeshComponent* Component, bool bOccluder)
{
    if (!IsValid(Component) || !Component->GetWorld() || Component->GetWorld()->IsGameWorld())
    {
        return;
    }

    // ABCameraOcclusion is the first project trace channel in DefaultEngine.ini.
    const ECollisionResponse Response = bOccluder ? ECR_Overlap : ECR_Ignore;
    if ((bOccluder && Component->bUseDefaultCollision)
        || Component->GetCollisionResponseToChannel(ECC_GameTraceChannel1) != Response)
    {
        Component->Modify();
        // Keep the loaded responses on this instance so the mesh asset cannot reset the trace channel on load.
        Component->bUseDefaultCollision = false;
        Component->SetCollisionResponseToChannel(ECC_GameTraceChannel1, Response);
    }
}

int32 UWBLevelTools::CompactGroundCover(ULevel* Level, const TArray<FString>& MeshPrefixes)
{
    UWorld* World = Level ? Level->GetWorld() : nullptr;
    if (!World || World->IsGameWorld())
    {
        return 0;
    }

    constexpr double CellSize = 2000.0;
    TMap<FIntPoint, TMap<UStaticMesh*, TArray<AStaticMeshActor*>>> Cells;
    for (AActor* Actor : Level->Actors)
    {
        AStaticMeshActor* Foliage = Cast<AStaticMeshActor>(Actor);
        if (!IsValid(Foliage))
        {
            continue;
        }

        UStaticMeshComponent* Component = Foliage->GetStaticMeshComponent();
        UStaticMesh* Mesh = Component->GetStaticMesh();
        if (!Mesh || !Component->OverrideMaterials.IsEmpty() || !Foliage->Tags.IsEmpty()
            || !Component->ComponentTags.IsEmpty() || Component->GetComponentScale().GetMin() <= 0.0)
        {
            continue;
        }

        const FString Name = Mesh->GetName();
        if (!Algo::AnyOf(MeshPrefixes, [&Name](const FString& Prefix) { return Name.StartsWith(Prefix); }))
        {
            continue;
        }

        TArray<AActor*> Children;
        Foliage->GetAttachedActors(Children);
        if (Children.IsEmpty())
        {
            const FVector Position = Component->GetComponentLocation();
            const FIntPoint Cell(FMath::FloorToInt(Position.X / CellSize), FMath::FloorToInt(Position.Y / CellSize));
            Cells.FindOrAdd(Cell).FindOrAdd(Mesh).Add(Foliage);
        }
    }

    int32 InstanceCount = 0;
    FActorSpawnParameters Spawn;
    Spawn.OverrideLevel = Level;
    for (const auto& Cell : Cells)
    {
        const FVector Origin(Cell.Key.X * CellSize, Cell.Key.Y * CellSize, 0.0);
        for (const auto& Batch : Cell.Value)
        {
            const TArray<AStaticMeshActor*>& Originals = Batch.Value;
            if (Originals.Num() < 2)
            {
                continue;
            }

            AActor* Container = World->SpawnActor<AActor>(Origin, FRotator::ZeroRotator, Spawn);
            if (!Container)
            {
                continue;
            }
            Container->SetActorLabel(FString::Printf(TEXT("Ground Cover %d %d - %s"),
                Cell.Key.X, Cell.Key.Y, *Batch.Key->GetName()));

            auto* Instances = NewObject<UHierarchicalInstancedStaticMeshComponent>(Container);
            Instances->SetMobility(EComponentMobility::Static);
            Instances->SetStaticMesh(Batch.Key);
            Instances->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Instances->SetCanEverAffectNavigation(false);
            Container->SetRootComponent(Instances);
            Container->AddInstanceComponent(Instances);
            Instances->SetWorldLocation(Origin);

            TArray<FTransform> Transforms;
            Transforms.Reserve(Originals.Num());
            for (const AStaticMeshActor* Original : Originals)
            {
                Transforms.Add(Original->GetStaticMeshComponent()->GetComponentTransform());
            }
            Instances->AddInstances(Transforms, false, true, false);
            Instances->RegisterComponent();
            Container->MarkPackageDirty();

            for (AStaticMeshActor* Original : Originals)
            {
                World->DestroyActor(Original);
            }
            InstanceCount += Transforms.Num();
        }
    }
    return InstanceCount;
}

int32 UWBLevelTools::BuildNavigationForStart(ANavMeshBoundsVolume* Volume, FVector Start, bool& bStartOnNavMesh)
{
    bStartOnNavMesh = false;
    if (!IsValid(Volume) || !Volume->GetWorld() || Volume->GetWorld()->IsGameWorld())
    {
        return 0;
    }

    UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(Volume->GetWorld());
    if (!NavSystem)
    {
        return 0;
    }

    NavSystem->OnNavigationBoundsUpdated(Volume);
    NavSystem->Build();
    ARecastNavMesh* Mesh = Cast<ARecastNavMesh>(NavSystem->GetDefaultNavDataInstance(FNavigationSystem::Create));
    if (!Mesh)
    {
        return 0;
    }

    Mesh->EnsureBuildCompletion();
    FNavLocation Projected;
    bStartOnNavMesh = NavSystem->ProjectPointToNavigation(Start, Projected, FVector(60.0, 60.0, 160.0), Mesh);
    if (bStartOnNavMesh)
    {
        Mesh->MarkPackageDirty();
    }
    return Mesh->GetNumActiveTiles();
}

bool UWBLevelTools::ProjectNavigationPoint(UWorld* World, FVector Point, FVector Extent, FVector& Projected)
{
    UNavigationSystemV1* Navigation = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;
    FNavLocation Location;
    if (!Navigation || !Navigation->ProjectPointToNavigation(Point, Location, Extent))
    {
        return false;
    }
    Projected = Location.Location;
    return true;
}

UNavigationPath* UWBLevelTools::FindNavigationPath(UObject* WorldContext, FVector Start, FVector End)
{
    return IsValid(WorldContext)
        ? UNavigationSystemV1::FindPathToLocationSynchronously(WorldContext, Start, End, Cast<APawn>(WorldContext))
        : nullptr;
}

bool UWBLevelTools::SendPIEKey(APlayerController* Controller, FName KeyName, bool bPressed)
{
    const FKey Key(KeyName);
    const UWorld* World = IsValid(Controller) ? Controller->GetWorld() : nullptr;
    if (!World || World->WorldType != EWorldType::PIE ||
        !Controller->IsLocalController() || !Controller->PlayerInput || !Key.IsValid())
    {
        return false;
    }

    const FInputDeviceId Device = IPlatformInputDeviceMapper::Get().GetDefaultInputDevice();
    Controller->InputKey(FInputKeyEventArgs(nullptr, Device, Key, bPressed ? IE_Pressed : IE_Released,
        bPressed ? 1.0f : 0.0f, false, FPlatformTime::Cycles64()));
    return true;
}

#undef LOCTEXT_NAMESPACE
