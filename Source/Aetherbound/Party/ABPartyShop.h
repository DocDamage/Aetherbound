#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABPartyShop.generated.h"

class UBoxComponent;

UCLASS()
class AETHERBOUND_API AABPartyShop : public AActor
{
    GENERATED_BODY()

public:
    AABPartyShop();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Shop")
    TObjectPtr<UBoxComponent> Bounds;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Shop")
    FName RequiredDiscovery;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Shop")
    FText ShopName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Shop")
    TArray<FName> StockIds;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Shop", meta = (ClampMin = "1", ClampMax = "8"))
    int32 ImportedMinRank = 1;

    /** Zero disables imported equipment stock. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Shop", meta = (ClampMin = "0", ClampMax = "8"))
    int32 ImportedMaxRank = 0;
};
