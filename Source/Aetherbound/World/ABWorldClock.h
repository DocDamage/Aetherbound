#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "ABWorldClock.generated.h"

UCLASS(Config=Game)
class AETHERBOUND_API UABWorldClock : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    void Advance(float DeltaSeconds);

    UFUNCTION(BlueprintPure, Category="World Time")
    double GetHour() const;

    UFUNCTION(BlueprintPure, Category="World Time")
    int32 GetDay() const;

    UFUNCTION(BlueprintCallable, Category="World Time")
    void SetHour(double Hour);

private:
    UPROPERTY(Config)
    double DayLengthMinutes = 48.0;

    double AbsoluteHours = 9.5;
};
