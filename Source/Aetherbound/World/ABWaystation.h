#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ABWaystation.generated.h"

class UBoxComponent;

UENUM(BlueprintType)
enum class EABCourierProgress : uint8
{
    Unstarted,
    CarryingDispatch,
    StampedAtFaymere,
    Delivered
};

UCLASS()
class AETHERBOUND_API AABWaystation : public AActor
{
    GENERATED_BODY()

public:
    AABWaystation();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Waystation")
    TObjectPtr<UBoxComponent> InteractionBounds;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Waystation")
    FName StationId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Waystation")
    FText StationName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Waystation")
    FName ArrivalTag;
};
