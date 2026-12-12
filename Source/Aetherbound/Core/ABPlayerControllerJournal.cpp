#include "ABPlayerController.h"

#include "../Audio/ABAudioSubsystem.h"
#include "../Movement/ABExplorer.h"
#include "../World/ABBuildingSaveGame.h"
#include "../World/ABDiscoveryMarker.h"
#include "../World/ABDiscoveryPresentation.h"
#include "Components/InputComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PawnMovementComponent.h"
#include "InputCoreTypes.h"

#define LOCTEXT_NAMESPACE "ABExplorationJournal"

const FName AABPlayerController::IronreachPageId(TEXT("quest.ironreach.last-train"));
const FName AABPlayerController::TidebreakPageId(TEXT("quest.tidebreak.two-lights"));
const FName AABPlayerController::NerathisPageId(TEXT("quest.nerathis.lantern-below"));
const FName AABPlayerController::CalamityPageId(TEXT("quest.calamity.the-fivefold-oath"));

namespace
{
struct FTrailClue
{
    FName Id;
    FABDiscoveryEntry Page;
};

bool IsCalamityRegion(const FString& Map)
{
    return Map.StartsWith(TEXT("/Game/Aetherbound/World/Frostheim/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Skyreach/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Solkaris/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Kenzora/")) ||
        Map.StartsWith(TEXT("/Game/Aetherbound/World/Ashlands/"));
}

const TArray<FTrailClue>& GetEldervaleTrail()
{
    static const TArray<FTrailClue> Trail = {
        {TEXT("eldervale.elderboom.roadstone"),
            {LOCTEXT("Roadstone", "Elderboom roadstone"), LOCTEXT("Elderboom", "Elderboom Village"),
             LOCTEXT("RoadstoneClue", "Follow the village road to the signed Whisperwood trail and look for the carved stone beside it.")}},
        {TEXT("eldervale.whisperwood.birch-trail"),
            {LOCTEXT("BirchTrail", "Birch trail marker"), LOCTEXT("Whisperwood", "Whisperwood Forest"),
             LOCTEXT("BirchTrailClue", "Look among the birches beyond Whisperwood's arrival from Elderboom.")}},
        {TEXT("eldervale.faymere.ferry"),
            {LOCTEXT("Ferry", "Ferry tally"), LOCTEXT("Faymere", "Faymere River Village"),
             LOCTEXT("FerryClue", "Follow Faymere's west bank toward the road to Highcrest.")}},
        {TEXT("eldervale.highcrest.terrace"),
            {LOCTEXT("Terrace", "Terrace inscription"), LOCTEXT("Highcrest", "Highcrest Capital"),
             LOCTEXT("TerraceClue", "Climb the Marble Stair and look beside the monument in Terrace Plaza.")}},
    };
    return Trail;
}
}

void AABPlayerController::SetupInputComponent()
{
    Super::SetupInputComponent();
    if (!InputComponent)
    {
        return;
    }

    auto BindKey = [this](const FKey& Key, void (AABPlayerController::*Handler)())
    {
        InputComponent->BindKey(Key, IE_Pressed, this, Handler).bConsumeInput = false;
    };
    BindKey(EKeys::J, &AABPlayerController::ToggleJournal);
    BindKey(EKeys::Gamepad_Special_Left, &AABPlayerController::ToggleJournal);
    BindKey(EKeys::P, &AABPlayerController::ToggleRoutePing);
    BindKey(EKeys::Gamepad_LeftTrigger, &AABPlayerController::ToggleRoutePing);
    BindKey(EKeys::PageUp, &AABPlayerController::PreviousJournalPage);
    BindKey(EKeys::PageDown, &AABPlayerController::NextJournalPage);
    BindKey(EKeys::Gamepad_LeftShoulder, &AABPlayerController::PreviousJournalPage);
    BindKey(EKeys::Gamepad_RightShoulder, &AABPlayerController::NextJournalPage);
    BindKey(EKeys::F, &AABPlayerController::AnalyzeBattleTarget);
    BindKey(EKeys::Gamepad_FaceButton_Top, &AABPlayerController::AnalyzeBattleTarget);
    BindKey(EKeys::R, &AABPlayerController::RestAtWaystation);
    BindKey(EKeys::Gamepad_FaceButton_Top, &AABPlayerController::RestAtWaystation);
    BindKey(EKeys::Tab, &AABPlayerController::ToggleFieldSelection);
    BindKey(EKeys::Gamepad_Special_Right, &AABPlayerController::OpenCampaignMenu);
    BindKey(EKeys::M, &AABPlayerController::OpenCampaignMenu);
    BindKey(EKeys::I, &AABPlayerController::ToggleEquipment);
    BindKey(EKeys::Q, &AABPlayerController::ToggleGearHand);
    BindKey(EKeys::Left, &AABPlayerController::PreviousGearWarrior);
    BindKey(EKeys::Right, &AABPlayerController::NextGearWarrior);
    BindKey(EKeys::Gamepad_DPad_Left, &AABPlayerController::PreviousGearWarrior);
    BindKey(EKeys::Gamepad_DPad_Right, &AABPlayerController::NextGearWarrior);
    BindKey(EKeys::Gamepad_RightThumbstick, &AABPlayerController::ToggleEquipment);
    BindKey(EKeys::Up, &AABPlayerController::PreviousPartyOption);
    BindKey(EKeys::Gamepad_DPad_Up, &AABPlayerController::PreviousPartyOption);
    BindKey(EKeys::Down, &AABPlayerController::NextPartyOption);
    BindKey(EKeys::Gamepad_DPad_Down, &AABPlayerController::NextPartyOption);
    BindKey(EKeys::Enter, &AABPlayerController::ConfirmPartyOption);
    BindKey(EKeys::Escape, &AABPlayerController::CancelFieldSelection);
    BindKey(EKeys::Gamepad_FaceButton_Right, &AABPlayerController::CancelFieldSelection);
}

bool AABPlayerController::IsJournalAvailable() const
{
    if (const UWorld* World = GetWorld())
    {
        const FString Package = UWorld::RemovePIEPrefix(World->GetOutermost()->GetName());
        return Package.StartsWith(TEXT("/Game/Aetherbound/World/Eldervale/")) ||
            Package.StartsWith(TEXT("/Game/Aetherbound/World/Ironreach/")) ||
            Package.StartsWith(TEXT("/Game/Aetherbound/World/Underdeep/")) ||
            Package.StartsWith(TEXT("/Game/Aetherbound/World/Ashara/")) ||
            Package.StartsWith(TEXT("/Game/Aetherbound/World/Verdanth/")) ||
            Package.StartsWith(TEXT("/Game/Aetherbound/World/Tidebreak/")) ||
            Package.StartsWith(TEXT("/Game/Aetherbound/World/Nerathis/")) ||
            IsCalamityRegion(Package) ||
            Package.StartsWith(TEXT("/Game/Aetherbound/World/Overworld/"));
    }
    return false;
}

AABDiscoveryMarker* AABPlayerController::FindDiscovery() const
{
    const APawn* Explorer = GetPawn();
    if (!Explorer || !IsJournalAvailable())
    {
        return nullptr;
    }

    TArray<AActor*> Overlaps;
    Explorer->GetOverlappingActors(Overlaps, AABDiscoveryMarker::StaticClass());
    AABDiscoveryMarker* Nearest = nullptr;
    double NearestDistance = TNumericLimits<double>::Max();
    for (AActor* Actor : Overlaps)
    {
        AABDiscoveryMarker* Marker = CastChecked<AABDiscoveryMarker>(Actor);
        const double Distance = FVector::DistSquared(Explorer->GetActorLocation(), Marker->GetActorLocation());
        if (!Marker->DiscoveryId.IsNone() && !Marker->Entry.Title.IsEmpty() &&
            (!Marker->bSingleUse || !HasDiscovered(Marker->DiscoveryId)) &&
            (Marker->RequiredClear.IsNone() || HasClearedPartyEncounter(Marker->RequiredClear)) &&
            (Marker->RequiredDiscovery.IsNone() || HasDiscovered(Marker->RequiredDiscovery)) &&
            (Distance < NearestDistance ||
             (Nearest && Distance == NearestDistance && Marker->DiscoveryId.LexicalLess(Nearest->DiscoveryId))))
        {
            Nearest = Marker;
            NearestDistance = Distance;
        }
    }
    return Nearest;
}

bool AABPlayerController::HasDiscovered(FName DiscoveryId) const
{
    return BuildingSave && BuildingSave->Discoveries.Contains(DiscoveryId);
}

int32 AABPlayerController::GetDiscoveryCount() const
{
    return BuildingSave ? BuildingSave->Discoveries.Num() : 0;
}

int32 AABPlayerController::GetEldervaleTrailCount() const
{
    int32 Count = 0;
    for (const FTrailClue& Clue : GetEldervaleTrail())
    {
        Count += HasDiscovered(Clue.Id) ? 1 : 0;
    }
    return Count;
}

int32 AABPlayerController::GetEldervaleTrailTotal() const
{
    return GetEldervaleTrail().Num();
}

FName AABPlayerController::GetJournalSelection() const
{
    return JournalPages.IsValidIndex(JournalPageIndex) ? JournalPages[JournalPageIndex] : NAME_None;
}

const FABDiscoveryEntry* AABPlayerController::GetJournalEntry() const
{
    return FindJournalEntry(GetJournalSelection());
}

const FABDiscoveryEntry* AABPlayerController::FindJournalEntry(FName Selection) const
{
    if (Selection == CourierPageId)
    {
        return GetCourierPage();
    }
    if (Selection == CatacombsPageId)
    {
        return GetCatacombsPage();
    }
    if (Selection == IronreachPageId)
    {
        return GetIronreachPage();
    }
    if (Selection == TidebreakPageId)
    {
        return GetTidebreakPage();
    }
    if (Selection == NerathisPageId)
    {
        return GetNerathisPage();
    }
    if (Selection == CalamityPageId)
    {
        return GetCalamityPage();
    }
    if (BuildingSave)
    {
        if (const FABDiscoveryEntry* Discovered = BuildingSave->Discoveries.Find(Selection))
        {
            return Discovered;
        }
    }

    const FTrailClue* Clue = GetEldervaleTrail().FindByPredicate([Selection](const FTrailClue& Entry)
    {
        return Entry.Id == Selection;
    });
    return Clue ? &Clue->Page : nullptr;
}

const FABDiscoveryEntry* AABPlayerController::GetNerathisPage() const
{
    static const FText Title = LOCTEXT("LanternBelow", "The Lantern Below");
    static const FABDiscoveryEntry Complete{Title, LOCTEXT("NerathisComplete", "Nerathis Survey Camp"),
        LOCTEXT("NerathisCompleteDetails", "The signal lens is recorded. Take the lower causeway alongside the dais to find the thawshaft, or return to the survey camp.")};
    static const FABDiscoveryEntry Lens{Title, LOCTEXT("NerathisLens", "Lantern Sanctum"),
        LOCTEXT("NerathisLensDetails", "The Custodian's floodgate is open. Examine the lens at the far end of the sanctum.")};
    static const FABDiscoveryEntry Custodian{Title, LOCTEXT("NerathisCustodian", "Lantern Sanctum"),
        LOCTEXT("NerathisCustodianDetails", "Follow the sluice register into the sanctum and defeat the Abyssal Custodian to reach the lens.")};
    static const FABDiscoveryEntry Register{Title, LOCTEXT("NerathisRegister", "Drowned Vestibule"),
        LOCTEXT("NerathisRegisterDetails", "Descend through the wreck gate and read the register in the counterweight gallery.")};
    static const FABDiscoveryEntry Sluice{Title, LOCTEXT("NerathisSluice", "Wreck Landing"),
        LOCTEXT("NerathisSluiceDetails", "The inscription gives the release sequence. Use the brass sluice beside the wreck gate.")};
    if (HasDiscovered(TEXT("nerathis.sanctum.signal-lens"))) { return &Complete; }
    if (HasClearedPartyEncounter(TEXT("nerathis.sanctum.abyssal-custodian"))) { return &Lens; }
    if (HasDiscovered(TEXT("nerathis.vestibule.sluice-register"))) { return &Custodian; }
    if (HasDiscovered(TEXT("nerathis.wreck-landing.gate-sluice"))) { return &Register; }
    return HasDiscovered(TEXT("nerathis.wreck-landing.submerged-gate")) ? &Sluice : nullptr;
}

const FABDiscoveryEntry* AABPlayerController::GetCalamityPage() const
{
    static const FText Title = LOCTEXT("CalamityQuest", "The Fivefold Oath");
    static const FTrailClue Stages[] = {
        {TEXT("ashlands.calamity-resolved"), {Title, LOCTEXT("DawnBeaconComplete", "Dawn Beacon"),
            LOCTEXT("CalamityComplete", "The dawn beacon is lit. All five came home from the crucible, and the five-generation calamity is over.")}},
        {TEXT("ashlands.eclipse-crucible.heart-stilled"), {Title, LOCTEXT("DawnBeacon", "Dawn Beacon"),
            LOCTEXT("CalamityDawn", "The five locks are open. Gather the warriors at the beacon beyond the crucible to see the first dawn.")}},
        {TEXT("kenzora.five-vows"), {Title, LOCTEXT("EclipseCrucible", "Eclipse Crucible"),
            LOCTEXT("CalamityAshlands", "Cross into the Ashlands. Defeat the Calamity Heart and release the five channel locks beyond it.")}},
        {TEXT("solkaris.resonance-ledger"), {Title, LOCTEXT("KenzoraBellRoad", "Bell Road"),
            LOCTEXT("CalamityKenzora", "Take the eastern road to Kenzora. Speak to Bellkeeper Aya and seek the Five Vows beyond their guardian.")}},
        {TEXT("skyreach.windward-oath"), {Title, LOCTEXT("SolkarisWorks", "Resonance Works"),
            LOCTEXT("CalamitySolkaris", "Cross to Solkaris. Inspect the switchboard, overcome the Resonance Engine and recover the ledger.")}},
        {TEXT("frostheim.glacier-vault.first-oath"), {Title, LOCTEXT("SkyreachCloudhaven", "Cloudhaven"),
            LOCTEXT("CalamitySkyreach", "Take the windshaft to Skyreach. Cross the suspended walks, defeat the Storm Warden and read the Windward Oath.")}},
        {TEXT("frostheim.ridgehold.keeper"), {Title, LOCTEXT("FrostheimVault", "Glacier Vault"),
            LOCTEXT("CalamityFrostheimVault", "Enter the Glacier Vault beyond Ridgehold. Defeat its guardian and read the First Oath.")}},
        {TEXT("nerathis.sanctum.signal-lens"), {Title, LOCTEXT("FrostheimRidgehold", "Snowline Pass and Ridgehold"),
            LOCTEXT("CalamityFrostheim", "Follow the thawshaft out of the Lantern Sanctum. Show the lens record to Keeper Astrid at Ridgehold.")}},
    };
    for (const FTrailClue& Stage : Stages)
    {
        if (HasDiscovered(Stage.Id))
        {
            return &Stage.Page;
        }
    }
    return nullptr;
}

const FABDiscoveryEntry* AABPlayerController::GetTidebreakPage() const
{
    static const FText Title = LOCTEXT("TidebreakQuest", "Two Lights at High Tide");
    static const FABDiscoveryEntry Complete{Title, LOCTEXT("TidebreakComplete", "Nerathis   |   Complete"),
        LOCTEXT("TidebreakCompleteDetails", "The second light came from behind the sealed gate. The return packet waits at the wreck dock.")};
    static const FABDiscoveryEntry Cross{Title, LOCTEXT("TidebreakCross", "Pilots' Quay and Nerathis"),
        LOCTEXT("TidebreakCrossDetails", "Board the pilot's packet and follow the wreck shore to the submerged gate.")};
    static const FABDiscoveryEntry Claim{Title, LOCTEXT("TidebreakClaim", "Pilots' Quay"),
        LOCTEXT("TidebreakClaimDetails", "The Warden has fallen. Claim passage from the pilot beyond the bastion.")};
    static const FABDiscoveryEntry Warden{Title, LOCTEXT("TidebreakWarden", "Warden's Bastion"),
        LOCTEXT("TidebreakWardenDetails", "The chart points below Nerathis. Defeat the Warden to release the boats at the pilots' quay.")};
    static const FABDiscoveryEntry Beacon{Title, LOCTEXT("TidebreakBeacon", "Beacon Observatory"),
        LOCTEXT("TidebreakBeaconDetails", "Cross Tideglass Marsh and Wreckwater Cove. Read the Beacon Observatory log and compare it with Sera's bearings.")};
    static const FABDiscoveryEntry Sera{Title, LOCTEXT("TidebreakSera", "Netmakers' Square, Driftmarket"),
        LOCTEXT("TidebreakSeraDetails", "You found the beacon keeper's bearings. Ask Tidekeeper Sera in Driftmarket for the chart that records the same signals.")};
    if (HasDiscovered(TEXT("nerathis.wreck-landing.submerged-gate"))) { return &Complete; }
    if (HasDiscovered(TEXT("tidebreak.breakwater-citadel.passage"))) { return &Cross; }
    if (HasClearedPartyEncounter(TEXT("tidebreak.breakwater-citadel.breakwater-warden"))) { return &Claim; }
    if (HasDiscovered(TEXT("tidebreak.breakwater-citadel.matched-signals"))) { return &Warden; }
    if (HasDiscovered(TEXT("tidebreak.driftmarket.tidekeeper"))) { return &Beacon; }
    return HasDiscovered(TEXT("tidebreak.breakwater-citadel.signal")) ? &Sera : nullptr;
}

const FABDiscoveryEntry* AABPlayerController::GetIronreachPage() const
{
    const FText Title = LOCTEXT("LastTrain", "The Last Train to Meridian");
    static const FTrailClue Steps[] = {
        {TEXT("ironreach.far-side-observatory.relay-chart"),
            {Title, LOCTEXT("FarSideComplete", "Far-Side Observatory   |   Complete"),
             LOCTEXT("RelayComplete", "The five recovered the far-side relay chart and confirmed that the signal continued beyond the observatory.")}},
        {TEXT("ironreach.far-side-outpost.crew-directions"),
            {Title, LOCTEXT("FarSideRuin", "Far-Side Observatory"),
             LOCTEXT("FollowCrewDirections", "Follow the crew's route from the railway outpost to the abandoned observatory. Recover its relay chart.")}},
        {TEXT("ironreach.meridian.alignment-council"),
            {Title, LOCTEXT("FarSideRoad", "Far-Side Rail Route"),
             LOCTEXT("CouncilComplete", "Take the far-side route from Meridian and ask the railway crew where to find the second observatory. The supply shop in Rivet Market has reopened.")}},
        {TEXT("ironreach.meridian.eclipse-chart"),
            {Title, LOCTEXT("MeridianObjective", "Meridian Observatory"),
             LOCTEXT("CompareAtTelescope", "Gather the five by the telescope and compare Crownfall's tablet with the chart.")}},
        {TEXT("ironreach.boiler-tunnels.pressure-restored"),
            {Title, LOCTEXT("StormrailObjective", "Stormrail Station"),
             LOCTEXT("BoardMeridian", "The Meridian service has reopened. Board at Stormrail, then climb to the chart room. The maintenance door also leads back to Brassport.")}},
        {TEXT("ironreach.foundry.return-line"),
            {Title, LOCTEXT("BoilerObjective", "Boiler Tunnels"),
             LOCTEXT("FollowReturnLine", "The return line leads into the Boiler Tunnels. Find the pressure regulator there and restore service.")}},
        {TEXT("ironreach.foundry.pressure-hold"),
            {Title, LOCTEXT("BoilerObjective", "Boiler Tunnels"),
             LOCTEXT("TraceBoiler", "Check the return-line gauge below the foundry catwalk. Follow the marked line into the Boiler Tunnels and use the regulator. The old inspection passage is optional.")}},
        {TEXT("ironreach.rivet-market.worker-briefing"),
            {Title, LOCTEXT("FoundryObjective", "Ironreach Foundry"),
             LOCTEXT("FindDispatchHold", "Read the pressure report on the foundry catwalk, then check the return line on the shop floor.")}},
        {TEXT("ironreach.rivet-market.worker-account"),
            {Title, LOCTEXT("RivetObjective", "Rivet Market"),
             LOCTEXT("FollowWorker", "Ask riveter Pell at the dispatch speaking tube, or check the pressure report at Ironreach Foundry.")}},
    };
    for (const FTrailClue& Step : Steps)
    {
        if (HasDiscovered(Step.Id))
        {
            return &Step.Page;
        }
    }
    const UWorld* World = GetWorld();
    static const FABDiscoveryEntry FirstStop = {
        Title, LOCTEXT("RivetObjective", "Rivet Market"),
        LOCTEXT("SpeakToRiveter", "Take Brassport's freight gate to Rivet Market. Ask riveter Pell at the dispatch speaking tube why service to Meridian stopped.")
    };
    return World && UWorld::RemovePIEPrefix(World->GetOutermost()->GetName()).StartsWith(
        TEXT("/Game/Aetherbound/World/Ironreach/")) ? &FirstStop : nullptr;
}

void AABPlayerController::RefreshDiscoveryPresentations()
{
    for (AABDiscoveryPresentation* Presentation : TActorRange<AABDiscoveryPresentation>(GetWorld()))
    {
        Presentation->ApplyState(!Presentation->DiscoveryId.IsNone() && HasDiscovered(Presentation->DiscoveryId));
    }
}

void AABPlayerController::ReadDiscovery(const AABDiscoveryMarker& Marker)
{
    if (!BuildingSave)
    {
        return;
    }
    const bool bNewDiscovery = !HasDiscovered(Marker.DiscoveryId);
    if (bNewDiscovery)
    {
        BuildingSave->Discoveries.Add(Marker.DiscoveryId, Marker.Entry);
        bExplorationSaveDirty = true;
        RefreshDiscoveryPresentations();
    }
    FlushExplorationSave();
    OpenJournal(Marker.DiscoveryId);
    if (bNewDiscovery && bJournalOpen)
    {
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->PlayDiscovery(Marker.DiscoveryId, Marker.GetActorLocation());
        }
    }
}

void AABPlayerController::CollectJournalPages(TArray<FName>& Pages, FName& Selection) const
{
    Pages.Reset();
    for (const FTrailClue& Clue : GetEldervaleTrail())
    {
        Pages.Add(Clue.Id);
    }
    if (BuildingSave)
    {
        TArray<FName> Optional;
        BuildingSave->Discoveries.GetKeys(Optional);
        Optional.Sort(FNameLexicalLess());
        for (const FName Id : Optional)
        {
            Pages.AddUnique(Id);
        }
    }
    if (GetCourierPage())
    {
        Pages.Add(CourierPageId);
    }
    if (GetCatacombsPage())
    {
        Pages.Add(CatacombsPageId);
    }
    const bool bSelectMainQuest = Selection.IsNone();
    if (GetIronreachPage())
    {
        Pages.Add(IronreachPageId);
        if (Selection.IsNone())
        {
            Selection = IronreachPageId;
        }
    }
    if (GetTidebreakPage())
    {
        Pages.Add(TidebreakPageId);
        if (bSelectMainQuest)
        {
            Selection = TidebreakPageId;
        }
    }
    if (GetNerathisPage())
    {
        Pages.Add(NerathisPageId);
        const UWorld* World = GetWorld();
        if (bSelectMainQuest && World && UWorld::RemovePIEPrefix(World->GetOutermost()->GetName()).StartsWith(
            TEXT("/Game/Aetherbound/World/Nerathis/")))
        {
            Selection = NerathisPageId;
        }
    }
    if (GetCalamityPage())
    {
        Pages.Add(CalamityPageId);
        const UWorld* World = GetWorld();
        if (bSelectMainQuest && World && IsCalamityRegion(UWorld::RemovePIEPrefix(World->GetOutermost()->GetName())))
        {
            Selection = CalamityPageId;
        }
    }
}

void AABPlayerController::OpenJournal(FName Selection)
{
    if (!IsLocalController() || bJournalOpen || IsPartyInputModal() || !IsJournalAvailable())
    {
        return;
    }
    CollectJournalPages(JournalPages, Selection);
    JournalPageIndex = FMath::Max(0, JournalPages.IndexOfByKey(Selection));
    bJournalOpen = true;
    SetIgnoreMoveInput(true);
    StopMovement();
    if (AABExplorer* Explorer = Cast<AABExplorer>(GetPawn()))
    {
        Explorer->ReleaseMove();
        Explorer->GetMovementComponent()->StopMovementImmediately();
    }
}

void AABPlayerController::ToggleJournal()
{
    if (GetActiveOpeningGathering() || GetActiveResident())
    {
        OpenDialogueHistory();
        return;
    }
    if (!bJournalOpen)
    {
        OpenJournal(GetJournalSelection());
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this); Audio && bJournalOpen)
        {
            Audio->PlayEffect(TEXT("UI"), TEXT("basic_confirm"), {}, 0.26f);
        }
        return;
    }
    bJournalOpen = false;
    SetIgnoreMoveInput(false);
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->FinishDiscovery();
        Audio->PlayEffect(TEXT("UI"), TEXT("_cancel_"), {}, 0.22f);
    }
    FlushExplorationSave();
}

void AABPlayerController::PreviousJournalPage()
{
    if (bEquipmentOpen)
    {
        ToggleGearHand();
        return;
    }
    if (bJournalOpen && JournalPageIndex > 0)
    {
        --JournalPageIndex;
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->PlayEffect(TEXT("UI"), TEXT("basic_navigate"), {}, 0.21f);
        }
    }
}

void AABPlayerController::NextJournalPage()
{
    if (bJournalOpen && JournalPageIndex + 1 < JournalPages.Num())
    {
        ++JournalPageIndex;
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
        {
            Audio->PlayEffect(TEXT("UI"), TEXT("basic_navigate"), {}, 0.21f);
        }
    }
}

#undef LOCTEXT_NAMESPACE
