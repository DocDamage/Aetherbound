#include "ABExplorer.h"
#include "../Core/ABPlayerController.h"
#include "../Party/ABFieldAppearance.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "InteractionComponent.h"

AABExplorer::AABExplorer()
{
    FieldAppearance = CreateDefaultSubobject<UABFieldAppearance>(TEXT("FieldAppearance"));
    UInteractionComponent* Interaction = CreateDefaultSubobject<UInteractionComponent>(TEXT("FieldInteraction"));
    Interaction->TraceOrigin = EInteractionTraceOrigin::PawnBaseGround;
    Interaction->TraceType = EInteractionTraceType::SphereTrace;
    Interaction->InteractionCollisionChannel = ECC_GameTraceChannel3;
    Interaction->TraceDistance = 160.0f;
    Interaction->GroundHeightOffset = 68.0f;
    PrimaryActorTick.bCanEverTick = true;
    GetCapsuleComponent()->InitCapsuleSize(32.0f, 88.0f);
    GetMesh()->SetRelativeLocationAndRotation(FVector(0.0, 0.0, -88.0), FRotator(0.0, -90.0, 0.0));
    bUseControllerRotationYaw = false;
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->bOrientRotationToMovement = true;
    Movement->RotationRate = FRotator(0.0, 650.0, 0.0);
    Movement->MaxWalkSpeed = 440.0f;
    Movement->MinAnalogWalkSpeed = 90.0f;
    Movement->JumpZVelocity = 400.0f;
    Movement->AirControl = 0.28f;
    Movement->bCanWalkOffLedges = false;
}

void AABExplorer::BuildInputMapping()
{
    Mapping = NewObject<UInputMappingContext>(this);
    MoveAction = NewObject<UInputAction>(this);
    MoveAction->ValueType = EInputActionValueType::Axis2D;
    JumpAction = NewObject<UInputAction>(this);
    InteractAction = NewObject<UInputAction>(this);
    PrecisionWalkAction = NewObject<UInputAction>(this);

    FEnhancedActionKeyMapping& Stick = Mapping->MapKey(MoveAction, EKeys::Gamepad_Left2D);
    Stick.Modifiers.Add(NewObject<UInputModifierDeadZone>(Mapping));

    auto MapDirection = [this](const FKey& Key, bool bVertical, bool bNegative)
    {
        FEnhancedActionKeyMapping& KeyMapping = Mapping->MapKey(MoveAction, Key);
        if (bNegative)
        {
            KeyMapping.Modifiers.Add(NewObject<UInputModifierNegate>(Mapping));
        }
        if (bVertical)
        {
            KeyMapping.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(Mapping));
        }
    };
    MapDirection(EKeys::W, true, false);
    MapDirection(EKeys::S, true, true);
    MapDirection(EKeys::A, false, true);
    MapDirection(EKeys::D, false, false);
    MapDirection(EKeys::Up, true, false);
    MapDirection(EKeys::Down, true, true);
    MapDirection(EKeys::Left, false, true);
    MapDirection(EKeys::Right, false, false);
    Mapping->MapKey(JumpAction, EKeys::Gamepad_FaceButton_Bottom);
    Mapping->MapKey(JumpAction, EKeys::SpaceBar);
    Mapping->MapKey(InteractAction, EKeys::E);
    Mapping->MapKey(InteractAction, EKeys::Gamepad_FaceButton_Left);
    Mapping->MapKey(PrecisionWalkAction, EKeys::LeftControl);
    Mapping->MapKey(PrecisionWalkAction, EKeys::RightControl);
}

void AABExplorer::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
    Super::SetupPlayerInputComponent(PlayerInputComponent);
    UEnhancedInputComponent* Enhanced = Cast<UEnhancedInputComponent>(PlayerInputComponent);
    APlayerController* Player = Cast<APlayerController>(GetController());
    if (!Enhanced || !Player || !Player->GetLocalPlayer())
    {
        return;
    }

    FindComponentByClass<UInteractionComponent>()->ActivateInteractionLoop();

    if (!Mapping)
    {
        BuildInputMapping();
    }

    auto* Subsystem = Player->GetLocalPlayer()->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>();
    if (Subsystem)
    {
        if (AppliedSubsystem.IsValid() && AppliedSubsystem.Get() != Subsystem)
        {
            AppliedSubsystem->RemoveMappingContext(Mapping);
        }
        Subsystem->AddMappingContext(Mapping, 0);
        AppliedSubsystem = Subsystem;
    }

    Enhanced->BindAction(MoveAction, ETriggerEvent::Triggered, this, &AABExplorer::OnMove);
    Enhanced->BindAction(MoveAction, ETriggerEvent::Completed, this, &AABExplorer::ReleaseMove);
    Enhanced->BindAction(MoveAction, ETriggerEvent::Canceled, this, &AABExplorer::ReleaseMove);
    Enhanced->BindAction(JumpAction, ETriggerEvent::Started, this, &AABExplorer::OnJumpStarted);
    Enhanced->BindAction(JumpAction, ETriggerEvent::Completed, this, &ACharacter::StopJumping);
    Enhanced->BindAction(JumpAction, ETriggerEvent::Canceled, this, &ACharacter::StopJumping);
    Enhanced->BindAction(InteractAction, ETriggerEvent::Started, this, &AABExplorer::OnInteract);
    Enhanced->BindAction(PrecisionWalkAction, ETriggerEvent::Started, this, &AABExplorer::StartPrecisionWalk);
    Enhanced->BindAction(PrecisionWalkAction, ETriggerEvent::Completed, this, &AABExplorer::StopPrecisionWalk);
    Enhanced->BindAction(PrecisionWalkAction, ETriggerEvent::Canceled, this, &AABExplorer::StopPrecisionWalk);
}

void AABExplorer::OnInteract()
{
    if (AABPlayerController* Player = Cast<AABPlayerController>(GetController()))
    {
        Player->Interact();
    }
}

void AABExplorer::OnMove(const FInputActionValue& Value)
{
    MoveFromView(Value.Get<FVector2D>());
}

void AABExplorer::StartPrecisionWalk()
{
    bPrecisionWalking = true;
}

void AABExplorer::StopPrecisionWalk()
{
    bPrecisionWalking = false;
}

void AABExplorer::MoveFromView(const FVector2D& Axis)
{
    if (Axis.IsNearlyZero())
    {
        ReleaseMove();
        return;
    }

    if (IsOnLadder() || IsOnLedge())
    {
        TraversalInput = Axis.GetClampedToMaxSize(1.0);
        return;
    }
    if (IsMantling())
    {
        return;
    }

    const APlayerController* Player = Cast<APlayerController>(GetController());
    if (!HeldMoveYaw.IsSet())
    {
        HeldMoveYaw = Player && Player->PlayerCameraManager
            ? Player->PlayerCameraManager->GetCameraRotation().Yaw
            : GetActorRotation().Yaw;
    }

    const FRotationMatrix Basis(FRotator(0.0, HeldMoveYaw.GetValue(), 0.0));
    const FVector2D Input = Axis.GetClampedToMaxSize(1.0);
    const FVector Direction = Basis.GetUnitAxis(EAxis::X) * Input.Y + Basis.GetUnitAxis(EAxis::Y) * Input.X;
    if (CanSteerJumpToward(Direction))
    {
        AddMovementInput(Direction.GetSafeNormal(), Direction.Size() * (bPrecisionWalking ? 0.38f : 1.0f));
    }
}

void AABExplorer::ReleaseMove()
{
    HeldMoveYaw.Reset();
    TraversalInput = FVector2D::ZeroVector;
}

void AABExplorer::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (AppliedSubsystem.IsValid())
    {
        AppliedSubsystem->RemoveMappingContext(Mapping);
    }
    Super::EndPlay(EndPlayReason);
}
