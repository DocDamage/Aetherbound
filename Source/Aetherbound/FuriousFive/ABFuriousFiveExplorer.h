#pragma once

#include "CoreMinimal.h"
#include "../Movement/ABExplorer.h"
#include "ABFuriousFiveAnimInstance.h"
#include "ABFuriousFiveExplorer.generated.h"

class UAnimSequence;
class UEnhancedInputLocalPlayerSubsystem;
class UInputAction;
class UInputMappingContext;
class USkeletalMesh;

UENUM(BlueprintType)
enum class EABAcrobatic : uint8
{
    Cartwheel,
    MacacoSide,
    AuToRole
};

USTRUCT(BlueprintType)
struct AETHERBOUND_API FABFuriousFiveMember
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    FText DisplayName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    TSoftObjectPtr<USkeletalMesh> Mesh;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    TSoftObjectPtr<UAnimSequence> Cartwheel;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    TSoftObjectPtr<UAnimSequence> MacacoSide;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    TSoftObjectPtr<UAnimSequence> AuToRole;
};

/**
 * Exploration pawn played as the Furious Five party.
 *
 * Q / R or the shoulder buttons change the party member in place. 1 / B button performs Cartwheel,
 * 2 / Y button performs Macaco Side and 3 / right trigger performs Au To Role. A take carries the
 * capsule with it, ignores movement input until it lands and then blends back to the member's stance.
 */
UCLASS(Blueprintable)
class AETHERBOUND_API AABFuriousFiveExplorer : public AABExplorer
{
    GENERATED_BODY()

public:
    AABFuriousFiveExplorer();

    virtual void Tick(float DeltaSeconds) override;

    /** Makes a party member the one on screen. Fails during a take. */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    bool SelectMember(int32 Index);

    /** Steps through the party, wrapping at either end. */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    bool CycleMember(int32 Step);

    /** Starts a take from the current spot and facing. Fails in the air, during a take or while it blends out. */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    bool PerformAcrobatic(EABAcrobatic Move);

    UFUNCTION(BlueprintPure, Category = "Furious Five")
    int32 GetActiveMember() const { return ActiveMember; }

    UFUNCTION(BlueprintPure, Category = "Furious Five")
    int32 GetMemberCount() const { return Loaded.Num(); }

    UFUNCTION(BlueprintPure, Category = "Furious Five")
    FText GetActiveMemberName() const;

    UFUNCTION(BlueprintPure, Category = "Furious Five")
    bool IsPerformingAcrobatic() const { return bPerforming; }

    /** True while a take is playing or blending back to the stance. */
    UFUNCTION(BlueprintPure, Category = "Furious Five")
    bool IsAcrobaticBusy() const { return bPerforming || RecoveryRemaining > 0.0f; }

    UFUNCTION(BlueprintPure, Category = "Furious Five")
    EABAcrobatic GetCurrentAcrobatic() const { return CurrentMove; }

    /** Seconds into the current take. */
    UFUNCTION(BlueprintPure, Category = "Furious Five")
    float GetAcrobaticTime() const;

    UFUNCTION(BlueprintPure, Category = "Furious Five")
    float GetAcrobaticLength(EABAcrobatic Move) const;

    /** Horizontal distance and direction a take covers if started now, in world space. */
    UFUNCTION(BlueprintPure, Category = "Furious Five")
    FVector GetAcrobaticTravel(EABAcrobatic Move) const;

    /** Where a take started now has carried the capsule after Seconds, relative to where it started. */
    UFUNCTION(BlueprintPure, Category = "Furious Five")
    FVector GetAcrobaticTravelAt(EABAcrobatic Move, float Seconds) const;

    /** Number of takes that have run to the end since play began. */
    UFUNCTION(BlueprintPure, Category = "Furious Five")
    int32 GetCompletedAcrobatics() const { return CompletedAcrobatics; }

    FABAcrobaticPose GetAcrobaticPose() const;

    /** Party members in the order Q / R steps through them. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    TArray<FABFuriousFiveMember> Roster;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    int32 StartingMember = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five", meta = (ClampMin = "0"))
    float BlendInSeconds = 0.12f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five", meta = (ClampMin = "0"))
    float BlendOutSeconds = 0.2f;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
    virtual bool CanJumpInternal_Implementation() const override;
    virtual bool IsMoveInputIgnored() const override;

private:
    struct FLoadedMember
    {
        FText Name;
        USkeletalMesh* Mesh = nullptr;
        UAnimSequence* Takes[3] = {nullptr, nullptr, nullptr};
        FVector2f Anchors[3];
        TArray<FVector2f> Travel[3];
        float Bottom = 0.0f;
        float Height = 0.0f;
    };

    void LoadRoster();
    void ApplyMemberShape(const FLoadedMember& Member);
    void UpdateFloorOffset();
    void FinishAcrobatic();
    void BuildPartyMapping();
    void OnCartwheel() { PerformAcrobatic(EABAcrobatic::Cartwheel); }
    void OnMacacoSide() { PerformAcrobatic(EABAcrobatic::MacacoSide); }
    void OnAuToRole() { PerformAcrobatic(EABAcrobatic::AuToRole); }
    void OnPreviousMember() { CycleMember(-1); }
    void OnNextMember() { CycleMember(1); }
    const FLoadedMember* GetLoadedMember() const;

    TArray<FLoadedMember> Loaded;

    /** Keeps the loaded meshes and takes alive; FLoadedMember holds plain pointers into this. */
    UPROPERTY(Transient)
    TArray<TObjectPtr<UObject>> LoadedAssets;

    UPROPERTY(Transient)
    TObjectPtr<UInputMappingContext> PartyMapping;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> TakeActions[3];

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> PreviousMemberAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> NextMemberAction;

    TWeakObjectPtr<UEnhancedInputLocalPlayerSubsystem> PartySubsystem;
    int32 ActiveMember = INDEX_NONE;
    EABAcrobatic CurrentMove = EABAcrobatic::Cartwheel;
    uint16 TakeSourceId = 0;
    bool bPerforming = false;
    bool bRestoreOrientToMovement = true;
    float RecoveryRemaining = 0.0f;
    float MeshBaseHeight = 0.0f;
    float FloorGap = 0.0f;
    int32 CompletedAcrobatics = 0;
};
