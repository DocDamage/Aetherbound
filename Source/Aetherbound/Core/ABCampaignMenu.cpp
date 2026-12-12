#include "ABCampaignMenu.h"

#include "ABPlayerController.h"
#include "ABExplorationMode.h"
#include "ABShopStock.h"
#include "../Party/ABPartyShop.h"
#include "../World/ABBuildingSaveGame.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "TimerManager.h"
#include "../Audio/ABAudioSubsystem.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "../Party/ABPartyGear.h"
#include "../World/ABDiscoveryMarker.h"
#include "../World/ABTravelExit.h"
#include "../Party/ABPartyBattleComponent.h"
#include "Engine/LocalPlayer.h"
#include "InputCoreTypes.h"
#include "JRPGUIMenuRouter.h"
#include "Misc/ConfigCacheIni.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/SCanvas.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "ABCampaignMenu"

namespace
{
constexpr TCHAR AccessibilitySection[] = TEXT("TheSunWeOwe.CampaignAccessibility");
constexpr TCHAR LargeTextKey[] = TEXT("LargeText");
constexpr TCHAR HighContrastKey[] = TEXT("HighContrast");
}

void AABPlayerController::LoadCampaignAccessibility()
{
    GConfig->GetBool(AccessibilitySection, LargeTextKey, bLargeCampaignMenuText, GGameUserSettingsIni);
    GConfig->GetBool(AccessibilitySection, HighContrastKey, bHighContrastCampaignMenu, GGameUserSettingsIni);
}

void AABPlayerController::SetCampaignAccessibility(bool bLargeText, bool bHighContrast)
{
    bLargeCampaignMenuText = bLargeText;
    bHighContrastCampaignMenu = bHighContrast;
    GConfig->SetBool(AccessibilitySection, LargeTextKey, bLargeText, GGameUserSettingsIni);
    GConfig->SetBool(AccessibilitySection, HighContrastKey, bHighContrast, GGameUserSettingsIni);
    GConfig->Flush(false, GGameUserSettingsIni);
}

namespace
{
constexpr TCHAR CampaignStartMap[] = TEXT("/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown");
constexpr TCHAR CampaignStartedOption[] = TEXT("ABCampaignStarted");
}

bool AABPlayerController::QueueBootTitleScreen()
{
    UWorld* World = GetWorld();
    const auto* Mode = World->GetAuthGameMode<AABExplorationMode>();
    FString OpeningTest;
    if (!Mode || GetNetMode() != NM_Standalone || World->WorldType == EWorldType::PIE ||
        World->GetOutermost()->GetName() != CampaignStartMap ||
        UGameplayStatics::HasOption(Mode->OptionsString, CampaignStartedOption) ||
        UGameplayStatics::HasOption(Mode->OptionsString, TEXT("Arrival")) ||
        UGameplayStatics::HasOption(Mode->OptionsString, TEXT("ABManualArrival")) ||
        FParse::Value(FCommandLine::Get(), TEXT("ABOpeningTest="), OpeningTest) ||
        FParse::Param(FCommandLine::Get(), TEXT("ABSkipTitle")) || !GetLocalPlayer())
    {
        return false;
    }

    bAtTitleScreen = true;
    GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]
    {
        auto* Router = GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
        if (!Router->OpenRoot(UABTitleScreen::StaticClass(), true, true))
        {
            bAtTitleScreen = false;
            GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]
            {
                UGameplayStatics::OpenLevel(this, CampaignStartMap, true, CampaignStartedOption);
            }));
        }
    }));
    return true;
}

bool AABPlayerController::HasCampaignSaveFile() const
{
    return UGameplayStatics::DoesSaveGameExist(GetBuildingSaveSlot(), 0);
}

bool AABPlayerController::CanContinueCampaign() const
{
    return IsAtTitleScreen() && Cast<UABBuildingSaveGame>(UGameplayStatics::LoadGameFromSlot(GetBuildingSaveSlot(), 0));
}

bool AABPlayerController::StartCampaignFromTitle(bool bNewCampaign)
{
    if (!IsAtTitleScreen() || (!bNewCampaign && !CanContinueCampaign()))
    {
        return false;
    }
    if (bNewCampaign)
    {
        UABBuildingSaveGame* Fresh = NewObject<UABBuildingSaveGame>(this);
        if (!UGameplayStatics::SaveGameToSlot(Fresh, GetBuildingSaveSlot(), 0))
        {
            return false;
        }
    }
    UGameplayStatics::OpenLevel(this, CampaignStartMap, true, CampaignStartedOption);
    return true;
}

void AABPlayerController::OpenDialogueHistory()
{
    if ((GetActiveOpeningGathering() || GetActiveResident()) && GetLocalPlayer())
    {
        GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>()->OpenRoot(
            UABDialogueHistoryScreen::StaticClass(), true, true);
    }
}

void AABPlayerController::OpenCampaignMenu()
{
    if (IsJournalAvailable() && !IsJournalOpen() && !IsPartyInputModal() && !GetActiveResident() && GetLocalPlayer())
    {
        if (GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>()->OpenRoot(UABCampaignMenu::StaticClass(), true, true))
        {
            UpdateCompass();
        }
    }
}

void AABPlayerController::PreClientTravel(const FString& PendingURL, ETravelType TravelType, bool bIsSeamlessTravel)
{
    if (ULocalPlayer* LocalPlayer = GetLocalPlayer())
    {
        LocalPlayer->GetSubsystem<UJRPGUIMenuRouter>()->CloseAll();
    }
    Super::PreClientTravel(PendingURL, TravelType, bIsSeamlessTravel);
}

void UABCampaignMenu::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    SetIsFocusable(true);
}

TSharedRef<SWidget> UABCampaignMenu::RebuildWidget()
{
    AABPlayerController* Player = GetOwningPlayer<AABPlayerController>();
    UJRPGUIMenuRouter* Router = Player->GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
    const bool bInventory = IsA<UABInventoryScreen>();
    const bool bEquipment = IsA<UABEquipmentScreen>();
    const bool bStatus = IsA<UABStatusScreen>();
    const bool bSkills = IsA<UABSkillsScreen>();
    const bool bShop = IsA<UABShopScreen>();
    const AABPartyShop* ActiveShop = bShop ? Player->FindPartyShop() : nullptr;
    const bool bMemberScreen = bEquipment || bStatus || bSkills || bShop;
    const bool bJournal = IsA<UABJournalScreen>();
    const bool bStatistics = IsA<UABStatisticsScreen>();
    const bool bEncyclopedia = IsA<UABEncyclopediaScreen>();
    const bool bRecordedLore = IsA<UABRecordedLoreScreen>();
    const bool bEncyclopediaItems = IsA<UABEncyclopediaItemsScreen>();
    const bool bAccessibility = IsA<UABAccessibilityScreen>();
    const bool bSettings = IsA<UABSettingsScreen>();
    const bool bControls = IsA<UABControlsScreen>();
    const bool bAudio = IsA<UABAudioSettingsScreen>();
    const bool bFormation = IsA<UABFormationScreen>();
    const bool bSave = IsA<UABSaveScreen>();
    const bool bOverwrite = IsA<UABOverwriteSaveScreen>();
    const bool bLoadSave = IsA<UABLoadSaveScreen>();
    const bool bWorldMap = IsA<UABWorldMapScreen>();
    const bool bTitle = IsA<UABTitleScreen>();
    const bool bNewCampaign = IsA<UABNewCampaignScreen>();
    const bool bFieldGuide = IsA<UABFieldGuideScreen>();
    const bool bShopSell = IsA<UABShopSellScreen>();
    const bool bShopBuyback = IsA<UABShopBuybackScreen>();
    const bool bDialogueHistory = IsA<UABDialogueHistoryScreen>();
    const bool bRoot = !bInventory && !bMemberScreen && !bJournal && !bStatistics && !bEncyclopedia && !bRecordedLore && !bAccessibility && !bSettings && !bControls && !bAudio && !bFormation && !bSave && !bOverwrite && !bLoadSave && !bWorldMap && !bTitle && !bNewCampaign && !bFieldGuide && !bShopSell && !bShopBuyback && !bDialogueHistory;
    const auto& Roster = GetDefault<AABFuriousFiveExplorer>()->Roster;
    const auto SelectedMember = [this] () -> const FABFuriousFiveMember&
    {
        return GetDefault<AABFuriousFiveExplorer>()->Roster[MemberIndex];
    };

    const FLinearColor Brass(FColor::FromHex(TEXT("C1A064")));
    const FLinearColor Ink(FColor::FromHex(TEXT("F5EBD7")));
    const auto Text = [Player, Ink, bTitle](TAttribute<FText> Value, bool bHeading = false)
    {
        return SNew(STextBlock).Text(Value).ColorAndOpacity_Lambda([Player, Ink]
        {
            return FSlateColor(Player->UsesHighContrastCampaignMenu() ? FLinearColor::White : Ink);
        }).AutoWrapText(true)
            .Font_Lambda([Player, bHeading, bTitle]
            {
                const int32 Size = bHeading ? (bTitle ? 42 : 30) : 18;
                return FCoreStyle::GetDefaultFontStyle(bHeading ? "Bold" : "Regular",
                    Player->UsesLargeCampaignMenuText() ? Size * 3 / 2 : Size);
            });
    };

    TSharedRef<SVerticalBox> Frame = SNew(SVerticalBox);
    TSharedRef<SScrollBox> Body = SNew(SScrollBox)
        .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll);
    const auto Label = [&Body, &Text](TAttribute<FText> Value)
    {
        Body->AddSlot().Padding(8, 6)[Text(Value)];
    };
    FirstAction.Reset();
    const auto Button = [this, &Body, &Text](TAttribute<FText> Value, FOnClicked Action)
    {
        TSharedRef<SButton> Row = SNew(SButton).ContentPadding(FMargin(12, 7))
            .ButtonColorAndOpacity(FLinearColor(0.17f, 0.15f, 0.12f, 1))
            .OnClicked(Action)[Text(Value)];
        if (!FirstAction.IsValid())
        {
            FirstAction = Row;
        }
        Body->AddSlot().Padding(8, 3)
        [
            SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).Padding(2)
            .BorderBackgroundColor_Lambda([WeakRow = TWeakPtr<SButton>(Row)]
            {
                const TSharedPtr<SButton> Pinned = WeakRow.Pin();
                return Pinned && Pinned->HasKeyboardFocus() ? FLinearColor::White : FLinearColor::Transparent;
            })
            [Row]
        ];
        return Row;
    };

    const FText Title = bDialogueHistory ? LOCTEXT("HistoryTitle", "Dialogue History") :
        bShopSell ? LOCTEXT("SellTitle", "Sell") :
        bShopBuyback ? LOCTEXT("BuybackTitle", "Buyback") : bShop ? (ActiveShop && !ActiveShop->ShopName.IsEmpty()
        ? ActiveShop->ShopName : LOCTEXT("ShopTitle", "Shop")) : bFieldGuide ? LOCTEXT("FieldGuideTitle", "Field Guide") :
        bNewCampaign ? LOCTEXT("NewCampaignTitle", "Start a new campaign?") :
        bWorldMap ? LOCTEXT("WorldMapTitle", "World Map") :
        bSave ? LOCTEXT("SaveTitle", "Save and Load") :
        bOverwrite ? LOCTEXT("OverwriteTitle", "Overwrite manual save?") :
        bLoadSave ? LOCTEXT("LoadSaveTitle", "Load manual save?") : bFormation ? LOCTEXT("FormationTitle", "Formation") :
        bSettings ? LOCTEXT("SettingsTitle", "Settings") :
        bControls ? LOCTEXT("ControlsTitle", "Controls") :
        bAudio ? LOCTEXT("AudioTitle", "Audio") : bAccessibility ? LOCTEXT("AccessibilityTitle", "Accessibility") :
        bEncyclopediaItems ? LOCTEXT("KnownEquipmentTitle", "Known equipment") :
        bEncyclopedia ? LOCTEXT("EncyclopediaTitle", "Encyclopedia") :
        bRecordedLore ? LOCTEXT("RecordedLoreTitle", "Recorded lore") : bInventory ? LOCTEXT("InventoryTitle", "Inventory") :
        bEquipment ? LOCTEXT("EquipmentTitle", "Equipment") :
        bStatus ? LOCTEXT("StatusTitle", "Status") :
        bSkills ? LOCTEXT("SkillsTitle", "Skills") :
        bJournal ? LOCTEXT("JournalTitle", "Wayfarer's Journal") :
        bStatistics ? LOCTEXT("StatisticsTitle", "Statistics") : LOCTEXT("MainTitle", "The Sun We Owe");
    Frame->AddSlot().AutoHeight().Padding(8, 4)[Text(Title, true)];
    Frame->AddSlot().FillHeight(1)[Body];

    const auto Submenu = [this, Router, &Button](FText Caption, TSubclassOf<UJRPGUIScreen> Screen)
    {
        const TSharedRef<TWeakPtr<SWidget>> ReturnFocus = MakeShared<TWeakPtr<SWidget>>();
        *ReturnFocus = Button(Caption, FOnClicked::CreateWeakLambda(this, [this, Router, Screen, ReturnFocus]
        {
            FirstAction = *ReturnFocus;
            Router->Push(Screen);
            return FReply::Handled();
        }));
    };
    if (bTitle)
    {
        if (Player->CanContinueCampaign())
        {
            Button(LOCTEXT("ContinueCampaign", "Continue"), FOnClicked::CreateWeakLambda(this, [this, Player]
            {
                if (!Player->StartCampaignFromTitle(false))
                {
                    TitleNotice = LOCTEXT("ContinueFailed", "The campaign save could not be loaded.");
                }
                return FReply::Handled();
            }));
        }
        if (Player->HasCampaignSaveFile())
        {
            Submenu(LOCTEXT("NewCampaign", "New Game"), UABNewCampaignScreen::StaticClass());
        }
        else
        {
            Button(LOCTEXT("FirstCampaign", "New Game"), FOnClicked::CreateWeakLambda(this, [this, Player]
            {
                if (!Player->StartCampaignFromTitle(true))
                {
                    TitleNotice = LOCTEXT("NewCampaignFailed", "The new campaign could not be saved.");
                }
                return FReply::Handled();
            }));
        }
        if (Player->ManualSlotExists())
        {
            Submenu(LOCTEXT("TitleLoad", "Load Manual Save"), UABLoadSaveScreen::StaticClass());
        }
        Submenu(LOCTEXT("TitleSettings", "Settings"), UABSettingsScreen::StaticClass());
        Button(LOCTEXT("TitleQuit", "Quit"), FOnClicked::CreateWeakLambda(this, [Player]
        {
            UKismetSystemLibrary::QuitGame(Player, Player, EQuitPreference::Quit, false);
            return FReply::Handled();
        }));
    }
    if (bNewCampaign)
    {
        Label(LOCTEXT("NewCampaignPrompt", "Starting a new game replaces your campaign progress."));
        Button(LOCTEXT("CancelNewCampaign", "Cancel"), FOnClicked::CreateWeakLambda(this, [Router]
        {
            Router->Back();
            return FReply::Handled();
        }));
        Button(LOCTEXT("ConfirmNewCampaign", "Start New Game"), FOnClicked::CreateWeakLambda(this, [this, Player]
        {
            if (!Player->StartCampaignFromTitle(true))
            {
                TitleNotice = LOCTEXT("ConfirmNewCampaignFailed", "The new campaign could not be saved.");
            }
            return FReply::Handled();
        }));
    }
    if (bTitle || bNewCampaign)
    {
        Label(TAttribute<FText>::CreateLambda([this] { return TitleNotice; }));
    }

    if (bRoot)
    {
        Label(FText::Format(LOCTEXT("PartyTotals", "Party rank {0}   |   Gold {1}"),
            Player->GetPartyRank(), Player->GetPartyGold()));
        TArray<FText> Names;
        for (const auto& Member : Roster)
        {
            Names.Add(Member.DisplayName);
        }
        Label(FText::Join(FText::FromString(TEXT("  /  ")), Names));
        Submenu(LOCTEXT("Inventory", "Inventory"), UABInventoryScreen::StaticClass());
        Submenu(LOCTEXT("Equipment", "Equipment"), UABEquipmentScreen::StaticClass());
        Submenu(LOCTEXT("Status", "Status"), UABStatusScreen::StaticClass());
        Submenu(LOCTEXT("Skills", "Skills"), UABSkillsScreen::StaticClass());
        Submenu(LOCTEXT("SettingsCommand", "Settings"), UABSettingsScreen::StaticClass());
        Submenu(LOCTEXT("JournalCommand", "Journal"), UABJournalScreen::StaticClass());
        Submenu(LOCTEXT("StatisticsCommand", "Statistics"), UABStatisticsScreen::StaticClass());
        Submenu(LOCTEXT("EncyclopediaCommand", "Encyclopedia"), UABEncyclopediaScreen::StaticClass());
        Submenu(LOCTEXT("FormationCommand", "Formation"), UABFormationScreen::StaticClass());
        Submenu(LOCTEXT("SaveCommand", "Save and Load"), UABSaveScreen::StaticClass());
        Submenu(LOCTEXT("WorldMapCommand", "World Map"), UABWorldMapScreen::StaticClass());
        Submenu(LOCTEXT("FieldGuideCommand", "Field Guide"), UABFieldGuideScreen::StaticClass());
        Submenu(LOCTEXT("DialogueHistoryCommand", "Dialogue History"), UABDialogueHistoryScreen::StaticClass());
    }

    if (bDialogueHistory)
    {
        const TArray<TPair<FText, FText>>& Lines = Player->GetDialogueHistory();
        if (Lines.IsEmpty())
        {
            Label(LOCTEXT("NoDialogueHistory", "No dialogue has been recorded in this area."));
        }
        else
        {
            DialogueHistoryIndex = Lines.Num() - 1;
            Button(LOCTEXT("EarlierDialogue", "Earlier line"), FOnClicked::CreateWeakLambda(this, [this]
            {
                DialogueHistoryIndex = FMath::Max(0, DialogueHistoryIndex - 1);
                return FReply::Handled();
            }));
            Button(LOCTEXT("LaterDialogue", "Later line"), FOnClicked::CreateWeakLambda(this, [this, Player]
            {
                DialogueHistoryIndex = FMath::Min(DialogueHistoryIndex + 1, Player->GetDialogueHistory().Num() - 1);
                return FReply::Handled();
            }));
            Label(TAttribute<FText>::CreateLambda([this, Player]
            {
                const auto& Entries = Player->GetDialogueHistory();
                if (!Entries.IsValidIndex(DialogueHistoryIndex))
                {
                    return FText::GetEmpty();
                }
                const auto& Line = Entries[DialogueHistoryIndex];
                return FText::Format(LOCTEXT("DialogueHistoryLine", "Line {0} of {1}\n\n{2}\n{3}"),
                    DialogueHistoryIndex + 1, Entries.Num(), Line.Key, Line.Value);
            }));
        }
    }

    if (bFieldGuide)
    {
        static const TArray<TPair<FText, FText>> Topics = {
            {LOCTEXT("GuideCombat", "Combat"),
             LOCTEXT("GuideCombatText", "The five warriors act before the enemy turn. Read the foe's intent before choosing Strike, Guard, or a technique. Guard when an enemy telegraphs a heavy hit. To reveal a foe's HP, choose Analyze with F or the top face button, then confirm the target. Analyzing spends the acting warrior's turn.")},
            {LOCTEXT("GuideEquipment", "Equipment"),
             LOCTEXT("GuideEquipmentText", "Use the shoulder buttons or Page Up and Page Down to change warriors in Equipment. Each item shows how equipping or removing it changes max HP, power, and armor. Confirm to apply the change. Shields need a compatible one-handed weapon.")},
            {LOCTEXT("GuideTravel", "Travel and saves"),
             LOCTEXT("GuideTravelText", "Choose a local exit on the World Map to mark it on your compass. Walk to the exit and interact to travel. Waystations can save a checkpoint. The Save and Load screen tells you whether you can write a manual save at your current location.")}
        };
        for (int32 TopicIndex = 0; TopicIndex < Topics.Num(); ++TopicIndex)
        {
            Button(TAttribute<FText>::CreateLambda([this, TopicIndex]
            {
                return TopicIndex == HelpTopicIndex
                    ? FText::Format(LOCTEXT("GuideCurrentTopic", "{0}  (Selected)"), Topics[TopicIndex].Key)
                    : Topics[TopicIndex].Key;
            }), FOnClicked::CreateWeakLambda(this, [this, TopicIndex]
            {
                HelpTopicIndex = TopicIndex;
                return FReply::Handled();
            }));
        }
        Label(TAttribute<FText>::CreateLambda([this] { return Topics[HelpTopicIndex].Value; }));
    }

    if (bWorldMap)
    {
        const auto Routes = Player->GetMapRoutes();
        if (!Player->GetPawn() || Routes.IsEmpty())
        {
            Label(LOCTEXT("NoMapRoutes", "No routes are available from here."));
        }
        else
        {
            const FVector2D PartyPosition(Player->GetPawn()->GetActorLocation());
            FBox2D Bounds(PartyPosition, PartyPosition);
            for (const AABTravelExit* Exit : Routes)
            {
                Bounds += FVector2D(Exit->GetActorLocation());
            }
            const FVector2D MapSize(420.0, 190.0);
            const FVector2D Extent = Bounds.GetSize();
            const double MapScale = FMath::Min((MapSize.X - 60) / FMath::Max(Extent.X, 1.0),
                (MapSize.Y - 60) / FMath::Max(Extent.Y, 1.0));
            const auto Position = [Center = Bounds.GetCenter(), MapSize, MapScale](FVector2D Point)
            {
                return (Point - Center) * MapScale + MapSize * 0.5 - FVector2D(14.0);
            };
            TSharedRef<SCanvas> Plot = SNew(SCanvas);
            Plot->AddSlot().Position(Position(PartyPosition)).Size(FVector2D(100.0, 32.0))
                [Text(LOCTEXT("PartyMarker", "You"))];
            for (int32 Index = 0; Index < Routes.Num(); ++Index)
            {
                const AABTravelExit* Exit = Routes[Index];
                const FName Id = Exit->ExitId;
                const FText Name = Exit->DestinationName;
                Plot->AddSlot().Position(Position(FVector2D(Exit->GetActorLocation()))).Size(FVector2D(44.0, 32.0))
                    [Text(FText::AsNumber(Index + 1))];
                Button(TAttribute<FText>::CreateLambda([Player, Id, Name, Index]
                {
                    return FText::Format(Player->GetRoutePingId() == Id
                        ? LOCTEXT("MarkedMapRoute", "{0}. {1}  (Tracked)") : LOCTEXT("MapRoute", "{0}. {1}"),
                        Index + 1, Name);
                }), FOnClicked::CreateWeakLambda(this, [this, Player, Id]
                {
                    const bool bSuccess = Player->SelectMapRoute(Id);
                    RouteNotice = bSuccess
                        ? Player->GetRoutePingId() == Id ? LOCTEXT("RouteTracked", "Route marked on your compass.")
                            : LOCTEXT("RouteCleared", "Route marker cleared.")
                        : LOCTEXT("RouteUnavailable", "This route could not be marked.");
                    return FReply::Handled();
                }));
            }
            Frame->InsertSlot(1).AutoHeight().HAlign(HAlign_Center).Padding(8, 4)
            [
                SNew(SBox).WidthOverride(MapSize.X).HeightOverride(MapSize.Y)
                [SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                    .BorderBackgroundColor(FLinearColor(0.065f, 0.055f, 0.040f))[Plot]]
            ];
            Label(TAttribute<FText>::CreateLambda([this] { return RouteNotice; }));
        }
    }

    if (bSave)
    {
        Label(TAttribute<FText>::CreateLambda([Player] { return Player->DescribeManualSlot(); }));
        Label(TAttribute<FText>::CreateLambda([Player] { return Player->DescribeManualSaveAvailability(); }));
        Button(LOCTEXT("WriteManual", "Write manual save"), FOnClicked::CreateWeakLambda(this, [this, Player, Router]
        {
            if (!Player->CanWriteManualSave())
            {
                SaveNotice = Player->DescribeManualSaveAvailability();
            }
            else if (Player->ManualSlotExists())
            {
                Router->Push(UABOverwriteSaveScreen::StaticClass());
            }
            else
            {
                SaveNotice = Player->WriteManualSave();
            }
            return FReply::Handled();
        }));
        Submenu(LOCTEXT("LoadManual", "Load manual save"), UABLoadSaveScreen::StaticClass());
    }
    if (bOverwrite || bLoadSave)
    {
        Label(bOverwrite ? LOCTEXT("OverwritePrompt", "Replace the existing manual save with your current progress?")
            : LOCTEXT("LoadSavePrompt", "Return to the location and progress in your manual save?"));
        Label(Player->DescribeManualSlot());
        Button(LOCTEXT("CancelSaveAction", "Cancel"), FOnClicked::CreateWeakLambda(this, [Router]
        {
            Router->Back();
            return FReply::Handled();
        }));
        Button(bOverwrite ? LOCTEXT("Overwrite", "Overwrite") : LOCTEXT("Load", "Load"),
            FOnClicked::CreateWeakLambda(this, [this, Player, bOverwrite]
            {
                SaveNotice = bOverwrite ? Player->WriteManualSave() : Player->LoadManualSave();
                return FReply::Handled();
            }));
    }
    if (bSave || bOverwrite || bLoadSave)
    {
        Label(TAttribute<FText>::CreateLambda([this] { return SaveNotice; }));
    }

    if (bFormation)
    {
        Label(LOCTEXT("FormationHelp", "Choose two positions to swap their warriors. All five remain active."));
        const int32 Count = Roster.Num();
        for (int32 Position = 0; Position < Count; ++Position)
        {
            Button(TAttribute<FText>::CreateLambda([this, Player, Position]
            {
                const auto Order = Player->GetBattlePositionOrder();
                const auto& Members = GetDefault<AABFuriousFiveExplorer>()->Roster;
                const auto* Member = Order.IsValidIndex(Position) ? Members.FindByPredicate(
                    [&Order, Position](const FABFuriousFiveMember& Entry) { return Entry.MemberId == Order[Position]; }) : nullptr;
                return FText::Format(Position == FormationOrigin
                    ? LOCTEXT("FormationSelected", "Position {0}   {1}   (Selected)")
                    : LOCTEXT("FormationPosition", "Position {0}   {1}"),
                    Position + 1, Member ? Member->DisplayName : FText::GetEmpty());
            }), FOnClicked::CreateWeakLambda(this, [this, Player, Position]
            {
                if (FormationOrigin == INDEX_NONE)
                {
                    FormationOrigin = Position;
                    FormationNotice = FText::GetEmpty();
                }
                else
                {
                    auto Order = Player->GetBattlePositionOrder();
                    if (FormationOrigin != Position && Order.IsValidIndex(Position) && Order.IsValidIndex(FormationOrigin))
                    {
                        Order.Swap(FormationOrigin, Position);
                        FormationNotice = Player->SetBattlePositionOrder(Order)
                            ? LOCTEXT("FormationSaved", "Formation saved.")
                            : LOCTEXT("FormationSaveFailed", "Formation could not be saved.");
                    }
                    FormationOrigin = INDEX_NONE;
                }
                return FReply::Handled();
            }));
        }
        Button(LOCTEXT("FormationReset", "Restore original positions"), FOnClicked::CreateWeakLambda(this, [this, Player]
        {
            TArray<FName> Order;
            for (const auto& Member : GetDefault<AABFuriousFiveExplorer>()->Roster)
            {
                Order.Add(Member.MemberId);
            }
            FormationOrigin = INDEX_NONE;
            FormationNotice = Player->SetBattlePositionOrder(Order)
                ? LOCTEXT("FormationRestored", "Original formation restored.")
                : LOCTEXT("FormationRestoreFailed", "Formation could not be restored.");
            return FReply::Handled();
        }));
        Label(TAttribute<FText>::CreateLambda([this] { return FormationNotice; }));
    }

    if (bSettings)
    {
        Submenu(LOCTEXT("AccessibilityCommand", "Accessibility"), UABAccessibilityScreen::StaticClass());
        Submenu(LOCTEXT("ControlsCommand", "Controls"), UABControlsScreen::StaticClass());
        Submenu(LOCTEXT("AudioCommand", "Audio"), UABAudioSettingsScreen::StaticClass());
    }
    if (bControls)
    {
        Label(LOCTEXT("ControllerMenuControls", "Controller menus\nD-pad: Navigate   A: Confirm   B: Back\nMenu: Open or resume\nShoulders: Switch party member or turn journal page"));
        Label(LOCTEXT("KeyboardMenuControls", "Keyboard menus\nArrows: Navigate   Enter: Confirm   Esc: Back\nM: Open or resume\nPage Up / Down: Switch party member or turn journal page"));
        Label(LOCTEXT("FieldShortcuts", "Exploration shortcuts\nJournal: J / View\nMark route: P / Left Trigger\nEquipment: I / Right Stick Button\nRest at waystation: R / Y"));
    }
    if (bAudio)
    {
        if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(Player))
        {
            Label(TAttribute<FText>::CreateLambda([Audio]
            {
                return FText::Format(LOCTEXT("MusicLevel", "Music volume: {0}%"), Audio->GetMusicLevel());
            }));
            Button(LOCTEXT("DecreaseMusic", "Decrease music"), FOnClicked::CreateWeakLambda(this, [Audio]
            {
                Audio->SetMusicLevel(Audio->GetMusicLevel() - 10);
                return FReply::Handled();
            }));
            Button(LOCTEXT("IncreaseMusic", "Increase music"), FOnClicked::CreateWeakLambda(this, [Audio]
            {
                Audio->SetMusicLevel(Audio->GetMusicLevel() + 10);
                return FReply::Handled();
            }));
        }
    }

    if (bAccessibility)
    {
        Button(TAttribute<FText>::CreateLambda([Player]
        {
            return Player->UsesLargeCampaignMenuText() ? LOCTEXT("LargeTextOn", "Menu text size: 150%")
                : LOCTEXT("LargeTextOff", "Menu text size: 100%");
        }), FOnClicked::CreateWeakLambda(this, [Player]
        {
            Player->SetCampaignAccessibility(!Player->UsesLargeCampaignMenuText(), Player->UsesHighContrastCampaignMenu());
            return FReply::Handled();
        }));
        Button(TAttribute<FText>::CreateLambda([Player]
        {
            return Player->UsesHighContrastCampaignMenu() ? LOCTEXT("ContrastOn", "High contrast: On")
                : LOCTEXT("ContrastOff", "High contrast: Off");
        }), FOnClicked::CreateWeakLambda(this, [Player]
        {
            Player->SetCampaignAccessibility(Player->UsesLargeCampaignMenuText(), !Player->UsesHighContrastCampaignMenu());
            return FReply::Handled();
        }));
        Button(LOCTEXT("RestoreDefaults", "Restore defaults"), FOnClicked::CreateWeakLambda(this, [Player]
        {
            Player->SetCampaignAccessibility(false, false);
            return FReply::Handled();
        }));
    }

    if (bEncyclopedia)
    {
        Submenu(LOCTEXT("LoreCommand", "Recorded lore"), UABRecordedLoreScreen::StaticClass());
        Submenu(LOCTEXT("KnownEquipmentCommand", "Known equipment"), UABEncyclopediaItemsScreen::StaticClass());
    }
    if (bRecordedLore)
    {
        TArray<FName> Pages;
        FName DefaultPage;
        Player->CollectJournalPages(Pages, DefaultPage);
        bool bHasRecords = false;
        for (const FName Id : Pages)
        {
            if (Player->HasDiscovered(Id))
            {
                if (const FABDiscoveryEntry* Entry = Player->FindJournalEntry(Id))
                {
                    Label(FText::Format(LOCTEXT("LoreRecord", "{0}\n{1}\n{2}"),
                        Entry->Title, Entry->Location, Entry->Details));
                    bHasRecords = true;
                }
            }
        }
        if (!bHasRecords)
        {
            Label(LOCTEXT("NoLoreRecords", "No discoveries have been recorded yet."));
        }
    }

    if (bStatistics)
    {
        Label(LOCTEXT("CombatRecords", "Combat"));
        Label(FText::Format(LOCTEXT("ClearedEncounters", "Encounters cleared: {0}"), Player->GetClearedEncounterCount()));
        Label(FText::Format(LOCTEXT("PartyProgress", "Party rank: {0}   |   Experience: {1}"),
            Player->GetPartyRank(), Player->GetPartyExperience()));
        Label(LOCTEXT("ExplorationRecords", "Exploration"));
        Label(FText::Format(LOCTEXT("VisitedBuildings", "Buildings visited: {0}"), Player->GetVisitedBuildingCount()));
        Label(FText::Format(LOCTEXT("RecordedDiscoveries", "Discoveries recorded: {0}"), Player->GetDiscoveryCount()));
        Label(FText::Format(LOCTEXT("TrailProgress", "Eldervale trail: {0}/{1}"),
            Player->GetEldervaleTrailCount(), Player->GetEldervaleTrailTotal()));
        Label(LOCTEXT("CollectionRecords", "Collections"));
        Label(FText::Format(LOCTEXT("GearOwned", "Equipment owned: {0}"), Player->GetOwnedGearCount()));
    }

    if (bJournal)
    {
        FName Selection = Player->GetJournalSelection();
        Player->CollectJournalPages(JournalEntries, Selection);
        JournalIndex = FMath::Max(0, JournalEntries.IndexOfByKey(Selection));
        Button(LOCTEXT("PreviousJournal", "Previous page"), FOnClicked::CreateWeakLambda(this, [this]
        {
            TurnJournalPage(-1);
            return FReply::Handled();
        }));
        Button(LOCTEXT("NextJournal", "Next page"), FOnClicked::CreateWeakLambda(this, [this]
        {
            TurnJournalPage(1);
            return FReply::Handled();
        }));
        Label(TAttribute<FText>::CreateLambda([this, Player]
        {
            if (JournalEntries.IsValidIndex(JournalIndex))
            {
                const FName Id = JournalEntries[JournalIndex];
                if (const FABDiscoveryEntry* Entry = Player->FindJournalEntry(Id))
                {
                    return FText::Format(LOCTEXT("JournalPage", "Page {0} of {1}\n\n{2}\n{3}\n\n{4}"),
                        JournalIndex + 1, JournalEntries.Num(), Entry->Title, Entry->Location, Entry->Details);
                }
            }
            return LOCTEXT("EmptyJournal", "No journal entries.");
        }));
    }

    if (bMemberScreen && !Roster.IsEmpty())
    {
        Frame->InsertSlot(1).AutoHeight().Padding(8, 4)[Text(TAttribute<FText>::CreateLambda([SelectedMember, this, Count = Roster.Num()]
        {
            return FText::Format(LOCTEXT("MemberHeading", "{0}  ({1}/{2})"),
                SelectedMember().DisplayName, MemberIndex + 1, Count);
        }))];
        Button(LOCTEXT("PreviousMember", "Previous party member"), FOnClicked::CreateWeakLambda(this, [this]
        {
            SwitchMember(-1);
            return FReply::Handled();
        }));
        Button(LOCTEXT("NextMember", "Next party member"), FOnClicked::CreateWeakLambda(this, [this]
        {
            SwitchMember(1);
            return FReply::Handled();
        }));
        if (bSkills)
        {
            Label(TAttribute<FText>::CreateLambda([SelectedMember]
            {
                return UABPartyBattleComponent::DescribeMemberTechnique(SelectedMember().MemberId);
            }));
        }
        else
        {
            Label(TAttribute<FText>::CreateLambda([Player, SelectedMember]
            {
                const FName Id = SelectedMember().MemberId;
                return UABPartyBattleComponent::DescribeMemberStats(Id, Player->GetBattleGear(Id));
            }));
            Label(TAttribute<FText>::CreateLambda([Player, SelectedMember]
            {
                const FABGearLoadout Gear = Player->GetGearLoadout(SelectedMember().MemberId);
                const auto Name = [](FName Id)
                {
                    const FABGearItem* Item = ABPartyGear::Find(Id);
                    return Item ? Item->Name : LOCTEXT("EmptySlot", "Empty");
                };
                return FText::Format(LOCTEXT("Loadout", "Main hand: {0}\nOff hand: {1}\nArmor: {2}"),
                    Name(Gear.Weapon), Name(Gear.OffHand), Name(Gear.Armor));
            }));
        }
        if (bEquipment)
        {
            Button(TAttribute<FText>::CreateLambda([this]
            {
                return bOffHand ? LOCTEXT("OffHand", "Weapon slot: Off hand") : LOCTEXT("MainHand", "Weapon slot: Main hand");
            }), FOnClicked::CreateWeakLambda(this, [this]
            {
                bOffHand = !bOffHand;
                return FReply::Handled();
            }));
        }
    }

    if (bShop && ActiveShop && !Roster.IsEmpty())
    {
        Label(TAttribute<FText>::CreateLambda([Player]
        {
            return FText::Format(LOCTEXT("ShopGold", "Gold: {0}   |   Party rank: {1}"),
                Player->GetPartyGold(), Player->GetPartyRank());
        }));
        const auto Stock = GetPartyShopStock(*ActiveShop, NAME_None);
        if (Stock.IsEmpty())
        {
            Label(LOCTEXT("ShopEmpty", "The shop has no equipment available."));
        }
        for (const FABGearItem* Item : Stock)
        {
            Button(TAttribute<FText>::CreateLambda([Player, Item, SelectedMember]
            {
                const FText State = Player->OwnsGear(Item->Id) ? LOCTEXT("ShopOwned", "Owned") :
                    !Item->CanEquip(SelectedMember().MemberId) ? LOCTEXT("ShopIncompatible", "Incompatible") :
                    Player->GetPartyRank() < Item->MinimumRank ?
                        FText::Format(LOCTEXT("ShopRank", "Requires rank {0}"), Item->MinimumRank) :
                    Player->GetPartyGold() < Item->Price ? LOCTEXT("ShopUnaffordable", "Insufficient gold") :
                    LOCTEXT("ShopBuy", "Buy and equip");
                const FText Row = FText::Format(LOCTEXT("ShopItem", "{0}   |   {1} gold   |   {2}\n{3}"),
                    Item->Name, Item->Price, State, ABPartyGear::DescribeEffects(Item->Stats));
                FABGearStats Projected;
                bool bRemoving = false;
                if (Player->OwnsGear(Item->Id) ||
                    !Player->PreviewEquipment(SelectedMember().MemberId, Item->Id, false, Projected, bRemoving))
                {
                    return Row;
                }
                const FABGearStats Current = Player->GetBattleGear(SelectedMember().MemberId);
                FNumberFormattingOptions Format;
                Format.SetAlwaysSign(true);
                return FText::Format(LOCTEXT("ShopItemComparison", "{0}\nChange: HP {1}   Power {2}   Armor {3}"),
                    Row, FText::AsNumber(Projected.Health - Current.Health, &Format),
                    FText::AsNumber(Projected.Power - Current.Power, &Format),
                    FText::AsNumber(Projected.Armor - Current.Armor, &Format));
            }), FOnClicked::CreateWeakLambda(this, [this, Player, Item, SelectedMember]
            {
                if (Player->OwnsGear(Item->Id))
                {
                    EquipmentNotice = LOCTEXT("ShopAlreadyOwned", "The party already owns this item.");
                }
                else
                {
                    Player->ChangeEquipment(SelectedMember().MemberId, Item->Id, false, true);
                    EquipmentNotice = Player->GetWaystationNotice();
                }
                return FReply::Handled();
            }));
        }
        Submenu(LOCTEXT("SellShopCommand", "Sell"), UABShopSellScreen::StaticClass());
        Submenu(LOCTEXT("BuybackShopCommand", "Buyback"), UABShopBuybackScreen::StaticClass());
        Frame->AddSlot().AutoHeight().Padding(8, 4)[Text(TAttribute<FText>::CreateLambda([this]
        {
            return EquipmentNotice;
        }))];
    }

    if (bShopSell || bShopBuyback)
    {
        Label(TAttribute<FText>::CreateLambda([Player]
        {
            return FText::Format(LOCTEXT("TradeGold", "Gold: {0}"), Player->GetPartyGold());
        }));
        TArray<FName> TradeIds;
        if (bShopSell)
        {
            for (const FABGearItem* Item : Player->GetGearMenuItems())
            {
                if (Item->Price > 0)
                {
                    TradeIds.Add(Item->Id);
                }
            }
        }
        else
        {
            TradeIds = Player->GetShopBuybackItems();
        }
        if (TradeIds.IsEmpty())
        {
            Label(bShopSell ? LOCTEXT("NothingToSell", "No equipment can be sold.")
                : LOCTEXT("NothingToBuyBack", "This merchant has no equipment to buy back."));
        }
        for (const FName Id : TradeIds)
        {
            const FABGearItem* Item = ABPartyGear::Find(Id);
            Button(TAttribute<FText>::CreateLambda([this, Player, Item, Id, bShopSell]
            {
                if (bShopSell)
                {
                    const FText Action = !Player->OwnsGear(Id) ? LOCTEXT("AlreadySold", "Sold") :
                        Player->IsGearEquippedByParty(Id) ? LOCTEXT("CannotSellEquipped", "Equipped") :
                        SelectedShopSale == Id ? LOCTEXT("ConfirmSale", "Confirm sale") : LOCTEXT("SellItem", "Sell");
                    return FText::Format(LOCTEXT("SellPrice", "{0}   |   {1} gold   |   {2}"),
                        Item->Name, FMath::Max(1, Item->Price / 2), Action);
                }
                const int32 Price = Player->GetShopBuybackPrice(Id);
                if (Player->OwnsGear(Id) || Price == 0)
                {
                    return FText::Format(LOCTEXT("AlreadyBoughtBack", "{0}   |   Owned"), Item->Name);
                }
                return FText::Format(LOCTEXT("BuybackPrice", "{0}   |   {1} gold   |   Buy back"), Item->Name, Price);
            }), FOnClicked::CreateWeakLambda(this, [this, Player, Id, bShopSell]
            {
                if (!bShopSell)
                {
                    EquipmentNotice = Player->BuyBackShopGear(Id);
                }
                else if (SelectedShopSale == Id || Player->IsGearEquippedByParty(Id) || !Player->OwnsGear(Id))
                {
                    EquipmentNotice = Player->SellShopGear(Id);
                    SelectedShopSale = NAME_None;
                }
                else
                {
                    SelectedShopSale = Id;
                    EquipmentNotice = LOCTEXT("ConfirmSaleInstructions", "Select the item again to confirm the sale.");
                }
                return FReply::Handled();
            }));
        }
        Frame->AddSlot().AutoHeight().Padding(8, 4)[Text(TAttribute<FText>::CreateLambda([this]
        {
            return EquipmentNotice;
        }))];
    }

    if (bInventory || (bEquipment && !Roster.IsEmpty()))
    {
        const auto Items = Player->GetGearMenuItems();
        if (Items.IsEmpty())
        {
            Label(LOCTEXT("Empty", "No equipment in inventory."));
        }
        for (const FABGearItem* Item : Items)
        {
            if (bInventory)
            {
                Label(FText::Format(LOCTEXT("Item", "{0}\n{1}"), Item->Name, ABPartyGear::DescribeEffects(Item->Stats)));
                continue;
            }
            Button(TAttribute<FText>::CreateLambda([this, Player, Item, SelectedMember]
            {
                const FName Warrior = SelectedMember().MemberId;
                FABGearStats Projected;
                bool bRemoving = false;
                if (!Player->PreviewEquipment(Warrior, Item->Id, bOffHand, Projected, bRemoving))
                {
                    return FText::Format(LOCTEXT("UnavailableEquipmentRow", "{0}   |   Unavailable\n{1}"),
                        Item->Name, ABPartyGear::DescribeEffects(Item->Stats));
                }
                const FABGearStats Current = Player->GetBattleGear(Warrior);
                const auto Signed = [](int32 Value)
                {
                    FNumberFormattingOptions Format;
                    Format.SetAlwaysSign(true);
                    return FText::AsNumber(Value, &Format);
                };
                return FText::Format(LOCTEXT("EquipmentComparison", "{0}   |   {1}\n{2}\nChange: HP {3}   Power {4}   Armor {5}"),
                    Item->Name, bRemoving ? LOCTEXT("RemoveItem", "Unequip") : LOCTEXT("EquipItem", "Equip"),
                    ABPartyGear::DescribeEffects(Item->Stats), Signed(Projected.Health - Current.Health),
                    Signed(Projected.Power - Current.Power), Signed(Projected.Armor - Current.Armor));
            }), FOnClicked::CreateWeakLambda(this, [this, Player, Item, SelectedMember]
            {
                Player->ChangeEquipment(SelectedMember().MemberId, Item->Id, bOffHand);
                EquipmentNotice = Player->GetWaystationNotice();
                return FReply::Handled();
            }));
        }
        if (bEquipment)
        {
            Frame->AddSlot().AutoHeight().Padding(8, 4)[Text(TAttribute<FText>::CreateLambda([this]
            {
                return EquipmentNotice;
            }))];
        }
    }

    if (!bTitle && !bNewCampaign)
    {
        Button(bRoot ? LOCTEXT("Resume", "Resume") : LOCTEXT("Back", "Back"),
            FOnClicked::CreateWeakLambda(this, [Router] { Router->Back(); return FReply::Handled(); }));
    }
    Frame->AddSlot().AutoHeight().Padding(8, 4)[Text(Player->IsAtTitleScreen()
        ? LOCTEXT("TitleControls", "D-pad or arrows: Navigate   |   A or Enter: Confirm")
        : bMemberScreen
        ? LOCTEXT("MemberControls", "Shoulders or Page Up / Down: Party member   |   Menu: Resume")
        : bJournal ? LOCTEXT("JournalControls", "Shoulders or Page Up / Down: Turn page   |   Menu: Resume")
        : LOCTEXT("MenuControls", "Menu or M: Resume   |   B or Esc: Back"))];
    if (bTitle)
    {
        return SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor_Lambda([Player]
            {
                return Player->UsesHighContrastCampaignMenu() ? FLinearColor::Black : FLinearColor(0.025f, 0.022f, 0.019f, 0.82f);
            })
            .HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(20)
            [SNew(SBox).WidthOverride(780).HeightOverride(570)
                [SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                    .BorderBackgroundColor_Lambda([Player, Brass]
                    {
                        return Player->UsesHighContrastCampaignMenu() ? FLinearColor::White : Brass;
                    })
                    .Padding(FMargin(0, 2, 0, 0))
                    [SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                        .BorderBackgroundColor_Lambda([Player]
                        {
                            return Player->UsesHighContrastCampaignMenu() ? FLinearColor::Black : FLinearColor(0.022f, 0.018f, 0.015f, 0.96f);
                        })
                        .Padding(22)[Frame]]]];
    }
    return SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).HAlign(HAlign_Center).VAlign(VAlign_Fill).Padding(FMargin(16, 14))
        .BorderBackgroundColor(FLinearColor(FColor::FromHex(TEXT("101010ED"))))
        [SNew(SBox).WidthOverride(760)
            [SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).Padding(2).BorderBackgroundColor_Lambda([Player, Brass] { return Player->UsesHighContrastCampaignMenu() ? FLinearColor::White : Brass; })
                [SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).Padding(16).BorderBackgroundColor_Lambda([Player] { return Player->UsesHighContrastCampaignMenu() ? FLinearColor::Black : FLinearColor(FColor::FromHex(TEXT("242323"))); })[Frame]]]];
}

void UABCampaignMenu::TurnJournalPage(int32 Direction)
{
    JournalIndex = FMath::Clamp(JournalIndex + Direction, 0, FMath::Max(0, JournalEntries.Num() - 1));
}

void UABCampaignMenu::SwitchMember(int32 Direction)
{
    const int32 Count = GetDefault<AABFuriousFiveExplorer>()->Roster.Num();
    if (Count > 0)
    {
        MemberIndex = (MemberIndex + Direction + Count) % Count;
        EquipmentNotice = FText::GetEmpty();
    }
}

FReply UABCampaignMenu::NativeOnFocusReceived(const FGeometry& Geometry, const FFocusEvent& Event)
{
    if (const TSharedPtr<SWidget> Action = FirstAction.Pin())
    {
        return FReply::Handled().SetUserFocus(Action.ToSharedRef(), Event.GetCause());
    }
    return Super::NativeOnFocusReceived(Geometry, Event);
}

void UABCampaignMenu::ReleaseSlateResources(bool bReleaseChildren)
{
    FirstAction.Reset();
    Super::ReleaseSlateResources(bReleaseChildren);
}

FReply UABCampaignMenu::NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
    const FKey Key = Event.GetKey();
    if (Key == EKeys::M || Key == EKeys::Gamepad_Special_Right)
    {
        auto* Router = GetOwningLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>();
        if (!GetOwningPlayer<AABPlayerController>()->IsAtTitleScreen())
        {
            Router->CloseAll();
        }
        else if (Router->GetDepth() > 1)
        {
            Router->Back();
        }
        return FReply::Handled();
    }
    if (IsA<UABJournalScreen>())
    {
        if (Key == EKeys::Gamepad_LeftShoulder || Key == EKeys::PageUp)
        {
            TurnJournalPage(-1);
            return FReply::Handled();
        }
        if (Key == EKeys::Gamepad_RightShoulder || Key == EKeys::PageDown)
        {
            TurnJournalPage(1);
            return FReply::Handled();
        }
    }
    if (IsA<UABEquipmentScreen>() || IsA<UABSkillsScreen>() || IsA<UABStatusScreen>() || IsA<UABShopScreen>())
    {
        if (Key == EKeys::Gamepad_LeftShoulder || Key == EKeys::PageUp)
        {
            SwitchMember(-1);
            return FReply::Handled();
        }
        if (Key == EKeys::Gamepad_RightShoulder || Key == EKeys::PageDown)
        {
            SwitchMember(1);
            return FReply::Handled();
        }
    }
    if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right)
    {
        if (!IsA<UABTitleScreen>())
        {
            GetOwningLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>()->Back();
        }
        return FReply::Handled();
    }
    return Super::NativeOnPreviewKeyDown(Geometry, Event);
}

void UABShopScreen::NativeConstruct()
{
    Super::NativeConstruct();
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->SetMusic(EABMusic::Shop);
    }
}

void UABShopScreen::NativeDestruct()
{
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->SetMusic(EABMusic::Explore);
    }
    Super::NativeDestruct();
}

#undef LOCTEXT_NAMESPACE
