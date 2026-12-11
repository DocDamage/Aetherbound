#include "ABTownResident.h"

#include "../Core/ABPlayerController.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/CollisionProfile.h"

AABTownResident::AABTownResident()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
    Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("ResidentMesh"));
    Mesh->SetupAttachment(GetRootComponent());
    Mesh->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
    Mesh->SetCanEverAffectNavigation(false);

    UCapsuleComponent* Body = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Body"));
    Body->SetupAttachment(GetRootComponent());
    Body->InitCapsuleSize(27.0f, 78.0f);
    Body->SetRelativeLocation(FVector(0.0, 0.0, 78.0));
    Body->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Body->SetCollisionObjectType(ECC_WorldDynamic);
    Body->SetCollisionResponseToAllChannels(ECR_Ignore);
    Body->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    Body->SetCanEverAffectNavigation(false);

    TalkBounds = CreateDefaultSubobject<UBoxComponent>(TEXT("TalkBounds"));
    TalkBounds->SetupAttachment(GetRootComponent());
    TalkBounds->SetRelativeLocation(FVector(0.0, 0.0, 80.0));
    TalkBounds->InitBoxExtent(FVector(105.0, 105.0, 90.0));
    TalkBounds->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    TalkBounds->SetCollisionResponseToAllChannels(ECR_Ignore);
    TalkBounds->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
    TalkBounds->SetCollisionResponseToChannel(ECC_GameTraceChannel3, ECR_Block);
    TalkBounds->SetCanEverAffectNavigation(false);
}

bool AABTownResident::CanInteract_Implementation(APawn* InteractorPawn) const
{
    const AABPlayerController* Player = InteractorPawn ? InteractorPawn->GetController<AABPlayerController>() : nullptr;
    return Player && Player->CanTalkToResident(*this);
}

void AABTownResident::OnInteract_Implementation(APawn* InteractorPawn)
{
    if (AABPlayerController* Player = InteractorPawn ? InteractorPawn->GetController<AABPlayerController>() : nullptr)
    {
        Player->OpenResidentConversation(*this);
    }
}

void AABTownResident::GetInteractionWidgetInfo_Implementation(APawn*, FText& OutActionText) const
{
    OutActionText = FText::Format(NSLOCTEXT("ABTownResident", "Talk", "E / West button   Talk to {0}"), ResidentName);
}
