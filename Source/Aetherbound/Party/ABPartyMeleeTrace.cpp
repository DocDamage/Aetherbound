#include "ABPartyBattleEncounter.h"
#include "ABMeleeTraceSource.h"

#include "Components/BoxComponent.h"
#include "Engine/World.h"

#if AB_WITH_MELEE_TRACE
#include "MeleeTraceComponent.h"
#include "MeleeTraceShape.h"

DEFINE_LOG_CATEGORY_STATIC(LogABMeleeTrace, Log, All);
#endif

const FName UABMeleeTraceSource::Hilt(TEXT("ABStrikeHilt"));
const FName UABMeleeTraceSource::Tip(TEXT("ABStrikeTip"));

void UABMeleeTraceSource::SetSegment(FVector Start, FVector End, FVector Direction)
{
    StartPoint = Start;
    EndPoint = End;
    Orientation = Direction.ToOrientationQuat();
}

bool UABMeleeTraceSource::DoesSocketExist(FName Name) const
{
    return Name == Hilt || Name == Tip || Super::DoesSocketExist(Name);
}

FTransform UABMeleeTraceSource::GetSocketTransform(FName Name, ERelativeTransformSpace Space) const
{
    if (Name != Hilt && Name != Tip)
    {
        return Super::GetSocketTransform(Name, Space);
    }
    const FTransform World(Orientation, Name == Hilt ? StartPoint : EndPoint);
    if (Space == RTS_World)
    {
        return World;
    }
    if (Space == RTS_Actor && GetOwner())
    {
        return World.GetRelativeTransform(GetOwner()->GetActorTransform());
    }
    return World.GetRelativeTransform(GetComponentTransform());
}

void AABPartyBattleEncounter::SampleMeleeTrace(FVector Start, FVector End, FVector Direction, float Progress)
{
#if AB_WITH_MELEE_TRACE
    constexpr ECollisionChannel BattleMeleeChannel = ECC_GameTraceChannel2;
    if (bContactApplied || bLastContactTraceHit || !TargetMesh.IsValid() || !GetWorld())
    {
        return;
    }
    if (!MeleeTraceComponent)
    {
        FActorSpawnParameters Spawn;
        Spawn.Owner = this;
        Spawn.ObjectFlags |= RF_Transient;
        Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        AActor* Receiver = GetWorld()->SpawnActor<AActor>(FVector::ZeroVector, FRotator::ZeroRotator, Spawn);
        if (!Receiver)
        {
            return;
        }
        Receiver->SetActorHiddenInGame(true);
        Receiver->Tags.Add(TEXT("ABBattleMeleeReceiver"));
        MeleeTraceReceiver = NewObject<UBoxComponent>(Receiver, TEXT("StrikeReceiver"), RF_Transient);
        Receiver->SetRootComponent(MeleeTraceReceiver);
        Receiver->AddInstanceComponent(MeleeTraceReceiver);
        MeleeTraceReceiver->SetMobility(EComponentMobility::Movable);
        MeleeTraceReceiver->SetGenerateOverlapEvents(false);
        MeleeTraceReceiver->SetCanEverAffectNavigation(false);
        MeleeTraceReceiver->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        MeleeTraceReceiver->SetCollisionResponseToAllChannels(ECR_Ignore);
        MeleeTraceReceiver->SetCollisionResponseToChannel(BattleMeleeChannel, ECR_Block);
        MeleeTraceReceiver->RegisterComponent();

        MeleeTraceSource = NewObject<UABMeleeTraceSource>(this, TEXT("StrikeTraceSource"), RF_Transient);
        MeleeTraceSource->SetupAttachment(GetRootComponent());
        MeleeTraceSource->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        MeleeTraceSource->SetCanEverAffectNavigation(false);
        AddInstanceComponent(MeleeTraceSource);
        MeleeTraceSource->RegisterComponent();

        UMeleeTraceComponent* Trace = NewObject<UMeleeTraceComponent>(this, TEXT("BattleMeleeTrace"), RF_Transient);
        MeleeTraceComponent = Trace;
        AddInstanceComponent(Trace);
        Trace->SetTraceChannel(BattleMeleeChannel);
        Trace->RegisterComponent();
        // Advance the trace after the battle pose, so its samples and the hit frame use the same pose.
        Trace->SetComponentTickEnabled(false);
    }

    UMeleeTraceComponent& Trace = *CastChecked<UMeleeTraceComponent>(MeleeTraceComponent);
    MeleeTraceSource->SetSegment(Start, End, Direction);
    if (!bLastContactTraced)
    {
        const FVector TargetExtent = TargetMesh->Bounds.BoxExtent;
        const double Width = FMath::Clamp(FMath::Min(TargetExtent.X, TargetExtent.Y) * 0.66, 21.0, 48.0);
        const double Height = FMath::Clamp(TargetExtent.Z * 0.32, 28.0, 73.0);
        MeleeTraceReceiver->SetBoxExtent(FVector(Width, Width, Height), false);
        MeleeTraceReceiver->SetWorldLocation(Aim + Forward * 15.0);
        MeleeTraceReceiver->SetCollisionEnabled(ECollisionEnabled::QueryOnly);

        FMeleeTraceInfo Info;
        Info.StartSocketName = UABMeleeTraceSource::Hilt;
        Info.EndSocketName = UABMeleeTraceSource::Tip;
        Info.TraceDensity = bLastContactArmed ? 10 : 2;
        Info.TraceShape = UMeleeTraceShape_Sphere::MakeSphereShape(bLastContactArmed ? 8.0f : 10.0f);
        Trace.StartTraceWithContext(Info, this);
        bLastContactTraced = Trace.IsAnyTraceActive();
    }
    if (bLastContactTraced && Progress >= 0.28f)
    {
        Trace.TickComponent(0.0f, LEVELTICK_All, &Trace.PrimaryComponentTick);
        bLastContactTraceHit = Trace.GetActorsHitByTraceWithContext(this).Contains(MeleeTraceReceiver->GetOwner());
        if (bLastContactTraceHit)
        {
            UE_LOG(LogABMeleeTrace, Verbose, TEXT("Melee Trace contact encounter=%s attacker=%d target=%d armed=%d"),
                *EncounterId.ToString(), MovingIndex, TargetIndex, bLastContactArmed);
        }
        else if (Progress >= 0.56f)
        {
            UE_LOG(LogABMeleeTrace, Verbose, TEXT("Melee Trace miss encounter=%s attacker=%d target=%d tip_error_cm=%.1f"),
                *EncounterId.ToString(), MovingIndex, TargetIndex, FVector::Distance(End, Aim));
        }
    }
#endif
}

void AABPartyBattleEncounter::EndMeleeTrace()
{
#if AB_WITH_MELEE_TRACE
    if (UMeleeTraceComponent* Trace = Cast<UMeleeTraceComponent>(MeleeTraceComponent); Trace && Trace->IsAnyTraceActive())
    {
        Trace->EndTraceWithContext(this);
    }
    if (MeleeTraceReceiver)
    {
        MeleeTraceReceiver->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
#endif
}

void AABPartyBattleEncounter::EndPlay(const EEndPlayReason::Type Reason)
{
    EndMeleeTrace();
    if (MeleeTraceReceiver && MeleeTraceReceiver->GetOwner())
    {
        MeleeTraceReceiver->GetOwner()->Destroy();
    }
    Super::EndPlay(Reason);
}
