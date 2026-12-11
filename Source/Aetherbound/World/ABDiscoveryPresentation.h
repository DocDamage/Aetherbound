#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABDiscoveryPresentation.generated.h"

UCLASS()
class AETHERBOUND_API AABDiscoveryPresentation : public AActor
{
    GENERATED_BODY()

public:
    AABDiscoveryPresentation();
    void ApplyState(bool bDiscovered);

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    FName DiscoveryId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    TArray<TObjectPtr<AActor>> BeforeDiscovery;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    TArray<TObjectPtr<AActor>> AfterDiscovery;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    TArray<TObjectPtr<AActor>> EffectsAfterDiscovery;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Discovery")
    TArray<TObjectPtr<AActor>> CollisionBeforeDiscovery;

    UFUNCTION(BlueprintPure, Category = "Discovery")
    bool IsAfterDiscovery() const { return bAfterDiscovery; }

private:
    bool bAfterDiscovery = false;
};
