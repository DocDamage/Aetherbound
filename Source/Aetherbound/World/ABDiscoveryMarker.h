#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABDiscoveryMarker.generated.h"

class UBoxComponent;

USTRUCT(BlueprintType)
struct FABDiscoveryEntry
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, SaveGame, Category = "Discovery")
    FText Title;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, SaveGame, Category = "Discovery")
    FText Location;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, SaveGame, Category = "Discovery")
    FText Details;
};

UCLASS()
class AETHERBOUND_API AABDiscoveryMarker : public AActor
{
    GENERATED_BODY()

public:
    AABDiscoveryMarker();

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    FName DiscoveryId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    FName RequiredClear;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    FName RequiredDiscovery;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    bool bSingleUse = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    FABDiscoveryEntry Entry;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    FText InteractionLabel;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Discovery")
    TObjectPtr<UBoxComponent> InteractionBounds;
};
