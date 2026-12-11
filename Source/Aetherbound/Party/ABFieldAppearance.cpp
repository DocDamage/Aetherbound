#include "ABFieldAppearance.h"

#include "ABGearAppearance.h"
#include "../Audio/ABAudioSubsystem.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "../Movement/ABExplorer.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/MeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogABFootsteps, Log, All);

namespace
{
const TCHAR* const TraversalNames[] = {
    TEXT(""), TEXT("LadderIdle"), TEXT("LadderUpLeft"), TEXT("LadderUpRight"), TEXT("LadderDownLeft"),
    TEXT("LadderDownRight"), TEXT("LadderMountBottom"), TEXT("LadderMountTop"), TEXT("LadderDismountBottom"),
    TEXT("LadderDismountTop"), TEXT("LedgeHang"), TEXT("LedgeShimmyLeft"), TEXT("LedgeShimmyRight"),
    TEXT("LedgeCatch"), TEXT("LedgeMantle"), TEXT("LedgeLower"), TEXT("LedgeRelease")
};
static_assert(UE_ARRAY_COUNT(TraversalNames) == static_cast<int32>(EABTraversalTake::Count));

const FName FootCurves[] = {TEXT("contact_l"), TEXT("contact_r")};
const FName FootSockets[] = {TEXT("foot_l"), TEXT("foot_r")};
const FName HyperStepFunction(TEXT("ExcecuteFootstepLogic"));

bool CallHyperFootstep(UActorComponent& Component, USkeletalMeshComponent& Visual, int32 Foot, bool bRun)
{
    UFunction* Function = Component.FindFunction(HyperStepFunction);
    if (!Function)
    {
        return false;
    }
    FStructOnScope Parameters(Function);
    uint8* Data = Parameters.GetStructMemory();
    int32 Bound = 0;
    for (TFieldIterator<FProperty> It(Function); It && It->HasAnyPropertyFlags(CPF_Parm); ++It)
    {
        const FProperty* Param = *It;
        if (const FObjectPropertyBase* Object = CastField<FObjectPropertyBase>(Param);
            Object && Object->PropertyClass == USkeletalMeshComponent::StaticClass())
        {
            Object->SetObjectPropertyValue_InContainer(Data, &Visual);
            ++Bound;
            continue;
        }
        const FByteProperty* Byte = CastField<FByteProperty>(Param);
        const FEnumProperty* StrongEnum = CastField<FEnumProperty>(Param);
        const UEnum* Enum = Byte ? Byte->Enum.Get() : StrongEnum ? StrongEnum->GetEnum() : nullptr;
        if (!Enum)
        {
            continue;
        }
        // Hyper v4 stores the notify side, locomotion type and weight as user-defined enum ordinals.
        int32 Index = INDEX_NONE;
        if (Enum->GetFName() == TEXT("E_Notify_Type"))
        {
            Index = Foot;
        }
        else if (Enum->GetFName() == TEXT("E_Walk_Types"))
        {
            Index = bRun ? 1 : 0;
        }
        else if (Enum->GetFName() == TEXT("E_Footstep_Weight"))
        {
            Index = 1;
        }
        if (Index < 0 || Index >= Enum->NumEnums() - 1)
        {
            continue;
        }
        const int64 Value = Enum->GetValueByIndex(Index);
        if (Byte)
        {
            Byte->SetPropertyValue_InContainer(Data, static_cast<uint8>(Value));
        }
        else
        {
            StrongEnum->GetUnderlyingProperty()->SetIntPropertyValue(Param->ContainerPtrToValuePtr<void>(Data), Value);
        }
        ++Bound;
    }
    if (Bound != 4)
    {
        UE_LOG(LogABFootsteps, Warning, TEXT("Hyper v4 footstep signature changed: bound %d of 4 arguments"), Bound);
        return false;
    }
    Component.ProcessEvent(Function, Data);
    return true;
}

const TCHAR* FootstepCue(const UCharacterMovementComponent& Movement, float RunAlpha)
{
    const UMeshComponent* Surface = Cast<UMeshComponent>(Movement.CurrentFloor.HitResult.GetComponent());
    const UMaterialInterface* Material = Surface ? Surface->GetMaterial(0) : nullptr;
    const FString Name = Material ? Material->GetName() : FString();
    if (Name.Contains(TEXT("wood")) || Name.Contains(TEXT("plank")) || Name.Contains(TEXT("timber")))
    {
        return TEXT("footstep_in_boots");
    }
    if (Name.Contains(TEXT("sand")))
    {
        return TEXT("footstep_on_sand");
    }
    if (Name.Contains(TEXT("grass")))
    {
        return RunAlpha >= 0.45f ? TEXT("hard_grass_steps") : TEXT("light_grass_steps");
    }
    return TEXT("footstep_armed_in_boots");
}
}

bool UABFieldAppearance::Apply(const FABFuriousFiveMember& Member)
{
    if (MemberId == Member.MemberId && !MemberId.IsNone())
    {
        return true;
    }
    AABExplorer* Explorer = Cast<AABExplorer>(GetOwner());
    USkeletalMesh* Mesh = Member.Mesh.LoadSynchronous();
    UAnimSequence* NewStance = Member.Cartwheel.LoadSynchronous();
    UAnimSequence* NewWalk = Member.Walk.LoadSynchronous();
    UAnimSequence* NewRun = Member.Run.LoadSynchronous();
    if (!Explorer || !Mesh || !NewStance || NewStance->GetSkeleton() != Mesh->GetSkeleton())
    {
        return false;
    }

    const FBoxSphereBounds Bounds = Mesh->GetImportedBounds();
    const float DisplayScale = FMath::Min(1.0f, 196.0f / FMath::Max(static_cast<float>(Bounds.BoxExtent.Z * 2.0), 1.0f));
    const float Bottom = Bounds.Origin.Z - Bounds.BoxExtent.Z;
    USkeletalMeshComponent* Visual = Explorer->GetMesh();
    const FVector Offset(0.0, 0.0, -Explorer->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()
        - Bottom * DisplayScale - 2.2f);
    const FRotator Rotation(0.0, -90.0, 0.0);

    // Match the animation stride to the shared pawn's motion. Different rigs never change the pawn's speed.
    if (NewWalk && NewRun &&
        AABFuriousFiveExplorer::SampleLocomotionCycle(*NewWalk, *Mesh, WalkSpeed, WalkPhaseOffset) &&
        AABFuriousFiveExplorer::SampleLocomotionCycle(*NewRun, *Mesh, RunSpeed, RunPhaseOffset))
    {
        Walk = NewWalk;
        Run = NewRun;
        WalkSpeed *= DisplayScale;
        RunSpeed *= DisplayScale;
    }
    else
    {
        Walk = nullptr;
        Run = nullptr;
    }
    Stance = NewStance;
    TraversalTakes.Init(nullptr, UE_ARRAY_COUNT(TraversalNames));
    FString Slug = Member.Walk.ToSoftObjectPath().GetAssetName();
    if (Slug.RemoveFromEnd(TEXT("-locomotionWalk")))
    {
        const FString Folder = FPackageName::GetLongPackagePath(Member.Mesh.ToSoftObjectPath().GetLongPackageName());
        for (int32 Index = 1; Index < TraversalTakes.Num(); ++Index)
        {
            const FString Name = Slug + TEXT("-traversal") + TraversalNames[Index];
            UAnimSequence* Clip = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%s/Traversal/%s.%s"),
                *Folder, *Name, *Name), nullptr, LOAD_NoWarn);
            if (Clip && Clip->GetSkeleton() == Mesh->GetSkeleton())
            {
                TraversalTakes[Index] = Clip;
            }
        }
    }
    Phase = RunAlpha = LocomotionWeight = 0.0f;
    PendingFootsteps = 0;
    PreviousLocation.Reset();
    MemberId = Member.MemberId;
    Visual->SetSkeletalMeshAsset(Mesh);
    Visual->SetRelativeLocationAndRotation(Offset, Rotation);
    Visual->SetRelativeScale3D(FVector(DisplayScale));
    Explorer->CacheInitialMeshOffset(Offset, Rotation);
    Visual->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    Visual->SetAnimInstanceClass(UABFuriousFiveAnimInstance::StaticClass());
    ConfigureFootsteps(*Visual);
    return true;
}

void UABFieldAppearance::ConfigureFootsteps(USkeletalMeshComponent& Visual)
{
    bUsesHyperFootsteps = false;
    if (!GetWorld() || !GetWorld()->IsGameWorld() || !Walk || !Run)
    {
        return;
    }
    for (int32 Foot = 0; Foot < 2; ++Foot)
    {
        if (!Visual.DoesSocketExist(FootSockets[Foot]) || !Walk->HasCurveData(FootCurves[Foot], false) ||
            !Run->HasCurveData(FootCurves[Foot], false))
        {
            return;
        }
    }
    if (!HyperFootsteps)
    {
        UClass* Class = LoadClass<UActorComponent>(nullptr,
            TEXT("/Game/Hyper/FootstepSystem/Blueprints/AC_CH_Footsteps.AC_CH_Footsteps_C"), nullptr, LOAD_NoWarn);
        if (!Class || !Class->FindFunctionByName(HyperStepFunction))
        {
            return;
        }
        HyperFootsteps = NewObject<UActorComponent>(GetOwner(), Class, TEXT("HyperFootsteps"), RF_Transient);
        GetOwner()->AddInstanceComponent(HyperFootsteps);
        HyperFootsteps->RegisterComponent();
    }
    if (!FootstepPoseHandle.IsValid())
    {
        FootstepPoseHandle = Visual.RegisterOnBoneTransformsFinalizedDelegate(
            FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &UABFieldAppearance::DispatchFootsteps));
    }
    bUsesHyperFootsteps = FootstepPoseHandle.IsValid();
    if (bUsesHyperFootsteps)
    {
        // The foot sockets drive positional effects even when the camera is transitioning.
        Visual.VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        UE_LOG(LogABFootsteps, Verbose, TEXT("Hyper contact curves ready member=%s"), *MemberId.ToString());
    }
}

void UABFieldAppearance::DispatchFootsteps()
{
    if (!PendingFootsteps || !HyperFootsteps)
    {
        return;
    }
    const uint8 Contacts = PendingFootsteps;
    PendingFootsteps = 0;
    AABExplorer& Explorer = *CastChecked<AABExplorer>(GetOwner());
    USkeletalMeshComponent& Visual = *Explorer.GetMesh();
    for (int32 Foot = 0; Foot < 2; ++Foot)
    {
        if (!(Contacts & (1 << Foot)))
        {
            continue;
        }
        if (!CallHyperFootstep(*HyperFootsteps, Visual, Foot, RunAlpha >= 0.45f))
        {
            bUsesHyperFootsteps = false;
            return;
        }
        UE_LOG(LogABFootsteps, Verbose, TEXT("Hyper contact member=%s foot=%s gait=%s at=%s"), *MemberId.ToString(),
            *FootSockets[Foot].ToString(), RunAlpha >= 0.45f ? TEXT("run") : TEXT("walk"),
            *Visual.GetSocketLocation(FootSockets[Foot]).ToCompactString());
    }
}

void UABFieldAppearance::EndPlay(const EEndPlayReason::Type Reason)
{
    if (AABExplorer* Explorer = Cast<AABExplorer>(GetOwner()); Explorer && FootstepPoseHandle.IsValid())
    {
        Explorer->GetMesh()->UnregisterOnBoneTransformsFinalizedDelegate(FootstepPoseHandle);
    }
    Super::EndPlay(Reason);
}

void UABFieldAppearance::ApplyGear(const FABGearLoadout& Loadout)
{
    AABExplorer* Explorer = Cast<AABExplorer>(GetOwner());
    if (!Explorer || MemberId.IsNone())
    {
        return;
    }
    USkeletalMeshComponent& Wearer = *Explorer->GetMesh();
    Wearer.TickAnimation(0.0f, false);
    Wearer.RefreshBoneTransforms();
    const FABWeaponVisual Secondary = ABGearAppearance::Secondary(MemberId, Loadout.OffHand);
    ABGearAppearance::Stow(Wearer, PrimaryWeapon, TEXT("FieldPrimaryWeapon"), MemberId,
        ABGearAppearance::Primary(MemberId, Loadout.Weapon), false, Secondary.Mesh != nullptr);
    ABGearAppearance::Stow(Wearer, OffHand, TEXT("FieldOffHand"), MemberId, Secondary, true, Secondary.Mesh != nullptr);
}

FABAcrobaticPose UABFieldAppearance::UpdatePose(float DeltaSeconds)
{
    FABAcrobaticPose Pose;
    Pose.Stance = Stance;
    const AABExplorer* Explorer = Cast<AABExplorer>(GetOwner());
    if (!Explorer)
    {
        return Pose;
    }
    const FABTraversalPose Traversal = Explorer->GetTraversalPose();
    const int32 Take = static_cast<int32>(Traversal.Take);
    if (TraversalTakes.IsValidIndex(Take) && TraversalTakes[Take])
    {
        Pose.Traversal = TraversalTakes[Take];
        Pose.TraversalTime = Traversal.Phase * Pose.Traversal->GetPlayLength();
        Pose.Contacts = Traversal;
        Pose.MeshToWorld = Explorer->GetMesh()->GetComponentTransform();
        PreviousLocation.Reset();
        PendingFootsteps = 0;
        LocomotionWeight = 0.0f;
        return Pose;
    }
    if (!Walk || !Run)
    {
        return Pose;
    }
    const FVector Location = Explorer->GetActorLocation();
    const double Covered = PreviousLocation.IsSet() ? FVector::Dist2D(Location, PreviousLocation.GetValue()) : 0.0;
    PreviousLocation = Location;
    const bool bGrounded = Explorer->GetCharacterMovement()->IsMovingOnGround();
    const float Speed = bGrounded ? static_cast<float>(Explorer->GetVelocity().Size2D()) : 0.0f;
    const float TargetBlend = FMath::Clamp((Speed - WalkSpeed) / FMath::Max(RunSpeed - WalkSpeed, 1.0f), 0.0f, 1.0f);
    const float TargetWeight = FMath::Clamp(Speed / FMath::Max(0.3f * WalkSpeed, 1.0f), 0.0f, 1.0f);
    if (TargetWeight <= 0.2f || Covered >= 300.0)
    {
        PendingFootsteps = 0;
    }
    RunAlpha = FMath::FInterpTo(RunAlpha, TargetBlend, DeltaSeconds, 10.0f);
    LocomotionWeight = FMath::FInterpTo(LocomotionWeight, TargetWeight, DeltaSeconds, 10.0f);
    const float Stride = FMath::Lerp(WalkSpeed * Walk->GetPlayLength(), RunSpeed * Run->GetPlayLength(), RunAlpha);
    if (bGrounded && Covered < 300.0 && Stride > UE_SMALL_NUMBER)
    {
        // Walk and run both align their first foot plant to phase zero. Each half-cycle is one step.
        const float AdvancedPhase = Phase + static_cast<float>(Covered) / Stride;
        if (TargetWeight > 0.2f && bUsesHyperFootsteps)
        {
            for (int32 Foot = 0; Foot < 2; ++Foot)
            {
                const auto Contact = [&](float Sample)
                {
                    const FAnimExtractContext WalkContext(FMath::Frac(Sample + WalkPhaseOffset) * Walk->GetPlayLength());
                    const FAnimExtractContext RunContext(FMath::Frac(Sample + RunPhaseOffset) * Run->GetPlayLength());
                    return FMath::Lerp(Walk->EvaluateCurveData(FootCurves[Foot], WalkContext),
                        Run->EvaluateCurveData(FootCurves[Foot], RunContext), RunAlpha);
                };
                if (Contact(Phase) < 0.5f && Contact(AdvancedPhase) >= 0.5f)
                {
                    PendingFootsteps |= 1 << Foot;
                    UE_LOG(LogABFootsteps, VeryVerbose, TEXT("Queued plant %s at gait phase %.3f"),
                        *FootSockets[Foot].ToString(), AdvancedPhase);
                }
            }
        }
        else if (TargetWeight > 0.2f && FMath::FloorToInt(AdvancedPhase * 2.0f) > FMath::FloorToInt(Phase * 2.0f))
        {
            if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(Explorer))
            {
                Audio->PlayEffect(TEXT("Movements"), FootstepCue(*Explorer->GetCharacterMovement(), RunAlpha),
                    {}, FMath::Lerp(0.18f, 0.28f, RunAlpha));
            }
        }
        Phase = FMath::Frac(AdvancedPhase);
    }
    Pose.Walk = Walk;
    Pose.Run = Run;
    Pose.WalkTime = FMath::Frac(Phase + WalkPhaseOffset) * Walk->GetPlayLength();
    Pose.RunTime = FMath::Frac(Phase + RunPhaseOffset) * Run->GetPlayLength();
    Pose.RunAlpha = RunAlpha;
    Pose.LocomotionWeight = LocomotionWeight;
    return Pose;
}
