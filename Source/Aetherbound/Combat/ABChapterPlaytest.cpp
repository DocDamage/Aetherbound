#include "ABChapterPlaytest.h"

#if !UE_BUILD_SHIPPING
#include "ABCatacombsWard.h"
#include "../Core/ABPlayerController.h"
#include "../Core/ABCampaignMenu.h"
#include "Engine/LocalPlayer.h"
#include "JRPGUIMenuRouter.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameModeBase.h"
#include "../Movement/ABExplorer.h"
#include "../Party/ABFieldAppearance.h"
#include "../Party/ABOpeningGathering.h"
#include "../Party/ABPartyBattleComponent.h"
#include "../Party/ABPartyBattleEncounter.h"
#include "../Party/ABPartyGear.h"
#include "../Core/ABShopStock.h"
#include "../Party/ABBattleRewards.h"
#include "../Party/ABPartyShop.h"
#include "../World/ABDiscoveryMarker.h"
#include "../World/ABDiscoveryPresentation.h"
#include "../World/ABTravelExit.h"
#include "Blueprint/AIBlueprintHelperLibrary.h"
#include "Camera/CameraActor.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Containers/Ticker.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerStart.h"
#include "GameFramework/WorldSettings.h"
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

enum class EChapter { Catacombs, Tidebreak, Nerathis, Finale, Opening, Guardian, Fall, Title, Equipment, Dialogue };

struct FChapterSpec
{
    EChapter Chapter;
    const TCHAR* Flag;
    const TCHAR* CaptureFlag;
    const TCHAR* LogPrefix;
    const TCHAR* Evidence;
    const TCHAR* RunMap;
    const TCHAR* ReloadMap;
};

const FChapterSpec Chapters[] = {
    {EChapter::Dialogue, TEXT("ABDialogueTest="), TEXT("ABDialogueCapture"), TEXT("AB_DIALOGUE"),
        TEXT("DialogueTests"), TEXT("L_CoastalHometown"), TEXT("L_CoastalHometown")},
    {EChapter::Equipment, TEXT("ABEquipmentTest="), TEXT("ABEquipmentCapture"), TEXT("AB_EQUIPMENT"),
        TEXT("EquipmentTests"), TEXT("L_Whisperwood"), TEXT("L_Whisperwood")},
    {EChapter::Title, TEXT("ABTitleTest="), TEXT("ABTitleCapture"), TEXT("AB_TITLE"),
        TEXT("TitleTests"), TEXT("L_CoastalHometown"), TEXT("L_CoastalHometown")},
    {EChapter::Catacombs, TEXT("ABCatacombsTest="), TEXT("ABCatacombsCapture"), TEXT("AB_CATACOMBS_QUEST"),
        TEXT("CatacombsTests"), Keep, Catacombs},
    {EChapter::Tidebreak, TEXT("ABTidebreakTest="), TEXT("ABTidebreakCapture"), TEXT("AB_TIDEBREAK_CHAPTER"),
        TEXT("TidebreakTests"), TEXT("L_Driftmarket"), TEXT("L_Elderboom")},
    {EChapter::Nerathis, TEXT("ABNerathisTest="), TEXT("ABNerathisCapture"), TEXT("AB_NERATHIS_RUINS"),
        TEXT("NerathisTests"), TEXT("L_WreckLanding"), TEXT("L_Elderboom")},
    {EChapter::Finale, TEXT("ABFinaleTest="), TEXT("ABFinaleCapture"), TEXT("AB_CAMPAIGN_FINALE"),
        TEXT("FinaleTests"), TEXT("L_LanternSanctum"), TEXT("L_EclipseCrucible")},
    {EChapter::Opening, TEXT("ABOpeningTest="), TEXT("ABOpeningCapture"), TEXT("AB_OPENING"),
        TEXT("OpeningTests"), TEXT("L_CoastalHometown"), TEXT("L_CoastalHometown")},
    {EChapter::Guardian, TEXT("ABGuardianTest="), TEXT("ABGuardianCapture"), TEXT("AB_ELASMOTHERIUM"),
        TEXT("GuardianTests"), TEXT("L_SunspireCrossing"), TEXT("L_SunspireCrossing")},
    {EChapter::Fall, TEXT("ABFallTest="), TEXT("ABFallCapture"), TEXT("AB_FALL_TEST"),
        TEXT("FallTests"), TEXT(""), TEXT("")},
};

FString EvidenceFolder(const FChapterSpec& Spec)
{
    return FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / Spec.Evidence);
}

void FinishRun(bool bPIE, const FChapterSpec& Spec, const FString& Mode, bool bSucceeded)
{
    if (!bPIE)
    {
        FPlatformMisc::RequestExitWithStatus(false, bSucceeded ? 0 : 1);
        return;
    }
    const FString Folder = EvidenceFolder(Spec);
    FPlatformFileManager::Get().GetPlatformFile().CreateDirectoryTree(*Folder);
    FFileHelper::SaveStringToFile(bSucceeded ? TEXT("OK") : TEXT("FAILED"), *(Folder / (Mode + TEXT(".result"))));
}

enum class EStepResult { Waiting, Done, Failed };
enum class EInteraction { Archive, Roll, Seal, Exit, Dialogue, Waystation, Shop };

namespace Tidebreak
{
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

namespace Nerathis
{
const TCHAR* Vestibule = TEXT("L_DrownedVestibule");
const TCHAR* Sanctum = TEXT("L_LanternSanctum");
const FName Sluice(TEXT("nerathis.wreck-landing.gate-sluice"));
const FName Register(TEXT("nerathis.vestibule.sluice-register"));
const FName Custodian(TEXT("nerathis.sanctum.abyssal-custodian"));
const FName Lens(TEXT("nerathis.sanctum.signal-lens"));
const FName Inbound(TEXT("wreck-landing.to-vestibule"));
const FName Inward(TEXT("vestibule.to-sanctum"));
const FName Outward(TEXT("sanctum.to-vestibule"));
const FName Outbound(TEXT("vestibule.to-wreck-landing"));
}

namespace Finale
{
const TCHAR* Snowline = TEXT("L_SnowlinePass");
const TCHAR* Ridgehold = TEXT("L_Ridgehold");
const TCHAR* Glacier = TEXT("L_GlacierVault");
const TCHAR* Cloudhaven = TEXT("L_Cloudhaven");
const TCHAR* Works = TEXT("L_ResonanceWorks");
const TCHAR* Bells = TEXT("L_BellRoad");
const TCHAR* Crucible = TEXT("L_EclipseCrucible");
const FName Keeper(TEXT("frostheim.ridgehold.keeper"));
const FName Dragon(TEXT("frostheim.glacier-vault.frostbound-dragon"));
const FName FirstOath(TEXT("frostheim.glacier-vault.first-oath"));
const FName Warden(TEXT("skyreach.cloudhaven.storm-warden"));
const FName WindwardOath(TEXT("skyreach.windward-oath"));
const FName Switchboard(TEXT("solkaris.resonance-works.switchboard"));
const FName Engine(TEXT("solkaris.resonance-works.resonance-engine"));
const FName Ledger(TEXT("solkaris.resonance-ledger"));
const FName Bellkeeper(TEXT("kenzora.bell-road.bellkeeper"));
const FName Oathkeeper(TEXT("kenzora.bell-road.oathkeeper"));
const FName Vows(TEXT("kenzora.five-vows"));
const FName Heart(TEXT("ashlands.eclipse-crucible.calamity-heart"));
const FName Relay(TEXT("ashlands.eclipse-crucible.heart-stilled"));
const FName Ending(TEXT("ashlands.calamity-resolved"));
const FName Mail(TEXT("ashlands.oathkeeper-mail"));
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
    const FChapterSpec* Spec = &Chapters[0];
    int32 GoldBeforeBoss = 0;
    int32 ExperienceBeforeBoss = 0;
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

    static void SendMenuKey(const FKey& Key)
    {
        const FKeyEvent Event(Key, FModifierKeysState(), 0, false, 0, 0);
        FSlateApplication::Get().ProcessKeyDownEvent(Event);
        FSlateApplication::Get().ProcessKeyUpEvent(Event);
    }

    void Capture(FString Filename)
    {
        if (!bCapture)
        {
            return;
        }
        const FString Label = TEXT("Capture ") + Filename;
        Add(Label, [this, Filename = MoveTemp(Filename), bWaitingForFrame = false, CaptureFrame = uint64(0)](const FScene& Scene) mutable
        {
            const FString Folder = EvidenceFolder(*Spec);
            FPlatformFileManager::Get().GetPlatformFile().CreateDirectoryTree(*Folder);
            if (Filename.StartsWith(TEXT("Campaign")))
            {
                if (!bWaitingForFrame)
                {
                    bWaitingForFrame = true;
                    CaptureFrame = GFrameCounter + 2;
                }
                if (GFrameCounter < CaptureFrame)
                {
                    return EStepResult::Waiting;
                }
                UJRPGUIScreen* Screen = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>()->GetTop();
                TArray<FColor> Pixels;
                FIntVector Size = FIntVector::ZeroValue;
                if (!Screen || !FSlateApplication::Get().TakeScreenshot(Screen->TakeWidget(), Pixels, Size))
                {
                    return Fail(TEXT("Could not capture the active campaign screen"));
                }
                for (FColor& Pixel : Pixels)
                {
                    Pixel.A = 255;
                }
                return FImageUtils::SaveImageByExtension(*(Folder / Filename), FImageView(Pixels.GetData(), Size.X, Size.Y))
                    ? EStepResult::Done : Fail(TEXT("Could not write the campaign screen screenshot"));
            }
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
        if (Spec->Chapter == EChapter::Opening && Scene.Pawn.GetCharacterMovement()->IsMovingOnGround() &&
            Scene.Pawn.GetVelocity().SizeSquared2D() > FMath::Square(80.0))
        {
            const FVector Toe = Scene.Pawn.GetMesh()->GetSocketTransform(TEXT("mixamorig_LeftToeBase"),
                RTS_Component).GetLocation();
            if (OpeningToe.IsSet() && FVector::DistSquared(OpeningToe.GetValue(), Toe) > FMath::Square(1.0))
            {
                ++OpeningAnimatedFrames;
            }
            OpeningToe = Toe;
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
            if (Spec->Chapter != EChapter::Catacombs && Scene.Player.GetPartyBattle()->IsBattleOpen())
            {
                const auto& Battle = *Scene.Player.GetPartyBattle();
                if (Battle.GetPhase() == EABPartyBattlePhase::Result)
                {
                    if (Battle.GetLastOutcome() != EABPartyBattleOutcome::Victory)
                    {
                        return Fail(TEXT("The party lost an ambush while walking to the interaction"));
                    }
                    if (const AABPartyBattleEncounter* Encounter = Cast<AABPartyBattleEncounter>(Scene.Player.GetViewTarget());
                        Encounter && Encounter->bRandomEncounter)
                    {
                        UE_LOG(LogTemp, Display, TEXT("%s_REPEAT_AMBUSH %s"), Spec->LogPrefix, *Encounter->EncounterId.ToString());
                    }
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
                            Position = Gathering->InteractionBounds->GetComponentLocation();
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
        }, Spec->Chapter == EChapter::Catacombs ? 65.0 : 240.0);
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
            const bool bCompleted = Id.IsNone() ? Scene.Player.HasCompletedOpening() : Scene.Player.HasDiscovered(Id);
            if (bCompleted && !Scene.Player.GetActiveOpeningGathering())
            {
                return EStepResult::Done;
            }
            Press(Scene.Player, EKeys::E);
            return EStepResult::Waiting;
        });
    }

    void BuildTitleSteps()
    {
        const bool bContinue = Mode == TEXT("Reload");
        Add(TEXT("Show the title and block backing into the world"), [bContinue](const FScene& Scene)
        {
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            if (!Cast<UABTitleScreen>(Router->GetTop()))
            {
                return EStepResult::Waiting;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            SendMenuKey(EKeys::Gamepad_Special_Right);
            return Router->GetDepth() == 1 && Scene.Player.CanContinueCampaign() == bContinue
                && UGameplayStatics::IsGamePaused(&Scene.World) ? EStepResult::Done : EStepResult::Failed;
        });
        Capture(TEXT("CampaignTitle.png"));
        if (bContinue)
        {
            Expect(TEXT("Require confirmation before replacing an existing campaign"), [](const FScene& Scene)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
                SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
                const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
                return Cast<UABNewCampaignScreen>(Router->GetTop()) != nullptr;
            });
            Capture(TEXT("CampaignTitleOverwrite.png"));
            Expect(TEXT("Default new campaign confirmation to Cancel and keep the save"), [](const FScene& Scene)
            {
                SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
                SendMenuKey(EKeys::Gamepad_DPad_Up);
                const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
                return Cast<UABTitleScreen>(Router->GetTop()) && Scene.Player.CanContinueCampaign();
            });
        }
        Expect(TEXT("Open title Settings and restore title focus"), [bContinue](const FScene& Scene)
        {
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            for (int32 Index = 0; Index < (bContinue ? 2 : 1); ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            if (!Cast<UABSettingsScreen>(Router->GetTop()))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            for (int32 Index = 0; Index < (bContinue ? 2 : 1); ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Up);
            }
            return Cast<UABTitleScreen>(Router->GetTop()) != nullptr;
        });
        Expect(TEXT("Choose the campaign's first title action with the controller"), [](const FScene&)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return true;
        });
        Add(TEXT("Enter the playable hometown"), [](const FScene& Scene)
        {
            const auto* GameMode = Scene.World.GetAuthGameMode<AGameModeBase>();
            if (!GameMode || !UGameplayStatics::HasOption(GameMode->OptionsString, TEXT("ABCampaignStarted")))
            {
                return EStepResult::Waiting;
            }
            return !Scene.Player.IsAtTitleScreen() && !UGameplayStatics::IsGamePaused(&Scene.World)
                ? EStepResult::Done : EStepResult::Waiting;
        });
    }

    void BuildDialogueHistorySteps()
    {
        Expect(TEXT("Start on the field-leader selector"), [](const FScene& Scene)
        {
            return Scene.Player.IsFieldSelectionOpen();
        });
        Key(TEXT("Choose the field leader"), EKeys::Enter);
        Use(TEXT("Start the opening conversation"), EInteraction::Dialogue, NAME_None, EKeys::E);
        Expect(TEXT("Record just the first displayed line"), [](const FScene& Scene)
        {
            const auto* Gathering = Scene.Player.GetActiveOpeningGathering();
            const auto& History = Scene.Player.GetDialogueHistory();
            return Gathering && History.Num() == 1 && History[0].Value.EqualTo(Gathering->GetLine());
        });
        Key(TEXT("Advance the conversation"), EKeys::Enter);
        Expect(TEXT("Record the second line and keep the first"), [](const FScene& Scene)
        {
            const auto* Gathering = Scene.Player.GetActiveOpeningGathering();
            const auto& History = Scene.Player.GetDialogueHistory();
            return Gathering && History.Num() == 2 && History[1].Value.EqualTo(Gathering->GetLine());
        });
        Capture(TEXT("LiveDialogueAccessibility.png"));
        Key(TEXT("Open dialogue history using View"), EKeys::Gamepad_Special_Left);
        Expect(TEXT("Pause the scene and browse earlier dialogue"), [](const FScene& Scene)
        {
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            if (!Cast<UABDialogueHistoryScreen>(Router->GetTop()) || !UGameplayStatics::IsGamePaused(&Scene.World))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return Scene.Player.GetDialogueHistory().Num() == 2;
        });
        Capture(TEXT("CampaignDialogueHistory.png"));
        Expect(TEXT("Close history without advancing the scene or unlocking movement"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            const auto* Gathering = Scene.Player.GetActiveOpeningGathering();
            const auto& History = Scene.Player.GetDialogueHistory();
            return Gathering && History.Num() == 2 && History[1].Value.EqualTo(Gathering->GetLine()) &&
                !UGameplayStatics::IsGamePaused(&Scene.World) && Scene.Player.IsMoveInputIgnored();
        });
    }

    void BuildOpeningSteps()
    {
        if (Mode == TEXT("Reload"))
        {
            Expect(TEXT("Restore field leader and completed reunion"), [](const FScene& Scene)
            {
                return Scene.Player.HasCompletedOpening() && !Scene.Player.IsFieldSelectionOpen() &&
                    !Scene.Player.GetFieldRepresentative().IsNone();
            });
            return;
        }
        Expect(TEXT("Show the field-leader selector on a fresh save"), [](const FScene& Scene)
        {
            return Scene.Player.IsFieldSelectionOpen() && !Scene.Player.HasCompletedOpening();
        });
        Key(TEXT("Choose the field leader"), EKeys::Enter);
        if (Mode == TEXT("Menu"))
        {
            Talk(NAME_None);
            BuildOpeningMenuSteps();
            return;
        }
        CheckOpeningGait(false);
        CheckOpeningGait(true);
        Talk(NAME_None);
        Expect(TEXT("Show moving feet on the fountain approach and return control"), [this](const FScene& Scene)
        {
            return OpeningAnimatedFrames >= 2 && !Scene.Player.GetFieldRepresentative().IsNone() &&
                !Scene.Player.IsMoveInputIgnored() && Scene.Player.GetViewTarget() == &Scene.Pawn;
        });
        Expect(TEXT("Find solid ground in both former road gaps"), [](const FScene& Scene)
        {
            for (const double Y : {-480.0, 480.0})
            {
                FHitResult Floor;
                const FCollisionQueryParams Query(SCENE_QUERY_STAT(HometownRoadShoulder), false, &Scene.Pawn);
                if (!Scene.World.LineTraceSingleByChannel(Floor, FVector(1510, Y, 110),
                    FVector(1510, Y, -15), ECC_Pawn, Query) || Floor.ImpactNormal.Z < 0.9)
                {
                    return false;
                }
            }
            return true;
        });
        Expect(TEXT("Load the Good SKY V3 dome in the hometown"), [](const FScene& Scene)
        {
            for (const AActor* Actor : TActorRange<AActor>(&Scene.World))
            {
                if (Actor->GetClass()->GetPathName().Contains(TEXT("/Game/GoodSkyV3/Blueprints/BP_GoodSkyV3")))
                {
                    return true;
                }
            }
            return false;
        });
        if (bCapture)
        {
            Expect(TEXT("Frame the coastal horizon"), [](const FScene& Scene)
            {
                ACameraActor* Camera = Scene.World.SpawnActor<ACameraActor>(
                    FVector(1450, -430, 690), FRotator(-8, 172, 0));
                if (Camera)
                {
                    Scene.Player.SetViewTarget(Camera);
                }
                return Camera != nullptr;
            });
            Capture(TEXT("HometownGoodSKY.png"));
            Expect(TEXT("Restore the field camera"), [](const FScene& Scene)
            {
                Scene.Player.SetViewTarget(&Scene.Pawn);
                return true;
            });
        }
        Expect(TEXT("Block the capsule before the seaward bluff edge"), [](const FScene& Scene)
        {
            const FVector Start(-1400, 1480, 90);
            if (!Scene.Pawn.TeleportTo(Start, FRotator::ZeroRotator, false, false))
            {
                return false;
            }
            FHitResult Barrier;
            Scene.Pawn.SetActorLocation(FVector(-1660, 1480, 90), true, &Barrier, ETeleportType::None);
            return Barrier.bBlockingHit && !Barrier.bStartPenetrating &&
                Barrier.ImpactPoint.X < -1500.0 && Scene.Pawn.GetActorLocation().X > -1585.0;
        });
        BuildOpeningMenuSteps();
    }

    void BuildOpeningMenuSteps()
    {
        Expect(TEXT("Open the paused campaign main menu"), [](const FScene& Scene)
        {
            Scene.Player.OpenCampaignMenu();
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            return IsValid(Router->GetTop()) && Router->GetDepth() == 1 && UGameplayStatics::IsGamePaused(&Scene.World)
                && !Scene.Player.IsCompassVisible();
        });
        Capture(TEXT("CampaignMainMenu.png"));
        Expect(TEXT("Open inventory from the campaign menu"), [](const FScene& Scene)
        {
            auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const FKeyEvent Enter(EKeys::Enter, FModifierKeysState(), 0, false, 0, 0);
            FSlateApplication::Get().ProcessKeyDownEvent(Enter);
            FSlateApplication::Get().ProcessKeyUpEvent(Enter);
            return Cast<UABInventoryScreen>(Router->GetTop()) && Router->GetDepth() == 2;
        });
        Capture(TEXT("CampaignInventory.png"));
        Expect(TEXT("Return from inventory and resume gameplay"), [](const FScene& Scene)
        {
            auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const FKeyEvent Escape(EKeys::Escape, FModifierKeysState(), 0, false, 0, 0);
            FSlateApplication::Get().ProcessKeyDownEvent(Escape);
            FSlateApplication::Get().ProcessKeyUpEvent(Escape);
            const bool bReturned = Router->GetDepth() == 1;
            FSlateApplication::Get().ProcessKeyDownEvent(Escape);
            FSlateApplication::Get().ProcessKeyUpEvent(Escape);
            return bReturned && Router->GetDepth() == 0 && !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Expect(TEXT("Open the campaign menu and enable 150 percent text via gamepad"), [](const FScene& Scene)
        {
            Scene.Player.OpenCampaignMenu();
            for (int32 Index = 0; Index < 4; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            if (!Cast<UABAccessibilityScreen>(Router->GetTop()))
            {
                return false;
            }
            if (!Scene.Player.UsesLargeCampaignMenuText())
            {
                SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            }
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            if (!Scene.Player.UsesHighContrastCampaignMenu())
            {
                SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            }
            return Scene.Player.UsesLargeCampaignMenuText() && Scene.Player.UsesHighContrastCampaignMenu();
        });
        Capture(TEXT("CampaignAccessibilityLarge.png"));
        Expect(TEXT("Open Controls and Audio from Settings, then restore Settings focus"), [](const FScene& Scene)
        {
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            if (!Cast<UABControlsScreen>(Router->GetTop()))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            if (!Cast<UABAudioSettingsScreen>(Router->GetTop()))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            return Router->GetDepth() == 1;
        });
        Expect(TEXT("Open Equipment with the D-pad and switch members with the shoulders"), [](const FScene& Scene)
        {
            for (int32 Index = 0; Index < 3; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Up);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const auto* Screen = Cast<UABEquipmentScreen>(Router->GetTop());
            if (!Screen)
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_LeftShoulder);
            const bool bWrapped = Screen->GetSelectedMemberIndex() == 4;
            SendMenuKey(EKeys::Gamepad_RightShoulder);
            return bWrapped && Screen->GetSelectedMemberIndex() == 0 && UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Capture(TEXT("CampaignEquipmentLarge.png"));
        Expect(TEXT("Restore Equipment focus and open Status"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            return Cast<UABStatusScreen>(Router->GetTop()) != nullptr;
        });
        Capture(TEXT("CampaignStatusLarge.png"));
        Expect(TEXT("Restore Status focus and open Skills"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            return Cast<UABSkillsScreen>(Router->GetTop()) != nullptr;
        });
        Capture(TEXT("CampaignSkillsLarge.png"));
        Expect(TEXT("Quick resume from Skills and release the world pause"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_Special_Right);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            return Router->GetDepth() == 0 && !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Expect(TEXT("Open the paused journal and turn pages with the controller"), [](const FScene& Scene)
        {
            Scene.Player.OpenCampaignMenu();
            for (int32 Index = 0; Index < 5; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const auto* Screen = Cast<UABJournalScreen>(Router->GetTop());
            if (!Screen || !UGameplayStatics::IsGamePaused(&Scene.World))
            {
                return false;
            }
            const int32 Original = Screen->GetJournalIndex();
            SendMenuKey(EKeys::Gamepad_RightShoulder);
            return Screen->GetJournalIndex() == Original + 1 && !Scene.Player.IsJournalOpen();
        });
        Capture(TEXT("CampaignJournalLarge.png"));
        Expect(TEXT("Close the paused journal and release the world pause"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const bool bReturned = Router->GetDepth() == 1;
            SendMenuKey(EKeys::Gamepad_Special_Right);
            return bReturned && Router->GetDepth() == 0 && !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Expect(TEXT("Open Statistics with enlarged text and the controller"), [](const FScene& Scene)
        {
            Scene.Player.OpenCampaignMenu();
            for (int32 Index = 0; Index < 6; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            return Cast<UABStatisticsScreen>(Router->GetTop()) && Scene.Player.UsesLargeCampaignMenuText()
                && UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Capture(TEXT("CampaignStatisticsLarge.png"));
        Expect(TEXT("Return from Statistics and restore exploration"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const bool bReturned = Router->GetDepth() == 1;
            SendMenuKey(EKeys::Gamepad_Special_Right);
            return bReturned && Router->GetDepth() == 0 && !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Expect(TEXT("Open Encyclopedia and browse recorded lore with the controller"), [](const FScene& Scene)
        {
            Scene.Player.OpenCampaignMenu();
            for (int32 Index = 0; Index < 7; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            if (!Cast<UABEncyclopediaScreen>(Router->GetTop()))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return Cast<UABRecordedLoreScreen>(Router->GetTop()) && UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Capture(TEXT("CampaignEncyclopediaLoreLarge.png"));
        Expect(TEXT("Restore lore focus, then open known equipment and quick resume"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const bool bEquipment = Cast<UABEncyclopediaItemsScreen>(Router->GetTop()) != nullptr;
            SendMenuKey(EKeys::Gamepad_Special_Right);
            return bEquipment && Router->GetDepth() == 0 && !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Expect(TEXT("Swap two formation positions with the controller"), [](const FScene& Scene)
        {
            const auto Before = Scene.Player.GetBattlePositionOrder();
            Scene.Player.OpenCampaignMenu();
            for (int32 Index = 0; Index < 8; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            if (!Cast<UABFormationScreen>(Router->GetTop()) || Before.Num() != 5)
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto After = Scene.Player.GetBattlePositionOrder();
            return After.Num() == 5 && After[0] == Before[1] && After[1] == Before[0];
        });
        Capture(TEXT("CampaignFormationLarge.png"));
        Expect(TEXT("Resume from Formation"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_Special_Right);
            return !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Expect(TEXT("Mark the hometown route from the map with the controller"), [](const FScene& Scene)
        {
            Scene.Player.OpenCampaignMenu();
            for (int32 Index = 0; Index < 10; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            if (!Cast<UABWorldMapScreen>(Router->GetTop()))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return !Scene.Player.GetRoutePingId().IsNone();
        });
        Capture(TEXT("CampaignWorldMapLarge.png"));
        Expect(TEXT("Clear the route and leave the map with the controller"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            SendMenuKey(EKeys::Gamepad_Special_Right);
            return Scene.Player.GetRoutePingId().IsNone() && !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        const auto OpenSaveMenu = [](const FScene& Scene)
        {
            Scene.Player.OpenCampaignMenu();
            for (int32 Index = 0; Index < 9; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return Cast<UABSaveScreen>(Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>()->GetTop()) != nullptr;
        };
        Expect(TEXT("Block manual saving in the hometown away from a save point"), [OpenSaveMenu](const FScene& Scene)
        {
            if (!OpenSaveMenu(Scene))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const bool bBlocked = !Scene.Player.CanWriteManualSave() && !Scene.Player.ManualSlotExists();
            SendMenuKey(EKeys::Gamepad_Special_Right);
            return bBlocked;
        });
        CheckOpenLedge();
        Expect(TEXT("Enter Whisperwood to exercise unrestricted manual saving"), [](const FScene& Scene)
        {
            UGameplayStatics::OpenLevel(&Scene.Player, TEXT("/Game/Aetherbound/World/Eldervale/Whisperwood/L_Whisperwood"));
            return true;
        });
        const auto SavedPosition = MakeShared<FVector>();
        Add(TEXT("Write a manual save in Whisperwood with the controller"), [OpenSaveMenu, SavedPosition](const FScene& Scene)
        {
            if (UGameplayStatics::GetCurrentLevelName(&Scene.World) != TEXT("L_Whisperwood"))
            {
                return EStepResult::Waiting;
            }
            *SavedPosition = Scene.Pawn.GetActorLocation();
            if (!OpenSaveMenu(Scene) || !Scene.Player.CanWriteManualSave())
            {
                return EStepResult::Failed;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return Scene.Player.ManualSlotExists() ? EStepResult::Done : EStepResult::Failed;
        });
        Capture(TEXT("CampaignSaveLarge.png"));
        Expect(TEXT("Default overwrite confirmation to Cancel and load the manual save"), [](const FScene& Scene)
        {
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            if (!Cast<UABOverwriteSaveScreen>(Router->GetTop()))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            if (!Cast<UABSaveScreen>(Router->GetTop()))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            if (!Cast<UABLoadSaveScreen>(Router->GetTop()))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return true;
        });
        Add(TEXT("Resume at the manual-save position"), [SavedPosition](const FScene& Scene)
        {
            const auto* GameMode = Scene.World.GetAuthGameMode<AGameModeBase>();
            if (!GameMode || !UGameplayStatics::HasOption(GameMode->OptionsString, TEXT("ABManualArrival")))
            {
                return EStepResult::Waiting;
            }
            return FVector::Dist2D(Scene.Pawn.GetActorLocation(), *SavedPosition) < 100.f &&
                !UGameplayStatics::IsGamePaused(&Scene.World) ? EStepResult::Done : EStepResult::Waiting;
        });

        BuildEquipmentComparisonSteps();
        Expect(TEXT("Hide regular enemy HP when battle opens"), [](const FScene& Scene)
        {
            auto* Battle = Scene.Player.GetPartyBattle();
            return Battle->StartBattle() && !Battle->CanSeeEnemyHealth(0) && Battle->GetActingMember() == 0;
        });
        Key(TEXT("Start Analyze with the controller"), EKeys::Gamepad_FaceButton_Top);
        Expect(TEXT("Choose a foe to analyze"), [](const FScene& Scene)
        {
            return Scene.Player.GetPartyBattle()->GetPhase() == EABPartyBattlePhase::ChoosingTarget;
        });
        Key(TEXT("Cancel Analyze with the controller"), EKeys::Gamepad_FaceButton_Right);
        Expect(TEXT("Cancel Analyze without taking a turn"), [](const FScene& Scene)
        {
            const auto* Battle = Scene.Player.GetPartyBattle();
            return Battle->GetPhase() == EABPartyBattlePhase::PartyTurn && Battle->GetActingMember() == 0
                && Battle->GetSelectedCommand() == EABPartyBattleCommand::Strike && !Battle->CanSeeEnemyHealth(0);
        });
        Capture(TEXT("BattleHealthUnknown.png"));
        Key(TEXT("Open Analyze again"), EKeys::Gamepad_FaceButton_Top);
        Key(TEXT("Confirm Analyze with the controller"), EKeys::Gamepad_FaceButton_Left);
        Expect(TEXT("Reveal the selected foe's health and advance the turn"), [](const FScene& Scene)
        {
            const auto* Battle = Scene.Player.GetPartyBattle();
            return Battle->CanSeeEnemyHealth(0) && Battle->GetActingMember() == 1;
        });
        Capture(TEXT("BattleHealthRevealed.png"));
    }

    void BuildEquipmentComparisonSteps()
    {
        Expect(TEXT("Preview owned armor without equipping it, then confirm the change"), [](const FScene& Scene)
        {
            const FName Warrior(TEXT("DragonMaster"));
            const FName Item(TEXT("ironreach.rail-mail"));
            auto* Reward = Scene.World.SpawnActor<AABPartyBattleEncounter>();
            Reward->EncounterId = TEXT("playtest.equipment-preview");
            Reward->GearReward = Item;
            Scene.Player.GetPartyBattle()->OnBattleFinished.Broadcast(EABPartyBattleOutcome::Victory, Reward);
            const FABGearStats Before = Scene.Player.GetBattleGear(Warrior);
            FABGearStats Preview;
            bool bRemoving = false;
            if (!Scene.Player.PreviewEquipment(Warrior, Item, false, Preview, bRemoving) || bRemoving ||
                !Scene.Player.GetEquippedGear(Warrior, false).IsNone() ||
                Preview.Armor != Before.Armor + 2 || Preview.Health != Before.Health + 3)
            {
                return false;
            }
            Scene.Player.OpenCampaignMenu();
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            if (!Cast<UABEquipmentScreen>(Router->GetTop()))
            {
                return false;
            }
            for (int32 Index = 0; Index < 3; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            const bool bFocusDidNotEquip = Scene.Player.GetEquippedGear(Warrior, false).IsNone();
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const FABGearStats After = Scene.Player.GetBattleGear(Warrior);
            return bFocusDidNotEquip && Scene.Player.GetEquippedGear(Warrior, false) == Item &&
                After.Armor == Preview.Armor && After.Health == Preview.Health && After.Power == Preview.Power;
        });
        Capture(TEXT("CampaignEquipmentComparison.png"));
        Expect(TEXT("Resume exploration after the equipment comparison"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_Special_Right);
            return !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Expect(TEXT("Open the Field Guide and select a lesson with the controller"), [](const FScene& Scene)
        {
            Scene.Player.OpenCampaignMenu();
            for (int32 Index = 0; Index < 11; ++Index)
            {
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const auto* Guide = Cast<UABFieldGuideScreen>(Router->GetTop());
            if (!Guide || !UGameplayStatics::IsGamePaused(&Scene.World))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return Guide->GetHelpTopicIndex() == 1;
        });
        Capture(TEXT("CampaignFieldGuide.png"));
        Expect(TEXT("Return from the Field Guide and resume exploration"), [](const FScene& Scene)
        {
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            const bool bReturned = Router->GetDepth() == 1;
            SendMenuKey(EKeys::Gamepad_Special_Right);
            return bReturned && Router->GetDepth() == 0 && !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        const FName RewardId(TEXT("playtest.battle-rewards"));
        Expect(TEXT("Start a short encounter and compute its reward preview"), [RewardId](const FScene& Scene)
        {
            auto* Encounter = Scene.World.SpawnActor<AABPartyBattleEncounter>();
            if (!Encounter)
            {
                return false;
            }
            Encounter->EncounterId = RewardId;
            Encounter->EnemyHealth = 1;
            Encounter->GoldReward = 120;
            Encounter->GearReward = TEXT("ironreach.work-leather");
            const FABBattleRewards Rewards = GetBattleRewards(Scene.Player, Encounter);
            return Rewards.Gold == 120 && Rewards.Experience == 90 && Rewards.Gear == Encounter->GearReward
                && Scene.Player.GetPartyBattle()->StartEncounter(Encounter);
        });
        Capture(TEXT("BattleCommandContrast.png"));
        Key(TEXT("Use a strike to reach Victory"), EKeys::Enter);
        Add(TEXT("Show the victory result before paying rewards"), [RewardId](const FScene& Scene)
        {
            const auto* Battle = Scene.Player.GetPartyBattle();
            if (Battle->GetPhase() != EABPartyBattlePhase::Result)
            {
                return EStepResult::Waiting;
            }
            return Battle->GetLastOutcome() == EABPartyBattleOutcome::Victory && !Scene.Player.HasClearedPartyEncounter(RewardId)
                ? EStepResult::Done : EStepResult::Failed;
        });
        Capture(TEXT("BattleVictoryRewards.png"));
        const TSharedRef<int32> GoldBefore = MakeShared<int32>(0);
        const TSharedRef<int32> ExperienceBefore = MakeShared<int32>(0);
        Expect(TEXT("Record progression before confirming the battle result"), [GoldBefore, ExperienceBefore](const FScene& Scene)
        {
            *GoldBefore = Scene.Player.GetPartyGold();
            *ExperienceBefore = Scene.Player.GetPartyExperience();
            return true;
        });
        Key(TEXT("Confirm battle rewards with the controller"), EKeys::Gamepad_FaceButton_Left);
        Expect(TEXT("Grant the exact gold, XP, and item shown in the victory preview"),
            [RewardId, GoldBefore, ExperienceBefore](const FScene& Scene)
        {
            return Scene.Player.HasClearedPartyEncounter(RewardId) && Scene.Player.GetPartyGold() == *GoldBefore + 120
                && Scene.Player.GetPartyExperience() == *ExperienceBefore + 90 && Scene.Player.OwnsGear(TEXT("ironreach.work-leather"));
        });
        Expect(TEXT("Open a stocked shop and purchase gear using the controller"), [](const FScene& Scene)
        {
            const FName ItemId(TEXT("ironreach.rail-spear"));
            const FABGearItem* Item = ABPartyGear::Find(ItemId);
            if (!Item)
            {
                return false;
            }
            const int32 GoldBefore = Scene.Player.GetPartyGold();
            auto* Shop = Scene.World.SpawnActor<AABPartyShop>(Scene.Pawn.GetActorLocation(), FRotator::ZeroRotator);
            if (!Shop || GoldBefore < Item->Price)
            {
                return false;
            }
            Shop->StockIds = {ItemId};
            Scene.Player.Interact();
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            if (!Cast<UABShopScreen>(Router->GetTop()))
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return Scene.Player.OwnsGear(ItemId) && Scene.Player.GetPartyGold() == GoldBefore - Item->Price;
        });
        Capture(TEXT("CampaignShop.png"));
        Expect(TEXT("Protect equipped gear and confirm a sale with the controller"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const int32 Gold = Scene.Player.GetPartyGold();
            const FName Equipped(TEXT("ironreach.rail-spear"));
            const FName ForSale(TEXT("ironreach.work-leather"));
            const auto* Sale = ABPartyGear::Find(ForSale);
            if (!Cast<UABShopSellScreen>(Router->GetTop()) || !Sale)
            {
                return false;
            }
            for (const auto* Item : Scene.Player.GetGearMenuItems())
            {
                if (Item->Price <= 0)
                {
                    continue;
                }
                if (Item->Id == ForSale)
                {
                    break;
                }
                SendMenuKey(EKeys::Gamepad_DPad_Down);
            }
            Scene.Player.SellShopGear(Equipped);
            if (!Scene.Player.OwnsGear(Equipped) || Scene.Player.GetPartyGold() != Gold)
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const bool bStillOwned = Scene.Player.OwnsGear(ForSale);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            return bStillOwned && !Scene.Player.OwnsGear(ForSale) &&
                Scene.Player.GetPartyGold() == Gold + FMath::Max(1, Sale->Price / 2);
        });
        Capture(TEXT("CampaignShopSell.png"));
        Expect(TEXT("Buy back the sold item from the same merchant"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            SendMenuKey(EKeys::Gamepad_DPad_Down);
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const FName ItemId(TEXT("ironreach.work-leather"));
            const int32 Gold = Scene.Player.GetPartyGold();
            const int32 Price = Scene.Player.GetShopBuybackPrice(ItemId);
            if (!Cast<UABShopBuybackScreen>(Router->GetTop()) || Price <= 0)
            {
                return false;
            }
            SendMenuKey(EKeys::Gamepad_FaceButton_Bottom);
            const bool bBoughtBack = Scene.Player.OwnsGear(ItemId) && Scene.Player.GetPartyGold() == Gold - Price &&
                Scene.Player.GetShopBuybackPrice(ItemId) == 0;
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            return bBoughtBack;
        });
        Expect(TEXT("Close the shop and resume exploration"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Gamepad_FaceButton_Right);
            return !UGameplayStatics::IsGamePaused(&Scene.World);
        });
    }

    void CheckOpenLedge()
    {
        constexpr double PlatformX = 6000.0;
        constexpr double PlatformTop = 1240.0;
        constexpr double Edge = PlatformX + 200.0;
        Expect(TEXT("Set up an uncovered ledge with no wall or rail"), [](const FScene& Scene)
        {
            AActor* Platform = Scene.World.SpawnActor<AActor>();
            if (!Platform)
            {
                return false;
            }
            UBoxComponent* Floor = NewObject<UBoxComponent>(Platform);
            Platform->SetRootComponent(Floor);
            Floor->SetBoxExtent(FVector(200, 240, 40));
            Floor->SetWorldLocation(FVector(PlatformX, 0, PlatformTop - 40));
            Floor->SetMobility(EComponentMobility::Static);
            Floor->SetCollisionProfileName(TEXT("BlockAll"));
            Floor->RegisterComponent();
            Scene.Pawn.GetCharacterMovement()->StopMovementImmediately();
            return Scene.Pawn.TeleportTo(FVector(PlatformX, 0, PlatformTop + 92), FRotator::ZeroRotator);
        });
        Add(TEXT("Walk into an uncovered edge without leaving the platform"), [this, Started = 0.0](const FScene& Scene) mutable
        {
            const double Now = FPlatformTime::Seconds();
            if (Started == 0.0)
            {
                if (!Scene.Pawn.GetCharacterMovement()->IsMovingOnGround())
                {
                    return EStepResult::Waiting;
                }
                Started = Now;
            }
            if (Scene.Pawn.GetActorLocation().X > Edge + Scene.Pawn.GetSimpleCollisionRadius() ||
                Scene.Pawn.GetCharacterMovement()->IsFalling())
            {
                return Fail(TEXT("The explorer left the platform while walking"));
            }
            if (Now - Started < 1.0)
            {
                Scene.Pawn.AddMovementInput(FVector::ForwardVector);
                return EStepResult::Waiting;
            }
            return Scene.Pawn.GetActorLocation().X > Edge - 80
                ? EStepResult::Done : Fail(TEXT("The explorer did not reach the platform edge"));
        }, 5.0);
        Expect(TEXT("Start the jump just inside the edge"), [](const FScene& Scene)
        {
            Scene.Pawn.GetCharacterMovement()->StopMovementImmediately();
            return Scene.Pawn.TeleportTo(FVector(Edge - 40, 0, PlatformTop + 92), FRotator::ZeroRotator);
        });
        Add(TEXT("Jump toward an uncovered edge and land on the same platform"),
            [this, bJumpSent = false, bWasAirborne = false](const FScene& Scene) mutable
        {
            if (!bJumpSent)
            {
                if (!Scene.Pawn.GetCharacterMovement()->IsMovingOnGround())
                {
                    return EStepResult::Waiting;
                }
                Scene.Pawn.Jump();
                bJumpSent = true;
            }
            if (Scene.Pawn.GetActorLocation().X > Edge + Scene.Pawn.GetSimpleCollisionRadius() ||
                Scene.Pawn.GetActorLocation().Z < PlatformTop + 65)
            {
                return Fail(TEXT("The jump left the platform"));
            }
            bWasAirborne |= Scene.Pawn.GetCharacterMovement()->IsFalling() &&
                Scene.Pawn.GetActorLocation().Z > PlatformTop + 125;
            if (bWasAirborne && Scene.Pawn.GetCharacterMovement()->IsMovingOnGround())
            {
                Scene.Pawn.StopJumping();
                return EStepResult::Done;
            }
            Scene.Pawn.AddMovementInput(FVector::ForwardVector);
            return EStepResult::Waiting;
        }, 5.0);
    }

    void CheckOpeningGait(bool bRun)
    {
        Add(bRun ? TEXT("Run at full speed with the run clip") : TEXT("Ctrl and movement play the walking clip"),
            [this, bRun, Start = 0.0](const FScene& Scene) mutable
        {
            const double Now = FPlatformTime::Seconds();
            if (Start == 0.0)
            {
                Start = Now;
                if (!bRun)
                {
                    SendKey(Scene.Player, EKeys::LeftControl, true);
                }
                SendKey(Scene.Player, EKeys::W, true);
                return EStepResult::Waiting;
            }
            const UABFieldAppearance* Appearance = Scene.Pawn.GetFieldAppearance();
            const double Speed = Scene.Pawn.GetVelocity().Size2D();
            const float Blend = Appearance->GetRunBlend();
            const bool bGaitReady = Appearance->GetLocomotionWeight() > 0.65f &&
                Scene.Pawn.GetCharacterMovement()->IsMovingOnGround() &&
                (bRun ? Speed >= 365.0 && Blend > OpeningWalkBlend + 0.15f : Speed >= 130.0 && Speed < 240.0);
            if (Now - Start < 1.6 && (!bGaitReady || Now - Start < 0.3))
            {
                return EStepResult::Waiting;
            }
            SendKey(Scene.Player, EKeys::W, false);
            if (!bRun)
            {
                OpeningWalkBlend = Blend;
                SendKey(Scene.Player, EKeys::LeftControl, false);
            }
            UE_LOG(LogTemp, Display, TEXT("AB_OPENING_GAIT %s speed=%.1f run_blend=%.3f"),
                bRun ? TEXT("run") : TEXT("walk"), Speed, Blend);
            return bGaitReady ? EStepResult::Done : Fail(TEXT("Grounded gait did not reach its speed or animation blend"));
        }, 6.0);
    }

    void BuildGuardianSteps()
    {
        const FName Guardian(TEXT("ashara.sunspire-crossing.elasmotherium-saxosum"));
        const FName Reward(TEXT("gear.gilded_filigree_cuira"));
        if (Mode != TEXT("Reload"))
        {
            Expect(TEXT("Start with the guardian alive and its reward unclaimed"), [Guardian, Reward](const FScene& Scene)
            {
                return Scene.Encounter(Guardian) && !Scene.Encounter(Guardian)->IsCleared() &&
                    !Scene.Player.OwnsGear(Reward);
            });
            Use(TEXT("Walk into the quarry and challenge Elasmotherium Saxosum"), EInteraction::Seal, Guardian, EKeys::E);
            Expect(TEXT("Stage all five warriors against the guardian"), [](const FScene& Scene)
            {
                const UABPartyBattleComponent* Battle = Scene.Player.GetPartyBattle();
                return Battle->IsBattleOpen() && Battle->GetVisiblePartyCount() == 5 && Battle->GetEnemyHealth() > 0;
            });
            Capture(TEXT("ElasmotheriumBattle.png"));
            BattleToResult(EABPartyBattleOutcome::Victory, EKeys::Enter);
            Key(TEXT("Return to the quarry"), EKeys::E);
        }
        Expect(TEXT("Restore exploration with the guardian cleared and its armor awarded"), [Guardian, Reward](const FScene& Scene)
        {
            return Scene.Encounter(Guardian) && Scene.Encounter(Guardian)->IsCleared() &&
                Scene.Player.OwnsGear(Reward) && !Scene.Player.GetPartyBattle()->IsBattleOpen();
        });
    }

    void BuildFallSteps()
    {
        Add(TEXT("Force a fall over empty space"), [this](const FScene& Scene)
        {
            if (!Scene.Pawn.GetCharacterMovement()->IsMovingOnGround())
            {
                return EStepResult::Waiting;
            }
            FallOrigin = Scene.Pawn.GetActorLocation();
            FallPawn = &Scene.Pawn;
            Scene.Pawn.SetActorLocation(FallOrigin + FVector(5000000, 5000000, 1000),
                false, nullptr, ETeleportType::TeleportPhysics);
            Scene.Pawn.GetCharacterMovement()->SetMovementMode(MOVE_Falling);
            return EStepResult::Done;
        });
        ConfirmRecovery();
        Add(TEXT("Cross the map KillZ"), [this](const FScene& Scene)
        {
            FVector Below = FallOrigin;
            Below.Z = Scene.World.GetWorldSettings()->KillZ - 500.0;
            Scene.Pawn.SetActorLocation(Below, false, nullptr, ETeleportType::TeleportPhysics);
            Scene.Pawn.GetCharacterMovement()->SetMovementMode(MOVE_Falling);
            return EStepResult::Done;
        });
        ConfirmRecovery();
        Add(TEXT("Cross the horizontal engine world bounds"), [this](const FScene& Scene)
        {
            FVector Outside = FallOrigin;
            Outside.X = HALF_WORLD_MAX + 10000.0;
            Scene.Pawn.SetActorLocation(Outside, false, nullptr, ETeleportType::TeleportPhysics);
            Scene.Pawn.GetCharacterMovement()->SetMovementMode(MOVE_Falling);
            return EStepResult::Done;
        });
        ConfirmRecovery();
    }

    void ConfirmRecovery()
    {
        Add(TEXT("Keep the original pawn on safe ground"), [this](const FScene& Scene)
        {
            if (FallPawn.Get() != &Scene.Pawn)
            {
                return Fail(TEXT("Fall recovery replaced the player pawn"));
            }
            return Scene.Pawn.GetCharacterMovement()->IsMovingOnGround() &&
                FVector::Dist(Scene.Pawn.GetActorLocation(), FallOrigin) < 200.0
                ? EStepResult::Done : EStepResult::Waiting;
        }, 12.0);
    }

    FVector FallOrigin = FVector::ZeroVector;
    TWeakObjectPtr<AABExplorer> FallPawn;
    TOptional<FVector> OpeningToe;
    int32 OpeningAnimatedFrames = 0;
    float OpeningWalkBlend = 0.0f;

    void WalkIntoAmbush(FName Group, FVector Target, const TCHAR* Screenshot = nullptr)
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
            UE_LOG(LogTemp, Display, TEXT("%s_AMBUSH %s"), Spec->LogPrefix, *Encounter->EncounterId.ToString());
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

    void SurgeBossToResult()
    {
        Add(TEXT("Guard against the surge and strike during recovery"), [this](const FScene& Scene)
        {
            const UABPartyBattleComponent& Battle = *Scene.Player.GetPartyBattle();
            const auto Phase = Battle.GetPhase();
            if (Phase == EABPartyBattlePhase::Result)
            {
                return Battle.GetLastOutcome() == EABPartyBattleOutcome::Victory && RecoveryHealth < 0
                    ? EStepResult::Done : Fail(TEXT("The boss did not fall after its recovery was used"));
            }
            if (Phase == EABPartyBattlePhase::Closed)
            {
                return Fail(TEXT("The boss fight unexpectedly closed"));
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

        Arrive(Spec->RunMap, TEXT("DefaultArrival"));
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
            const auto* Router = Scene.Player.GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
            const auto* Shop = Scene.Player.FindPartyShop();
            return Cast<UABShopScreen>(Router->GetTop()) && Shop && !GetPartyShopStock(*Shop, NAME_None).IsEmpty();
        });
        Expect(TEXT("Close outfitter"), [](const FScene& Scene)
        {
            SendMenuKey(EKeys::Escape);
            return !UGameplayStatics::IsGamePaused(&Scene.World);
        });
        Travel(TEXT("driftmarket.to-tideglass-marsh"), Marsh, TEXT("TideglassMarsh.FromDriftmarket"));
        WalkIntoAmbush(TEXT("tidebreak.marsh"), FVector(-570, 671, 94), TEXT("TideglassBattle.png"));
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
        WalkIntoAmbush(TEXT("tidebreak.cove"), FVector(-560, -847, 94), TEXT("WreckwaterBattle.png"));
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
        SurgeBossToResult();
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

    void ReadNerathisEntry(FString Label, FName Id)
    {
        Use(MoveTemp(Label), EInteraction::Roll, Id, EKeys::E);
        Expect(TEXT("Save the journal entry ") + Id.ToString(), [Id](const FScene& Scene)
        {
            return Scene.Player.HasDiscovered(Id) && Scene.Player.IsJournalOpen() && Scene.Player.GetJournalSelection() == Id;
        });
        Key(TEXT("Close the journal"), EKeys::J);
    }

    static bool WreckGateIsOpen(const FScene& Scene, bool bExpectedOpen)
    {
        for (const AABDiscoveryPresentation* State : TActorRange<AABDiscoveryPresentation>(&Scene.World))
        {
            if (State->DiscoveryId == Nerathis::Sluice)
            {
                return State->IsAfterDiscovery() == bExpectedOpen && State->CollisionBeforeDiscovery.Num() == 1 &&
                    IsValid(State->CollisionBeforeDiscovery[0]) &&
                    State->CollisionBeforeDiscovery[0]->GetActorEnableCollision() == !bExpectedOpen &&
                    State->BeforeDiscovery.Num() == 1 && IsValid(State->BeforeDiscovery[0]) &&
                    State->BeforeDiscovery[0]->IsHidden() == bExpectedOpen;
            }
        }
        return false;
    }

    static bool CustodianGateIsOpen(const FScene& Scene, bool bExpectedOpen)
    {
        const AABPartyBattleEncounter* Encounter = Scene.Encounter(Nerathis::Custodian);
        return Encounter && Encounter->IsCleared() == bExpectedOpen && Encounter->CompletionGate &&
            Encounter->CompletionGate->GetActorEnableCollision() == !bExpectedOpen &&
            Encounter->CompletionGate->IsHidden() == bExpectedOpen;
    }

    void BuildNerathisSteps()
    {
        using namespace Nerathis;
        if (Mode == TEXT("Reload"))
        {
            Arrive(Tidebreak::Landing, TEXT("Waystation.nerathis"));
            Expect(TEXT("Reload the gate state, sluice register, signal lens, Custodian clear and survey checkpoint"),
                [](const FScene& Scene)
            {
                return WreckGateIsOpen(Scene, true) && Scene.Player.GetCheckpointArrival() == TEXT("Waystation.nerathis") &&
                    Scene.Player.HasDiscovered(Tidebreak::Gate) && Scene.Player.HasDiscovered(Sluice) &&
                    Scene.Player.HasDiscovered(Register) && Scene.Player.HasDiscovered(Lens) &&
                    Scene.Player.HasClearedPartyEncounter(Custodian);
            });
            Travel(Inbound, Vestibule, TEXT("DrownedVestibule.FromLanding"));
            Travel(Inward, Sanctum, TEXT("LanternSanctum.FromVestibule"));
            Expect(TEXT("Restore the unlocked inner gate and keep the boss defeated"), [](const FScene& Scene)
            {
                return CustodianGateIsOpen(Scene, true) && Scene.Encounter(Custodian)->EnemyVisual &&
                    Scene.Encounter(Custodian)->EnemyVisual->IsHidden();
            });
            return;
        }

        Arrive(Tidebreak::Landing, TEXT("DefaultArrival"));
        Use(TEXT("Try the sealed wreck gate"), EInteraction::Exit, Inbound, EKeys::E);
        Expect(TEXT("Keep the wreck gate physically shut before releasing the sluice"), [](const FScene& Scene)
        {
            const AABTravelExit* Gate = Scene.Player.FindTravelExit();
            return Gate && Gate->ExitId == Inbound && !Scene.Player.CanUseTravelExit(*Gate) && WreckGateIsOpen(Scene, false);
        });
        ReadNerathisEntry(TEXT("Read the wreck gate's five-ring inscription"), Tidebreak::Gate);
        ReadNerathisEntry(TEXT("Release the brass sluice"), Sluice);
        Expect(TEXT("Raise the gate slab, disable its blocker and retire the sluice prompt"), [](const FScene& Scene)
        {
            const AABDiscoveryMarker* Marker = Scene.Player.FindDiscovery();
            return WreckGateIsOpen(Scene, true) && (!Marker || Marker->DiscoveryId != Sluice);
        });
        Capture(TEXT("WreckGateOpen.png"));
        Travel(Inbound, Vestibule, TEXT("DrownedVestibule.FromLanding"));
        WalkIntoAmbush(TEXT("nerathis.vestibule.portico"), FVector(440, 0, -32), TEXT("PorticoAmbush.png"));

        Use(TEXT("Check the inner door before finding the register"), EInteraction::Exit, Inward, EKeys::E);
        Expect(TEXT("Require the sluice register at the inner door"), [](const FScene& Scene)
        {
            const AABTravelExit* Gate = Scene.Player.FindTravelExit();
            return Gate && Gate->ExitId == Inward && !Scene.Player.CanUseTravelExit(*Gate);
        });
        ReadNerathisEntry(TEXT("Read the register in the counterweight gallery"), Register);
        Travel(Inward, Sanctum, TEXT("LanternSanctum.FromVestibule"), EKeys::Gamepad_FaceButton_Left);
        WalkIntoAmbush(TEXT("nerathis.sanctum.pillar-walk"), FVector(-720, 0, 94), TEXT("PillarWalkAmbush.png"));

        Use(TEXT("Challenge the Abyssal Custodian"), EInteraction::Seal, Custodian, EKeys::E);
        Expect(TEXT("Stage all five while the Custodian keeps the lens gate shut"), [this](const FScene& Scene)
        {
            GoldBeforeBoss = Scene.Player.GetPartyGold();
            return Scene.Player.GetPartyBattle()->GetVisiblePartyCount() == 5 &&
                Scene.Player.GetViewTarget() == Scene.Encounter(Custodian) && CustodianGateIsOpen(Scene, false);
        });
        Capture(TEXT("AbyssalCustodian.png"));
        BattleToResult(EABPartyBattleOutcome::Defeat, EKeys::E);
        Key(TEXT("Fall back to the entrance of the Custodian's court"), EKeys::E);
        Expect(TEXT("Keep the boss available and preserve the wallet after defeat"), [this](const FScene& Scene)
        {
            return Scene.Player.GetViewTarget() == &Scene.Pawn && !Scene.Pawn.IsHidden() &&
                !Scene.Player.IsMoveInputIgnored() && !Scene.Player.HasClearedPartyEncounter(Custodian) &&
                Scene.Player.GetPartyGold() == GoldBeforeBoss && CustodianGateIsOpen(Scene, false);
        });
        Use(TEXT("Retry the Abyssal Custodian"), EInteraction::Seal, Custodian, EKeys::E);
        SurgeBossToResult();
        Key(TEXT("Claim the Custodian's victory reward"), EKeys::E);
        Expect(TEXT("Persist the Custodian clear and open the floodgate with exactly 135 gold"), [this](const FScene& Scene)
        {
            return Scene.Player.HasClearedPartyEncounter(Custodian) && CustodianGateIsOpen(Scene, true) &&
                Scene.Player.GetPartyGold() == GoldBeforeBoss + 135;
        });
        ReadNerathisEntry(TEXT("Recover the lantern's signal lens"), Lens);
        Capture(TEXT("NerathisSignalLens.png"));
        Travel(Outward, Vestibule, TEXT("DrownedVestibule.FromSanctum"));
        Travel(Outbound, Tidebreak::Landing, TEXT("WreckLanding.FromVestibule"));
        Expect(TEXT("Preserve both discoveries and the opened wreck gate on the return"), [](const FScene& Scene)
        {
            return Scene.Player.HasDiscovered(Register) && Scene.Player.HasDiscovered(Lens) && WreckGateIsOpen(Scene, true);
        });
        Use(TEXT("Save at the Nerathis survey camp"), EInteraction::Waystation, TEXT("nerathis"), EKeys::E);
        Expect(TEXT("Set a saved return point at the survey camp"), [](const FScene& Scene)
        {
            return Scene.Player.GetCheckpointArrival() == TEXT("Waystation.nerathis");
        });
        Travel(Tidebreak::Inbound, Tidebreak::Citadel, TEXT("BreakwaterCitadel.FromNerathis"));
        Expect(TEXT("Preserve the signal lens and Custodian clear on the return ferry"), [](const FScene& Scene)
        {
            return Scene.Player.HasDiscovered(Lens) && Scene.Player.HasClearedPartyEncounter(Custodian);
        });
    }

    static bool FinaleGateIsOpen(const FScene& Scene, FName Id, bool bOpen)
    {
        const AABPartyBattleEncounter* Boss = Scene.Encounter(Id);
        return Boss && Boss->CompletionGate && Boss->CompletionGate->IsHidden() == bOpen &&
            Boss->CompletionGate->GetActorEnableCollision() == !bOpen;
    }

    static bool HasFinaleRewards(const FScene& Scene)
    {
        for (FName Id : {Nerathis::Lens, Finale::Keeper, Finale::FirstOath, Finale::WindwardOath,
            Finale::Switchboard, Finale::Ledger, Finale::Bellkeeper, Finale::Vows, Finale::Relay, Finale::Ending})
        {
            if (!Scene.Player.HasDiscovered(Id))
            {
                return false;
            }
        }
        for (FName Id : {Nerathis::Custodian, Finale::Dragon, Finale::Warden, Finale::Engine, Finale::Oathkeeper, Finale::Heart})
        {
            if (!Scene.Player.HasClearedPartyEncounter(Id))
            {
                return false;
            }
        }
        return Scene.Player.OwnsGear(Finale::Mail) && Scene.Player.OwnsGear(TEXT("frostheim.oathguard")) &&
            Scene.Player.GetPartyRank() > 1;
    }

    static bool DawnBeaconIsLit(const FScene& Scene, bool bLit)
    {
        for (const AABDiscoveryPresentation* State : TActorRange<AABDiscoveryPresentation>(&Scene.World))
        {
            if (State->DiscoveryId == Finale::Ending)
            {
                return State->IsAfterDiscovery() == bLit && !State->AfterDiscovery.IsEmpty() &&
                    !State->AfterDiscovery.ContainsByPredicate([bLit](const AActor* Actor)
                    {
                        return !IsValid(Actor) || Actor->IsHidden() == bLit;
                    });
            }
        }
        return false;
    }

    void CheckLockedFinaleExit(FName Id)
    {
        Use(TEXT("Try the locked route ") + Id.ToString(), EInteraction::Exit, Id, EKeys::E);
        Expect(TEXT("Require the story objective at ") + Id.ToString(), [Id](const FScene& Scene)
        {
            const AABTravelExit* Exit = Scene.Player.FindTravelExit();
            return Exit && Exit->ExitId == Id && !Scene.Player.CanUseTravelExit(*Exit);
        });
    }

    void FinaleBoss(FName Id, int32 Foes, const TCHAR* Screenshot)
    {
        Use(TEXT("Challenge ") + Id.ToString(), EInteraction::Seal, Id, EKeys::E);
        Expect(TEXT("Frame every warrior and keep the gate shut"), [this, Id, Foes](const FScene& Scene)
        {
            const UABPartyBattleComponent& Battle = *Scene.Player.GetPartyBattle();
            GoldBeforeBoss = Scene.Player.GetPartyGold();
            ExperienceBeforeBoss = Scene.Player.GetPartyExperience();
            return Battle.GetVisiblePartyCount() == 5 && Battle.GetEnemyCount() == Foes &&
                Battle.HasTechniqueCharge(0) && Scene.Pawn.IsHidden() && Scene.Player.GetViewTarget() == Scene.Encounter(Id) &&
                FinaleGateIsOpen(Scene, Id, false);
        });
        Capture(Screenshot);
        Add(TEXT("Win ") + Id.ToString(), [this, Id, Foes, Turns = 0u, bChoseEnemy = false,
            InterruptedRound = 0, ShieldedRound = 0](const FScene& Scene) mutable
        {
            using Phase = EABPartyBattlePhase;
            using Command = EABPartyBattleCommand;
            const UABPartyBattleComponent& Battle = *Scene.Player.GetPartyBattle();
            const bool bHeart = Id == Finale::Heart;
            const int32 Round = Battle.GetRound();
            const bool bSurge = Round % 3 == 2;
            switch (Battle.GetPhase())
            {
                case Phase::Closed:
                    return Fail(TEXT("The battle closed before awarding victory"));
                case Phase::Result:
                    if (Battle.GetLastOutcome() == EABPartyBattleOutcome::Victory && Turns == 31 &&
                        !Battle.HasTechniqueCharge(0) && (Foes == 1 || bChoseEnemy))
                    {
                        return EStepResult::Done;
                    }
                    return Fail(FString::Printf(TEXT("outcome=%d rank=%d round=%d party_turn_mask=0x%02x thrust_used=%d "
                        "secondary_target_selected=%d boss_hp=%d hammer_round=%d shield_round=%d"),
                        static_cast<int32>(Battle.GetLastOutcome()), Scene.Player.GetPartyRank(), Round, Turns,
                        !Battle.HasTechniqueCharge(0), bChoseEnemy, Battle.GetEnemyHealth(), InterruptedRound, ShieldedRound));
                case Phase::ExecutingAttack:
                    return EStepResult::Waiting;
                case Phase::EnemyTurn:
                    Press(Scene.Player, EKeys::E);
                    return EStepResult::Waiting;
                case Phase::ChoosingTarget:
                {
                    const bool bInterruptHeart = bHeart && bSurge && Battle.GetActingMember() == 2 &&
                        Battle.GetSelectedCommand() == Command::Technique && Battle.GetEnemyHealth() > 0;
                    int32 Target = bInterruptHeart ? 0 : Battle.GetEnemyCount() - 1;
                    while (Target > 0 && Battle.GetEnemyHealthAt(Target) == 0)
                    {
                        --Target;
                    }
                    if (Battle.GetTargetEnemy() == Target)
                    {
                        if (bInterruptHeart)
                        {
                            InterruptedRound = Round;
                        }
                        bChoseEnemy |= Target > 0;
                        Press(Scene.Player, EKeys::E);
                    }
                    else
                    {
                        Press(Scene.Player, EKeys::Down);
                    }
                    return EStepResult::Waiting;
                }
                case Phase::PartyTurn:
                    break;
            }

            const int32 Warrior = Battle.GetActingMember();
            Turns |= 1u << Warrior;
            int32 PartyDamage = 0;
            int32 MostMissing = 0;
            int32 Living = 0;
            bool bFallen = false;
            for (int32 Member = 0; Member < 5; ++Member)
            {
                const int32 Health = Battle.GetMemberHealth(Member);
                const int32 Missing = Battle.GetMemberMaxHealth(Member) - Health;
                PartyDamage += Missing;
                Living += Health > 0 ? 1 : 0;
                MostMissing = Health > 0 ? FMath::Max(Missing, MostMissing) : MostMissing;
                bFallen |= Health == 0;
            }

            Command Desired = Command::Strike;
            const int32 ShieldRound = bHeart ? 5 : 2;
            const bool bCanShield = Round == ShieldRound && Battle.GetMemberHealth(1) > 0 && Battle.HasTechniqueCharge(1);
            const bool bCanInterrupt = bHeart && bSurge && Battle.GetMemberHealth(2) > 0 && Battle.HasTechniqueCharge(2);
            const bool bProtectedSurge = bCanShield || bCanInterrupt || Round == InterruptedRound || Round == ShieldedRound;
            const bool bCanFinishHeart = bHeart && Battle.GetEnemyHealthAt(1) == 0 && Battle.GetEnemyHealthAt(2) == 0 &&
                Battle.GetEnemyHealth() <= 8 * Living;
            const bool bUseHammer = bSurge || (!bHeart && Battle.GetEnemyHealthAt(1) > 0);
            if (Warrior == 0 || Warrior == 3 || (Warrior == 2 && bUseHammer) ||
                (Warrior == 1 && Round == ShieldRound) || (Warrior == 4 && (bFallen || PartyDamage >= 22)))
            {
                if (Battle.HasTechniqueCharge(Warrior))
                {
                    Desired = Command::Technique;
                }
            }
            if (Desired == Command::Strike && bSurge && !bProtectedSurge && !bCanFinishHeart)
            {
                Desired = Command::Guard;
            }
            else if (Desired == Command::Strike && MostMissing >= 16 && Battle.GetSalves() > 0 && (Warrior == 1 || Warrior == 4))
            {
                Desired = Command::Mend;
            }
            const Command Current = Battle.GetSelectedCommand();
            if (Warrior == 1 && Desired == Command::Technique && Current == Desired)
            {
                ShieldedRound = Round;
            }
            const FKey Key = Desired == Current ? EKeys::E
                : (Desired == Command::Technique && Current == Command::Strike ? EKeys::Up : EKeys::Down);
            Press(Scene.Player, Key);
            return EStepResult::Waiting;
        }, 300.0);
        Key(TEXT("Claim rewards for ") + Id.ToString(), EKeys::E);
        Expect(TEXT("Persist victory, pay the rewards and open the physical passage"), [this, Id](const FScene& Scene)
        {
            const AABPartyBattleEncounter* Encounter = Scene.Encounter(Id);
            return Encounter && Scene.Player.HasClearedPartyEncounter(Id) && FinaleGateIsOpen(Scene, Id, true) &&
                Scene.Player.GetPartyGold() == GoldBeforeBoss + Encounter->GoldReward &&
                Scene.Player.GetPartyExperience() > ExperienceBeforeBoss && Scene.Player.GetViewTarget() == &Scene.Pawn;
        });
    }

    void EquipOathguard()
    {
        Key(TEXT("Open the party equipment menu"), EKeys::I);
        Expect(TEXT("Offer the earned Oathguard in the party inventory"), [](const FScene& Scene)
        {
            return Scene.Player.IsEquipmentOpen() && !Scene.Player.IsShopping() &&
                Scene.Player.OwnsGear(TEXT("frostheim.oathguard")) && Scene.Player.GetGearWarrior() == 0;
        });
        Key(TEXT("Select God Being for Oathguard"), EKeys::Left);
        Add(TEXT("Equip the Oathguard coat using the inventory"), [this](const FScene& Scene)
        {
            const FName GodBeing(TEXT("GodBeing"));
            const FName Coat(TEXT("frostheim.oathguard"));
            if (Scene.Player.GetGearWarrior() != 4)
            {
                return Fail(TEXT("The gear menu did not select God Being"));
            }
            if (Scene.Player.GetEquippedGear(GodBeing, false) == Coat)
            {
                return EStepResult::Done;
            }
            const TArray<const FABGearItem*> Items = Scene.Player.GetGearMenuItems();
            if (!Items.IsValidIndex(Scene.Player.GetGearCursor()))
            {
                return Fail(TEXT("The gear cursor was outside the inventory"));
            }
            Press(Scene.Player, Items[Scene.Player.GetGearCursor()]->Id == Coat ? EKeys::Enter : EKeys::Down);
            return EStepResult::Waiting;
        });
        Key(TEXT("Close the party equipment menu"), EKeys::I);
    }

    void BuildFinaleSteps()
    {
        using namespace Finale;
        if (Mode == TEXT("Return"))
        {
            Arrive(Cloudhaven, TEXT("Skyreach.FromSolkaris"));
            Expect(TEXT("Resume the completed campaign in Cloudhaven"), HasFinaleRewards);
            FinishFinaleReturn();
            return;
        }
        if (Mode == TEXT("Reload"))
        {
            Arrive(Crucible, TEXT("DefaultArrival"));
            Expect(TEXT("Restore campaign discoveries, boss clears, gear and daylight from disk"), [](const FScene& Scene)
            {
                return HasFinaleRewards(Scene) && DawnBeaconIsLit(Scene, true) && FinaleGateIsOpen(Scene, Heart, true);
            });
            return;
        }
        if (Mode == TEXT("Finish"))
        {
            Arrive(Crucible, TEXT("DefaultArrival"));
            Expect(TEXT("Resume the existing campaign before the Calamity Heart"), [](const FScene& Scene)
            {
                return Scene.Player.HasDiscovered(Vows) && !Scene.Player.HasClearedPartyEncounter(Heart) &&
                    !Scene.Player.HasDiscovered(Ending);
            });
            FinishFinaleRoute();
            return;
        }

        Arrive(Nerathis::Sanctum, TEXT("DefaultArrival"));
        Expect(TEXT("Start with a fresh finale slot"), [](const FScene& Scene) { return !Scene.Player.HasDiscovered(Nerathis::Lens); });
        Use(TEXT("Challenge the Abyssal Custodian"), EInteraction::Seal, Nerathis::Custodian, EKeys::E);
        SurgeBossToResult();
        Key(TEXT("Claim the Custodian's reward"), EKeys::E);
        CheckLockedFinaleExit(TEXT("sanctum.to-frostheim"));
        ReadNerathisEntry(TEXT("Recover the signal lens"), Nerathis::Lens);
        Travel(TEXT("sanctum.to-frostheim"), Snowline, TEXT("Frostheim.FromNerathis"));
        Capture(TEXT("SnowlinePass.png"));
        Travel(TEXT("snowline.to-ridgehold"), Ridgehold, TEXT("Ridgehold.FromSnowline"));
        CheckLockedFinaleExit(TEXT("ridgehold.to-vault"));
        Talk(Keeper);
        Travel(TEXT("ridgehold.to-vault"), Glacier, TEXT("GlacierVault.FromRidgehold"));
        FinaleBoss(Dragon, 1, TEXT("FrostboundDragon.png"));
        CheckLockedFinaleExit(TEXT("frostheim.to-skyreach"));
        ReadNerathisEntry(TEXT("Record the first oath"), FirstOath);
        Travel(TEXT("frostheim.to-skyreach"), Cloudhaven, TEXT("Skyreach.FromFrostheim"));
        Capture(TEXT("CloudhavenLanding.png"));
        FinaleBoss(Warden, 3, TEXT("StormWarden.png"));
        CheckLockedFinaleExit(TEXT("skyreach.to-solkaris"));
        ReadNerathisEntry(TEXT("Read the windward oath"), WindwardOath);
        Travel(TEXT("skyreach.to-solkaris"), Works, TEXT("Solkaris.FromSkyreach"));
        ReadNerathisEntry(TEXT("Set the diagnostics bypass"), Switchboard);
        FinaleBoss(Engine, 2, TEXT("ResonanceEngine.png"));
        CheckLockedFinaleExit(TEXT("solkaris.to-kenzora"));
        ReadNerathisEntry(TEXT("Record the five-channel ledger"), Ledger);
        Travel(TEXT("solkaris.to-kenzora"), Bells, TEXT("Kenzora.FromSolkaris"));
        Talk(Bellkeeper);
        FinaleBoss(Oathkeeper, 3, TEXT("TempleOathkeeper.png"));
        CheckLockedFinaleExit(TEXT("kenzora.to-ashlands"));
        ReadNerathisEntry(TEXT("Listen to the five vows"), Vows);
        Travel(TEXT("kenzora.to-ashlands"), Crucible, TEXT("Ashlands.FromKenzora"));
        WalkIntoAmbush(TEXT("ashlands.grey-ford"), FVector(-917, -473, 95), TEXT("GreyFordAmbush.png"));
        FinishFinaleRoute();
    }

    void FinishFinaleRoute()
    {
        using namespace Finale;
        EquipOathguard();
        FinaleBoss(Heart, 3, TEXT("CalamityHeart.png"));
        ReadNerathisEntry(TEXT("Release the five channel locks"), Relay);
        Expect(TEXT("Keep the eclipse until all five reach the beacon"), [this](const FScene& Scene)
        {
            GoldBeforeBoss = Scene.Player.GetPartyGold();
            return DawnBeaconIsLit(Scene, false) && !Scene.Player.OwnsGear(Mail);
        });
        Talk(Ending);
        Expect(TEXT("Break the cycle and pay the ending rewards exactly once"), [this](const FScene& Scene)
        {
            return HasFinaleRewards(Scene) && DawnBeaconIsLit(Scene, true) && Scene.Player.GetPartyGold() == GoldBeforeBoss + 180;
        });
        Capture(TEXT("TheDawnBeacon.png"));
        Travel(TEXT("ashlands.to-kenzora"), Bells, TEXT("Kenzora.FromAshlands"));
        Travel(TEXT("kenzora.to-solkaris"), Works, TEXT("Solkaris.FromKenzora"));
        Travel(TEXT("solkaris.to-skyreach"), Cloudhaven, TEXT("Skyreach.FromSolkaris"));
        FinishFinaleReturn();
    }

    void FinishFinaleReturn()
    {
        using namespace Finale;
        Travel(TEXT("skyreach.to-frostheim"), Glacier, TEXT("Frostheim.FromSkyreach"));
        Travel(TEXT("vault.to-ridgehold"), Ridgehold, TEXT("Ridgehold.FromVault"));
        Travel(TEXT("ridgehold.to-snowline"), Snowline, TEXT("Snowline.FromRidgehold"));
        Travel(TEXT("frostheim.to-nerathis"), Nerathis::Sanctum, TEXT("LanternSanctum.FromFrostheim"));
        Expect(TEXT("Retain the complete campaign state after the return journey"), HasFinaleRewards);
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
                Spec->LogPrefix,
                *Mode, bPIE ? TEXT("PIE") : TEXT("Game"), Arrivals, TotalWalkCm);
            FinishRun(bPIE, *Spec, Mode, true);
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
                    Spec->LogPrefix, *Step.Label);
                ++StepIndex;
                StepStarted = Now;
                bWalking = false;
                return true;
            }
        }
        if (!Error.IsEmpty() || Now - StepStarted > Step.TimeoutSeconds)
        {
            UE_LOG(LogTemp, Error, TEXT("%s_FAILED %s | %s | pawn=%s"),
                Spec->LogPrefix,
                *Step.Label, Error.IsEmpty() ? TEXT("Timed out") : *Error,
                Pawn ? *Pawn->GetActorLocation().ToCompactString() : TEXT("missing"));
            FinishRun(bPIE, *Spec, Mode, false);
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
    const FChapterSpec* Spec = nullptr;
    for (const FChapterSpec& Candidate : Chapters)
    {
        if (FParse::Value(FCommandLine::Get(), Candidate.Flag, Mode))
        {
            Spec = &Candidate;
            break;
        }
    }
    if (!Spec)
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
    const bool bRun = Mode == TEXT("Run") && (Spec->Chapter == EChapter::Fall || Level == Spec->RunMap);
    const bool bMenu = Spec->Chapter == EChapter::Opening && Mode == TEXT("Menu") && Level == Spec->RunMap;
    const bool bReload = Mode == TEXT("Reload") && Level == Spec->ReloadMap;
    const bool bFinish = Spec->Chapter == EChapter::Finale && Mode == TEXT("Finish") && Level == Spec->ReloadMap;
    const bool bReturn = Spec->Chapter == EChapter::Finale && Mode == TEXT("Return") && Level == Finale::Cloudhaven;
    if (!bRun && !bMenu && !bReload && !bFinish && !bReturn)
    {
        UE_LOG(LogTemp, Error, TEXT("%s_FAILED use Run in %s or %s in %s"),
            Spec->LogPrefix, Spec->RunMap, Spec->Chapter == EChapter::Finale ? TEXT("Reload/Finish") : TEXT("Reload"),
            Spec->ReloadMap);
        if (Spec->Chapter == EChapter::Finale)
        {
            UE_LOG(LogTemp, Display, TEXT("Return starts at Cloudhaven with ?Arrival=Skyreach.FromSolkaris."));
        }
        FinishRun(World.WorldType == EWorldType::PIE, *Spec, Mode, false);
        return;
    }
    const TSharedRef<FQuestRun> Test = MakeShared<FQuestRun>();
    ActiveRun = Test;
    Test->World = &World;
    Test->Instance = World.GetGameInstance();
    Test->Mode = Mode;
    Test->bPIE = World.WorldType == EWorldType::PIE;
    Test->Spec = Spec;
    Test->bCapture = FParse::Param(FCommandLine::Get(), Spec->CaptureFlag);
    switch (Spec->Chapter)
    {
        case EChapter::Catacombs: Test->BuildSteps(); break;
        case EChapter::Tidebreak: Test->BuildTidebreakSteps(); break;
        case EChapter::Nerathis: Test->BuildNerathisSteps(); break;
        case EChapter::Finale: Test->BuildFinaleSteps(); break;
        case EChapter::Opening: Test->BuildOpeningSteps(); break;
        case EChapter::Guardian: Test->BuildGuardianSteps(); break;
        case EChapter::Fall: Test->BuildFallSteps(); break;
        case EChapter::Title: Test->BuildTitleSteps(); break;
        case EChapter::Equipment: Test->BuildEquipmentComparisonSteps(); break;
        case EChapter::Dialogue: Test->BuildDialogueHistorySteps(); break;
    }
    FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
        [Test](float) { return Test->Tick(); }));
#endif
}
