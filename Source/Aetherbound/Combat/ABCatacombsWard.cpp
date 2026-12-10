#include "ABCatacombsWard.h"

#include "../Core/ABPlayerController.h"
#include "../Movement/ABExplorer.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"

#define LOCTEXT_NAMESPACE "ABCatacombsWard"

namespace
{
constexpr double PulseRadius = 265.0;
constexpr double StrikeRange = 195.0;
constexpr double WindupSeconds = 1.30;
constexpr double RecoverySeconds = 1.18;
const FLinearColor Amber(1.0f, 0.27f, 0.035f);
const FLinearColor Blue(0.11f, 0.65f, 1.0f);
}

const FName AABCatacombsWard::RetryArrival(TEXT("Catacombs.FromWardDefeat"));

AABCatacombsWard::AABCatacombsWard()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("WardRoot")));

    ActivationBounds = CreateDefaultSubobject<UBoxComponent>(TEXT("ActivationBounds"));
    ActivationBounds->SetupAttachment(GetRootComponent());
    ActivationBounds->InitBoxExtent(FVector(112, 105, 110));
    ActivationBounds->SetRelativeLocation(FVector(-445, 0, 88));
    ActivationBounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    ActivationBounds->SetCollisionObjectType(ECC_WorldDynamic);
    ActivationBounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    ActivationBounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
    ActivationBounds->SetCanEverAffectNavigation(false);

    Sentinel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Sentinel"));
    Sentinel->SetupAttachment(GetRootComponent());
    Sentinel->SetCollisionProfileName(TEXT("NoCollision"));
    Sentinel->SetCanEverAffectNavigation(false);

    Telegraph = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Telegraph"));
    Telegraph->SetupAttachment(GetRootComponent());
    Telegraph->SetCollisionProfileName(TEXT("NoCollision"));
    Telegraph->SetCanEverAffectNavigation(false);
    Telegraph->CastShadow = false;
    Telegraph->SetVisibility(false);

    WardLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("WardLight"));
    WardLight->SetupAttachment(GetRootComponent());
    WardLight->SetRelativeLocation(FVector(-62, 0, 128));
    WardLight->SetAttenuationRadius(570.0f);
    WardLight->SetCastShadows(false);
    WardLight->SetIntensity(0.0f);
}

bool AABCatacombsWard::IsFighting() const
{
    return Phase == EABWardPhase::Watching || Phase == EABWardPhase::Windup || Phase == EABWardPhase::Recovery;
}

bool AABCatacombsWard::IsWithin(const AABExplorer& Explorer, double Distance) const
{
    const FVector Offset = Explorer.GetActorLocation() - GetActorLocation();
    return FMath::Abs(Offset.Z - Explorer.GetSimpleCollisionHalfHeight()) < 100.0 &&
        Offset.SizeSquared2D() <= FMath::Square(Distance);
}

bool AABCatacombsWard::IsReadyToStrike(const AABExplorer* Explorer) const
{
    return Explorer && Phase == EABWardPhase::Recovery && !bStruckThisOpening && IsWithin(*Explorer, StrikeRange);
}

double AABCatacombsWard::GetWindupRemaining() const
{
    return Phase == EABWardPhase::Windup ? FMath::Max(0.0, PhaseEndsAt - GetWorld()->GetTimeSeconds()) : 0.0;
}

void AABCatacombsWard::BeginEncounter(AABPlayerController& Controller)
{
    if (Phase != EABWardPhase::Dormant || Controller.GetCatacombsProgress() != EABCatacombsProgress::Investigating)
    {
        return;
    }
    ActivePlayer = &Controller;
    PlayerHealth = WardHealth = MaxHealth;
    LastImpact = EABWardImpact::None;
    ImpactGlowEndsAt = StrikeGlowEndsAt = 0.0;
    TelegraphMaterial = Telegraph->CreateDynamicMaterialInstance(0);
    SetActorTickEnabled(true);
    SetPhase(EABWardPhase::Watching, 0.3);
}

void AABCatacombsWard::RestoreCleared()
{
    Phase = EABWardPhase::Victory;
    WardHealth = 0;
    ActivationBounds->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SetActorHiddenInGame(true);
    SetActorTickEnabled(false);
}

void AABCatacombsWard::SetPhase(EABWardPhase NewPhase, double Duration)
{
    Phase = NewPhase;
    PhaseEndsAt = GetWorld()->GetTimeSeconds() + Duration;
    if (Phase == EABWardPhase::Recovery)
    {
        bStruckThisOpening = false;
    }
}

void AABCatacombsWard::ResolvePulse(AABExplorer& Explorer)
{
    ImpactGlowEndsAt = GetWorld()->GetTimeSeconds() + 0.24;
    LastImpact = EABWardImpact::Missed;
    if (IsWithin(Explorer, PulseRadius))
    {
        LastImpact = EABWardImpact::Dodged;
        if (!Explorer.IsWardDodging())
        {
            LastImpact = EABWardImpact::Hit;
            --PlayerHealth;
        }
    }
    if (PlayerHealth > 0)
    {
        SetPhase(EABWardPhase::Recovery, RecoverySeconds);
    }
    else
    {
        SetPhase(EABWardPhase::Defeated);
        if (AABPlayerController* Controller = ActivePlayer.Get())
        {
            Controller->OnCatacombsDefeat(*this);
        }
    }
}

void AABCatacombsWard::Strike(AABExplorer& Explorer)
{
    if (!IsReadyToStrike(&Explorer) || Explorer.IsWardDodging())
    {
        return;
    }
    AABPlayerController* Controller = ActivePlayer.Get();
    if (WardHealth == 1 && (!Controller || !Controller->DispelCatacombsWard()))
    {
        return;
    }
    bStruckThisOpening = true;
    StrikeGlowEndsAt = GetWorld()->GetTimeSeconds() + 0.25;
    if (--WardHealth == 0)
    {
        SetPhase(EABWardPhase::Victory, 0.80);
    }
}

void AABCatacombsWard::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const double Now = GetWorld()->GetTimeSeconds();
    AABPlayerController* Controller = ActivePlayer.Get();
    AABExplorer* Explorer = Controller ? Cast<AABExplorer>(Controller->GetPawn()) : nullptr;
    if (IsFighting() && (!Explorer || !IsWithin(*Explorer, 1030.0)))
    {
        SetPhase(EABWardPhase::Dormant);
        WardLight->SetIntensity(0.0f);
        Telegraph->SetVisibility(false);
        SetActorTickEnabled(false);
        return;
    }
    if (Phase == EABWardPhase::Watching && Now >= PhaseEndsAt && IsWithin(*Explorer, PulseRadius + 45.0))
    {
        SetPhase(EABWardPhase::Windup, WindupSeconds);
    }
    else if (Phase == EABWardPhase::Windup && Now >= PhaseEndsAt)
    {
        ResolvePulse(*Explorer);
    }
    else if (Phase == EABWardPhase::Recovery && Now >= PhaseEndsAt)
    {
        SetPhase(EABWardPhase::Watching, 0.28);
    }
    else if (Phase == EABWardPhase::Victory && Now >= PhaseEndsAt)
    {
        RestoreCleared();
        return;
    }

    const bool bCharging = Phase == EABWardPhase::Windup;
    const bool bImpact = Now < ImpactGlowEndsAt;
    const bool bFeedback = Now < StrikeGlowEndsAt;
    const FLinearColor Color = bCharging || bImpact ? Amber : Blue;
    Telegraph->SetVisibility(bCharging || bImpact);
    if (TelegraphMaterial)
    {
        const float Pulse = bImpact ? 5.5f : FMath::Lerp(1.5f, 4.8f, 1.0f - GetWindupRemaining() / WindupSeconds);
        TelegraphMaterial->SetVectorParameterValue(TEXT("Glow"), Color * Pulse);
    }
    WardLight->SetLightColor(bFeedback ? FLinearColor(1.0f, 0.95f, 0.52f) : Color);
    WardLight->SetIntensity(bFeedback ? 1850.0f : (bCharging || bImpact ? 990.0f : 650.0f));
    if (Phase == EABWardPhase::Defeated && !bImpact)
    {
        SetActorTickEnabled(false);
    }
}

FText AABCatacombsWard::GetPrompt(const AABExplorer* Explorer) const
{
    switch (Phase)
    {
        case EABWardPhase::Watching:
            return LOCTEXT("Approach", "Approach the Hollow Sentinel");
        case EABWardPhase::Windup:
            return LOCTEXT("Windup", "Pulse charging   |   Shift / RB  Dodge");
        case EABWardPhase::Recovery:
            if (bStruckThisOpening)
            {
                return LOCTEXT("Struck", "Ward cracked   |   Watch for the next pulse");
            }
            return IsReadyToStrike(Explorer) ? LOCTEXT("Strike", "Ward open   |   F / East  Strike")
                                             : LOCTEXT("Close", "Ward open   |   Close in to strike");
        case EABWardPhase::Defeated:
            return LOCTEXT("Defeat", "Defeated   |   E / West  Retry from the lower hall");
        default:
            return FText::GetEmpty();
    }
}

#undef LOCTEXT_NAMESPACE
