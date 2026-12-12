#include "ABPlayerController.h"

#include "ABExplorationMode.h"
#include "../Movement/ABExplorer.h"
#include "../Party/ABPartyBattleComponent.h"
#include "../Party/ABPartyInventory.h"
#include "../World/ABBuildingSaveGame.h"
#include "../World/ABWorldClock.h"
#include "CometforgeSubsystem.h"
#include "JRPGUIViewData.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "TimerManager.h"

#define LOCTEXT_NAMESPACE "ABManualSave"

namespace
{
constexpr TCHAR ManualArrivalOption[] = TEXT("ABManualArrival");

EJRPGLocationKind Classify(const FString& Map)
{
    const FName Level(*FPackageName::GetShortName(Map));
    static const TSet<FName> Wilderness = {
        TEXT("L_EldervaleOverworld"), TEXT("L_Whisperwood"), TEXT("L_DustgatePass"),
        TEXT("L_GlassDunes"), TEXT("L_CanopyRoad"), TEXT("L_VinewaterBasin"),
        TEXT("L_TideglassMarsh"), TEXT("L_SaltwindApproach"), TEXT("L_SnowlinePass"),
        TEXT("L_FarSideRoute"), TEXT("L_RelayDescent"), TEXT("L_BellRoad")
    };
    static const TSet<FName> Restricted = {
        TEXT("L_CoastalHometown"), TEXT("L_Elderboom"), TEXT("L_Faymere"), TEXT("L_Highcrest"),
        TEXT("L_HighcrestCastle"), TEXT("L_HighcrestKeep"), TEXT("L_Crownfall"),
        TEXT("L_ForgottenCatacombs"), TEXT("L_RivetMarket"), TEXT("L_Rainmarket"),
        TEXT("L_Driftmarket"), TEXT("L_Ridgehold"), TEXT("L_Cloudhaven"), TEXT("L_SaffronBazaar"),
        TEXT("L_PressureVault"), TEXT("L_GlacierVault"), TEXT("L_BoilerTunnels")
    };
    if (Wilderness.Contains(Level))
    {
        return EJRPGLocationKind::WildernessOrOverworld;
    }
    return Restricted.Contains(Level) ? EJRPGLocationKind::Town : EJRPGLocationKind::Unknown;
}

FJRPGSaveContext MakeContext(const AABPlayerController& Player)
{
    FJRPGSaveContext Context;
    const auto* Pawn = Cast<AABExplorer>(Player.GetPawn());
    Context.bInCombat = Player.GetPartyBattle() && Player.GetPartyBattle()->IsBattleOpen();
    Context.bTransitioning = !Pawn || Pawn->IsTraversing() || Player.IsPartyInputModal() ||
        Player.GetWorld()->IsInSeamlessTravel();
    if (Player.IsJournalAvailable())
    {
        Context.Location = Player.IsInBuildingInterior() ? EJRPGLocationKind::Town
            : Classify(UWorld::RemovePIEPrefix(Player.GetWorld()->GetOutermost()->GetName()));
        Context.bAtDesignatedSavePoint = Player.FindWaystation() != nullptr;
    }
    return Context;
}

bool IsValidSnapshot(const UABBuildingSaveGame* Save)
{
    return Save && Save->ManualMap.StartsWith(TEXT("/Game/Aetherbound/World/")) &&
        FPackageName::IsValidLongPackageName(Save->ManualMap) && FPackageName::DoesPackageExist(Save->ManualMap) &&
        !Save->ManualPosition.ContainsNaN() && Save->ManualPosition.GetRotation().IsNormalized();
}
}

bool AABPlayerController::CanWriteManualSave() const
{
    return BuildingSave && UJRPGUIViewData::EvaluateManualSave(MakeContext(*this)) == EJRPGSaveAvailability::Allowed;
}

FText AABPlayerController::DescribeManualSaveAvailability() const
{
    return UJRPGUIViewData::SaveAvailabilityText(UJRPGUIViewData::EvaluateManualSave(MakeContext(*this)));
}

bool AABPlayerController::ManualSlotExists() const
{
    return UGameplayStatics::DoesSaveGameExist(GetBuildingSaveSlot() + TEXT("Manual"), 0);
}

FText AABPlayerController::DescribeManualSlot() const
{
    if (!CachedManualSlotDescription.IsSet())
    {
        if (!ManualSlotExists())
        {
            CachedManualSlotDescription = LOCTEXT("Empty", "Manual save slot is empty.");
        }
        else
        {
            const auto* Save = Cast<UABBuildingSaveGame>(UGameplayStatics::LoadGameFromSlot(GetBuildingSaveSlot() + TEXT("Manual"), 0));
            CachedManualSlotDescription = IsValidSnapshot(Save)
                ? FText::Format(LOCTEXT("SlotSummary", "Manual save  |  {0} XP"), Save->PartyExperience)
                : LOCTEXT("Unreadable", "The manual save could not be read.");
        }
    }
    return CachedManualSlotDescription.GetValue();
}

FText AABPlayerController::WriteManualSave()
{
    if (!CanWriteManualSave())
    {
        return DescribeManualSaveAvailability();
    }
    auto* Snapshot = DuplicateObject<UABBuildingSaveGame>(BuildingSave, this);
    Snapshot->ManualMap = UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName());
    Snapshot->ManualPosition = GetPawn()->GetActorTransform();
    Snapshot->OwnedGear = PartyInventory->GetSavedIds();
    Snapshot->ResidentMemory = GetGameInstance()->GetSubsystem<UCometforgeSubsystem>()->GetMemorySnapshot();
    Snapshot->WorldHours = GetGameInstance()->GetSubsystem<UABWorldClock>()->GetAbsoluteHours();
    CachedManualSlotDescription.Reset();
    return UGameplayStatics::SaveGameToSlot(Snapshot, GetBuildingSaveSlot() + TEXT("Manual"), 0)
        ? LOCTEXT("Saved", "Manual save written.") : LOCTEXT("SaveFailed", "The manual save could not be written.");
}

FText AABPlayerController::LoadManualSave()
{
    const FJRPGSaveContext Context = MakeContext(*this);
    if (!IsAtTitleScreen() && (Context.bInCombat || Context.bTransitioning))
    {
        return LOCTEXT("CannotLoad", "Wait until combat or the current transition ends.");
    }
    const auto* Snapshot = Cast<UABBuildingSaveGame>(UGameplayStatics::LoadGameFromSlot(GetBuildingSaveSlot() + TEXT("Manual"), 0));
    if (!IsValidSnapshot(Snapshot))
    {
        CachedManualSlotDescription.Reset();
        return DescribeManualSlot();
    }
    UGameplayStatics::OpenLevel(this, FName(*Snapshot->ManualMap), true, ManualArrivalOption);
    return LOCTEXT("Loading", "Loading manual save...");
}

bool AABPlayerController::RestoreManualArrival()
{
    const auto* Mode = GetWorld()->GetAuthGameMode<AABExplorationMode>();
    if (!Mode || !UGameplayStatics::HasOption(Mode->OptionsString, ManualArrivalOption))
    {
        return false;
    }
    auto* Snapshot = Cast<UABBuildingSaveGame>(UGameplayStatics::LoadGameFromSlot(GetBuildingSaveSlot() + TEXT("Manual"), 0));
    if (!IsValidSnapshot(Snapshot) || Snapshot->ManualMap != UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName()))
    {
        SetWaystationNotice(LOCTEXT("LoadFailed", "The manual save could not be loaded."));
        return false;
    }
    BuildingSave = Snapshot;
    GetGameInstance()->GetSubsystem<UABWorldClock>()->SetAbsoluteHours(Snapshot->WorldHours);
    GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]
    {
        if (APawn* Pawn = GetPawn(); Pawn && Pawn->TeleportTo(
            BuildingSave->ManualPosition.GetLocation(), BuildingSave->ManualPosition.Rotator(), false, false))
        {
            bExplorationSaveDirty = true;
            FlushExplorationSave();
        }
        else
        {
            SetWaystationNotice(LOCTEXT("PositionBlocked", "The saved position was blocked. You arrived at the local entrance."));
        }
    }));
    return true;
}

#undef LOCTEXT_NAMESPACE
