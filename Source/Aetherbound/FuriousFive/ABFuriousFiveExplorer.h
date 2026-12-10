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

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Furious Five")
    FName MemberId;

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

    /** Looping walk cycle played in place. The member's walking speed is the speed its planted feet move back at. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    TSoftObjectPtr<UAnimSequence> Walk;

    /** Looping run cycle played in place, used while running. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    TSoftObjectPtr<UAnimSequence> Run;
};

/**
 * Exploration pawn played as the Furious Five party.
 *
 * Members walk at the pace of their own walk cycle. Holding Shift runs, and clicking the left stick runs
 * until the member next stops; a light stick push walks slower. The cycles play at the member's speed so the
 * planted feet keep their place on the ground.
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

    static bool SampleLocomotionCycle(const UAnimSequence& Sequence, USkeletalMesh& Mesh,
        float& OutSpeed, float& OutLeftReach);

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

    /** Advances the walk/run phase by the ground the member has covered since the last call. The animation calls
        this just before it reads the pose, after the capsule has moved for the frame, so a planted foot stays put
        however long the frame was. */
    void AdvanceLocomotionPhase();

    /** Sets whether the member runs, as holding Shift does. */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    void SetRunHeld(bool bHeld) { bRunHeld = bHeld; }

    /** Turns running on or off until the member next stops, as clicking the left stick does. */
    UFUNCTION(BlueprintCallable, Category = "Furious Five")
    void ToggleRun() { bRunToggled = !bRunToggled; }

    UFUNCTION(BlueprintPure, Category = "Furious Five")
    bool IsRunning() const { return bRunHeld || bRunToggled; }

    /** Whether the active member has walk and run cycles. Without them the member glides in the stance. */
    UFUNCTION(BlueprintPure, Category = "Furious Five")
    bool HasLocomotionCycles() const;

    /** Ground speed of the active member's walk or run cycle in cm/s, the speed that keeps the planted feet still. */
    UFUNCTION(BlueprintPure, Category = "Furious Five")
    float GetCycleSpeed(bool bRunning) const;

    /** World direction the active member's cycles walk towards, from how the planted feet move. */
    UFUNCTION(BlueprintPure, Category = "Furious Five")
    FVector GetCycleForward() const;

    /** Shared phase of the walk and run cycles: 0 when the left foot reaches furthest forward. */
    UFUNCTION(BlueprintPure, Category = "Furious Five")
    float GetLocomotionPhase() const { return LocomotionPhase; }

    UFUNCTION(BlueprintPure, Category = "Furious Five")
    float GetLocomotionWeight() const { return LocomotionWeight; }

    UFUNCTION(BlueprintPure, Category = "Furious Five")
    float GetRunAlpha() const { return RunAlpha; }

    /** Party members in the order Q / R steps through them. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    TArray<FABFuriousFiveMember> Roster;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five")
    int32 StartingMember = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five", meta = (ClampMin = "0"))
    float BlendInSeconds = 0.12f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five", meta = (ClampMin = "0"))
    float BlendOutSeconds = 0.2f;

    /** How quickly the cycles fade in and out over the stance and between walk and run, per second. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five", meta = (ClampMin = "0"))
    float LocomotionBlendRate = 10.0f;

    /** Fraction of the walking speed at which the walk cycle has fully replaced the stance. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Furious Five", meta = (ClampMin = "0.01", ClampMax = "1"))
    float CycleStartFraction = 0.3f;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
    virtual bool CanJumpInternal_Implementation() const override;
    virtual bool IsMoveInputIgnored() const override;

private:
    /** A looping in-place cycle and what its planted feet say about it, in the mesh's component space. */
    struct FLocomotionCycle
    {
        UAnimSequence* Sequence = nullptr;
        /** Speed the planted feet move back at, so the ground speed that keeps them still, in cm/s. */
        float Speed = 0.0f;
        /** Ground covered in one cycle at that speed. */
        float Stride = 0.0f;
        /** Fraction of the cycle at which the left foot reaches furthest forward. */
        float LeftReach = 0.0f;
        FVector Forward = FVector::ZeroVector;
    };

    struct FLoadedMember
    {
        FText Name;
        USkeletalMesh* Mesh = nullptr;
        UAnimSequence* Takes[3] = {nullptr, nullptr, nullptr};
        FVector2f Anchors[3];
        TArray<FVector2f> Travel[3];
        /** Walk then run; both or neither are set. */
        FLocomotionCycle Cycles[2];
        float Bottom = 0.0f;
        float Height = 0.0f;
    };

    void LoadRoster();
    void ApplyMemberShape(const FLoadedMember& Member);
    void UpdateFloorOffset();
    void FinishAcrobatic();
    void UpdateLocomotion(float DeltaSeconds);
    void ApplyMemberSpeed();
    float CycleTime(const FLocomotionCycle& Cycle) const;
    void BuildPartyMapping();
    void OnRunPressed() { SetRunHeld(true); }
    void OnRunReleased() { SetRunHeld(false); }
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

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> RunAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> RunToggleAction;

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
    /** MaxWalkSpeed for members without cycles. */
    float GlideSpeed = 440.0f;
    bool bRunHeld = false;
    bool bRunToggled = false;
    float LocomotionPhase = 0.0f;
    /** Where the capsule was when the phase last advanced. */
    TOptional<FVector> PhaseLocation;
    float LocomotionWeight = 0.0f;
    float RunAlpha = 0.0f;
};
