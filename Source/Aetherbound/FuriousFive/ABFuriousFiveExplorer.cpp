#include "ABFuriousFiveExplorer.h"

#include "ABAcrobaticRootMotion.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputAction.h"
#include "InputMappingContext.h"

#define LOCTEXT_NAMESPACE "ABFuriousFiveExplorer"

DEFINE_LOG_CATEGORY_STATIC(LogFuriousFive, Log, All);

namespace
{
constexpr int32 FuriousTakeCount = 3;
constexpr float FuriousTravelSamplesPerSecond = 120.0f;
const TCHAR* const FuriousContentRoot = TEXT("/Game/Aetherbound/Characters/FuriousFive");

FABFuriousFiveMember MakeFuriousMember(const FText& Name, const TCHAR* Folder, const TCHAR* Stem)
{
    auto Asset = [Folder](const FString& Name)
    {
        return FSoftObjectPath(FString::Printf(TEXT("%s/%s/%s.%s"), FuriousContentRoot, Folder, *Name, *Name));
    };
    FABFuriousFiveMember Member;
    Member.DisplayName = Name;
    Member.Mesh = TSoftObjectPtr<USkeletalMesh>(Asset(Stem));
    Member.Cartwheel = TSoftObjectPtr<UAnimSequence>(Asset(FString(Stem) + TEXT("Cartwheel")));
    Member.MacacoSide = TSoftObjectPtr<UAnimSequence>(Asset(FString(Stem) + TEXT("MacacoSide")));
    Member.AuToRole = TSoftObjectPtr<UAnimSequence>(Asset(FString(Stem) + TEXT("AuToRole")));
    return Member;
}

/** Samples the horizontal position of the rig's root (the hips) evenly across a take. */
void SampleFuriousTravel(const UAnimSequence& Take, FVector2f& OutAnchor, TArray<FVector2f>& OutTravel)
{
    const double Length = Take.GetPlayLength();
    const int32 Count = FMath::Max(2, FMath::CeilToInt32(Length * FuriousTravelSamplesPerSecond) + 1);
    OutTravel.SetNum(Count);
    for (int32 Index = 0; Index < Count; ++Index)
    {
        FTransform Hips;
        Take.GetBoneTransform(Hips, FSkeletonPoseBoneIndex(0),
            FAnimExtractContext(Length * Index / (Count - 1)), false);
        const FVector2f Position(Hips.GetTranslation().X, Hips.GetTranslation().Y);
        if (Index == 0)
        {
            OutAnchor = Position;
        }
        OutTravel[Index] = Position - OutAnchor;
    }
}
}

AABFuriousFiveExplorer::AABFuriousFiveExplorer()
{
    PrimaryActorTick.bCanEverTick = true;
    GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    GetMesh()->SetAnimInstanceClass(UABFuriousFiveAnimInstance::StaticClass());
    GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;

    Roster = {
        MakeFuriousMember(LOCTEXT("DragonMaster", "DragonMaster"), TEXT("DragonMaster"), TEXT("dragon-master-hand-plants")),
        MakeFuriousMember(LOCTEXT("ArmedTurtle", "Armed Turtle"), TEXT("ArmedTurtle"), TEXT("armed-turtle-hand-plants")),
        MakeFuriousMember(LOCTEXT("GalanMonster", "Galan Monster"), TEXT("GalanMonster"), TEXT("galan-monster-hand-plants")),
        MakeFuriousMember(LOCTEXT("Panda", "Panda"), TEXT("Panda"), TEXT("panda-hand-plants")),
        MakeFuriousMember(LOCTEXT("GodBeing", "God Being"), TEXT("GodBeing"), TEXT("god-being-hand-plants")),
    };
}

void AABFuriousFiveExplorer::BeginPlay()
{
    LoadRoster();
    Super::BeginPlay();
    if (!SelectMember(FMath::Clamp(StartingMember, 0, FMath::Max(0, Loaded.Num() - 1))))
    {
        UE_LOG(LogFuriousFive, Error, TEXT("%s has no playable Furious Five member"), *GetName());
    }
}

void AABFuriousFiveExplorer::LoadRoster()
{
    Loaded.Reset();
    LoadedAssets.Reset();
    for (const FABFuriousFiveMember& Entry : Roster)
    {
        FLoadedMember Member;
        Member.Name = Entry.DisplayName;
        Member.Mesh = Entry.Mesh.LoadSynchronous();
        const TSoftObjectPtr<UAnimSequence>* Sources[FuriousTakeCount] = {&Entry.Cartwheel, &Entry.MacacoSide, &Entry.AuToRole};
        bool bComplete = Member.Mesh != nullptr;
        for (int32 Take = 0; Take < FuriousTakeCount && bComplete; ++Take)
        {
            Member.Takes[Take] = Sources[Take]->LoadSynchronous();
            bComplete = Member.Takes[Take] && Member.Takes[Take]->GetSkeleton() == Member.Mesh->GetSkeleton();
        }
        if (!bComplete)
        {
            UE_LOG(LogFuriousFive, Warning, TEXT("Skipping %s: its mesh or one of its takes is missing or uses another skeleton"),
                *Entry.DisplayName.ToString());
            continue;
        }

        const FReferenceSkeleton& Skeleton = Member.Mesh->GetRefSkeleton();
        if (!Skeleton.GetBoneName(0).ToString().EndsWith(TEXT("Hips")))
        {
            UE_LOG(LogFuriousFive, Warning, TEXT("%s's root bone is %s; takes travel with it as if it were the hips"),
                *Entry.DisplayName.ToString(), *Skeleton.GetBoneName(0).ToString());
        }
        for (int32 Take = 0; Take < FuriousTakeCount; ++Take)
        {
            SampleFuriousTravel(*Member.Takes[Take], Member.Anchors[Take], Member.Travel[Take]);
            LoadedAssets.Add(Member.Takes[Take]);
        }
        const FBoxSphereBounds Bounds = Member.Mesh->GetImportedBounds();
        Member.Bottom = Bounds.Origin.Z - Bounds.BoxExtent.Z;
        Member.Height = Bounds.BoxExtent.Z * 2.0f;
        LoadedAssets.Add(Member.Mesh);
        Loaded.Add(MoveTemp(Member));
    }
}

const AABFuriousFiveExplorer::FLoadedMember* AABFuriousFiveExplorer::GetLoadedMember() const
{
    return Loaded.IsValidIndex(ActiveMember) ? &Loaded[ActiveMember] : nullptr;
}

FText AABFuriousFiveExplorer::GetActiveMemberName() const
{
    const FLoadedMember* Member = GetLoadedMember();
    return Member ? Member->Name : FText::GetEmpty();
}

bool AABFuriousFiveExplorer::SelectMember(int32 Index)
{
    if (!Loaded.IsValidIndex(Index) || IsAcrobaticBusy())
    {
        return false;
    }
    if (Index == ActiveMember)
    {
        return true;
    }
    ActiveMember = Index;
    const FLoadedMember& Member = Loaded[Index];
    GetMesh()->SetSkeletalMeshAsset(Member.Mesh);
    ApplyMemberShape(Member);
    return true;
}

bool AABFuriousFiveExplorer::CycleMember(int32 Step)
{
    const int32 Count = Loaded.Num();
    return Count > 0 && SelectMember(((ActiveMember + Step) % Count + Count) % Count);
}

void AABFuriousFiveExplorer::ApplyMemberShape(const FLoadedMember& Member)
{
    // Proportions follow the Explorer's capsule for the 1.8 m mannequin (radius 32, half height 88).
    const float Radius = FMath::Clamp(Member.Height * 0.17f, 28.0f, 70.0f);
    const float HalfHeight = FMath::Max(Member.Height * 0.5f, Radius + 1.0f);
    UCapsuleComponent* Capsule = GetCapsuleComponent();
    const float OldHalfHeight = Capsule->GetUnscaledCapsuleHalfHeight();
    Capsule->SetCapsuleSize(Radius, HalfHeight);
    if (HasActorBegunPlay() || IsActorBeginningPlay())
    {
        // Keep the feet where they were.
        SetActorLocation(GetActorLocation() + FVector(0.0, 0.0, HalfHeight - OldHalfHeight));
    }
    MeshBaseHeight = -HalfHeight - Member.Bottom;
    const FVector MeshLocation(0.0, 0.0, MeshBaseHeight - FloorGap);
    GetMesh()->SetRelativeLocation(MeshLocation);
    CacheInitialMeshOffset(MeshLocation, GetMesh()->GetRelativeRotation());
}

void AABFuriousFiveExplorer::UpdateFloorOffset()
{
    // Walking keeps the capsule about 2 cm above the floor. Lower the mesh by that gap so planted
    // hands and feet touch the ground.
    const UCharacterMovementComponent* Movement = GetCharacterMovement();
    if (Movement->IsMovingOnGround() && Movement->CurrentFloor.IsWalkableFloor())
    {
        FloorGap = Movement->CurrentFloor.GetDistanceToFloor();
    }
    if (ActiveMember != INDEX_NONE)
    {
        GetMesh()->SetRelativeLocation(FVector(0.0, 0.0, MeshBaseHeight - FloorGap));
    }
}

void AABFuriousFiveExplorer::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateFloorOffset();
    if (bPerforming)
    {
        const TSharedPtr<FRootMotionSource> Source = GetCharacterMovement()->GetRootMotionSourceByID(TakeSourceId);
        if (!Source.IsValid() || Source->Status.HasFlag(ERootMotionSourceStatusFlags::Finished))
        {
            FinishAcrobatic();
        }
    }
    else if (RecoveryRemaining > 0.0f)
    {
        RecoveryRemaining = FMath::Max(0.0f, RecoveryRemaining - DeltaSeconds);
    }
}

bool AABFuriousFiveExplorer::PerformAcrobatic(EABAcrobatic Move)
{
    const FLoadedMember* Member = GetLoadedMember();
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    if (!Member || IsAcrobaticBusy() || !Movement->IsMovingOnGround())
    {
        return false;
    }

    const int32 Take = static_cast<int32>(Move);
    TSharedPtr<FABAcrobaticRootMotion> Source = MakeShared<FABAcrobaticRootMotion>();
    Source->InstanceName = TEXT("FuriousFiveAcrobatic");
    Source->Duration = Member->Takes[Take]->GetPlayLength();
    Source->StartLocation = GetActorLocation();
    Source->MeshRotation = GetMesh()->GetComponentQuat();
    Source->Travel = Member->Travel[Take];

    Movement->StopMovementImmediately();
    TakeSourceId = Movement->ApplyRootMotionSource(Source);
    if (TakeSourceId == 0)
    {
        return false;
    }
    bRestoreOrientToMovement = Movement->bOrientRotationToMovement;
    Movement->bOrientRotationToMovement = false;
    ReleaseMove();
    CurrentMove = Move;
    bPerforming = true;
    return true;
}

void AABFuriousFiveExplorer::FinishAcrobatic()
{
    bPerforming = false;
    TakeSourceId = 0;
    RecoveryRemaining = BlendOutSeconds;
    GetCharacterMovement()->bOrientRotationToMovement = bRestoreOrientToMovement;
    ++CompletedAcrobatics;
}

float AABFuriousFiveExplorer::GetAcrobaticTime() const
{
    const FLoadedMember* Member = GetLoadedMember();
    if (!Member || !IsAcrobaticBusy())
    {
        return 0.0f;
    }
    const float Length = Member->Takes[static_cast<int32>(CurrentMove)]->GetPlayLength();
    if (bPerforming)
    {
        const TSharedPtr<FRootMotionSource> Source = GetCharacterMovement()->GetRootMotionSourceByID(TakeSourceId);
        return Source.IsValid() ? FMath::Min(Source->GetTime(), Length) : Length;
    }
    return Length;
}

float AABFuriousFiveExplorer::GetAcrobaticLength(EABAcrobatic Move) const
{
    const FLoadedMember* Member = GetLoadedMember();
    return Member ? Member->Takes[static_cast<int32>(Move)]->GetPlayLength() : 0.0f;
}

FVector AABFuriousFiveExplorer::GetAcrobaticTravel(EABAcrobatic Move) const
{
    return GetAcrobaticTravelAt(Move, GetAcrobaticLength(Move));
}

FVector AABFuriousFiveExplorer::GetAcrobaticTravelAt(EABAcrobatic Move, float Seconds) const
{
    const FLoadedMember* Member = GetLoadedMember();
    if (!Member)
    {
        return FVector::ZeroVector;
    }
    const int32 Take = static_cast<int32>(Move);
    return FABAcrobaticRootMotion::TravelAt(Member->Travel[Take], Member->Takes[Take]->GetPlayLength(),
        GetMesh()->GetComponentQuat(), Seconds);
}

FABAcrobaticPose AABFuriousFiveExplorer::GetAcrobaticPose() const
{
    FABAcrobaticPose Pose;
    const FLoadedMember* Member = GetLoadedMember();
    if (!Member)
    {
        return Pose;
    }
    Pose.Stance = Member->Takes[static_cast<int32>(EABAcrobatic::Cartwheel)];
    if (!IsAcrobaticBusy())
    {
        return Pose;
    }
    const int32 Take = static_cast<int32>(CurrentMove);
    Pose.Move = Member->Takes[Take];
    Pose.Anchor = Member->Anchors[Take];
    Pose.MoveTime = GetAcrobaticTime();
    if (bPerforming)
    {
        Pose.MoveWeight = BlendInSeconds > 0.0f ? FMath::Clamp(Pose.MoveTime / BlendInSeconds, 0.0f, 1.0f) : 1.0f;
    }
    else
    {
        Pose.MoveWeight = BlendOutSeconds > 0.0f ? FMath::Clamp(RecoveryRemaining / BlendOutSeconds, 0.0f, 1.0f) : 0.0f;
    }
    return Pose;
}

bool AABFuriousFiveExplorer::CanJumpInternal_Implementation() const
{
    return !bPerforming && Super::CanJumpInternal_Implementation();
}

bool AABFuriousFiveExplorer::IsMoveInputIgnored() const
{
    return bPerforming || Super::IsMoveInputIgnored();
}

void AABFuriousFiveExplorer::BuildPartyMapping()
{
    PartyMapping = NewObject<UInputMappingContext>(this);
    const FKey TakeKeys[FuriousTakeCount][2] = {
        {EKeys::One, EKeys::Gamepad_FaceButton_Right},
        {EKeys::Two, EKeys::Gamepad_FaceButton_Top},
        {EKeys::Three, EKeys::Gamepad_RightTrigger},
    };
    for (int32 Take = 0; Take < FuriousTakeCount; ++Take)
    {
        TakeActions[Take] = NewObject<UInputAction>(this);
        PartyMapping->MapKey(TakeActions[Take], TakeKeys[Take][0]);
        PartyMapping->MapKey(TakeActions[Take], TakeKeys[Take][1]);
    }
    PreviousMemberAction = NewObject<UInputAction>(this);
    NextMemberAction = NewObject<UInputAction>(this);
    PartyMapping->MapKey(PreviousMemberAction, EKeys::Q);
    PartyMapping->MapKey(PreviousMemberAction, EKeys::Gamepad_LeftShoulder);
    PartyMapping->MapKey(NextMemberAction, EKeys::R);
    PartyMapping->MapKey(NextMemberAction, EKeys::Gamepad_RightShoulder);
}

void AABFuriousFiveExplorer::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
    Super::SetupPlayerInputComponent(PlayerInputComponent);
    UEnhancedInputComponent* Enhanced = Cast<UEnhancedInputComponent>(PlayerInputComponent);
    APlayerController* Player = Cast<APlayerController>(GetController());
    if (!Enhanced || !Player || !Player->GetLocalPlayer())
    {
        return;
    }
    if (!PartyMapping)
    {
        BuildPartyMapping();
    }
    if (auto* Subsystem = Player->GetLocalPlayer()->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
    {
        if (PartySubsystem.IsValid() && PartySubsystem.Get() != Subsystem)
        {
            PartySubsystem->RemoveMappingContext(PartyMapping);
        }
        Subsystem->AddMappingContext(PartyMapping, 1);
        PartySubsystem = Subsystem;
    }
    Enhanced->BindAction(TakeActions[0], ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnCartwheel);
    Enhanced->BindAction(TakeActions[1], ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnMacacoSide);
    Enhanced->BindAction(TakeActions[2], ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnAuToRole);
    Enhanced->BindAction(PreviousMemberAction, ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnPreviousMember);
    Enhanced->BindAction(NextMemberAction, ETriggerEvent::Started, this, &AABFuriousFiveExplorer::OnNextMember);
}

void AABFuriousFiveExplorer::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (PartySubsystem.IsValid())
    {
        PartySubsystem->RemoveMappingContext(PartyMapping);
    }
    Super::EndPlay(EndPlayReason);
}

#undef LOCTEXT_NAMESPACE
