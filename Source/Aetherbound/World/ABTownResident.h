#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "InteractableInterface.h"
#include "ABTownResident.generated.h"

class UBoxComponent;
class UCometforgeDialogueScript;
class USkeletalMeshComponent;

USTRUCT(BlueprintType)
struct FABResidentTopic
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    FText Question;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    bool bUsesLocalModel = false;
};

UCLASS()
class AETHERBOUND_API AABTownResident : public AActor, public IInteractableInterface
{
    GENERATED_BODY()

public:
    AABTownResident();

    virtual bool CanInteract_Implementation(APawn* InteractorPawn) const override;
    virtual void OnInteract_Implementation(APawn* InteractorPawn) override;
    virtual void GetInteractionWidgetInfo_Implementation(APawn* InteractorPawn, FText& OutActionText) const override;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category = "Dialogue")
    FName ResidentId;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category = "Dialogue")
    FText ResidentName;

    UPROPERTY(EditInstanceOnly, Category = "Dialogue", meta = (MultiLine = true))
    FString Persona;

    UPROPERTY(EditInstanceOnly, Category = "Dialogue")
    TObjectPtr<UCometforgeDialogueScript> Dialogue;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category = "Dialogue")
    TArray<FABResidentTopic> Topics;

    UPROPERTY(EditInstanceOnly, Category = "Dialogue")
    FText SmallTalkFallback;

private:
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Presentation", meta = (AllowPrivateAccess = "true"))
    TObjectPtr<USkeletalMeshComponent> Mesh;

    UPROPERTY(VisibleAnywhere, Category = "Interaction")
    TObjectPtr<UBoxComponent> TalkBounds;
};
