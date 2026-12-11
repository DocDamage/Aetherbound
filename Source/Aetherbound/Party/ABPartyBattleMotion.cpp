#include "ABPartyBattleEncounter.h"

#include "ABOpeningGathering.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "Animation/AnimSequence.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"

namespace
{
FName FindBone(const USkinnedMeshComponent& Mesh, std::initializer_list<const TCHAR*> Suffixes)
{
    for (const TCHAR* Suffix : Suffixes)
    {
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

bool AABPartyBattleEncounter::BeginContactAttack(int32 Attacker, int32 Target, UStaticMesh* Weapon, float Reach,
    FSimpleDelegate Impact, FSimpleDelegate Completed)
{
    USkeletalMeshComponent* Source = Combatant(Attacker);
    USkeletalMeshComponent* Defender = Combatant(Target);
    if (ContactBeat != EContactBeat::Idle || !HasPartyStage() || !Source || !Defender ||
        !Source->GetSkeletalMeshAsset() || !Defender->GetSkeletalMeshAsset())
    {
        return false;
    }

    Source->RefreshBoneTransforms();
    Defender->RefreshBoneTransforms();
    MovingMesh = Source;
    TargetMesh = Defender;
    MovingIndex = Attacker;
    TargetIndex = Target;
    MovingHome = Source->GetComponentTransform();
    Forward = (Defender->GetComponentLocation() - MovingHome.GetLocation()).GetSafeNormal2D();
    if (Forward.IsNearlyZero())
    {
        Forward = FVector::ForwardVector;
    }
    const FName Chest = FindBone(*Defender, {TEXT("spine2"), TEXT("spine_03"), TEXT("chest"), TEXT("spine_02")});
    Aim = Chest.IsNone() ? Defender->Bounds.Origin : BonePoint(*Defender, Chest);
    Aim -= Forward * FMath::Clamp(Defender->Bounds.BoxExtent.GetMin() * 0.53, 8.0, 25.0);
    UpperArm = FindBone(*Source, {TEXT("RightArm"), TEXT("upperarm_r"), TEXT("upper_arm.R"), TEXT("upperarm.R")});
    Forearm = FindBone(*Source, {TEXT("RightForeArm"), TEXT("lowerarm_r"), TEXT("forearm.R"), TEXT("forearm_r"), TEXT("lower_arm.R")});
    Hand = FindBone(*Source, {TEXT("RightHand"), TEXT("hand_r"), TEXT("hand.R")});
    LastContactError = -1.0f;
    bLastContactArmed = IsValid(Weapon);
    WeaponLength = 0.0f;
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
    const float Approach = FMath::Max(0.0, FVector::Dist2D(Defender->GetComponentLocation(), MovingHome.GetLocation()) -
        ReachWithArm - WeaponLength - FVector::Dist2D(Aim, Defender->GetComponentLocation()));
    ApproachEnd = MovingHome.GetLocation() + Forward * Approach;
    TravelTime = FMath::Clamp(Approach / 610.0f, 0.10f, 1.75f);
    UAnimSequence* Attack = Attacker < 0 ? GetEnemyProfile(-Attacker - 1).Attack.Get() : nullptr;
    if (Attack && Attack->GetSkeleton() != Source->GetSkeletalMeshAsset()->GetSkeleton())
    {
        Attack = nullptr;
    }
    ContactAttack = Attack;
    SwingTime = Attack ? FMath::Clamp(Attack->GetPlayLength(), 0.48f, 1.8f) : 0.64f;
    ImpactTime = SwingTime * 0.56f;
    OnContact = MoveTemp(Impact);
    OnContactComplete = MoveTemp(Completed);
    bContactApplied = false;
    ContactBeat = EContactBeat::Approach;
    BeatTime = 0.0f;
    Source->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Source->SetComponentTickEnabled(true);
    StartRun();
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
        for (const bool bRight : {false, true})
        {
            const FName Thigh = bRight ? FindBone(Source, {TEXT("RightUpLeg"), TEXT("Thigh_R"), TEXT("Thigh.R")}) :
                FindBone(Source, {TEXT("LeftUpLeg"), TEXT("Thigh_L"), TEXT("Thigh.L")});
            const FName Shin = bRight ? FindBone(Source, {TEXT("RightLeg"), TEXT("Calf_R"), TEXT("Shin.R")}) :
                FindBone(Source, {TEXT("LeftLeg"), TEXT("Calf_L"), TEXT("Shin.L")});
            const FName Foot = bRight ? FindBone(Source, {TEXT("RightFoot"), TEXT("Foot_R"), TEXT("Foot.R")}) :
                FindBone(Source, {TEXT("LeftFoot"), TEXT("Foot_L"), TEXT("Foot.L")});
            if (Thigh.IsNone() || Shin.IsNone() || Foot.IsNone())
            {
                continue;
            }
            const float Phase = FMath::Frac(Progress * Distance / 142.0f + (bRight ? 0.5f : 0.0f));
            const bool bSwing = Phase > 0.56f;
            const float Swing = FMath::Clamp((Phase - 0.56f) / 0.44f, 0.0f, 1.0f);
            const float Offset = bSwing ? FMath::Lerp(-40.0f, 40.0f, Ease(Swing)) :
                FMath::Lerp(40.0f, -40.0f, Phase / 0.56f);
            const float Lift = FMath::Sin(UE_PI * Swing) * 23.0f;
            ReachPose(*ContactPose, Source, Thigh, Shin, Foot,
                BonePoint(Source, Foot) + (Direction * Offset + FVector::UpVector * Lift) * Blend, Direction);
        }
    }
    if (!Hand.IsNone())
    {
        PlaceContactWeapon(BonePoint(Source, Hand), (Direction + FVector::UpVector * 0.65).GetSafeNormal());
    }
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
    if (!ContactPose || UpperArm.IsNone() || Forearm.IsNone() || Hand.IsNone())
    {
        if (ContactPose)
        {
            // Creatures with a different limb layout use their authored strike pose and a short body lunge.
            const float Lunge = Ease(Progress / 0.56f) * Ease((1.0f - Progress) / 0.44f);
            Source->SetWorldLocation(ApproachEnd + Forward * 24.0f * Lunge);
            ContactPose->SetWorldTransform(Source->GetComponentTransform());
            ContactPose->CopyPoseFromSkeletalComponent(Source);
            ContactPose->RefreshBoneTransforms();
        }
        return;
    }

    const FVector ContactHand = Aim - Forward * WeaponLength;
    FVector Shoulder = BonePoint(*Source, UpperArm);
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
    const FVector BladeDirection = (Forward + FVector(0, 0, 0.75 * (1.0 - Ease(Progress / 0.56f)))).GetSafeNormal();
    PlaceContactWeapon(End, BladeDirection);
    if (bImpact)
    {
        LastContactError = FVector::Distance(Aim, End + Forward * WeaponLength);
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
        ABPartyStage::PlaceWarrior(*Mesh, *PartyStances[Index], PartyMarks[Index]);
        Mesh->SetRelativeRotation(Pose.GetRotation());
        Mesh->SetComponentTickEnabled(false);
    }
}

void AABPartyBattleEncounter::CancelContact()
{
    const bool bWasMoving = ContactBeat != EContactBeat::Idle;
    ContactBeat = EContactBeat::Idle;
    if (USkeletalMeshComponent* Mesh = MovingMesh.Get())
    {
        Mesh->SetVisibility(true);
        Mesh->SetWorldTransform(MovingHome);
        if (bWasMoving)
        {
            RestoreCombatant(MovingIndex);
        }
    }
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
    SetActorTickEnabled(false);
}

void AABPartyBattleEncounter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    USkeletalMeshComponent* Source = MovingMesh.Get();
    if (!Source || !TargetMesh.IsValid())
    {
        FSimpleDelegate Impact = bContactApplied ? FSimpleDelegate() : MoveTemp(OnContact);
        FSimpleDelegate Done = MoveTemp(OnContactComplete);
        CancelContact();
        Impact.ExecuteIfBound();
        Done.ExecuteIfBound();
        return;
    }

    BeatTime += DeltaSeconds;
    const FRotator ToTarget(0.0, Forward.Rotation().Yaw - 90.0, 0.0);
    if (ContactBeat == EContactBeat::Approach)
    {
        const float Progress = FMath::Clamp(BeatTime / TravelTime, 0.0f, 1.0f);
        Source->SetWorldLocationAndRotation(FMath::Lerp(MovingHome.GetLocation(), ApproachEnd, Progress), ToTarget);
        UpdateRun(Forward, Progress);
        if (BeatTime >= TravelTime)
        {
            ContactBeat = EContactBeat::Swing;
            BeatTime = 0.0f;
            PrepareContactPose();
        }
        return;
    }

    if (ContactBeat == EContactBeat::Swing)
    {
        if (!bContactApplied && BeatTime >= ImpactTime)
        {
            UpdateContactPose(0.56f, true);
            bContactApplied = true;
            UAnimSequence* Hit = TargetIndex < 0 ? GetEnemyProfile(-TargetIndex - 1).Hit.Get() : nullptr;
            if (Hit && TargetMesh->GetSkeletalMeshAsset() && Hit->GetSkeleton() == TargetMesh->GetSkeletalMeshAsset()->GetSkeleton())
            {
                TargetMesh->PlayAnimation(Hit, false);
            }
            OnContact.ExecuteIfBound();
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
