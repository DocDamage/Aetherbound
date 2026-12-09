#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ABCameraProfile.generated.h"

UENUM(BlueprintType)
enum class EABCameraMode : uint8
{
    Follow,
    Fixed
};

USTRUCT(BlueprintType)
struct FABCameraSettings
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera")
    EABCameraMode Mode = EABCameraMode::Follow;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera")
    FRotator FollowRotation = FRotator(-45.0, -45.0, 0.0);

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "100"))
    float Distance = 1200.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "0"))
    float FocusHeight = 76.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "5", ClampMax = "120"))
    float FOV = 30.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "0.1"))
    float BlendSpeed = 4.5f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera")
    bool bCheckCollision = true;
};

UCLASS(BlueprintType)
class AETHERBOUND_API UABCameraProfile : public UPrimaryDataAsset
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Camera")
    FABCameraSettings Settings;
};
