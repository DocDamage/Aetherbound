#include "ABPartySpellCircle.h"

#include "ABPartyBattleEncounter.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
struct FSpellLayer
{
    const TCHAR* Material;
    float Diameter;
    float Rotation;
    float Strength;
};

constexpr FSpellLayer SpellLayers[] = {
    {TEXT("Rim"), 2.30f, 53.0f, 0.78f},
    {TEXT("Glyph"), 2.10f, -36.0f, 0.84f},
    {TEXT("Runes"), 1.65f, 30.0f, 0.72f},
    {TEXT("Seal"), 1.20f, -59.0f, 0.66f},
    {TEXT("Mist"), 2.49f, 17.0f, 0.12f},
};
}

AABPartySpellCircle::AABPartySpellCircle()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AABPartySpellCircle::Play(AABPartyBattleEncounter& Encounter, FVector Ground, FLinearColor Tint, float Seconds)
{
    UWorld* World = Encounter.GetWorld();
    UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
    if (!World || !Plane || !Encounter.IsPresentingBattle())
    {
        return;
    }

    TArray<UMaterialInterface*, TInlineAllocator<UE_ARRAY_COUNT(SpellLayers)>> SourceMaterials;
    for (const FSpellLayer& Layer : SpellLayers)
    {
        const FString Path = FString::Printf(
            TEXT("/Game/Aetherbound/Marketplace/VFX/MagicCircle/M_%s.M_%s"), Layer.Material, Layer.Material);
        UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn);
        if (!Material)
        {
            return;
        }
        SourceMaterials.Add(Material);
    }

    FActorSpawnParameters Params;
    Params.Owner = &Encounter;
    AABPartySpellCircle* Circle = World->SpawnActor<AABPartySpellCircle>(Ground, FRotator::ZeroRotator, Params);
    if (!Circle)
    {
        return;
    }
    Circle->Duration = Seconds;
    Circle->SetLifeSpan(Seconds);
    for (int32 Index = 0; Index < SourceMaterials.Num(); ++Index)
    {
        UStaticMeshComponent* Mesh = NewObject<UStaticMeshComponent>(Circle);
        Mesh->SetupAttachment(Circle->GetRootComponent());
        Mesh->SetRelativeLocation(FVector(0.0, 0.0, 3.0 + Index * 0.45));
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetStaticMesh(Plane);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetGenerateOverlapEvents(false);
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCastShadow(false);
        Mesh->RegisterComponent();
        UMaterialInstanceDynamic* Material = Mesh->CreateDynamicMaterialInstance(0, SourceMaterials[Index]);
        Material->SetVectorParameterValue(TEXT("Tint"), Tint * (0.46f * SpellLayers[Index].Strength));
        Material->SetScalarParameterValue(TEXT("Fade"), 0.0f);
        Circle->GlyphMeshes.Add(Mesh);
        Circle->Materials.Add(Material);
    }
    Circle->SetActorTickEnabled(true);
}

void AABPartySpellCircle::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const AABPartyBattleEncounter* Encounter = Cast<AABPartyBattleEncounter>(GetOwner());
    if (!Encounter || !Encounter->IsPresentingBattle())
    {
        Destroy();
        return;
    }
    Age += DeltaSeconds;
    const float Progress = FMath::Clamp(Age / Duration, 0.0f, 1.0f);
    const float Fade = FMath::Min(FMath::Clamp(Progress / 0.19f, 0.0f, 1.0f),
        1.0f - FMath::SmoothStep(0.55f, 1.0f, Progress));
    const float Spread = FMath::Lerp(0.76f, 1.08f, FMath::SmoothStep(0.0f, 0.65f, Progress));
    for (int32 Index = 0; Index < GlyphMeshes.Num(); ++Index)
    {
        GlyphMeshes[Index]->SetRelativeScale3D(FVector(SpellLayers[Index].Diameter * Spread));
        GlyphMeshes[Index]->SetRelativeRotation(FRotator(0.0, Age * SpellLayers[Index].Rotation, 0.0));
        Materials[Index]->SetScalarParameterValue(TEXT("Fade"), Fade);
    }
}
