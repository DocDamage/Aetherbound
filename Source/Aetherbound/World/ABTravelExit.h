#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABTravelExit.generated.h"

class UBoxComponent;
class UWorld;

UCLASS()
class AETHERBOUND_API AABTravelExit : public AActor
{
    GENERATED_BODY()

public:
    AABTravelExit();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Travel")
    TObjectPtr<UBoxComponent> InteractionBounds;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Travel")
    FName ExitId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Travel")
    FText DestinationName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Travel")
    TSoftObjectPtr<UWorld> Destination;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Travel")
    FName DestinationStart;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Travel")
    FName RequiredDiscovery;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Travel")
    FText LockedMessage;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Travel")
    bool bRequiresCourierDelivery = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Travel")
    bool bRequiresCatacombsClear = false;
};
