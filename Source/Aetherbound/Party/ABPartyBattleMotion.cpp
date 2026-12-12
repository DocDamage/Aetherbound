#include "ABPartyBattleEncounter.h"

#include "ABGearAppearance.h"
#include "ABOpeningGathering.h"
#include "ABPartyBattleEffects.h"
#include "ABPartySpellCircle.h"
#include "../Audio/ABAudioSubsystem.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "Animation/AnimSequence.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "NiagaraComponent.h"

namespace
{
constexpr float JumpHeight = 430.0f;
constexpr float LaunchDuration = 0.36f;

struct FCombatCue
{
    const TCHAR* Category;
    const TCHAR* Match;
    float Volume;

    void Play(const UObject& Context, FVector Position) const
    {
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(&Context))
        {
            Audio->PlayEffect(FName(Category), Match, Position, Volume);
        }
    }
};

struct FEnemySpellEffects
{
    EABBattleEffect Projectile;
    EABBattleEffect Impact;
    FLinearColor Circle;
    float ImpactScale;
    FCombatCue Charge;
    FCombatCue Release;
    FCombatCue Land;
};

FEnemySpellEffects SpellEffects(EABEnemySpell Spell)
{
    switch (Spell)
    {
        case EABEnemySpell::Fire:
            return {EABBattleEffect::FireBolt, EABBattleEffect::FireImpact, FLinearColor(1.7f, 0.37f, 0.14f), 0.37f,
                {TEXT("Fire"), TEXT("_sparkling_"), 0.36f}, {TEXT("Effect"), TEXT("_fire_ball_"), 0.48f},
                {TEXT("Fire"), TEXT("_short_steam_"), 0.46f}};
        case EABEnemySpell::Stone:
            return {EABBattleEffect::StoneBolt, EABBattleEffect::StoneImpact, FLinearColor(1.25f, 0.82f, 0.34f), 0.44f,
                {TEXT("Objects"), TEXT("_moveable_stone_pile_"), 0.38f}, {TEXT("Weapon"), TEXT("_heavy_swing_"), 0.42f},
                {TEXT("Ceramics"), TEXT("_tile_"), 0.46f}};
        case EABEnemySpell::Frost:
            return {EABBattleEffect::FrostBolt, EABBattleEffect::FrostImpact, FLinearColor(0.22f, 0.85f, 1.75f), 0.42f,
                {TEXT("Ice"), TEXT("_crack_"), 0.34f}, {TEXT("Movements"), TEXT("_quick_dash_"), 0.38f},
                {TEXT("Ice"), TEXT("_cube_"), 0.47f}};
        case EABEnemySpell::Glass:
            return {EABBattleEffect::GlassBolt, EABBattleEffect::GlassImpact, FLinearColor(0.35f, 1.75f, 1.48f), 0.27f,
                {TEXT("Effect"), TEXT("_energy_rise_"), 0.29f}, {TEXT("Weapon"), TEXT("_sharp_spike_"), 0.38f},
                {TEXT("Glass"), TEXT("_break_"), 0.45f}};
        case EABEnemySpell::Lightning:
            return {EABBattleEffect::LightningBolt, EABBattleEffect::LightningImpact, FLinearColor(0.85f, 0.64f, 1.8f), 0.18f,
                {TEXT("Effect"), TEXT("_energy_rise_"), 0.36f}, {TEXT("Electricity"), TEXT("_shock_"), 0.44f},
                {TEXT("Effect"), TEXT("_thunder_short_"), 0.45f}};
        default:
            return {EABBattleEffect::GhostBolt, EABBattleEffect::GhostImpact, FLinearColor(0.75f, 0.34f, 1.9f), 0.43f,
                {TEXT("Effect"), TEXT("_energy_morph_sweep_"), 0.39f}, {TEXT("Effect"), TEXT("_teleport_"), 0.34f},
                {TEXT("Effect"), TEXT("_explode_"), 0.40f}};
    }
}

const TCHAR* EnemyVoiceCue(EABEnemyVoice Voice)
{
    switch (Voice)
    {
        case EABEnemyVoice::Feline: return TEXT("quick_growl_tiger_chuff");
        case EABEnemyVoice::Hound: return TEXT("_beast_");
        case EABEnemyVoice::Giant: return TEXT("_low_pulsated_trumpet_");
        case EABEnemyVoice::Restless: return TEXT("_scream_and_attack_");
        case EABEnemyVoice::Amphibian: return TEXT("_medium_frog_");
        case EABEnemyVoice::Draconic: return TEXT("_low_roar_");
        default: return nullptr;
    }
}

void PrepareShotMesh(AActor& Owner, TObjectPtr<UStaticMeshComponent>& Component, FName Name,
    UStaticMesh* Mesh)
{
    if (!Component && Mesh)
    {
        Component = NewObject<UStaticMeshComponent>(&Owner, Name);
        Component->SetupAttachment(Owner.GetRootComponent());
        Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Component->SetCanEverAffectNavigation(false);
        Component->SetGenerateOverlapEvents(false);
        Component->bDisallowNanite = true;
        Component->SetVisibility(false);
        Component->RegisterComponent();
    }
    if (Component)
    {
        Component->SetStaticMesh(Mesh);
        Component->SetVisibility(false);
    }
}

FVector ShotAxis(const FBoxSphereBounds& Bounds)
{
    const FVector E = Bounds.BoxExtent;
    return E.X >= E.Y && E.X >= E.Z ? FVector::ForwardVector :
        (E.Y >= E.Z ? FVector::RightVector : FVector::UpVector);
}

void PlaceShotMesh(UStaticMeshComponent& Component, const FVector& Center, const FQuat& Rotation, double Length)
{
    const FBoxSphereBounds Bounds = Component.GetStaticMesh()->GetBounds();
    const double Scale = Length / FMath::Max(2.0 * Bounds.BoxExtent.GetMax(), 1.0);
    Component.SetWorldTransform(FTransform(Rotation, Center - Rotation.RotateVector(Bounds.Origin * Scale), FVector(Scale)));
    Component.SetVisibility(true);
}

FVector Torso(const USkeletalMeshComponent& Body)
{
    return Body.GetComponentLocation() + FVector::UpVector * Body.Bounds.BoxExtent.Z * 1.1;
}

FName FindBone(const USkinnedMeshComponent& Mesh, std::initializer_list<const TCHAR*> Suffixes)
{
    for (const TCHAR* Suffix : Suffixes)
    {
        const FName Exact(Suffix);
        if (Mesh.GetBoneIndex(Exact) != INDEX_NONE)
        {
            return Exact;
        }
        for (int32 Index = 0; Index < Mesh.GetNumBones(); ++Index)
        {
            const FName Name = Mesh.GetBoneName(Index);
            if (Name.ToString().EndsWith(Suffix, ESearchCase::IgnoreCase))
            {
                return Name;
            }
        }
    }
    return NAME_None;
}

FVector BonePoint(const USkinnedMeshComponent& Mesh, FName Bone)
{
    return Mesh.GetBoneTransform(Mesh.GetBoneIndex(Bone)).GetLocation();
}

float Ease(float Value)
{
    return FMath::SmoothStep(0.0f, 1.0f, FMath::Clamp(Value, 0.0f, 1.0f));
}

void MoveBone(UPoseableMeshComponent& Pose, FName Bone, FVector Position, FVector From, FVector To)
{
    FTransform Transform = Pose.GetBoneTransformByName(Bone, EBoneSpaces::WorldSpace);
    if (!From.IsNearlyZero() && !To.IsNearlyZero())
    {
        Transform.SetRotation(FQuat::FindBetweenVectors(From, To) * Transform.GetRotation());
    }
    Transform.SetLocation(Position);
    Pose.SetBoneTransformByName(Bone, Transform, EBoneSpaces::WorldSpace);
    Pose.RefreshBoneTransforms();
}

FVector ReachPose(UPoseableMeshComponent& Pose, const USkeletalMeshComponent& Source,
    FName Upper, FName Lower, FName EndBone, FVector Goal, FVector BendHint)
{
    const FVector Root = BonePoint(Source, Upper);
    const FVector RestJoint = BonePoint(Source, Lower);
    const FVector RestEnd = BonePoint(Source, EndBone);
    const double UpperLength = FVector::Distance(Root, RestJoint);
    const double LowerLength = FVector::Distance(RestJoint, RestEnd);
    const FVector Direction = (Goal - Root).GetSafeNormal();
    if (UpperLength < 1.0 || LowerLength < 1.0 || Direction.IsNearlyZero())
    {
        return RestEnd;
    }
    const double Distance = FMath::Clamp(FVector::Distance(Goal, Root),
        FMath::Abs(UpperLength - LowerLength) + 0.01, UpperLength + LowerLength - 0.01);
    const double Along = (FMath::Square(UpperLength) - FMath::Square(LowerLength) + FMath::Square(Distance)) /
        (2.0 * Distance);
    FVector Bend = FVector::VectorPlaneProject(RestJoint - Root, Direction).GetSafeNormal();
    if (Bend.IsNearlyZero())
    {
        Bend = FVector::VectorPlaneProject(BendHint, Direction).GetSafeNormal();
    }
    const FVector Joint = Root + Direction * Along +
        Bend * FMath::Sqrt(FMath::Max(0.0, FMath::Square(UpperLength) - FMath::Square(Along)));
    const FVector End = Root + Direction * Distance;
    MoveBone(Pose, Upper, Root, RestJoint - Root, Joint - Root);
    MoveBone(Pose, Lower, Joint, RestEnd - RestJoint, End - Joint);
    MoveBone(Pose, EndBone, End, FVector::ZeroVector, FVector::ZeroVector);
    return End;
}

float FindPlantedFrame(const UAnimSequence& Run)
{
    constexpr int32 SamplesPerSecond = 60;
    const int32 Samples = FMath::Min(FMath::CeilToInt(Run.GetPlayLength() * SamplesPerSecond), 240);
    for (int32 Frame = 0; Frame < Samples; ++Frame)
    {
        const float Time = static_cast<float>(Frame) / SamplesPerSecond;
        const FAnimExtractContext Context(static_cast<double>(Time));
        if (Run.EvaluateCurveData(TEXT("contact_l"), Context) > 0.5f ||
            Run.EvaluateCurveData(TEXT("contact_r"), Context) > 0.5f)
        {
            return Time;
        }
    }
    return 0.0f;
}
}

USkeletalMeshComponent* AABPartyBattleEncounter::Combatant(int32 Index) const
{
    if (Index < 0)
    {
        AActor* Visual = GetEnemyProfile(-Index - 1).Visual;
        return IsValid(Visual) ? Visual->FindComponentByClass<USkeletalMeshComponent>() : nullptr;
    }
    return PartyMeshes.IsValidIndex(Index) ? PartyMeshes[Index].Get() : nullptr;
}

FVector AABPartyBattleEncounter::GetCombatantPosition(int32 Index) const
{
    const USkeletalMeshComponent* Mesh = Combatant(Index);
    return Mesh ? Mesh->GetComponentLocation() : FVector::ZeroVector;
}

bool AABPartyBattleEncounter::BeginJump(int32 Warrior, FSimpleDelegate Completed)
{
    USkeletalMeshComponent* Source = Combatant(Warrior);
    if (ContactBeat != EContactBeat::Idle || !bBattlePresentation || !HasPartyStage() ||
        !Source || !Source->GetSkeletalMeshAsset() || !Source->IsVisible())
    {
        return false;
    }
    MovingMesh = Source;
    MovingIndex = Warrior;
    MovingHome = Source->GetComponentTransform();
    OnContactComplete = MoveTemp(Completed);
    ContactBeat = EContactBeat::Launch;
    BeatTime = 0.0f;
    SetActorTickEnabled(true);
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->PlayEffect(TEXT("Movements"), TEXT("medium_dash"), Source->GetComponentLocation(), 0.54f);
    }
    return true;
}

bool AABPartyBattleEncounter::BeginStationaryAttack(int32 Index, int32 Target, UAnimSequence* Animation,
    EContactBeat Beat, FSimpleDelegate Impact, FSimpleDelegate Completed)
{
    USkeletalMeshComponent* Source = Combatant(Index);
    if (ContactBeat != EContactBeat::Idle || !bBattlePresentation || !Source || !Animation ||
        !Source->GetSkeletalMeshAsset() || Animation->GetSkeleton() != Source->GetSkeletalMeshAsset()->GetSkeleton())
    {
        return false;
    }
    MovingMesh = Source;
    MovingIndex = Index;
    TargetIndex = Target;
    MovingHome = Source->GetComponentTransform();
    OnContact = MoveTemp(Impact);
    OnContactComplete = MoveTemp(Completed);
    bContactApplied = false;
    ContactBeat = Beat;
    BeatTime = 0.0f;
    Source->PlayAnimation(Animation, false);
    Source->Stop();
    ContactAttack = Animation;
    SetActorTickEnabled(true);
    return true;
}

bool AABPartyBattleEncounter::BeginEnemyCast(int32 Slot, int32 LeadTarget, FSimpleDelegate Impact, FSimpleDelegate Completed)
{
    const int32 Index = EnemyCombatantId(Slot);
    const FABPartyEnemy Profile = GetEnemyProfile(Slot);
    if (!BeginStationaryAttack(Index, LeadTarget, Profile.Cast, EContactBeat::Cast, MoveTemp(Impact), MoveTemp(Completed)))
    {
        return false;
    }
    SwingTime = FMath::Clamp(Profile.Cast->GetPlayLength(), 0.6f, 2.2f);
    ImpactTime = SwingTime * 0.63f;
    const FEnemySpellEffects Effects = SpellEffects(Profile.Spell);
    ABBattleEffects::Preload(Effects.Projectile);
    ABBattleEffects::Preload(Effects.Impact);
    ShowSpellCircle(Index, Effects.Circle, SwingTime);
    Effects.Charge.Play(*this, MovingHome.GetLocation());
    return true;
}

bool AABPartyBattleEncounter::BeginEnemyShot(int32 Slot, int32 Target, const FABEnemyRangedAttack& Shot,
    FSimpleDelegate Impact, FSimpleDelegate Completed)
{
    USkeletalMeshComponent* Defender = Combatant(Target);
    if (!Shot.Projectile || !Defender || !BeginStationaryAttack(EnemyCombatantId(Slot), Target,
        Shot.Animation, EContactBeat::Shot, MoveTemp(Impact), MoveTemp(Completed)))
    {
        return false;
    }
    USkeletalMeshComponent& Source = *MovingMesh.Get();
    const FVector Direction = (Defender->GetComponentLocation() - Source.GetComponentLocation()).GetSafeNormal2D();
    if (!Direction.IsNearlyZero())
    {
        Source.SetWorldRotation(FRotator(0.0, Direction.Rotation().Yaw - 90.0, 0.0));
    }
    ShotStyle = Shot.Style;
    ShotHand = ShotStyle == EABEnemyRangedStyle::Bow ?
        FindBone(Source, {TEXT("hand_l"), TEXT("LeftHand"), TEXT("hand.L")}) :
        FindBone(Source, {TEXT("hand_r"), TEXT("RightHand"), TEXT("hand.R")});
    PrepareShotMesh(*this, ShotProjectile, TEXT("EnemyShotProjectile"), Shot.Projectile);
    PrepareShotMesh(*this, ShotLauncher, TEXT("EnemyShotLauncher"), Shot.Launcher);
    ABBattleEffects::Preload(EABBattleEffect::SwordImpact);
    SwingTime = FMath::Clamp(Shot.Animation->GetPlayLength(), 1.35f, 2.2f);
    ShotReleaseTime = SwingTime * FMath::Clamp(Shot.ReleaseFraction, 0.1f, 0.8f);
    ImpactTime = ShotReleaseTime + (ShotStyle == EABEnemyRangedStyle::Crossbow ? 0.22f : 0.34f);
    SwingTime = FMath::Max(SwingTime, ImpactTime + 0.12f);
    return true;
}

UNiagaraComponent* AABPartyBattleEncounter::SpawnBattleEffect(EABBattleEffect Effect, FVector At,
    FRotator Facing, float Scale, bool bInFlight)
{
    if (!bBattlePresentation)
    {
        return nullptr;
    }
    UNiagaraComponent* Component = ABBattleEffects::Spawn(*this, Effect, At, Facing, Scale, bInFlight);
    if (Component && !bInFlight)
    {
        BattleEffects.RemoveAllSwap([](const auto& Existing) { return !Existing.IsValid(); });
        BattleEffects.Add(Component);
    }
    return Component;
}

void AABPartyBattleEncounter::UpdateSpellFlight()
{
    constexpr float FlightTime = 0.32f;
    const float LaunchTime = FMath::Max(0.0f, ImpactTime - FlightTime);
    if (BeatTime < LaunchTime || bContactApplied)
    {
        return;
    }
    if (!bSpellReleased)
    {
        bSpellReleased = true;
        const USkeletalMeshComponent* Source = MovingMesh.Get();
        const USkeletalMeshComponent* Target = Combatant(TargetIndex);
        if (Source && Target)
        {
            SpellFinish = Torso(*Target);
            const FVector Direction = (SpellFinish - Torso(*Source)).GetSafeNormal();
            SpellRelease = Torso(*Source) + Direction * 48.0;
            const FEnemySpellEffects Spell = SpellEffects(GetEnemyProfile(-MovingIndex - 1).Spell);
            SpellProjectile = SpawnBattleEffect(Spell.Projectile, SpellRelease, Direction.Rotation(), 0.52f, true);
            Spell.Release.Play(*this, SpellRelease);
        }
    }
    if (SpellProjectile.IsValid())
    {
        const float Progress = FMath::Clamp((BeatTime - LaunchTime) / (ImpactTime - LaunchTime), 0.0f, 1.0f);
        SpellProjectile->SetWorldLocation(FMath::Lerp(SpellRelease, SpellFinish, Progress));
    }
}

void AABPartyBattleEncounter::ClearSpellFlight()
{
    if (SpellProjectile.IsValid())
    {
        SpellProjectile->DestroyComponent();
    }
    SpellProjectile.Reset();
    bSpellReleased = false;
}

bool AABPartyBattleEncounter::PlaceShotLauncher(FVector Direction, FVector& Release)
{
    if (!ShotLauncher || !ShotLauncher->GetStaticMesh())
    {
        return false;
    }
    const FBoxSphereBounds LauncherBounds = ShotLauncher->GetStaticMesh()->GetBounds();
    const FVector Axis = ShotAxis(LauncherBounds);
    if (ShotStyle == EABEnemyRangedStyle::Bow)
    {
        const FQuat Rotation = FQuat::FindBetweenNormals(Axis, FVector::UpVector);
        PlaceShotMesh(*ShotLauncher, Release, Rotation, 150.0);
        Release += FVector::UpVector * 9.0 + Direction * 10.0;
    }
    else
    {
        const FVector E = LauncherBounds.BoxExtent;
        const FVector Thin = E.X <= E.Y && E.X <= E.Z ? FVector::ForwardVector :
            (E.Y <= E.Z ? FVector::RightVector : FVector::UpVector);
        const FQuat Rotation = FRotationMatrix::MakeFromXZ(Direction, FVector::UpVector).ToQuat() *
            FRotationMatrix::MakeFromXZ(Axis, Thin).ToQuat().Inverse();
        PlaceShotMesh(*ShotLauncher, Release + Direction * 24.0 + FVector::UpVector * 6.0, Rotation, 86.0);
        Release += Direction * 61.0 + FVector::UpVector * 12.0;
    }
    return true;
}

void AABPartyBattleEncounter::UpdateShotFlight(const USkeletalMeshComponent& Source)
{
    const USkeletalMeshComponent* Target = Combatant(TargetIndex);
    if (!ShotProjectile || !ShotProjectile->GetStaticMesh() || !Target || bContactApplied)
    {
        return;
    }
    const FVector TargetPoint = Torso(*Target);
    FVector Release = ShotHand.IsNone() ? Torso(Source) : BonePoint(Source, ShotHand);
    const FVector AimDirection = (TargetPoint - Release).GetSafeNormal();
    const FVector Facing = AimDirection.GetSafeNormal2D();
    const bool bHasLauncher = PlaceShotLauncher(Facing, Release);
    const double Length = ShotStyle == EABEnemyRangedStyle::Crossbow ? 55.0 :
        (ShotStyle == EABEnemyRangedStyle::Bow ? 74.0 : 40.0);
    const FVector HeldCenter = Release + AimDirection * Length * 0.32;
    if (!bShotReleased && BeatTime >= ShotReleaseTime)
    {
        bShotReleased = true;
        ShotOrigin = HeldCenter;
        ShotDestination = TargetPoint;
        const FCombatCue Cue = bHasLauncher ? FCombatCue{TEXT("Weapon"), TEXT("_arrow_launch_"), 0.58f} :
            FCombatCue{TEXT("Movements"), TEXT("_quick_dash_"), 0.42f};
        Cue.Play(*this, ShotOrigin);
    }
    FVector Center = HeldCenter;
    FVector Direction = AimDirection;
    if (bShotReleased)
    {
        const double Progress = FMath::Clamp((BeatTime - ShotReleaseTime) / (ImpactTime - ShotReleaseTime), 0.0f, 1.0f);
        const double Height = ShotStyle == EABEnemyRangedStyle::Crossbow ? 8.0 :
            (ShotStyle == EABEnemyRangedStyle::Bow ? 32.0 : 46.0);
        Center = FMath::Lerp(ShotOrigin, ShotDestination, Progress) +
            FVector::UpVector * (4.0 * Height * Progress * (1.0 - Progress));
        Direction = (ShotDestination - ShotOrigin + FVector::UpVector * (4.0 * Height * (1.0 - 2.0 * Progress))).GetSafeNormal();
        Center -= Direction * Length * 0.5 * Progress;
    }
    const FVector LocalAxis = ShotAxis(ShotProjectile->GetStaticMesh()->GetBounds());
    PlaceShotMesh(*ShotProjectile, Center, FQuat::FindBetweenNormals(LocalAxis, Direction), Length);
}

void AABPartyBattleEncounter::ClearShotFlight()
{
    for (UStaticMeshComponent* Mesh : {ShotProjectile.Get(), ShotLauncher.Get()})
    {
        if (Mesh)
        {
            Mesh->SetVisibility(false);
        }
    }
    bShotReleased = false;
}

void AABPartyBattleEncounter::ShowSpellImpact(int32 Slot, int32 Defender, bool bPlaySound)
{
    const USkeletalMeshComponent* Source = Combatant(EnemyCombatantId(Slot));
    const USkeletalMeshComponent* Target = Combatant(Defender);
    if (Source && Target)
    {
        const FEnemySpellEffects Spell = SpellEffects(GetEnemyProfile(Slot).Spell);
        const FVector Direction = Torso(*Target) - Torso(*Source);
        SpawnBattleEffect(Spell.Impact, Torso(*Target), Direction.Rotation(), Spell.ImpactScale);
        if (bPlaySound)
        {
            Spell.Land.Play(*this, Torso(*Target));
        }
    }
}

void AABPartyBattleEncounter::ShowGuardEffect(int32 Defender, bool bPlaySound)
{
    if (const USkeletalMeshComponent* Target = Combatant(Defender))
    {
        const FVector Facing = Target->GetComponentQuat().GetAxisY().GetSafeNormal2D();
        SpawnBattleEffect(EABBattleEffect::GuardWard, Torso(*Target) + Facing * 44.0, Facing.Rotation(), bPlaySound ? 0.47f : 0.30f);
        if (bPlaySound)
        {
            FCombatCue{TEXT("Weapon"), TEXT("one_shot_parry_"), 0.38f}.Play(*this, Torso(*Target));
        }
    }
}

void AABPartyBattleEncounter::ShowGearWard(int32 Defender, bool bSpell)
{
    if (const USkeletalMeshComponent* Target = Combatant(Defender))
    {
        const FVector Facing = Target->GetComponentQuat().GetAxisY().GetSafeNormal2D();
        SpawnBattleEffect(bSpell ? EABBattleEffect::SpellWard : EABBattleEffect::SurgeWard,
            Torso(*Target) + Facing * 26.0, Facing.Rotation(), 0.34f);
    }
}

void AABPartyBattleEncounter::ShowTechniqueEffect(EABBattleEffect Effect, int32 Attacker, int32 Defender)
{
    const USkeletalMeshComponent* Source = Combatant(Attacker);
    const USkeletalMeshComponent* Target = Combatant(Defender);
    if (!Source || !Target)
    {
        return;
    }
    const FVector Facing = (Target->GetComponentLocation() - Source->GetComponentLocation()).GetSafeNormal2D();
    if (Effect == EABBattleEffect::SwordSweep)
    {
        SpawnBattleEffect(Effect, Torso(*Target) - Facing * 34.0, Facing.Rotation(), 0.64f);
        SpawnBattleEffect(EABBattleEffect::SwordImpact, Torso(*Target), Facing.Rotation(), 0.52f);
    }
    else
    {
        SpawnBattleEffect(Effect, Target->GetComponentLocation() + FVector::UpVector * 7.0,
            Facing.Rotation(), Effect == EABBattleEffect::JumpImpact ? 0.21f : 0.43f);
        if (Effect == EABBattleEffect::HammerImpact)
        {
            FCombatCue{TEXT("Metal"), TEXT("_metal_hammer_on_"), 0.52f}.Play(*this, Target->GetComponentLocation());
        }
    }
}

void AABPartyBattleEncounter::ShowSpellCircle(int32 CombatantIndex, FLinearColor Tint, float Seconds)
{
    if (const USkeletalMeshComponent* Mesh = Combatant(CombatantIndex))
    {
        AABPartySpellCircle::Play(*this, Mesh->GetComponentLocation(), Tint, Seconds);
    }
}

bool AABPartyBattleEncounter::BeginContactAttack(int32 Attacker, int32 Target, UStaticMesh* Weapon, float Reach,
    FSimpleDelegate Impact, FSimpleDelegate Completed, bool bFromAbove, bool bTwoHanded, FSimpleDelegate Missed)
{
    USkeletalMeshComponent* Source = Combatant(Attacker);
    USkeletalMeshComponent* Defender = Combatant(Target);
    if (ContactBeat != EContactBeat::Idle || !HasPartyStage() || !Source || !Defender ||
        !Source->GetSkeletalMeshAsset() || !Defender->GetSkeletalMeshAsset())
    {
        if (bFromAbove && HasPartyStage() && Source && Source->GetSkeletalMeshAsset() && bBattlePresentation)
        {
            RestoreCombatant(Attacker);
            Source->SetVisibility(true);
            SetStowedVisibility(Attacker, true, true);
        }
        return false;
    }

    Source->RefreshBoneTransforms();
    Defender->RefreshBoneTransforms();
    MovingMesh = Source;
    TargetMesh = Defender;
    MovingIndex = Attacker;
    TargetIndex = Target;
    MovingHome = Source->GetComponentTransform();
    const FName MeleeTarget = Target < 0 ? GetEnemyProfile(-Target - 1).MeleeTarget : NAME_None;
    bAimAtMeleeTarget = !MeleeTarget.IsNone() && Defender->DoesSocketExist(MeleeTarget);
    const FVector TargetCenter = bAimAtMeleeTarget ? Defender->GetSocketLocation(MeleeTarget) : Defender->GetComponentLocation();
    Forward = (TargetCenter - MovingHome.GetLocation()).GetSafeNormal2D();
    if (Forward.IsNearlyZero())
    {
        Forward = FVector::ForwardVector;
    }
    const FName Chest = FindBone(*Defender, {TEXT("spine2"), TEXT("spine_03"), TEXT("chest"), TEXT("spine_02")});
    Aim = bAimAtMeleeTarget ? TargetCenter : (Chest.IsNone() ? Defender->Bounds.Origin : BonePoint(*Defender, Chest));
    Aim -= Forward * FMath::Clamp(Defender->Bounds.BoxExtent.GetMin() * 0.53, 8.0, 25.0);
    UpperArm = FindBone(*Source, {TEXT("RightArm"), TEXT("upperarm_r"), TEXT("upper_arm.R"), TEXT("upperarm.R")});
    Forearm = FindBone(*Source, {TEXT("RightForeArm"), TEXT("lowerarm_r"), TEXT("forearm.R"), TEXT("forearm_r"), TEXT("lower_arm.R")});
    Hand = FindBone(*Source, {TEXT("RightHand"), TEXT("hand_r"), TEXT("hand.R")});
    LeftHand = FindBone(*Source, {TEXT("LeftHand"), TEXT("hand_l"), TEXT("hand.L")});
    bHoldingTwoHanded = bTwoHanded && Weapon && !LeftHand.IsNone();
    if (bHoldingTwoHanded)
    {
        LeftUpperArm = FindBone(*Source, {TEXT("LeftArm"), TEXT("upperarm_l"), TEXT("upper_arm.L")});
        LeftForearm = FindBone(*Source, {TEXT("LeftForeArm"), TEXT("lowerarm_l"), TEXT("forearm.L")});
        bHoldingTwoHanded = !LeftUpperArm.IsNone() && !LeftForearm.IsNone();
    }
    SetStowedVisibility(Attacker, false, true);
    if (PartyOffHands.IsValidIndex(Attacker) && PartyOffHands[Attacker] && PartyOffHands[Attacker]->GetStaticMesh())
    {
        OffHandHome = PartyOffHands[Attacker]->GetRelativeTransform();
    }
    LastContactError = -1.0f;
    bLastContactArmed = IsValid(Weapon);
    bLastContactTraced = false;
    bLastContactTraceHit = false;
    WeaponLength = 0.0f;
    const FABPartyEnemy Enemy = Attacker < 0 ? GetEnemyProfile(-Attacker - 1) : FABPartyEnemy();
    UAnimSequence* Attack = Enemy.Attack;
    if (Attack && Attack->GetSkeleton() != Source->GetSkeletalMeshAsset()->GetSkeleton())
    {
        Attack = nullptr;
    }
    bAuthoredStrike = Attack && !Weapon && Enemy.AuthoredStrikeReach > 0.0f;
    if (Weapon)
    {
        if (!ContactWeapon)
        {
            ContactWeapon = NewObject<UStaticMeshComponent>(this);
            ContactWeapon->SetupAttachment(GetRootComponent());
            ContactWeapon->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            ContactWeapon->SetCanEverAffectNavigation(false);
            ContactWeapon->bDisallowNanite = true;
            ContactWeapon->SetVisibility(false);
            ContactWeapon->RegisterComponent();
        }
        ContactWeapon->SetStaticMesh(Weapon);
        const FBoxSphereBounds WeaponBounds = Weapon->GetBounds();
        const FVector AxisSize = WeaponBounds.BoxExtent;
        const int32 Axis = AxisSize.X >= AxisSize.Y && AxisSize.X >= AxisSize.Z ? 0 :
            AxisSize.Y >= AxisSize.Z ? 1 : 2;
        WeaponAxis = FVector::ZeroVector;
        WeaponAxis[Axis] = 1.0;
        const double Size = FMath::Max(2.0 * AxisSize[Axis], 1.0);
        const float Scale = FMath::Clamp(Reach, 40.0f, 170.0f) / Size;
        WeaponGrip = (WeaponBounds.Origin - WeaponAxis * Size * 0.32) * Scale;
        WeaponLength = Size * Scale * 0.82;
        ContactWeapon->SetWorldScale3D(FVector(Scale));
    }

    const bool bHasArm = !UpperArm.IsNone() && !Forearm.IsNone() && !Hand.IsNone();
    const FVector Shoulder = bHasArm ? BonePoint(*Source, UpperArm) : Source->Bounds.Origin;
    const float ReachWithArm = bHasArm ?
        (FVector::Distance(Shoulder, BonePoint(*Source, Forearm)) +
            FVector::Distance(BonePoint(*Source, Forearm), BonePoint(*Source, Hand))) * 0.68 :
        FMath::Max(38.0f, Source->Bounds.BoxExtent.GetMin() * 0.65f);
    const float ContactReach = bAuthoredStrike ? Enemy.AuthoredStrikeReach : ReachWithArm + WeaponLength;
    const double ReachAlongFloor = bAimAtMeleeTarget ? FMath::Sqrt(FMath::Max(0.0,
        FMath::Square(static_cast<double>(ContactReach)) - FMath::Square(Aim.Z - Shoulder.Z))) : ContactReach;
    const double TargetDistance = bAimAtMeleeTarget ? FVector::Dist2D(Aim, MovingHome.GetLocation()) :
        FVector::Dist2D(TargetCenter, MovingHome.GetLocation()) - FVector::Dist2D(Aim, TargetCenter);
    const float Approach = FMath::Max(0.0, TargetDistance - ReachAlongFloor);
    ApproachEnd = MovingHome.GetLocation() + Forward * Approach;
    TravelTime = FMath::Clamp(Approach / 610.0f, 0.10f, 1.75f);
    ContactAttack = Attack;
    SwingTime = Attack ? FMath::Clamp(Attack->GetPlayLength(), 0.48f, 1.8f) : 0.64f;
    ImpactTime = SwingTime * 0.56f;
    OnContact = MoveTemp(Impact);
    OnContactComplete = MoveTemp(Completed);
    OnContactMiss = MoveTemp(Missed);
    bContactApplied = false;
    ContactBeat = EContactBeat::Approach;
    BeatTime = 0.0f;
    bDivingAttack = bFromAbove;
    Source->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Source->SetComponentTickEnabled(true);
    if (bDivingAttack)
    {
        Source->SetWorldLocation(ApproachEnd - Forward * 55.0f + FVector::UpVector * JumpHeight);
        Source->SetVisibility(true);
    }
    else
    {
        StartRun();
    }
    SetActorTickEnabled(true);
    return true;
}

void AABPartyBattleEncounter::StartRun()
{
    USkeletalMeshComponent& Source = *MovingMesh.Get();
    const auto& Roster = GetDefault<AABFuriousFiveExplorer>()->Roster;
    UAnimSequence* Run = MovingIndex < 0 ? GetEnemyProfile(-MovingIndex - 1).Run.Get() :
        Roster.IsValidIndex(MovingIndex) ? Roster[MovingIndex].Run.LoadSynchronous() : nullptr;
    bProceduralRun = !Run || Run->GetSkeleton() != Source.GetSkeletalMeshAsset()->GetSkeleton();
    if (!bProceduralRun)
    {
        Source.PlayAnimation(Run, true);
        Source.SetPosition(FindPlantedFrame(*Run), false);
        Source.SetVisibility(true);
        if (ContactPose)
        {
            ContactPose->SetVisibility(false);
        }
        return;
    }
    if (MovingIndex < 0)
    {
        PlayEnemyIdle(MovingIndex);
    }
    SetPoseOverlay(Source);
}

void AABPartyBattleEncounter::UpdateRun(FVector Direction, float Progress)
{
    USkeletalMeshComponent& Source = *MovingMesh.Get();
    Source.RefreshBoneTransforms();
    if (bProceduralRun)
    {
        ContactPose->SetWorldTransform(Source.GetComponentTransform());
        ContactPose->CopyPoseFromSkeletalComponent(&Source);
        ContactPose->RefreshBoneTransforms();
        const float Distance = FVector::Dist2D(MovingHome.GetLocation(), ApproachEnd);
        const float Blend = Ease(Progress * 10.0f) * Ease((1.0f - Progress) * 10.0f);
        const auto RunLeg = [&](FName Thigh, FName Shin, FName Foot, bool bOppositePhase, float Stride)
        {
            if (Thigh.IsNone() || Shin.IsNone() || Foot.IsNone())
            {
                return;
            }
            const float Phase = FMath::Frac(Progress * Distance / (142.0f * Stride) + (bOppositePhase ? 0.5f : 0.0f));
            const bool bSwing = Phase > 0.56f;
            const float Swing = FMath::Clamp((Phase - 0.56f) / 0.44f, 0.0f, 1.0f);
            const float Offset = bSwing ? FMath::Lerp(-40.0f, 40.0f, Ease(Swing)) :
                FMath::Lerp(40.0f, -40.0f, Phase / 0.56f);
            const float Lift = FMath::Sin(UE_PI * Swing) * 23.0f;
            ReachPose(*ContactPose, Source, Thigh, Shin, Foot,
                BonePoint(Source, Foot) + (Direction * Offset + FVector::UpVector * Lift) * Blend * Stride, Direction);
        };
        const bool bQuadruped = Source.GetBoneIndex(TEXT("FrontPaw_L")) != INDEX_NONE &&
            Source.GetBoneIndex(TEXT("FrontPaw_R")) != INDEX_NONE;
        const float Stride = bQuadruped ? FMath::Clamp(Source.Bounds.BoxExtent.Z / 95.0f, 0.55, 1.0) : 1.0f;
        for (const bool bRight : {false, true})
        {
            const FName Thigh = bRight ? FindBone(Source, {TEXT("RightUpLeg"), TEXT("Thigh_R"), TEXT("Thigh.R")}) :
                FindBone(Source, {TEXT("LeftUpLeg"), TEXT("Thigh_L"), TEXT("Thigh.L")});
            const FName Shin = bRight ? FindBone(Source, {TEXT("RightLeg"), TEXT("Calf_R"), TEXT("Shin.R")}) :
                FindBone(Source, {TEXT("LeftLeg"), TEXT("Calf_L"), TEXT("Shin.L")});
            const FName Foot = bRight ? FindBone(Source, {TEXT("RightFoot"), TEXT("Foot_R"), TEXT("Foot.R")}) :
                FindBone(Source, {TEXT("LeftFoot"), TEXT("Foot_L"), TEXT("Foot.L")});
            RunLeg(Thigh, Shin, Foot, bRight, Stride);
            if (bQuadruped)
            {
                RunLeg(bRight ? TEXT("FrontThigh_R") : TEXT("FrontThigh_L"),
                    bRight ? TEXT("FrontShin_R") : TEXT("FrontShin_L"),
                    bRight ? TEXT("FrontPaw_R") : TEXT("FrontPaw_L"), !bRight, Stride);
            }
        }
    }
    if (!Hand.IsNone())
    {
        PlaceContactWeapon(BonePoint(Source, Hand), (Direction + FVector::UpVector * 0.65).GetSafeNormal());
    }
    PlaceOffHand(Source, Direction);
}

void AABPartyBattleEncounter::SetPoseOverlay(USkeletalMeshComponent& Source)
{
    if (!ContactPose)
    {
        ContactPose = NewObject<UPoseableMeshComponent>(this);
        ContactPose->SetupAttachment(GetRootComponent());
        ContactPose->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ContactPose->SetCanEverAffectNavigation(false);
        ContactPose->SetVisibility(false);
        ContactPose->RegisterComponent();
    }
    ContactPose->SetSkinnedAssetAndUpdate(Source.GetSkeletalMeshAsset(), true);
    ContactPose->SetWorldTransform(Source.GetComponentTransform());
    for (int32 Index = 0; Index < ContactPose->GetNumMaterials(); ++Index)
    {
        ContactPose->SetMaterial(Index, Source.GetMaterial(Index));
    }
    ContactPose->SetVisibility(true);
    Source.SetVisibility(false);
}

void AABPartyBattleEncounter::PlaceContactWeapon(FVector Grip, FVector Direction)
{
    if (bLastContactArmed && ContactWeapon)
    {
        const FQuat Rotation = FQuat::FindBetweenNormals(WeaponAxis, Direction);
        ContactWeapon->SetWorldLocationAndRotation(Grip - Rotation.RotateVector(WeaponGrip), Rotation);
        ContactWeapon->SetVisibility(true);
    }
}

void AABPartyBattleEncounter::PlaceOffHand(const USkinnedMeshComponent& Pose, FVector Direction)
{
    if (OffHandHome.IsSet() && !LeftHand.IsNone())
    {
        ABGearAppearance::HoldOffHand(*PartyOffHands[MovingIndex], BonePoint(Pose, LeftHand), Direction,
            HasShield[MovingIndex]);
    }
}

void AABPartyBattleEncounter::SetWarriorGuarding(int32 Index, bool bGuarding)
{
    if (!HasShield.IsValidIndex(Index) || !HasShield[Index] || !PartyOffHands[Index] || !PartyOffHands[Index]->GetStaticMesh())
    {
        return;
    }
    UStaticMeshComponent& Shield = *PartyOffHands[Index];
    if (!bGuarding)
    {
        Shield.SetRelativeTransform(StowedOffHandTransforms[Index]);
        return;
    }
    const USkeletalMeshComponent* Warrior = Combatant(Index);
    const FName HandBone = FindBone(*Warrior, {TEXT("LeftHand"), TEXT("hand_l"), TEXT("hand.L")});
    if (!HandBone.IsNone())
    {
        const FVector Facing = Warrior->GetComponentQuat().GetAxisY();
        ABGearAppearance::HoldOffHand(Shield, BonePoint(*Warrior, HandBone) + Facing * 7.0f, Facing, true);
    }
}

void AABPartyBattleEncounter::PrepareContactPose()
{
    USkeletalMeshComponent& Source = *MovingMesh.Get();
    if (UAnimSequence* Attack = ContactAttack.Get())
    {
        Source.PlayAnimation(Attack, false);
    }
    else if (PartyStances.IsValidIndex(MovingIndex))
    {
        Source.PlayAnimation(PartyStances[MovingIndex], false);
        Source.SetPosition(0.0f, false);
    }
    Source.Stop();
    SetPoseOverlay(Source);
    const FVector At = Source.GetComponentLocation();
    if (MovingIndex < 0)
    {
        if (const TCHAR* Voice = EnemyVoiceCue(GetEnemyProfile(-MovingIndex - 1).Voice))
        {
            FCombatCue{TEXT("Creature"), Voice, 0.44f}.Play(*this, At);
        }
    }
    if (!bLastContactArmed)
    {
        FCombatCue{TEXT("Weapon"), TEXT("_light_swing_"), 0.29f}.Play(*this, At);
        return;
    }
    const auto& Members = GetDefault<AABFuriousFiveExplorer>()->Roster;
    const FName Warrior = Members.IsValidIndex(MovingIndex) ? Members[MovingIndex].MemberId : NAME_None;
    if (Warrior == TEXT("GodBeing"))
    {
        FCombatCue{TEXT("Effect"), TEXT("_energy_rise_"), 0.39f}.Play(*this, At);
        return;
    }
    const TCHAR* Swing = Warrior == TEXT("DragonMaster") ? TEXT("_long_swing_") :
        Warrior == TEXT("ArmedTurtle") ? TEXT("_axe_swing_") :
        Warrior == TEXT("GalanMonster") ? TEXT("_giant_quick_swing_") :
        Warrior == TEXT("Panda") ? TEXT("_sword_swing_") : TEXT("one_shot_medium_swing_");
    FCombatCue{TEXT("Weapon"), Swing, 0.46f}.Play(*this, At);
}

void AABPartyBattleEncounter::UpdateContactPose(float Progress, bool bImpact)
{
    USkeletalMeshComponent* Source = MovingMesh.Get();
    if (const UAnimSequence* Attack = ContactAttack.Get())
    {
        Source->SetPosition(Progress * Attack->GetPlayLength(), false);
    }
    Source->SetWorldLocation(ApproachEnd);
    Source->TickAnimation(0.0f, false);
    Source->RefreshBoneTransforms();
    if (!ContactPose || bAuthoredStrike || UpperArm.IsNone() || Forearm.IsNone() || Hand.IsNone())
    {
        if (ContactPose)
        {
            // Creatures with a different limb layout use their authored strike pose and a short body lunge.
            const float Lunge = bAuthoredStrike ? 0.0f : Ease(Progress / 0.56f) * Ease((1.0f - Progress) / 0.44f);
            Source->SetWorldLocation(ApproachEnd + Forward * 24.0f * Lunge);
            ContactPose->SetWorldTransform(Source->GetComponentTransform());
            ContactPose->CopyPoseFromSkeletalComponent(Source);
            ContactPose->RefreshBoneTransforms();
        }
        return;
    }

    FVector Shoulder = BonePoint(*Source, UpperArm);
    const FVector StrikeDirection = bAimAtMeleeTarget ? (Aim - Shoulder).GetSafeNormal(UE_SMALL_NUMBER, Forward) : Forward;
    const FVector ContactHand = Aim - StrikeDirection * WeaponLength;
    const FVector Elbow = BonePoint(*Source, Forearm);
    FVector RestHand = BonePoint(*Source, Hand);
    const double Reach = FVector::Distance(Shoulder, Elbow) + FVector::Distance(Elbow, RestHand) - 1.0;
    const FVector Gap = ContactHand - Shoulder;
    const double HorizontalReach = FMath::Sqrt(FMath::Max(0.0, FMath::Square(Reach) - FMath::Square(Gap.Z)));
    const float Lean = Ease((Progress - 0.28f) / .28f) * Ease((1.0f - Progress) / .44f);
    const FVector Lunge = Gap.GetSafeNormal2D() * FMath::Clamp(Gap.Size2D() - HorizontalReach, 0.0, 45.0) * Lean;
    Source->SetWorldLocation(ApproachEnd + Lunge);
    ContactPose->SetWorldTransform(Source->GetComponentTransform());
    ContactPose->CopyPoseFromSkeletalComponent(Source);
    ContactPose->RefreshBoneTransforms();
    Shoulder += Lunge;
    RestHand += Lunge;
    const FVector Windup = Shoulder - Forward * 0.24 * FVector::Distance(Shoulder, RestHand) + FVector(0, 0, 20);
    const FVector FollowThrough = ContactHand + Forward * 12.0 - FVector(0, 0, 12);
    FVector HandGoal;
    if (Progress < 0.28f)
    {
        HandGoal = FMath::Lerp(RestHand, Windup, Ease(Progress / 0.28f));
    }
    else if (Progress <= 0.56f)
    {
        HandGoal = FMath::Lerp(Windup, ContactHand, Ease((Progress - 0.28f) / 0.28f));
    }
    else
    {
        HandGoal = FMath::Lerp(FollowThrough, RestHand, Ease((Progress - 0.56f) / 0.44f));
        HandGoal = FMath::Lerp(ContactHand, HandGoal, Ease((Progress - 0.56f) / 0.13f));
    }

    const FVector End = ReachPose(*ContactPose, *Source, UpperArm, Forearm, Hand, HandGoal, -FVector::UpVector);
    const FVector BladeDirection = (StrikeDirection + FVector(0, 0, 0.75 * (1.0 - Ease(Progress / 0.56f)))).GetSafeNormal();
    if (bHoldingTwoHanded)
    {
        ReachPose(*ContactPose, *Source, LeftUpperArm, LeftForearm, LeftHand, End - BladeDirection * 15.0f,
            -FVector::UpVector);
    }
    PlaceContactWeapon(End, BladeDirection);
    PlaceOffHand(*ContactPose, Forward);
    if (bLastContactArmed)
    {
        SampleMeleeTrace(End, End + BladeDirection * WeaponLength, BladeDirection, Progress);
    }
    else
    {
        SampleMeleeTrace(End - BladeDirection * 14.0, End, BladeDirection, Progress);
    }
    if (bImpact)
    {
        LastContactError = FVector::Distance(Aim, End + StrikeDirection * WeaponLength);
    }
}

void AABPartyBattleEncounter::RestoreCombatant(int32 Index)
{
    if (Index < 0)
    {
        PlayEnemyIdle(Index);
        return;
    }
    if (USkeletalMeshComponent* Mesh = Combatant(Index); Mesh && PartyStances.IsValidIndex(Index) && PartyStances[Index])
    {
        const FTransform Pose = Mesh->GetRelativeTransform();
        ABPartyStage::PlaceWarrior(*Mesh, *PartyStances[Index], GetBattlePartyMark(Index));
        Mesh->SetRelativeRotation(Pose.GetRotation());
        Mesh->SetComponentTickEnabled(false);
    }
}

void AABPartyBattleEncounter::CancelContact()
{
    const bool bWasMoving = ContactBeat != EContactBeat::Idle;
    ClearSpellFlight();
    ClearShotFlight();
    EndMeleeTrace();
    ContactBeat = EContactBeat::Idle;
    if (USkeletalMeshComponent* Mesh = MovingMesh.Get())
    {
        Mesh->SetVisibility(true);
        Mesh->SetWorldTransform(MovingHome);
        if (bWasMoving)
        {
            RestoreCombatant(MovingIndex);
            if (OffHandHome.IsSet())
            {
                PartyOffHands[MovingIndex]->SetRelativeTransform(OffHandHome.GetValue());
            }
            SetStowedVisibility(MovingIndex, true, true);
        }
    }
    OffHandHome.Reset();
    if (ContactPose)
    {
        ContactPose->SetVisibility(false);
    }
    if (ContactWeapon)
    {
        ContactWeapon->SetVisibility(false);
    }
    MovingMesh.Reset();
    TargetMesh.Reset();
    ContactAttack.Reset();
    OnContact.Unbind();
    OnContactComplete.Unbind();
    OnContactMiss.Unbind();
    SetActorTickEnabled(false);
}

void AABPartyBattleEncounter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    USkeletalMeshComponent* Source = MovingMesh.Get();
    // Keep the release, flight and impact visible even after a slow frame.
    const bool bShot = ContactBeat == EContactBeat::Shot;
    const bool bStationary = bShot || ContactBeat == EContactBeat::Cast;
    BeatTime += bStationary ? FMath::Min(DeltaSeconds, 0.075f) : DeltaSeconds;
    if (bStationary && Source)
    {
        if (const UAnimSequence* Attack = ContactAttack.Get())
        {
            Source->SetPosition(FMath::Min(BeatTime / SwingTime, 1.0f) * Attack->GetPlayLength(), false);
        }
        if (bShot)
        {
            Source->RefreshBoneTransforms();
            UpdateShotFlight(*Source);
        }
        else
        {
            UpdateSpellFlight();
        }
        if (!bContactApplied && BeatTime >= ImpactTime)
        {
            bContactApplied = true;
            if (bShot)
            {
                ShotProjectile->SetVisibility(false);
                if (bShotReleased)
                {
                    SpawnBattleEffect(EABBattleEffect::SwordImpact, ShotDestination,
                        (ShotDestination - ShotOrigin).Rotation(), 0.30f);
                    FCombatCue{TEXT("Weapon"), TEXT("_sharp_spike_"), 0.32f}.Play(*this, ShotDestination);
                }
            }
            else
            {
                ClearSpellFlight();
            }
            OnContact.ExecuteIfBound();
        }
        if (BeatTime >= SwingTime)
        {
            FSimpleDelegate Done = MoveTemp(OnContactComplete);
            CancelContact();
            Done.ExecuteIfBound();
        }
        return;
    }
    if (ContactBeat == EContactBeat::Launch && Source)
    {
        const float Progress = FMath::Clamp(BeatTime / LaunchDuration, 0.0f, 1.0f);
        Source->SetWorldLocation(MovingHome.GetLocation() + FVector::UpVector * JumpHeight *
            (1.0f - FMath::Square(1.0f - Progress)));
        if (Progress >= 1.0f)
        {
            FSimpleDelegate Done = MoveTemp(OnContactComplete);
            CancelContact();
            Source->SetVisibility(false);
            SetStowedVisibility(MovingIndex, false, false);
            Done.ExecuteIfBound();
        }
        return;
    }
    if (!Source || !TargetMesh.IsValid())
    {
        const bool bUnconfirmedSwing = ContactBeat == EContactBeat::Swing && bLastContactTraced && !bLastContactTraceHit;
        FSimpleDelegate Impact = bContactApplied ? FSimpleDelegate() :
            MoveTemp(bUnconfirmedSwing ? OnContactMiss : OnContact);
        FSimpleDelegate Done = MoveTemp(OnContactComplete);
        CancelContact();
        Impact.ExecuteIfBound();
        Done.ExecuteIfBound();
        return;
    }

    const FRotator ToTarget(0.0, Forward.Rotation().Yaw - 90.0, 0.0);
    if (ContactBeat == EContactBeat::Approach)
    {
        const float Duration = bDivingAttack ? 0.44f : TravelTime;
        const float Progress = FMath::Clamp(BeatTime / Duration, 0.0f, 1.0f);
        if (bDivingAttack)
        {
            const FVector Offset = FVector::UpVector * JumpHeight - Forward * 55.0f;
            Source->SetWorldLocationAndRotation(ApproachEnd + Offset * (1.0f - FMath::Square(Progress)), ToTarget);
            Source->RefreshBoneTransforms();
            if (!Hand.IsNone())
            {
                PlaceContactWeapon(BonePoint(*Source, Hand), (Forward - FVector::UpVector * 0.6).GetSafeNormal());
            }
        }
        else
        {
            Source->SetWorldLocationAndRotation(FMath::Lerp(MovingHome.GetLocation(), ApproachEnd, Progress), ToTarget);
            UpdateRun(Forward, Progress);
        }
        if (Progress >= 1.0f)
        {
            ContactBeat = EContactBeat::Swing;
            BeatTime = 0.0f;
            PrepareContactPose();
            UpdateContactPose(0.0f);
        }
        return;
    }

    if (ContactBeat == EContactBeat::Swing)
    {
        if (!bContactApplied && BeatTime >= ImpactTime)
        {
            UpdateContactPose(0.56f, true);
            bContactApplied = true;
            EndMeleeTrace();
            if (bLastContactTraced && !bLastContactTraceHit)
            {
                OnContactMiss.ExecuteIfBound();
            }
            else
            {
                if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
                {
                    Audio->PlayEffect(TEXT("Fight"), TEXT("fight_hit"), Aim, 0.61f);
                }
                UAnimSequence* Hit = TargetIndex < 0 ? GetEnemyProfile(-TargetIndex - 1).Hit.Get() : nullptr;
                if (Hit && TargetMesh->GetSkeletalMeshAsset() && Hit->GetSkeleton() == TargetMesh->GetSkeletalMeshAsset()->GetSkeleton())
                {
                    TargetMesh->PlayAnimation(Hit, false);
                }
                OnContact.ExecuteIfBound();
            }
        }
        else
        {
            UpdateContactPose(FMath::Clamp(BeatTime / SwingTime, 0.0f, 1.0f));
        }
        if (BeatTime >= SwingTime)
        {
            StartRun();
            ContactBeat = EContactBeat::Return;
            BeatTime = 0.0f;
        }
        return;
    }

    FRotator ToHome = ToTarget;
    ToHome.Yaw += 180.0;
    const float Progress = FMath::Clamp(BeatTime / TravelTime, 0.0f, 1.0f);
    Source->SetWorldLocationAndRotation(FMath::Lerp(ApproachEnd, MovingHome.GetLocation(), Progress), ToHome);
    UpdateRun(-Forward, Progress);
    if (BeatTime >= TravelTime)
    {
        const int32 Defender = TargetIndex;
        FSimpleDelegate Done = MoveTemp(OnContactComplete);
        CancelContact();
        RestoreCombatant(Defender);
        Done.ExecuteIfBound();
    }
}
