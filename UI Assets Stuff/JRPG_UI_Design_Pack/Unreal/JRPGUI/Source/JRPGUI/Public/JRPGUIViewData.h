#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "JRPGUIViewData.generated.h"

UENUM(BlueprintType)
enum class EJRPGLocationKind : uint8
{
    Unknown,
    WildernessOrOverworld,
    OtherUnrestricted,
    Town,
    Castle,
    Dungeon
};

UENUM(BlueprintType)
enum class EJRPGSaveAvailability : uint8
{
    Allowed,
    InCombat,
    Transitioning,
    NeedSavePoint,
    UnknownLocation
};

USTRUCT(BlueprintType)
struct FJRPGSaveContext
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite) EJRPGLocationKind Location = EJRPGLocationKind::Unknown;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bAtDesignatedSavePoint = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bInCombat = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bTransitioning = false;
};

/** Display snapshot only; game state remains authoritative. */
USTRUCT(BlueprintType)
struct FJRPGPartyMemberView
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite) FName CharacterId = NAME_None;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FText DisplayName;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FText ClassName;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 Level = 1;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 HP = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 MaxHP = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 MP = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 MaxMP = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) float LimitFraction = 0.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) int64 XPToNextLevel = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) float XPFraction = 0.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bLimitReady = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bActiveTurn = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<FName> VisibleStatusIds;
};

UCLASS()
class JRPGUI_API UJRPGUIViewData : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintPure, Category="JRPG UI|Data")
    static bool IsFiveMemberParty(const TArray<FJRPGPartyMemberView>& Party);

    UFUNCTION(BlueprintPure, Category="JRPG UI|Data")
    static float SafeFraction(int32 Current, int32 Maximum);

    UFUNCTION(BlueprintPure, Category="JRPG UI|Data")
    static EJRPGSaveAvailability EvaluateManualSave(const FJRPGSaveContext& Context);

    UFUNCTION(BlueprintPure, Category="JRPG UI|Data")
    static FText SaveAvailabilityText(EJRPGSaveAvailability Availability);
};
