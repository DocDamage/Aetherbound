#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABCatacombsWard.generated.h"

class UStaticMeshComponent;

/** The Hollow Sentinel effigy at the Ward Seal. */
UCLASS()
class AETHERBOUND_API AABCatacombsWard : public AActor
{
    GENERATED_BODY()

public:
    AABCatacombsWard();

    static const FName EncounterId;
    static const FName RetryArrival;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Catacombs")
    TObjectPtr<UStaticMeshComponent> Sentinel;
};
