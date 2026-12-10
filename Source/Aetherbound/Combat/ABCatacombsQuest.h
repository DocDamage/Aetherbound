#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABCatacombsQuest.generated.h"

class UBoxComponent;

UENUM(BlueprintType)
enum class EABCatacombsProgress : uint8
{
    NotStarted,
    Investigating,
    WardDispelled,
    Complete
};

UCLASS()
class AETHERBOUND_API AABCatacombsArchive : public AActor
{
    GENERATED_BODY()

public:
    AABCatacombsArchive();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Catacombs")
    TObjectPtr<UBoxComponent> InteractionBounds;
};
