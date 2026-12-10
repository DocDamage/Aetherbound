#include "ABChapterPlaytest.h"

#if !UE_BUILD_SHIPPING
#include "ABCatacombsWard.h"
#include "../Core/ABPlayerController.h"
#include "../Movement/ABExplorer.h"
#include "../Party/ABOpeningGathering.h"
#include "../Party/ABPartyBattleComponent.h"
#include "../Party/ABPartyBattleEncounter.h"
#include "../Party/ABPartyGear.h"
#include "../Party/ABPartyShop.h"
#include "../World/ABDiscoveryMarker.h"
#include "../World/ABTravelExit.h"
#include "Blueprint/AIBlueprintHelperLibrary.h"
#include "Containers/Ticker.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/PlatformFileManager.h"
#include "GenericPlatform/GenericPlatformInputDeviceMapper.h"
#include "HAL/PlatformMisc.h"
#include "ImageUtils.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NavigationData.h"
#include "NavigationSystem.h"
#include "UnrealClient.h"

namespace ABChapterPlaytest
{
namespace
{
const FName RollId(TEXT("eldervale.keep.archive"));
const FName QuestPage(TEXT("eldervale.silent-watch"));
const FName WardStair(TEXT("catacombs.ward-stair"));
const TCHAR* Keep = TEXT("L_HighcrestKeep");
const TCHAR* Catacombs = TEXT("L_ForgottenCatacombs");
const TCHAR* Crownfall = TEXT("L_Crownfall");

FString EvidenceFolder(bool bTidebreak)
{
    return FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() /
        (bTidebreak ? TEXT("TidebreakTests") : TEXT("CatacombsTests")));
}

void FinishRun(bool bPIE, bool bTidebreak, const FString& Mode, bool bSucceeded)
{
    if (!bPIE)
    {
        FPlatformMisc::RequestExitWithStatus(false, bSucceeded ? 0 : 1);
        return;
    }
    const FString Folder = EvidenceFolder(bTidebreak);
    FPlatformFileManager::Get().GetPlatformFile().CreateDirectoryTree(*Folder);
    FFileHelper::SaveStringToFile(bSucceeded ? TEXT("OK") : TEXT("FAILED"), *(Folder / (Mode + TEXT(".result"))));
}

enum class EStepResult { Waiting, Done, Failed };
enum class EInteraction { Archive, Roll, Seal, Exit, Dialogue, Waystation, Shop };

namespace Tidebreak
{
const TCHAR* Market = TEXT("L_Driftmarket");
const TCHAR* Marsh = TEXT("L_TideglassMarsh");
const TCHAR* Cove = TEXT("L_WreckwaterCove");
const TCHAR* Citadel = TEXT("L_BreakwaterCitadel");
const TCHAR* Landing = TEXT("L_WreckLanding");
const FName Briefing(TEXT("tidebreak.driftmarket.tidekeeper"));
const FName Beacon(TEXT("tidebreak.breakwater-citadel.signal"));
const FName Signals(TEXT("tidebreak.breakwater-citadel.matched-signals"));
const FName Boss(TEXT("tidebreak.breakwater-citadel.breakwater-warden"));
const FName Passage(TEXT("tidebreak.breakwater-citadel.passage"));
const FName Gate(TEXT("nerathis.wreck-landing.submerged-gate"));
const FName Outbound(TEXT("breakwater-citadel.to-nerathis"));
const FName Inbound(TEXT("wreck-landing.to-breakwater"));
}

struct FScene
{
    UWorld& World;
    AABPlayerController& Player;
    AABExplorer& Pawn;

    AABPartyBattleEncounter* Encounter(FName Id = AABCatacombsWard::EncounterId) const
    {
        for (AABPartyBattleEncounter* Encounter : TActorRange<AABPartyBattleEncounter>(&World))
        {
            if (Encounter->EncounterId == Id)
            {
                return Encounter;
            }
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
    bool bTidebreak = false;
    int32 GoldBeforeBoss = 0;
    int32 RecoveryHealth = 0;
    int32 GuardHealth[5] = {};
    int32 AmbushGold = 0;
    int32 AmbushReward = 0;
    FKey HeldKey;
    TWeakObjectPtr<AABPlayerController> KeyPlayer;

    struct FStep
    {
        FString Label;
        TFunction<EStepResult(const FScene&)> Run;
        double TimeoutSeconds;
    };
    TArray<FStep> Steps;

    EStepResult Fail(const FString& Reason)
    {
        Error = Reason;
        return EStepResult::Failed;
    }

    void Add(FString Label, TFunction<EStepResult(const FScene&)> Run, double TimeoutSeconds = 65.0)
    {
        Steps.Add({MoveTemp(Label), MoveTemp(Run), TimeoutSeconds});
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
        Add(Label, [this, Filename = MoveTemp(Filename), bWaitingForFrame = false](const FScene& Scene) mutable
        {
            const FString Folder = EvidenceFolder(bTidebreak);
            FPlatformFileManager::Get().GetPlatformFile().CreateDirectoryTree(*Folder);
            if (!bPIE)
            {
                FScreenshotRequest::RequestScreenshot(Folder / Filename, false, false, false, FIntRect(), true);
                HoldUntil = FPlatformTime::Seconds() + 0.35;
                return EStepResult::Done;
            }
            if (!bWaitingForFrame)
            {
                HoldUntil = FPlatformTime::Seconds() + 0.3;
                bWaitingForFrame = true;
                return EStepResult::Waiting;
            }
            UGameViewportClient* Client = Scene.World.GetGameViewport();
            if (!Client || !Client->Viewport)
            {
                return EStepResult::Waiting;
            }
            FViewport* Viewport = Client->Viewport;
            TArray<FColor> Pixels;
            if (!GetViewportScreenShot(Viewport, Pixels))
            {
                return EStepResult::Waiting;
            }
            for (FColor& Pixel : Pixels)
            {
                Pixel.A = 255;
            }
            const FIntPoint Size = Viewport->GetSizeXY();
            return FImageUtils::SaveImageByExtension(*(Folder / Filename), FImageView(Pixels.GetData(), Size.X, Size.Y))
                ? EStepResult::Done : Fail(TEXT("Could not write the gameplay screenshot"));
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
            if (bTidebreak && Interaction == EInteraction::Exit && Scene.Player.GetPartyBattle()->IsBattleOpen())
            {
                const auto& Battle = *Scene.Player.GetPartyBattle();
                if (Battle.GetPhase() == EABPartyBattlePhase::Result &&
                    Battle.GetLastOutcome() != EABPartyBattleOutcome::Victory)
                {
                    return Fail(TEXT("The party lost a coastal ambush while walking to the exit"));
                }
                if (Battle.GetPhase() != EABPartyBattlePhase::ExecutingAttack)
                {
                    Press(Scene.Player, EKeys::E);
                }
                bWalking = false;
                return EStepResult::Waiting;
            }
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
                    if (AABPartyBattleEncounter* Ward = Id.IsNone() ? Scene.Encounter() : Scene.Encounter(Id))
                    {
                        Target = Ward;
                        Nearby = Scene.Player.FindPartyEncounter();
                        Position = Ward->GetActorLocation();
                    }
                    break;
                case EInteraction::Dialogue:
                    for (AABOpeningGathering* Gathering : TActorRange<AABOpeningGathering>(&Scene.World))
                    {
                        if (Gathering->StoryDiscovery == Id)
                        {
                            Target = Gathering;
                            Nearby = Scene.Player.FindOpeningGathering();
                            Position = Target->GetActorLocation();
                            break;
                        }
                    }
                    break;
                case EInteraction::Waystation:
                    for (AABWaystation* Station : TActorRange<AABWaystation>(&Scene.World))
                    {
                        if (Station->StationId == Id)
                        {
                            Target = Station;
                            Nearby = Scene.Player.FindWaystation();
                            Position = Target->GetActorLocation();
                            break;
                        }
                    }
                    break;
                case EInteraction::Shop:
                    for (AABPartyShop* Shop : TActorRange<AABPartyShop>(&Scene.World))
                    {
                        Target = Shop;
                        Nearby = Scene.Player.FindPartyShop();
                        Position = Target->GetActorLocation();
                        break;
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
        }, bTidebreak && Interaction == EInteraction::Exit ? 240.0 : 65.0);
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

    void BattleToResult(EABPartyBattleOutcome Expected, const FKey& Confirm)
    {
        Add(Expected == EABPartyBattleOutcome::Defeat
            ? TEXT("Guard through the party battle to test defeat")
            : TEXT("Use the party's strikes to win the encounter"),
            [this, Expected, Confirm](const FScene& Scene)
        {
            const UABPartyBattleComponent* Battle = Scene.Player.GetPartyBattle();
            if (!Battle || !Battle->IsBattleOpen())
            {
                return Fail(TEXT("The party battle closed before reaching its result"));
            }
            if (Battle->GetPhase() == EABPartyBattlePhase::Result)
            {
                return Battle->GetLastOutcome() == Expected ? EStepResult::Done : Fail(TEXT("Wrong battle result"));
            }
            if (Battle->GetPhase() == EABPartyBattlePhase::ExecutingAttack)
            {
                return EStepResult::Waiting;
            }
            const bool bSelectGuard = Expected == EABPartyBattleOutcome::Defeat &&
                Battle->GetPhase() == EABPartyBattlePhase::PartyTurn &&
                Battle->GetSelectedCommand() != EABPartyBattleCommand::Guard;
            Press(Scene.Player, bSelectGuard ? EKeys::Gamepad_DPad_Down : Confirm);
            return EStepResult::Waiting;
        }, 240.0);
    }

    void Talk(FName Id)
    {
        Use(TEXT("Start scene ") + Id.ToString(), EInteraction::Dialogue, Id, EKeys::E);
        Expect(TEXT("Stage every warrior for the conversation"), [](const FScene& Scene)
        {
            const AABOpeningGathering* Gathering = Scene.Player.GetActiveOpeningGathering();
            return Gathering && Gathering->GetVisibleCastCount() == 5;
        });
        Add(TEXT("Finish and save ") + Id.ToString(), [this, Id](const FScene& Scene)
        {
            if (Scene.Player.HasDiscovered(Id) && !Scene.Player.GetActiveOpeningGathering())
            {
                return EStepResult::Done;
            }
            Press(Scene.Player, EKeys::E);
            return EStepResult::Waiting;
        });
    }

    void CoastalAmbush(FName Group, FVector Target, const TCHAR* Screenshot = nullptr)
    {
        Add(TEXT("Walk into ") + Group.ToString(), [this, Group, Target](const FScene& Scene)
        {
            UABPartyBattleComponent& Battle = *Scene.Player.GetPartyBattle();
            if (!Battle.IsBattleOpen())
            {
                return Walk(Scene, Target, false);
            }
            const AABPartyBattleEncounter* Encounter = Cast<AABPartyBattleEncounter>(Scene.Player.GetViewTarget());
            if (!Encounter || !Encounter->bRandomEncounter || Encounter->RandomGroup != Group ||
                Battle.GetVisiblePartyCount() != 5 || !Scene.Pawn.IsHidden())
            {
                return Fail(TEXT("The encounter used the wrong route or failed to stage the five warriors"));
            }
            AmbushGold = Scene.Player.GetPartyGold();
            AmbushReward = Encounter->GoldReward;
            UE_LOG(LogTemp, Display, TEXT("AB_TIDEBREAK_AMBUSH %s"), *Encounter->EncounterId.ToString());
            return EStepResult::Done;
        });
        if (Screenshot)
        {
            Capture(Screenshot);
        }
        BattleToResult(EABPartyBattleOutcome::Victory, EKeys::E);
        Key(TEXT("Return to the field after victory"), EKeys::E);
        Expect(TEXT("Pay the ambush reward and restore field control"), [this](const FScene& Scene)
        {
            return !Scene.Player.GetPartyBattle()->IsBattleOpen() && !Scene.Pawn.IsHidden() &&
                Scene.Player.GetViewTarget() == &Scene.Pawn && Scene.Player.GetPartyGold() == AmbushGold + AmbushReward;
        });
    }

    void WardenToResult()
    {
        Add(TEXT("Guard against the surge and strike during recovery"), [this](const FScene& Scene)
        {
            const UABPartyBattleComponent& Battle = *Scene.Player.GetPartyBattle();
            const auto Phase = Battle.GetPhase();
            if (Phase == EABPartyBattlePhase::Result)
            {
                return Battle.GetLastOutcome() == EABPartyBattleOutcome::Victory && RecoveryHealth < 0
                    ? EStepResult::Done : Fail(TEXT("The Warden did not fall after its recovery was used"));
            }
            if (Phase == EABPartyBattlePhase::Closed)
            {
                return Fail(TEXT("Warden fight unexpectedly closed"));
            }
            if (Phase == EABPartyBattlePhase::ExecutingAttack)
            {
                return EStepResult::Waiting;
            }
            if (Battle.GetRound() == 2 && Phase == EABPartyBattlePhase::EnemyTurn)
            {
                for (int32 Index = 0; Index < 5; ++Index)
                {
                    GuardHealth[Index] = Battle.GetMemberHealth(Index);
                }
            }
            if (Battle.GetRound() == 3 && RecoveryHealth == 0)
            {
                for (int32 Index = 0; Index < 4; ++Index)
                {
                    const int32 Loss = GuardHealth[Index] - Battle.GetMemberHealth(Index);
                    if (Loss <= 0 || Loss > 10)
                    {
                        return Fail(TEXT("The guarded surge did not reduce damage to the party"));
                    }
                }
                RecoveryHealth = Battle.GetEnemyHealth();
            }
            else if (Battle.GetRound() == 3 && RecoveryHealth > 0 && Battle.GetActingMember() == 1)
            {
                const int32 Power = 8 + Scene.Player.GetBattleGear(TEXT("DragonMaster")).Power;
                if (RecoveryHealth - Battle.GetEnemyHealth() != Power + Power / 2)
                {
                    return Fail(TEXT("The first recovery strike did not deal the promised bonus damage"));
                }
                RecoveryHealth = -1;
            }
            const bool bChooseGuard = Battle.GetRound() % 3 == 2 && Phase == EABPartyBattlePhase::PartyTurn &&
                Battle.GetSelectedCommand() != EABPartyBattleCommand::Guard;
            Press(Scene.Player, bChooseGuard ? EKeys::Down : EKeys::E);
            return EStepResult::Waiting;
        }, 240.0);
    }

    void BuildTidebreakSteps()
    {
        using namespace Tidebreak;
        if (Mode == TEXT("Reload"))
        {
            Arrive(Landing, TEXT("Waystation.nerathis"));
            Expect(TEXT("Restore the chapter journal, the Warden clear and the survey checkpoint"), [](const FScene& Scene)
            {
                return Scene.Player.HasDiscovered(Briefing) && Scene.Player.HasDiscovered(Beacon) &&
                    Scene.Player.HasDiscovered(Signals) && Scene.Player.HasDiscovered(Passage) &&
                    Scene.Player.HasDiscovered(Gate) && Scene.Player.HasClearedPartyEncounter(Boss) &&
                    Scene.Player.GetCheckpointArrival() == TEXT("Waystation.nerathis");
            });
            Travel(Inbound, Citadel, TEXT("BreakwaterCitadel.FromNerathis"));
            Expect(TEXT("Keep the Warden defeated after reloading and traveling"), [](const FScene& Scene)
            {
                const AABPartyBattleEncounter* Warden = Scene.Encounter(Boss);
                return Warden && Warden->IsCleared() && Warden->EnemyVisual && Warden->EnemyVisual->IsHidden();
            });
            Travel(Outbound, Landing, TEXT("WreckLanding.FromBreakwater"));
            return;
        }

        Arrive(Market, TEXT("DefaultArrival"));
        Talk(Briefing);
        Use(TEXT("Rest at Driftmarket until dawn"), EInteraction::Waystation, TEXT("driftmarket"), EKeys::R);
        Expect(TEXT("Save the Driftmarket checkpoint"), [](const FScene& Scene)
        {
            return Scene.Player.GetCheckpointArrival() == TEXT("Waystation.driftmarket") &&
                Scene.Player.GetWaystationNotice().ToString().Contains(TEXT("Rested until dawn"));
        });
        Use(TEXT("Open the Driftmarket outfitter"), EInteraction::Shop, NAME_None, EKeys::E);
        Expect(TEXT("Offer weapon and armor stock"), [](const FScene& Scene)
        {
            return Scene.Player.IsEquipmentOpen() && Scene.Player.IsShopping() && !Scene.Player.GetGearMenuItems().IsEmpty();
        });
        Key(TEXT("Close outfitter"), EKeys::Escape);
        Travel(TEXT("driftmarket.to-tideglass-marsh"), Marsh, TEXT("TideglassMarsh.FromDriftmarket"));
        CoastalAmbush(TEXT("tidebreak.marsh"), FVector(-570, 671, 94), TEXT("TideglassBattle.png"));
        const auto* MarshRetry = TEXT("Walk through the marsh again to trigger a repeatable encounter");
        Add(MarshRetry, [this, bHeadEast = false](const FScene& Scene) mutable
        {
            if (!Scene.Player.GetPartyBattle()->IsBattleOpen())
            {
                const FVector Target = bHeadEast ? FVector(-565, 666, 94) : FVector(-2160, 651, 94);
                if (FVector::Dist2D(Scene.Pawn.GetActorLocation(), Target) < 95)
                {
                    bHeadEast = !bHeadEast;
                    bWalking = false;
                    return EStepResult::Waiting;
                }
                return Walk(Scene, Target, false);
            }
            const AABPartyBattleEncounter* Encounter = Cast<AABPartyBattleEncounter>(Scene.Player.GetViewTarget());
            if (!Encounter || Encounter->RandomGroup != TEXT("tidebreak.marsh"))
            {
                return Fail(TEXT("The marsh's repeatable encounter did not stage"));
            }
            UE_LOG(LogTemp, Display, TEXT("AB_TIDEBREAK_AMBUSH_REPEAT %s"), *Encounter->EncounterId.ToString());
            return EStepResult::Done;
        });
        BattleToResult(EABPartyBattleOutcome::Victory, EKeys::E);
        Key(TEXT("Close repeat ambush"), EKeys::E);
        Travel(TEXT("tideglass-marsh.to-wreckwater-cove"), Cove, TEXT("WreckwaterCove.FromTideglassMarsh"));
        CoastalAmbush(TEXT("tidebreak.cove"), FVector(-560, -847, 94), TEXT("WreckwaterBattle.png"));
        Travel(TEXT("wreckwater-cove.to-breakwater-citadel"), Citadel, TEXT("BreakwaterCitadel.FromWreckwaterCove"));
        Use(TEXT("Read the Beacon Observatory log"), EInteraction::Roll, Beacon, EKeys::E);
        Expect(TEXT("Read the saved beacon entry in the journal"), [](const FScene& Scene)
        {
            return Scene.Player.HasDiscovered(Beacon) && Scene.Player.IsJournalOpen() &&
                Scene.Player.GetJournalSelection() == Beacon;
        });
        Key(TEXT("Close the beacon journal entry"), EKeys::J);
        Talk(Signals);
        Use(TEXT("Try boarding while the Warden holds the harbor"), EInteraction::Exit, Outbound, EKeys::E);
        Expect(TEXT("Hold the ferry before victory"), [](const FScene& Scene)
        {
            const AABTravelExit* Exit = Scene.Player.FindTravelExit();
            return Exit && Exit->ExitId == Outbound && !Scene.Player.CanUseTravelExit(*Exit);
        });
        Use(TEXT("Challenge the Breakwater Warden"), EInteraction::Seal, Boss, EKeys::E);
        Expect(TEXT("Stage all five and record the wallet before defeat"), [this](const FScene& Scene)
        {
            GoldBeforeBoss = Scene.Player.GetPartyGold();
            return Scene.Player.GetPartyBattle()->GetVisiblePartyCount() == 5 &&
                Scene.Player.GetViewTarget() == Scene.Encounter(Boss);
        });
        Capture(TEXT("BreakwaterWarden.png"));
        BattleToResult(EABPartyBattleOutcome::Defeat, EKeys::E);
        Key(TEXT("Regroup at the bastion approach"), EKeys::E);
        Expect(TEXT("Restore field input and leave the Warden available for retry"), [this](const FScene& Scene)
        {
            return Scene.Player.GetViewTarget() == &Scene.Pawn && !Scene.Pawn.IsHidden() &&
                !Scene.Player.IsMoveInputIgnored() && !Scene.Player.HasClearedPartyEncounter(Boss) &&
                Scene.Player.GetPartyGold() == GoldBeforeBoss;
        });
        Use(TEXT("Retry the Breakwater Warden"), EInteraction::Seal, Boss, EKeys::E);
        WardenToResult();
        Key(TEXT("Collect the Warden's victory reward"), EKeys::E);
        Expect(TEXT("Pay exactly 90 gold and persist the Warden clear"), [this](const FScene& Scene)
        {
            return Scene.Player.HasClearedPartyEncounter(Boss) && Scene.Player.GetPartyGold() == GoldBeforeBoss + 90 &&
                Scene.Encounter(Boss)->IsCleared() && !Scene.Player.IsMoveInputIgnored();
        });
        Use(TEXT("Claim passage from the pilot"), EInteraction::Roll, Passage, EKeys::E);
        Key(TEXT("Close the passage journal entry"), EKeys::J);
        Travel(Outbound, Landing, TEXT("WreckLanding.FromBreakwater"), EKeys::Gamepad_FaceButton_Left);
        Expect(TEXT("Enable the journal at the Nerathis landing"), [](const FScene& Scene)
        {
            return Scene.Player.IsJournalAvailable() && Scene.Player.HasDiscovered(Passage);
        });
        Capture(TEXT("NerathisFerryLanding.png"));
        Use(TEXT("Walk to the submerged ruins and read their gate"), EInteraction::Roll, Gate, EKeys::E);
        Expect(TEXT("Record the ruins in the journal"), [](const FScene& Scene)
        {
            return Scene.Player.HasDiscovered(Gate) && Scene.Player.IsJournalOpen() && Scene.Player.GetJournalSelection() == Gate;
        });
        Key(TEXT("Close the ruins journal entry"), EKeys::J);
        Capture(TEXT("NerathisSubmergedGate.png"));
        Use(TEXT("Check in at the Nerathis survey camp"), EInteraction::Waystation, TEXT("nerathis"), EKeys::E);
        Expect(TEXT("Record the Nerathis checkpoint"), [](const FScene& Scene)
        {
            return Scene.Player.GetCheckpointArrival() == TEXT("Waystation.nerathis");
        });
        Travel(Inbound, Citadel, TEXT("BreakwaterCitadel.FromNerathis"));
        Expect(TEXT("Preserve discoveries and boss victory on the return crossing"), [](const FScene& Scene)
        {
            return Scene.Player.HasDiscovered(Gate) && Scene.Player.HasDiscovered(Passage) &&
                Scene.Player.HasClearedPartyEncounter(Boss);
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
                    Scene.HasRoll() && Scene.Encounter() && Scene.Encounter()->IsCleared() &&
                    Scene.Encounter()->EnemyVisual && Scene.Encounter()->EnemyVisual->IsHidden();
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
        Expect(TEXT("Open a separate battle for all five warriors"), [](const FScene& Scene)
        {
            const UABPartyBattleComponent* Battle = Scene.Player.GetPartyBattle();
            return Battle && Battle->IsBattleOpen() && Battle->GetRound() == 1 && Battle->GetActingMember() == 0 &&
                Battle->GetMemberHealth(4) > 0 && Battle->GetEnemyHealth() == 116 &&
                Scene.Player.GetViewTarget() == Scene.Encounter() && Scene.Player.IsMoveInputIgnored();
        });
        BattleToResult(EABPartyBattleOutcome::Defeat, West);
        Expect(TEXT("Keep the archive discovery and active quest after defeat"), [](const FScene& Scene)
        {
            const UABPartyBattleComponent* Battle = Scene.Player.GetPartyBattle();
            return Battle->GetEnemyHealth() == 116 && Scene.HasRoll() && Scene.Player.IsMoveInputIgnored() &&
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
            return Scene.Encounter() && !Scene.Encounter()->IsCleared() &&
                !Scene.Player.GetPartyBattle()->IsBattleOpen() && !Scene.Player.IsMoveInputIgnored() &&
                Scene.HasRoll() && Scene.Player.GetCatacombsProgress() == EABCatacombsProgress::Investigating;
        });
        Use(TEXT("Wake the Sentinel again"), EInteraction::Seal, NAME_None, West);
        Expect(TEXT("Retry starts with the same five healthy warriors"), [](const FScene& Scene)
        {
            const UABPartyBattleComponent* Battle = Scene.Player.GetPartyBattle();
            return Battle->GetPhase() == EABPartyBattlePhase::PartyTurn && Battle->GetActingMember() == 0 &&
                Battle->GetMemberHealth(0) == 28 && Battle->GetMemberHealth(4) == 24 && Battle->GetEnemyHealth() == 116;
        });
        Capture(TEXT("HollowSentinelPartyBattle.png"));
        BattleToResult(EABPartyBattleOutcome::Victory, EKeys::Enter);
        Key(TEXT("Return to the catacombs after victory"), West);
        Expect(TEXT("Save victory and unlock the Ward Stair"), [](const FScene& Scene)
        {
            return Scene.Player.GetCatacombsProgress() == EABCatacombsProgress::WardDispelled &&
                Scene.Encounter()->IsCleared() && Scene.Encounter()->EnemyVisual && Scene.Encounter()->EnemyVisual->IsHidden() &&
                Scene.Player.GetViewTarget() == &Scene.Pawn && !Scene.Player.IsMoveInputIgnored();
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
            return true;
        }
        if (StepIndex == Steps.Num())
        {
            UE_LOG(LogTemp, Display, TEXT("%s_OK mode=%s runtime=%s arrivals=%d RecastWalkCm=%.1f"),
                bTidebreak ? TEXT("AB_TIDEBREAK_CHAPTER") : TEXT("AB_CATACOMBS_QUEST"),
                *Mode, bPIE ? TEXT("PIE") : TEXT("Game"), Arrivals, TotalWalkCm);
            FinishRun(bPIE, bTidebreak, Mode, true);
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
                UE_LOG(LogTemp, Display, TEXT("%s_STEP %s"),
                    bTidebreak ? TEXT("AB_TIDEBREAK_CHAPTER") : TEXT("AB_CATACOMBS_QUEST"), *Step.Label);
                ++StepIndex;
                StepStarted = Now;
                bWalking = false;
                return true;
            }
        }
        if (!Error.IsEmpty() || Now - StepStarted > Step.TimeoutSeconds)
        {
            UE_LOG(LogTemp, Error, TEXT("%s_FAILED %s | %s | pawn=%s"),
                bTidebreak ? TEXT("AB_TIDEBREAK_CHAPTER") : TEXT("AB_CATACOMBS_QUEST"),
                *Step.Label, Error.IsEmpty() ? TEXT("Timed out") : *Error,
                Pawn ? *Pawn->GetActorLocation().ToCompactString() : TEXT("missing"));
            FinishRun(bPIE, bTidebreak, Mode, false);
            return false;
        }
        return true;
    }
};

TWeakPtr<FQuestRun> ActiveRun;
}
}
#endif

void ABChapterPlaytest::Start(UWorld& World)
{
#if !UE_BUILD_SHIPPING
    FString Mode;
    const bool bTidebreak = FParse::Value(FCommandLine::Get(), TEXT("ABTidebreakTest="), Mode);
    if (!bTidebreak && !FParse::Value(FCommandLine::Get(), TEXT("ABCatacombsTest="), Mode))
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
    const TCHAR* RunMap = bTidebreak ? Tidebreak::Market : Keep;
    const TCHAR* ReloadMap = bTidebreak ? TEXT("L_Elderboom") : Catacombs;
    if ((Mode == TEXT("Run") && Level != RunMap) || (Mode == TEXT("Reload") && Level != ReloadMap) ||
        (Mode != TEXT("Run") && Mode != TEXT("Reload")))
    {
        UE_LOG(LogTemp, Error, TEXT("%s_FAILED use Run in %s or Reload in %s"),
            bTidebreak ? TEXT("AB_TIDEBREAK_CHAPTER") : TEXT("AB_CATACOMBS_QUEST"), RunMap, ReloadMap);
        FinishRun(World.WorldType == EWorldType::PIE, bTidebreak, Mode, false);
        return;
    }
    const TSharedRef<FQuestRun> Test = MakeShared<FQuestRun>();
    ActiveRun = Test;
    Test->World = &World;
    Test->Instance = World.GetGameInstance();
    Test->Mode = Mode;
    Test->bPIE = World.WorldType == EWorldType::PIE;
    Test->bTidebreak = bTidebreak;
    Test->bCapture = FParse::Param(FCommandLine::Get(), bTidebreak ? TEXT("ABTidebreakCapture") : TEXT("ABCatacombsCapture"));
    if (bTidebreak)
    {
        Test->BuildTidebreakSteps();
    }
    else
    {
        Test->BuildSteps();
    }
    FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
        [Test](float) { return Test->Tick(); }));
#endif
}
