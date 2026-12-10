#include "WBTrailheadTools.h"

#include "Algo/AllOf.h"
#include "Components/BoxComponent.h"
#include "Editor.h"
#include "Engine/Level.h"
#include "Engine/LevelStreaming.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "FileHelpers.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/FileManager.h"
#include "Misc/PackageName.h"
#include "NavMesh/RecastNavMesh.h"
#include "NavigationSystem.h"
#include "ScopedTransaction.h"
#include "UObject/StrongObjectPtr.h"
#include "UObject/UnrealType.h"

#define LOCTEXT_NAMESPACE "WBTrailheadTools"

namespace
{
constexpr double CapsuleHalfHeight = 88.0;
constexpr double CapsuleRadius = 32.0;
constexpr double SpawnOffset = 94.0;
constexpr double MinSeparation = 300.0;

struct FResolvedEndpoint
{
    TStrongObjectPtr<UWorld> World;
    FName ArrivalTag;
    FName ExitId;
    FWBTrailheadPreview Preview;
};

struct FTravelExitProperties
{
    UClass* Class = LoadObject<UClass>(nullptr, TEXT("/Script/Aetherbound.ABTravelExit"));
    FNameProperty* ExitId = FindFProperty<FNameProperty>(Class, TEXT("ExitId"));
    FNameProperty* DestinationStart = FindFProperty<FNameProperty>(Class, TEXT("DestinationStart"));
    FTextProperty* DestinationName = FindFProperty<FTextProperty>(Class, TEXT("DestinationName"));
    FSoftObjectProperty* Destination = FindFProperty<FSoftObjectProperty>(Class, TEXT("Destination"));

    bool IsAvailable() const { return Class && ExitId && DestinationStart && DestinationName && Destination; }
};

FText ForMap(const FWBTrailheadEndpoint& Endpoint, const FText& Message)
{
    return FText::Format(LOCTEXT("MapError", "{0} — {1}"),
        FText::FromString(Endpoint.Map.ToSoftObjectPath().GetAssetName()), Message);
}

bool Fail(FText& Error, const FText& Reason)
{
    Error = Reason;
    return false;
}

bool Resolve(const FWBTrailheadEndpoint& Endpoint, const FString& RouteId, const TCHAR* Side,
    FResolvedEndpoint& Resolved, FText& Error)
{
    const FString PackageName = Endpoint.Map.ToSoftObjectPath().GetLongPackageName();
    if (!PackageName.StartsWith(TEXT("/Game/Aetherbound/World/")) || !FPackageName::DoesPackageExist(PackageName))
    {
        return Fail(Error, LOCTEXT("ProjectMaps", "Choose two saved maps under Aetherbound/World."));
    }

    UWorld* World = Endpoint.Map.LoadSynchronous();
    if (!World || !World->PersistentLevel || World->IsGameWorld())
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("UnavailableMap", "The editor could not load this map.")));
    }
    if (World->GetWorldPartition() || World->PersistentLevel->IsUsingExternalActors())
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("ExternalActors", "This tool supports maps with embedded actors.")));
    }

    Resolved.World.Reset(World);
    Resolved.ArrivalTag = FName(*FString::Printf(TEXT("trailhead.%s.arrival.%s"), *RouteId, Side));
    Resolved.ExitId = FName(*FString::Printf(TEXT("trailhead.%s.exit.%s"), *RouteId, Side));
    return true;
}

bool ResolvePair(const FWBTrailheadEndpoint& First, const FWBTrailheadEndpoint& Second, const FString& RouteId,
    FResolvedEndpoint& A, FResolvedEndpoint& B, FText& Error)
{
    Error = FText::GetEmpty();
    if (!GEditor || GEditor->PlayWorld || IsRunningCommandlet())
    {
        return Fail(Error, LOCTEXT("EditorOnly", "End Play in Editor before editing trailheads."));
    }
    if (RouteId.IsEmpty() || RouteId.Len() > 64 || !Algo::AllOf(RouteId, [](TCHAR C)
        {
            return (C >= 'a' && C <= 'z') || (C >= '0' && C <= '9') || C == '-' || C == '_';
        }))
    {
        return Fail(Error, LOCTEXT("InvalidId", "Use 1–64 lowercase letters, digits, hyphens or underscores for the route ID."));
    }
    if (First.Map == Second.Map || First.Name.IsEmptyOrWhitespace() || Second.Name.IsEmptyOrWhitespace())
    {
        return Fail(Error, LOCTEXT("DistinctEnds", "Choose two different maps and enter a destination name for each."));
    }

    return Resolve(First, RouteId, TEXT("a"), A, Error) && Resolve(Second, RouteId, TEXT("b"), B, Error);
}

FString SavedMapRevision(const UWorld& World)
{
    TArray<FName> Packages{World.GetOutermost()->GetFName()};
    for (const ULevelStreaming* Streaming : World.GetStreamingLevels())
    {
        Packages.AddUnique(Streaming->GetWorldAssetPackageFName());
    }
    Packages.Sort(FNameLexicalLess());
    FString Revision;
    for (const FName Name : Packages)
    {
        const FString PackageName = Name.ToString();
        const UPackage* Loaded = FindPackage(nullptr, *PackageName);
        FString Filename;
        if ((Loaded && Loaded->IsDirty()) || !FPackageName::DoesPackageExist(PackageName, &Filename))
        {
            return {};
        }
        const FFileStatData Stat = IFileManager::Get().GetStatData(*Filename);
        if (!Stat.bIsValid)
        {
            return {};
        }
        Revision += FString::Printf(TEXT("%s:%lld:%lld\n"), *PackageName, Stat.FileSize, Stat.ModificationTime.GetTicks());
    }
    return Revision;
}

bool FitArrivalCapsule(UWorld& World, double RequestedZ, FVector& Center)
{
    const FCollisionShape Capsule = FCollisionShape::MakeCapsule(CapsuleRadius, CapsuleHalfHeight);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(TrailheadArrival));
    for (const APlayerStart* Start : TActorRange<APlayerStart>(&World))
    {
        Query.AddIgnoredActor(Start);
    }

    // Recast's height can differ from the actual collision surface by several centimetres.
    const FVector Bottom = Center - FVector(0, 0, 55);
    const double ClampedZ = FMath::Clamp(RequestedZ, Center.Z - 30.0, Center.Z + 55.0);
    for (const double Z : {ClampedZ, Center.Z, Center.Z + 55.0})
    {
        const FVector Top(Center.X, Center.Y, Z);
        FHitResult Ground;
        if (!World.SweepSingleByChannel(Ground, Top, Bottom, FQuat::Identity, ECC_Pawn, Capsule, Query)
            || Ground.bStartPenetrating || Ground.ImpactNormal.Z < 0.71)
        {
            continue;
        }
        const FVector Standing = Ground.Location + FVector(0, 0, 6.0);
        if (!World.OverlapBlockingTestByChannel(Standing, FQuat::Identity, ECC_Pawn, Capsule, Query))
        {
            Center = Standing;
            return true;
        }
    }
    return false;
}

bool ValidateNavigation(const FWBTrailheadEndpoint& Endpoint, FResolvedEndpoint& Resolved, FText& Error)
{
    UWorld& World = *Resolved.World.Get();
    if (Endpoint.Arrival.ContainsNaN() || Endpoint.Departure.ContainsNaN() || !FMath::IsFinite(Endpoint.ArrivalYaw))
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("InvalidPoints", "Enter finite arrival and departure coordinates.")));
    }
    if (UNavigationSystemV1::IsNavigationBeingBuilt(&World))
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("BuildingNav", "Wait for Recast to finish building.")));
    }
    const auto* Navigation = FNavigationSystem::GetCurrent<UNavigationSystemV1>(&World);
    const auto* Mesh = Navigation ? Cast<ARecastNavMesh>(Navigation->GetDefaultNavDataInstance()) : nullptr;
    if (!Mesh || Mesh->GetNumActiveTiles() == 0)
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("MissingNav", "Build navigation in the open map.")));
    }

    FNavLocation Arrival, Departure;
    const FVector Extent(55, 55, 150);
    if (!Mesh->ProjectPoint(Endpoint.Arrival, Arrival, Extent))
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("ArrivalNav", "The arrival needs a nearby Recast polygon.")));
    }
    if (!Mesh->ProjectPoint(Endpoint.Departure, Departure, Extent))
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("DepartureNav", "The departure needs a nearby Recast polygon.")));
    }
    if (FVector::Dist2D(Arrival.Location, Departure.Location) < MinSeparation)
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("TooClose", "Place the arrival at least 3 m from the departure.")));
    }

    const FPathFindingResult Result = Mesh->FindPath(Mesh->GetConfig(),
        FPathFindingQuery(Mesh, *Mesh, Arrival.Location, Departure.Location));
    if (!Result.IsSuccessful() || !Result.Path.IsValid() || Result.IsPartial())
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("Disconnected", "Recast has no complete path from arrival to departure.")));
    }

    FWBTrailheadPreview& Preview = Resolved.Preview;
    Preview.Arrival = Arrival.Location + FVector(0, 0, SpawnOffset);
    Preview.Departure = Departure.Location + FVector(0, 0, SpawnOffset);
    Preview.DistanceCm = Result.Path->GetLength();
    for (const FNavPathPoint& Point : Result.Path->GetPathPoints())
    {
        Preview.Path.Add(Point.Location);
    }

    if (!FitArrivalCapsule(World, Endpoint.Arrival.Z, Preview.Arrival))
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("BlockedStart", "The character capsule is blocked at the arrival.")));
    }

    return true;
}

bool Validate(const FWBTrailheadEndpoint& Endpoint, const FWBTrailheadPreview& Staged,
    FResolvedEndpoint& Resolved, const FTravelExitProperties& Travel, FText& Error)
{
    UWorld& World = *Resolved.World.Get();
    if (!FMath::IsFinite(Endpoint.ArrivalYaw))
    {
        return Fail(Error, ForMap(Endpoint, LOCTEXT("InvalidYaw", "Enter a finite arrival rotation.")));
    }
    for (const AActor* Actor : World.PersistentLevel->Actors)
    {
        if (!IsValid(Actor))
        {
            continue;
        }
        if (const auto* Start = Cast<APlayerStart>(Actor); Start && Start->PlayerStartTag == Resolved.ArrivalTag)
        {
            return Fail(Error, ForMap(Endpoint, LOCTEXT("DuplicateArrival", "This route ID already has an arrival.")));
        }
        if (Actor->IsA(Travel.Class) && Travel.ExitId->GetPropertyValue_InContainer(Actor) == Resolved.ExitId)
        {
            return Fail(Error, ForMap(Endpoint, LOCTEXT("DuplicateExit", "This route ID already has a departure.")));
        }
    }
    if (&World == GEditor->GetEditorWorldContext().World())
    {
        if (!ValidateNavigation(Endpoint, Resolved, Error))
        {
            return false;
        }
    }
    else
    {
        if (Staged.Path.Num() < 2 || Staged.ValidatedMap != Endpoint.Map.ToSoftObjectPath()
            || Staged.RequestedArrival != Endpoint.Arrival || Staged.RequestedDeparture != Endpoint.Departure
            || Staged.MapRevision.IsEmpty() || Staged.MapRevision != SavedMapRevision(World))
        {
            return Fail(Error, ForMap(Endpoint, LOCTEXT("StageRequired", "Open this map and validate this end against its live Recast mesh.")));
        }
        Resolved.Preview = Staged;
    }

    const FWBTrailheadPreview& Preview = Resolved.Preview;
    const UBoxComponent* DefaultBounds = Travel.Class->GetDefaultObject<AActor>()->FindComponentByClass<UBoxComponent>();
    if (!DefaultBounds)
    {
        return Fail(Error, LOCTEXT("MissingBounds", "The travel actor has no interaction bounds."));
    }
    const FVector ExitExtent = DefaultBounds->GetUnscaledBoxExtent();
    const FBox NewGate(Preview.Departure - ExitExtent, Preview.Departure + ExitExtent);
    for (const AActor* Actor : World.PersistentLevel->Actors)
    {
        if (!IsValid(Actor) || !Actor->IsA(Travel.Class))
        {
            continue;
        }
        if (const UBoxComponent* Bounds = Actor->FindComponentByClass<UBoxComponent>())
        {
            // Component-to-world state can be unregistered until an inactive level opens.
            const FBox ExistingGate = Bounds->CalcBounds(Actor->GetActorTransform()).GetBox();
            if (ExistingGate.Intersect(NewGate) ||
                ExistingGate.ExpandBy(FVector(CapsuleRadius, CapsuleRadius, CapsuleHalfHeight)).IsInsideOrOn(Preview.Arrival))
            {
                return Fail(Error, ForMap(Endpoint, LOCTEXT("Overlap", "A proposed endpoint overlaps an existing departure.")));
            }
        }
    }
    return true;
}

bool SpawnEnd(const FWBTrailheadEndpoint& Draft, const FWBTrailheadEndpoint& Destination,
    const FResolvedEndpoint& End, const FResolvedEndpoint& Other, const FTravelExitProperties& Travel,
    TArray<AActor*>& Spawned)
{
    UWorld* World = End.World.Get();
    FActorSpawnParameters Spawn;
    Spawn.OverrideLevel = World->PersistentLevel;
    Spawn.ObjectFlags |= RF_Transactional;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

    auto* Start = World->SpawnActor<APlayerStart>(End.Preview.Arrival, FRotator(0, Draft.ArrivalYaw, 0), Spawn);
    if (!Start)
    {
        return false;
    }
    Spawned.Add(Start);
    Start->Modify();
    Start->PlayerStartTag = End.ArrivalTag;
    Start->SetActorLabel(FString::Printf(TEXT("%s Arrival from %s"), *Draft.Name.ToString(), *Destination.Name.ToString()));

    AActor* Exit = World->SpawnActor<AActor>(Travel.Class, End.Preview.Departure, FRotator::ZeroRotator, Spawn);
    if (!Exit)
    {
        return false;
    }
    Spawned.Add(Exit);
    Exit->Modify();
    Travel.ExitId->SetPropertyValue_InContainer(Exit, End.ExitId);
    Travel.DestinationStart->SetPropertyValue_InContainer(Exit, Other.ArrivalTag);
    Travel.DestinationName->SetPropertyValue_InContainer(Exit, Destination.Name);
    Travel.Destination->SetPropertyValue_InContainer(Exit, FSoftObjectPtr(Destination.Map.ToSoftObjectPath()));
    Exit->SetActorLabel(FString::Printf(TEXT("%s Trail to %s"), *Draft.Name.ToString(), *Destination.Name.ToString()));
    return true;
}
}

FText UWBTrailheadTools::StageTrailheadEndpoint(const FWBTrailheadEndpoint& Endpoint, FWBTrailheadPreview& Preview)
{
    Preview = {};
    if (!GEditor || GEditor->PlayWorld || IsRunningCommandlet())
    {
        return LOCTEXT("StageEditorOnly", "End Play in Editor before validating a trailhead.");
    }
    FText Error;
    FResolvedEndpoint End;
    if (!Resolve(Endpoint, FString(), TEXT(""), End, Error))
    {
        return Error;
    }
    if (End.World.Get() != GEditor->GetEditorWorldContext().World())
    {
        return ForMap(Endpoint, LOCTEXT("StageOpenMap", "Open this map before validating this end."));
    }
    if (!ValidateNavigation(Endpoint, End, Error))
    {
        return Error;
    }

    FString Revision = SavedMapRevision(*End.World.Get());
    if (Revision.IsEmpty())
    {
        return ForMap(Endpoint, LOCTEXT("SaveBeforeStage", "Save this map and its streaming levels before validating it."));
    }
    Preview = MoveTemp(End.Preview);
    Preview.ValidatedMap = Endpoint.Map.ToSoftObjectPath();
    Preview.RequestedArrival = Endpoint.Arrival;
    Preview.RequestedDeparture = Endpoint.Departure;
    Preview.MapRevision = MoveTemp(Revision);
    return FText::GetEmpty();
}

FText UWBTrailheadTools::PreviewTrailheadPair(const FWBTrailheadEndpoint& First, const FWBTrailheadEndpoint& Second,
    const FWBTrailheadPreview& StagedFirst, const FWBTrailheadPreview& StagedSecond,
    const FString& RouteId, FWBTrailheadPreview& FirstPreview, FWBTrailheadPreview& SecondPreview)
{
    FText Error;
    FirstPreview = {};
    SecondPreview = {};
    const FTravelExitProperties Travel;
    FResolvedEndpoint A, B;
    if (!Travel.IsAvailable())
    {
        return LOCTEXT("MissingTravelClass", "The Aetherbound travel actor is unavailable.");
    }
    if (!ResolvePair(First, Second, RouteId, A, B, Error) ||
        !Validate(First, StagedFirst, A, Travel, Error) || !Validate(Second, StagedSecond, B, Travel, Error))
    {
        return Error;
    }
    FirstPreview = MoveTemp(A.Preview);
    SecondPreview = MoveTemp(B.Preview);
    return FText::GetEmpty();
}

FText UWBTrailheadTools::CreateTrailheadPair(const FWBTrailheadEndpoint& First, const FWBTrailheadEndpoint& Second,
    const FWBTrailheadPreview& StagedFirst, const FWBTrailheadPreview& StagedSecond, const FString& RouteId)
{
    FText Error;
    const FTravelExitProperties Travel;
    FResolvedEndpoint A, B;
    if (!Travel.IsAvailable())
    {
        return LOCTEXT("MissingTravelClass", "The Aetherbound travel actor is unavailable.");
    }
    if (!ResolvePair(First, Second, RouteId, A, B, Error) ||
        !Validate(First, StagedFirst, A, Travel, Error) || !Validate(Second, StagedSecond, B, Travel, Error))
    {
        return Error;
    }

    FScopedTransaction Transaction(LOCTEXT("AddPair", "Create reciprocal trailheads"));
    const bool bADirty = A.World->GetOutermost()->IsDirty();
    const bool bBDirty = B.World->GetOutermost()->IsDirty();
    A.World->PersistentLevel->Modify();
    B.World->PersistentLevel->Modify();
    TArray<AActor*> Spawned;
    if (!SpawnEnd(First, Second, A, B, Travel, Spawned) || !SpawnEnd(Second, First, B, A, Travel, Spawned))
    {
        for (AActor* Actor : Spawned)
        {
            Actor->GetWorld()->DestroyActor(Actor, false, true);
        }
        Transaction.Cancel();
        A.World->GetOutermost()->SetDirtyFlag(bADirty);
        B.World->GetOutermost()->SetDirtyFlag(bBDirty);
        return LOCTEXT("SpawnFailed", "The pair could not be created. Both maps were restored.");
    }

    A.World->MarkPackageDirty();
    B.World->MarkPackageDirty();
    GEditor->RedrawLevelEditingViewports();
    return FText::GetEmpty();
}

FText UWBTrailheadTools::SaveTrailheadMaps(const FWBTrailheadEndpoint& First, const FWBTrailheadEndpoint& Second,
    const FString& RouteId)
{
    FText Error;
    FResolvedEndpoint A, B;
    if (!ResolvePair(First, Second, RouteId, A, B, Error))
    {
        return Error;
    }
    return UEditorLoadingAndSavingUtils::SavePackages({ A.World->GetOutermost(), B.World->GetOutermost() }, true)
        ? FText::GetEmpty()
        : LOCTEXT("SaveFailed", "One or both maps could not be saved. Check the Output Log and retry.");
}

#undef LOCTEXT_NAMESPACE
