#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "../World/ABDiscoveryMarker.h"
#include "ABOpeningGathering.generated.h"

class APlayerController;
class APawn;
class UAnimSequence;
class UBoxComponent;
class UCameraComponent;
class USkeletalMeshComponent;

namespace ABPartyStage
{
void PlaceWarrior(USkeletalMeshComponent& Warrior, UAnimSequence& Stance, FVector Mark);
}

USTRUCT(BlueprintType)
struct FABPartyDialoguePage
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    int32 WarriorIndex = INDEX_NONE;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    FText GuestSpeaker;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    FText Line;
};

UCLASS()
class AETHERBOUND_API AABOpeningGathering : public AActor
{
    GENERATED_BODY()

public:
    AABOpeningGathering();

    UFUNCTION(BlueprintCallable, CallInEditor, Category = "Opening")
    bool ConfigureCast();

    UFUNCTION(BlueprintCallable, CallInEditor, Category = "Dialogue")
    bool ConfigureStage(const TArray<FVector>& Marks, FVector Facing, FVector CameraAt, FVector Aim, float FieldOfView);

    UFUNCTION(BlueprintPure, Category = "Opening")
    FText GetPrompt() const;

    UFUNCTION(BlueprintPure, Category = "Opening")
    bool IsOpenFor(const APlayerController* Controller) const;

    bool IsOpenFor(const APlayerController& Controller) const { return IsOpenFor(&Controller); }

    UFUNCTION(BlueprintPure, Category = "Opening")
    FText GetSpeaker() const;

    UFUNCTION(BlueprintPure, Category = "Opening")
    FText GetLine() const;

    UFUNCTION(BlueprintPure, Category = "Opening")
    int32 GetVisibleCastCount() const;

    UFUNCTION(BlueprintPure, Category = "Opening")
    bool IsCompleted() const { return bCompleted; }

    bool TryBegin(APlayerController& Controller);

    // True on the last page. The controller saves, then commits the scene via SetCompleted.
    bool Advance(APlayerController& Controller);
    void SetCompleted(bool bInCompleted);

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Opening")
    TObjectPtr<UBoxComponent> InteractionBounds;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    FName StoryDiscovery;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    FName RequiredDiscovery;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    TArray<FName> AdditionalRequiredDiscoveries;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    FABDiscoveryEntry StoryEntry;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    FName RewardGear;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue", meta = (ClampMin = "0"))
    int32 RewardGold = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    FText InteractionPrompt;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dialogue")
    TArray<FABPartyDialoguePage> Dialogue;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;

private:
    void EndPresentation();
    const TArray<FABPartyDialoguePage>& GetPages() const;

    UPROPERTY(VisibleAnywhere, Category = "Opening")
    TObjectPtr<UCameraComponent> SceneCamera;

    UPROPERTY(VisibleAnywhere, Category = "Opening")
    TArray<TObjectPtr<USkeletalMeshComponent>> CastMeshes;

    // Commissioned maps hold hard references so the scene works in a packaged build.
    UPROPERTY(VisibleAnywhere, Category = "Opening")
    TArray<TObjectPtr<UAnimSequence>> Stances;

    UPROPERTY(VisibleAnywhere, Category = "Dialogue")
    TArray<FVector> StageMarks;

    UPROPERTY(VisibleAnywhere, Category = "Dialogue")
    FVector CameraAim = FVector(120.0, -5.0, 105.0);

    TWeakObjectPtr<APlayerController> ActiveController;
    TWeakObjectPtr<APawn> FieldPawn;
    TWeakObjectPtr<AActor> PreviousViewTarget;
    int32 Page = INDEX_NONE;
    bool bFieldPawnWasHidden = false;
    bool bCompleted = false;
    bool bCastReady = false;
};
