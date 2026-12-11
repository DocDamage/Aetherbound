#include "ABTraversalLift.h"

#include "../Audio/ABAudioSubsystem.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"

#define LOCTEXT_NAMESPACE "ABTraversalLift"

AABTraversalLift::AABTraversalLift()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("LiftOrigin")));

    Platform = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Platform"));
    Platform->SetupAttachment(RootComponent);
    Platform->SetMobility(EComponentMobility::Movable);
    Platform->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    Platform->SetCanEverAffectNavigation(false);

    UpperGate = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("UpperGate"));
    UpperGate->SetupAttachment(RootComponent);
    UpperGate->SetMobility(EComponentMobility::Movable);
    UpperGate->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    UpperGate->SetCanEverAffectNavigation(false);
}

void AABTraversalLift::BeginPlay()
{
    Super::BeginPlay();
    LowerPlatformHeight = Platform->GetRelativeLocation().Z;
    UpdateGate();
}

bool AABTraversalLift::IsRider(const ACharacter& Character) const
{
    return Character.GetMovementBaseObject() == Platform;
}

bool AABTraversalLift::FindCall(const ACharacter& Character, bool& bUpperCall) const
{
    const FTransform& Transform = GetActorTransform();
    const FVector Feet = Character.GetActorLocation() - FVector(0, 0, Character.GetSimpleCollisionHalfHeight());
    for (const bool bUpper : {false, true})
    {
        const FVector Offset = Feet - Transform.TransformPosition(bUpper ? UpperCall : LowerCall);
        if (FMath::Abs(Offset.Z) < 70.0 && Offset.SizeSquared2D() < FMath::Square(125.0))
        {
            bUpperCall = bUpper;
            return true;
        }
    }
    return false;
}

FText AABTraversalLift::Prompt(const ACharacter& Character) const
{
    const bool bRider = IsRider(Character);
    bool bUpperCall = false;
    if (!bRider && !FindCall(Character, bUpperCall))
    {
        return FText::GetEmpty();
    }
    if (bMoving)
    {
        return LOCTEXT("Moving", "Lift in transit");
    }
    if (bRider)
    {
        return bAtUpperStop ? LOCTEXT("RideDown", "E / West button   Ride to nave")
                            : LOCTEXT("RideUp", "E / West button   Ride to gallery");
    }
    return bUpperCall == bAtUpperStop ? LOCTEXT("Board", "Step onto the lift")
                                     : LOCTEXT("Call", "E / West button   Call lift");
}

bool AABTraversalLift::TryUse(const ACharacter& Character)
{
    const bool bRider = IsRider(Character);
    bool bUpperCall = false;
    if (!bRider && !FindCall(Character, bUpperCall))
    {
        return false;
    }
    if (!bMoving && (bRider || bUpperCall != bAtUpperStop))
    {
        bTargetUpper = bRider ? !bAtUpperStop : bUpperCall;
        bMoving = true;
        UpdateGate();
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->PlayEffect(TEXT("Chains"), TEXT("_chain_element_"), Platform->GetComponentLocation(), 0.46f);
        }
        SetActorTickEnabled(true);
    }
    return true;
}

void AABTraversalLift::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    FVector Next = Platform->GetRelativeLocation();
    const double Destination = LowerPlatformHeight + (bTargetUpper ? Rise : 0.0);
    Next.Z = FMath::FInterpConstantTo(Next.Z, Destination, DeltaSeconds, Speed);

    const FVector Delta = GetActorTransform().TransformPosition(Next) - Platform->GetComponentLocation();
    FCollisionQueryParams Query(SCENE_QUERY_STAT(LiftClearance), false, this);
    for (const ACharacter* Character : TActorRange<ACharacter>(GetWorld()))
    {
        if (IsRider(*Character))
        {
            Query.AddIgnoredActor(Character);
        }
    }
    const FBoxSphereBounds Bounds = Platform->Bounds;
    if (GetWorld()->SweepTestByObjectType(Bounds.Origin, Bounds.Origin + Delta, FQuat::Identity,
        FCollisionObjectQueryParams(ECC_Pawn), FCollisionShape::MakeBox(Bounds.BoxExtent - FVector(1)), Query))
    {
        return;
    }

    Platform->SetRelativeLocation(Next);
    if (Next.Z == Destination)
    {
        bAtUpperStop = bTargetUpper;
        bMoving = false;
        UpdateGate();
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->PlayEffect(TEXT("Metal"), TEXT("_metal_plate_"), Platform->GetComponentLocation(), 0.42f);
        }
        SetActorTickEnabled(false);
    }
}

void AABTraversalLift::UpdateGate()
{
    const bool bClosed = bMoving || !bAtUpperStop;
    UpperGate->SetVisibility(bClosed);
    UpperGate->SetCollisionEnabled(bClosed ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
}

#undef LOCTEXT_NAMESPACE
