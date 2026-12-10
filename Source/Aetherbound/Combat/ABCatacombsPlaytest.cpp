#include "ABCatacombsPlaytest.h"

#if !UE_BUILD_SHIPPING
#include "ABCatacombsWard.h"
#include "../Core/ABPlayerController.h"
#include "../Movement/ABExplorer.h"
#include "../World/ABDiscoveryMarker.h"
#include "../World/ABTravelExit.h"
#include "Blueprint/AIBlueprintHelperLibrary.h"
#include "Components/BoxComponent.h"
#include "Containers/Ticker.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/PlatformFileManager.h"
#include "GenericPlatform/GenericPlatformInputDeviceMapper.h"
#include "HAL/PlatformMisc.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NavigationData.h"
#include "NavigationSystem.h"
#include "UnrealClient.h"

namespace ABCatacombsPlaytest
{
namespace
{
const FName RollId(TEXT("eldervale.keep.archive"));
const FName QuestPage(TEXT("eldervale.silent-watch"));
const FName WardStair(TEXT("catacombs.ward-stair"));
const TCHAR* Keep = TEXT("L_HighcrestKeep");
const TCHAR* Catacombs = TEXT("L_ForgottenCatacombs");
const TCHAR* Crownfall = TEXT("L_Crownfall");

FString EvidenceFolder()
{
    return FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("CatacombsTests"));
}

void FinishRun(bool bPIE, const FString& Mode, bool bSucceeded)
{
    if (!bPIE)
    {
        FPlatformMisc::RequestExitWithStatus(false, bSucceeded ? 0 : 1);
        return;
    }
    const FString Folder = EvidenceFolder();
    FPlatformFileManager::Get().GetPlatformFile().CreateDirectoryTree(*Folder);
    FFileHelper::SaveStringToFile(bSucceeded ? TEXT("OK") : TEXT("FAILED"), *(Folder / (Mode + TEXT(".result"))));
}

enum class EStepResult { Waiting, Done, Failed };
enum class EInteraction { Archive, Roll, Seal, Exit };

struct FScene
{
    UWorld& World;
    AABPlayerController& Player;
    AABExplorer& Pawn;

    AABCatacombsWard* Ward() const
    {
        for (AABCatacombsWard* Ward : TActorRange<AABCatacombsWard>(&World))
        {
            return Ward;
        }
        return nullptr;
    }

    bool HasRoll() const { return Player.HasDiscovered(RollId); }
};

struct FQuestRun
{
    TWeakObjectPtr<UWorld> World;
    TWeakObjectPtr<UGameInstance> Instance;
    TWeakObjectPtr<UWorld> DepartureWorld;
    FString Mode;
    FString Error;
    double StepStarted = 0.0;
    double HoldUntil = 0.0;
    double TotalWalkCm = 0.0;
    int32 StepIndex = 0;
    int32 Arrivals = 0;
    bool bWalking = false;
    bool bCapture = false;
    bool bPIE = false;
    FKey HeldKey;
    TWeakObjectPtr<AABPlayerController> KeyPlayer;

    struct FStep
    {
        FString Label;
        TFunction<EStepResult(const FScene&)> Run;
    };
    TArray<FStep> Steps;

    EStepResult Fail(const FString& Reason)
    {
        Error = Reason;
        return EStepResult::Failed;
    }

    void Add(FString Label, TFunction<EStepResult(const FScene&)> Run)
    {
        Steps.Add({MoveTemp(Label), MoveTemp(Run)});
    }

    void Expect(FString Label, TFunction<bool(const FScene&)> Check)
    {
        Add(MoveTemp(Label), [this, Check = MoveTemp(Check)](const FScene& Scene)
        {
            return Check(Scene) ? EStepResult::Done : Fail(TEXT("Unexpected gameplay state"));
        });
    }

    static void SendKey(AABPlayerController& Player, const FKey& Key, bool bPressed)
    {
        const FInputDeviceId Device = IPlatformInputDeviceMapper::Get().GetDefaultInputDevice();
        Player.InputKey(FInputKeyEventArgs(nullptr, Device, Key, bPressed ? IE_Pressed : IE_Released,
            bPressed ? 1.0f : 0.0f, false, FPlatformTime::Cycles64()));
    }

    void Press(AABPlayerController& Player, const FKey& Key)
    {
        SendKey(Player, Key, true);
        KeyPlayer = &Player;
        HeldKey = Key;
        HoldUntil = FPlatformTime::Seconds() + 0.13;
    }

    void Key(FString Label, const FKey& Key)
    {
        Add(MoveTemp(Label), [this, Key](const FScene& Scene)
        {
            Press(Scene.Player, Key);
            return EStepResult::Done;
        });
    }

    void Capture(FString Filename)
    {
        if (!bCapture)
        {
            return;
        }
        const FString Label = TEXT("Capture ") + Filename;
        Add(Label, [this, Filename = MoveTemp(Filename)](const FScene&)
        {
            const FString Folder = EvidenceFolder();
            FPlatformFileManager::Get().GetPlatformFile().CreateDirectoryTree(*Folder);
            FScreenshotRequest::RequestScreenshot(Folder / Filename, true, false, false, FIntRect(), true);
            HoldUntil = FPlatformTime::Seconds() + 0.27;
            return EStepResult::Done;
        });
    }

    static bool Project(const FScene& Scene, const FVector& Point, FNavLocation& Result)
    {
        UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(&Scene.World);
        const ANavigationData* Data = Nav ? Nav->GetNavDataForProps(Scene.Pawn.GetNavAgentPropertiesRef()) : nullptr;
        return Data && Nav->ProjectPointToNavigation(Point, Result, FVector(75, 75, 170), Data);
    }

    EStepResult Walk(const FScene& Scene, const FVector& Target, bool bAtTarget)
    {
        if (bAtTarget)
        {
            Scene.Player.StopMovement();
            Scene.Pawn.GetCharacterMovement()->StopMovementImmediately();
            return EStepResult::Done;
        }
        if (!bWalking)
        {
            FNavLocation From, To;
            if (!Project(Scene, Scene.Pawn.GetActorLocation(), From) || !Project(Scene, Target, To))
            {
                return EStepResult::Waiting;
            }
            UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(&Scene.World);
            const ANavigationData* Data = Nav->GetNavDataForProps(Scene.Pawn.GetNavAgentPropertiesRef());
            const FPathFindingResult Path = Nav->FindPathSync(FPathFindingQuery(&Scene.Pawn, *Data, From.Location, To.Location));
            if (!Path.IsSuccessful() || Path.IsPartial())
            {
                return Fail(TEXT("The Recast path is incomplete"));
            }
            TotalWalkCm += Path.Path->GetLength();
            UAIBlueprintHelperLibrary::SimpleMoveToLocation(&Scene.Player, To.Location);
            bWalking = true;
        }
        if (FVector::Dist2D(Scene.Pawn.GetActorLocation(), Target) < 105.0)
        {
            Scene.Pawn.AddMovementInput((Target - Scene.Pawn.GetActorLocation()).GetSafeNormal2D());
        }
        return EStepResult::Waiting;
    }

    void Use(FString Label, EInteraction Interaction, FName Id, const FKey& Key, bool bTravel = false)
    {
        Add(MoveTemp(Label), [this, Interaction, Id, Key, bTravel](const FScene& Scene)
        {
            AActor* Target = nullptr;
            AActor* Nearby = nullptr;
            FVector Position = FVector::ZeroVector;
            switch (Interaction)
            {
                case EInteraction::Archive:
                    for (AABCatacombsArchive* Archive : TActorRange<AABCatacombsArchive>(&Scene.World))
                    {
                        Target = Archive;
                        Nearby = Scene.Player.FindCatacombsArchive();
                        Position = Target->GetActorLocation();
                        break;
                    }
                    break;
                case EInteraction::Roll:
                    for (AABDiscoveryMarker* Marker : TActorRange<AABDiscoveryMarker>(&Scene.World))
                    {
                        if (Marker->DiscoveryId == Id)
                        {
                            Target = Marker;
                            Nearby = Scene.Player.FindDiscovery();
                            Position = Target->GetActorLocation();
                            break;
                        }
                    }
                    break;
                case EInteraction::Seal:
                    if (AABCatacombsWard* Ward = Scene.Ward())
                    {
                        Target = Ward;
                        Nearby = Scene.Player.FindCatacombsWard();
                        Position = Ward->ActivationBounds->GetComponentLocation();
                    }
                    break;
                case EInteraction::Exit:
                    for (AABTravelExit* Exit : TActorRange<AABTravelExit>(&Scene.World))
                    {
                        if (Exit->ExitId == Id)
                        {
                            Target = Exit;
                            Nearby = Scene.Player.FindTravelExit();
                            Position = Target->GetActorLocation();
                            break;
                        }
                    }
                    break;
            }
            if (!Target)
            {
                return Fail(TEXT("The interaction is missing from the current map"));
            }
            const EStepResult Result = Walk(Scene, Position, Nearby == Target);
            if (Result == EStepResult::Done)
            {
                if (bTravel)
                {
                    DepartureWorld = &Scene.World;
                }
                Press(Scene.Player, Key);
            }
            return Result;
        });
    }

    void Arrive(const TCHAR* Map, FName Tag)
    {
        Add(FString::Printf(TEXT("Arrive at %s"), *Tag.ToString()), [this, Map, Tag](const FScene& Scene)
        {
            if (DepartureWorld.Get() == &Scene.World || UGameplayStatics::GetCurrentLevelName(&Scene.World) != Map ||
                !Scene.Pawn.GetCharacterMovement()->IsMovingOnGround())
            {
                return EStepResult::Waiting;
            }
            for (const APlayerStart* Start : TActorRange<APlayerStart>(&Scene.World))
            {
                if (Start->PlayerStartTag == Tag)
                {
                    FNavLocation Floor;
                    if (FVector::Dist2D(Start->GetActorLocation(), Scene.Pawn.GetActorLocation()) > 35.0)
                    {
                        return Fail(TEXT("The player spawned away from the named start"));
                    }
                    if (!Project(Scene, Scene.Pawn.GetActorLocation(), Floor))
                    {
                        return EStepResult::Waiting;
                    }
                    ++Arrivals;
                    return EStepResult::Done;
                }
            }
            return Fail(TEXT("The named Player Start is missing"));
        });
    }

    void Travel(FName Exit, const TCHAR* Map, FName Tag, const FKey& Key = EKeys::E)
    {
        Use(TEXT("Walk to ") + Exit.ToString(), EInteraction::Exit, Exit, Key, true);
        Arrive(Map, Tag);
    }

    void EnterPulseRange()
    {
        Add(TEXT("Walk into the pulse radius"), [this](const FScene& Scene)
        {
            const AABCatacombsWard* Ward = Scene.Ward();
            const FVector Goal = Ward->GetActorLocation() + FVector(-120, 0, 0);
            return Walk(Scene, Goal, FVector::Dist2D(Scene.Pawn.GetActorLocation(), Ward->GetActorLocation()) < 155.0);
        });
    }

    void WaitForPhase(EABWardPhase Phase, FString Label)
    {
        Add(MoveTemp(Label), [Phase](const FScene& Scene)
        {
            return Scene.Ward()->GetPhase() == Phase ? EStepResult::Done : EStepResult::Waiting;
        });
    }

    void Strike(const FKey& Key, int32 Remaining)
    {
        Add(TEXT("Strike during recovery"), [this, Key](const FScene& Scene)
        {
            if (!Scene.Ward()->IsReadyToStrike(&Scene.Pawn) || Scene.Pawn.IsWardDodging())
            {
                return EStepResult::Waiting;
            }
            Press(Scene.Player, Key);
            return EStepResult::Done;
        });
        Expect(TEXT("Verify a single point of ward damage"), [Remaining](const FScene& Scene)
        {
            return Scene.Ward()->GetWardHealth() == Remaining;
        });
    }

    void BuildSteps()
    {
        const FKey West = EKeys::Gamepad_FaceButton_Left;
        const FKey View = EKeys::Gamepad_Special_Left;
        if (Mode == TEXT("Reload"))
        {
            Arrive(Catacombs, TEXT("DefaultArrival"));
            Expect(TEXT("Restore the completed journal, discovery and cleared Sentinel"), [](const FScene& Scene)
            {
                return Scene.Player.GetCatacombsProgress() == EABCatacombsProgress::Complete &&
                    Scene.HasRoll() && Scene.Ward() && Scene.Ward()->IsHidden() && Scene.Ward()->GetWardHealth() == 0;
            });
            Travel(WardStair, Crownfall, TEXT("Crownfall.FromCatacombs"), West);
            return;
        }

        Arrive(Keep, TEXT("DefaultArrival"));
        Expect(TEXT("Start from a fresh automation save"), [](const FScene& Scene)
        {
            return Scene.Player.GetCatacombsProgress() == EABCatacombsProgress::NotStarted && !Scene.HasRoll();
        });
        Use(TEXT("Read the Garrison Roll"), EInteraction::Roll, RollId, EKeys::E);
        Expect(TEXT("Record the archive discovery"), [](const FScene& Scene)
        {
            return Scene.HasRoll() && Scene.Player.IsJournalOpen();
        });
        Key(TEXT("Close the discovery"), View);
        Use(TEXT("Read the archivist's request"), EInteraction::Archive, NAME_None, West);
        Expect(TEXT("Accept The Silent Watch and read the objective"), [](const FScene& Scene)
        {
            return Scene.Player.GetCatacombsProgress() == EABCatacombsProgress::Investigating &&
                Scene.Player.IsJournalOpen() && Scene.Player.GetJournalSelection() == QuestPage;
        });
        Key(TEXT("Close the quest journal"), EKeys::J);
        Travel(TEXT("highcrest-keep.to-castle"), TEXT("L_HighcrestCastle"), TEXT("HighcrestCastle.FromKeep"));
        Travel(TEXT("highcrest-castle.to-highcrest"), TEXT("L_Highcrest"), TEXT("Highcrest.FromCastle"), West);
        Travel(TEXT("highcrest.to-crownfall"), Crownfall, TEXT("Crownfall.FromHighcrest"));
        Travel(TEXT("crownfall.to-catacombs"), Catacombs, TEXT("Catacombs.FromCrownfall"), West);
        Use(TEXT("Try the sealed Ward Stair"), EInteraction::Exit, WardStair, EKeys::E);
        Expect(TEXT("Ward Stair stays locked before victory"), [](const FScene& Scene)
        {
            const AABTravelExit* Exit = Scene.Player.FindTravelExit();
            return Exit && Exit->ExitId == WardStair && !Scene.Player.CanUseTravelExit(*Exit);
        });
        Use(TEXT("Wake the Hollow Sentinel"), EInteraction::Seal, NAME_None, EKeys::E);
        EnterPulseRange();
        WaitForPhase(EABWardPhase::Windup, TEXT("Read the first pulse telegraph"));
        Capture(TEXT("HollowSentinelPulse.png"));
        WaitForPhase(EABWardPhase::Defeated, TEXT("Take three pulses and reach defeat"));
        Expect(TEXT("Keep the archive discovery and active quest after defeat"), [](const FScene& Scene)
        {
            return Scene.Ward()->GetPlayerHealth() == 0 && Scene.Ward()->GetWardHealth() == AABCatacombsWard::MaxHealth &&
                Scene.HasRoll() && Scene.Player.IsMoveInputIgnored() &&
                Scene.Player.GetCatacombsProgress() == EABCatacombsProgress::Investigating;
        });
        Add(TEXT("Retry with the west button"), [this, West](const FScene& Scene)
        {
            DepartureWorld = &Scene.World;
            Press(Scene.Player, West);
            return EStepResult::Done;
        });
        Arrive(Catacombs, AABCatacombsWard::RetryArrival);
        Expect(TEXT("Reset combat health and retain the save at the lower hall"), [](const FScene& Scene)
        {
            return Scene.Ward() && Scene.Ward()->GetPhase() == EABWardPhase::Dormant &&
                Scene.Ward()->GetPlayerHealth() == AABCatacombsWard::MaxHealth && !Scene.Player.IsMoveInputIgnored() &&
                Scene.HasRoll() && Scene.Player.GetCatacombsProgress() == EABCatacombsProgress::Investigating;
        });
        Use(TEXT("Wake the Sentinel again"), EInteraction::Seal, NAME_None, West);
        EnterPulseRange();
        WaitForPhase(EABWardPhase::Windup, TEXT("Wait for the retry telegraph"));
        Key(TEXT("Strike while the ward is shielded"), EKeys::F);
        Expect(TEXT("The shield blocks an early strike"), [](const FScene& Scene)
        {
            return Scene.Ward()->GetWardHealth() == AABCatacombsWard::MaxHealth;
        });
        Add(TEXT("Dodge the pulse with right shoulder"), [this](const FScene& Scene)
        {
            if (Scene.Ward()->GetPhase() != EABWardPhase::Windup || Scene.Ward()->GetWindupRemaining() > 0.16)
            {
                return EStepResult::Waiting;
            }
            Press(Scene.Player, EKeys::Gamepad_RightShoulder);
            return EStepResult::Done;
        });
        WaitForPhase(EABWardPhase::Recovery, TEXT("Wait for the pulse to resolve"));
        Expect(TEXT("The in-range pulse was dodged with full player health"), [](const FScene& Scene)
        {
            return Scene.Ward()->GetLastImpact() == EABWardImpact::Dodged &&
                Scene.Ward()->GetPlayerHealth() == AABCatacombsWard::MaxHealth;
        });
        Strike(EKeys::F, 2);
        Strike(EKeys::Gamepad_FaceButton_Right, 1);
        Strike(EKeys::F, 0);
        Expect(TEXT("Save victory and unlock the Ward Stair"), [](const FScene& Scene)
        {
            return Scene.Player.GetCatacombsProgress() == EABCatacombsProgress::WardDispelled &&
                Scene.Ward()->GetPhase() == EABWardPhase::Victory;
        });
        Travel(WardStair, Crownfall, TEXT("Crownfall.FromCatacombs"), West);
        Travel(TEXT("crownfall.to-highcrest"), TEXT("L_Highcrest"), TEXT("Highcrest.FromCrownfall"));
        Travel(TEXT("highcrest.to-castle"), TEXT("L_HighcrestCastle"), TEXT("HighcrestCastle.FromHighcrest"), West);
        Travel(TEXT("highcrest-castle.to-keep"), Keep, TEXT("HighcrestKeep.FromCastle"));
        Use(TEXT("Report to the Royal Archive"), EInteraction::Archive, NAME_None, West);
        Expect(TEXT("Complete The Silent Watch in the journal"), [](const FScene& Scene)
        {
            return Scene.Player.GetCatacombsProgress() == EABCatacombsProgress::Complete && Scene.HasRoll() &&
                Scene.Player.IsJournalOpen() && Scene.Player.GetJournalSelection() == QuestPage;
        });
        Capture(TEXT("SilentWatchComplete.png"));
    }

    bool Tick()
    {
        const double Now = FPlatformTime::Seconds();
        if (StepStarted == 0.0)
        {
            StepStarted = Now;
        }
        if (Now < HoldUntil)
        {
            return true;
        }
        if (HeldKey.IsValid())
        {
            if (AABPlayerController* Player = KeyPlayer.Get(); Player && Player->GetWorld() == World.Get())
            {
                SendKey(*Player, HeldKey, false);
            }
            HeldKey = FKey();
        }
        if (StepIndex == Steps.Num())
        {
            UE_LOG(LogTemp, Display, TEXT("AB_CATACOMBS_QUEST_OK mode=%s runtime=%s arrivals=%d RecastWalkCm=%.1f"),
                *Mode, bPIE ? TEXT("PIE") : TEXT("Game"),
                Arrivals, TotalWalkCm);
            FinishRun(bPIE, Mode, true);
            return false;
        }
        FStep& Step = Steps[StepIndex];
        AABPlayerController* Player = World.IsValid() ? Cast<AABPlayerController>(World->GetFirstPlayerController()) : nullptr;
        AABExplorer* Pawn = Player ? Cast<AABExplorer>(Player->GetPawn()) : nullptr;
        if (Pawn && Player->PlayerInput)
        {
            const EStepResult Result = Step.Run({*World.Get(), *Player, *Pawn});
            if (Result == EStepResult::Done)
            {
                UE_LOG(LogTemp, Display, TEXT("AB_CATACOMBS_QUEST_STEP %s"), *Step.Label);
                ++StepIndex;
                StepStarted = Now;
                bWalking = false;
                return true;
            }
        }
        if (!Error.IsEmpty() || Now - StepStarted > 65.0)
        {
            UE_LOG(LogTemp, Error, TEXT("AB_CATACOMBS_QUEST_FAILED %s | %s | pawn=%s"),
                *Step.Label, Error.IsEmpty() ? TEXT("Timed out") : *Error,
                Pawn ? *Pawn->GetActorLocation().ToCompactString() : TEXT("missing"));
            FinishRun(bPIE, Mode, false);
            return false;
        }
        return true;
    }
};

TWeakPtr<FQuestRun> ActiveRun;
}
}
#endif

void ABCatacombsPlaytest::Start(UWorld& World)
{
#if !UE_BUILD_SHIPPING
    FString Mode;
    if (!FParse::Value(FCommandLine::Get(), TEXT("ABCatacombsTest="), Mode))
    {
        return;
    }
    if (const TSharedPtr<FQuestRun> Existing = ActiveRun.Pin())
    {
        if (Existing->Instance.Get() == World.GetGameInstance())
        {
            Existing->World = &World;
        }
        return;
    }
    const FString Level = UGameplayStatics::GetCurrentLevelName(&World);
    if ((Mode == TEXT("Run") && Level != Keep) || (Mode == TEXT("Reload") && Level != Catacombs) ||
        (Mode != TEXT("Run") && Mode != TEXT("Reload")))
    {
        UE_LOG(LogTemp, Error, TEXT("AB_CATACOMBS_QUEST_FAILED use Run in Highcrest Keep or Reload in the Catacombs"));
        FinishRun(World.WorldType == EWorldType::PIE, Mode, false);
        return;
    }
    const TSharedRef<FQuestRun> Test = MakeShared<FQuestRun>();
    ActiveRun = Test;
    Test->World = &World;
    Test->Instance = World.GetGameInstance();
    Test->Mode = Mode;
    Test->bPIE = World.WorldType == EWorldType::PIE;
    Test->bCapture = FParse::Param(FCommandLine::Get(), TEXT("ABCatacombsCapture"));
    Test->BuildSteps();
    FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
        [Test](float) { return Test->Tick(); }));
#endif
}
