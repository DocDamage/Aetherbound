#include "ABCameraManager.h"
#include "ABCameraOcclusion.h"
#include "Components/PrimitiveComponent.h"
#include "ABCameraZone.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"

AABCameraManager::AABCameraManager()
{
    ViewPitchMin = -89.0f;
    ViewPitchMax = 0.0f;
}

void AABCameraManager::ResetFraming()
{
    FramedPawn.Reset();
    SetGameCameraCutThisFrame();
}

const AABCameraZone* AABCameraManager::FindCameraZone(const APawn& Pawn) const
{
    TArray<AActor*> Overlaps;
    Pawn.GetOverlappingActors(Overlaps, AABCameraZone::StaticClass());
    const AABCameraZone* Winner = nullptr;
    for (const AActor* Actor : Overlaps)
    {
        const AABCameraZone* Candidate = CastChecked<AABCameraZone>(Actor);
        if (!Winner || Candidate->Priority > Winner->Priority
            || (Candidate->Priority == Winner->Priority && Candidate->ZoneId.LexicalLess(Winner->ZoneId)))
        {
            Winner = Candidate;
        }
    }
    return Winner;
}

FVector AABCameraManager::ResolveCollision(const APawn& Pawn, const FVector& Focus, const FVector& Desired) const
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(AetherboundCamera), true, &Pawn);
    TArray<UPrimitiveComponent*> FloorCutaways;
    ABCameraOcclusion::CollectFloorCutaways(Pawn, FloorCutaways);
    Query.AddIgnoredComponents(FloorCutaways);
    FHitResult Hit;
    const FCollisionShape Shape = FCollisionShape::MakeSphere(14.0f);
    while (GetWorld()->SweepSingleByChannel(Hit, Focus, Desired, FQuat::Identity, ECC_Camera, Shape, Query))
    {
        UPrimitiveComponent* Component = Hit.GetComponent();
        if (!ABCameraOcclusion::CanHide(Component))
        {
            return Hit.bStartPenetrating ? Desired : Hit.Location;
        }
        Query.AddIgnoredComponent(Component);
    }
    return Desired;
}

void AABCameraManager::UpdateViewTargetInternal(FTViewTarget& OutVT, float DeltaTime)
{
    APawn* Pawn = Cast<APawn>(OutVT.Target);
    if (!Pawn)
    {
        FramedPawn.Reset();
        Super::UpdateViewTargetInternal(OutVT, DeltaTime);
        return;
    }

    const AABCameraZone* Zone = FindCameraZone(*Pawn);
    const FABCameraSettings& Settings = Zone ? Zone->GetSettings() : DefaultSettings;
    const FVector Focus = Pawn->GetActorLocation() + FVector(0.0, 0.0, Settings.FocusHeight);
    const bool bFixed = Zone && Settings.Mode == EABCameraMode::Fixed;
    const FRotator Rotation = bFixed ? Zone->GetFixedCamera().GetComponentRotation() : Settings.FollowRotation;
    const FVector Desired = bFixed
        ? Zone->GetFixedCamera().GetComponentLocation()
        : Focus - Rotation.Vector() * Settings.Distance;
    const float Alpha = FramedPawn.Get() == Pawn ? 1.0f - FMath::Exp(-Settings.BlendSpeed * DeltaTime) : 1.0f;
    FramedPawn = Pawn;

    SmoothedLocation = FMath::Lerp(SmoothedLocation, Desired, Alpha);
    SmoothedRotation = FQuat::Slerp(SmoothedRotation, Rotation.Quaternion(), Alpha);
    SmoothedFOV = FMath::Lerp(SmoothedFOV, Settings.FOV, Alpha);

    const FVector ViewLocation = Settings.bCheckCollision
        ? ResolveCollision(*Pawn, Focus, SmoothedLocation) : SmoothedLocation;
    OutVT.POV.Location = ViewLocation;
    OutVT.POV.Rotation = ViewLocation.Equals(SmoothedLocation, 1.0)
        ? SmoothedRotation.Rotator() : (Focus - ViewLocation).Rotation();
    OutVT.POV.FOV = SmoothedFOV;
}
