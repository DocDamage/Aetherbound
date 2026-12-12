#include "ABExplorationHUD.h"

#include "ABPlayerController.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "../Movement/ABExplorer.h"
#include "../Party/ABOpeningGathering.h"
#include "../Party/ABPartyBattleComponent.h"
#include "../Party/ABPartyBattleEncounter.h"
#include "../Party/ABPartyGear.h"
#include "../Party/ABPartyShop.h"
#include "../World/ABDiscoveryMarker.h"
#include "../World/ABTownResident.h"
#include "../World/ABTravelExit.h"
#include "../World/ABWorldClock.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "CanvasTypes.h"

#define LOCTEXT_NAMESPACE "ABExplorationHUD"

void AABExplorationHUD::DrawHUD()
{
    Super::DrawHUD();
    const AABPlayerController* Player = Cast<AABPlayerController>(GetOwningPlayerController());
    if (!Canvas || !Player || Player->IsAtTitleScreen())
    {
        return;
    }
    if (Player->IsFieldSelectionOpen())
    {
        DrawFieldSelection(*Player);
        return;
    }
    if (Player->IsEquipmentOpen())
    {
        DrawEquipment(*Player);
        return;
    }
    if (const AABOpeningGathering* Gathering = Player->GetActiveOpeningGathering())
    {
        DrawOpeningGathering(*Gathering, Player->GetWaystationNotice());
        return;
    }
    if (const UABPartyBattleComponent* Battle = Player->GetPartyBattle(); Battle && Battle->IsBattleOpen())
    {
        Battle->DrawBattle(*Canvas);
        return;
    }
    if (Player->IsJournalOpen())
    {
        DrawJournal(*Player);
        return;
    }
    if (Player->GetActiveResident())
    {
        DrawResidentConversation(*Player);
        return;
    }
    if (Player->IsJournalAvailable())
    {
        const FLinearColor Ink(0.95f, 0.91f, 0.79f);
        const FLinearColor Backdrop(0.018f, 0.024f, 0.025f, 0.90f);
        UFont* Caption = GEngine->GetSmallFont();
        const auto DrawCaption = [this, Caption, Ink, Backdrop](const FText& Message, float Y)
        {
            if (!Message.IsEmpty())
            {
                const FString Text = Message.ToString();
                float TextWidth, TextHeight;
                Canvas->StrLen(Caption, Text, TextWidth, TextHeight);
                DrawRect(Backdrop, 24.0f, Y - 4.0f, TextWidth + 16.0f, TextHeight + 8.0f);
                DrawText(Text, Ink, 32.0f, Y, Caption);
            }
        };
        if (const UABWorldClock* Clock = GetGameInstance()->GetSubsystem<UABWorldClock>())
        {
            const int32 Minutes = FMath::FloorToInt32(Clock->GetHour() * 60.0);
            const FText Time = FText::FromString(FString::Printf(TEXT("%02d:%02d"), Minutes / 60, Minutes % 60));
            FText Shortcuts = FText::Format(LOCTEXT("ClockAndJournal", "Day {0}  {1}    |    J / View   Journal"),
                Clock->GetDay() + 1, Time);
            if (Player->IsCompassVisible())
            {
                const FText PingHint = Player->GetRoutePingId().IsNone()
                    ? LOCTEXT("MarkRoute", "P / LT   Mark route") : LOCTEXT("ClearRoute", "P / LT   Clear route");
                Shortcuts = FText::Format(LOCTEXT("ExplorationShortcuts", "{0}    |    {1}"), Shortcuts, PingHint);
            }
            DrawCaption(Shortcuts, 27.0f);
        }
        DrawCaption(Player->GetWaystationNotice(), 50.0f);
        if (!Player->GetFieldRepresentative().IsNone())
        {
            DrawCaption(LOCTEXT("PartyShortcut", "M / Menu   Main menu    |    Tab   Field leader    |    I / R3   Equipment"), 73.0f);
        }
    }
    const AABOpeningGathering* Gathering = Player->FindOpeningGathering();
    const AABPartyBattleEncounter* Encounter = !Gathering ? Player->FindPartyEncounter() : nullptr;
    const AABPartyShop* Shop = !Gathering && !Encounter ? Player->FindPartyShop() : nullptr;
    const bool bCanUseBuilding = !Gathering && !Encounter && !Shop;
    const FText Building = bCanUseBuilding ? Player->GetBuildingInteractionPrompt() : FText::GetEmpty();
    AABTownResident* Resident = bCanUseBuilding && Building.IsEmpty() ? Player->FindTownResident() : nullptr;
    const AABExplorer* Explorer = Cast<AABExplorer>(Player->GetPawn());
    const FText Traversal = Explorer && bCanUseBuilding && Building.IsEmpty() && !Resident
        ? Explorer->GetTraversalPrompt() : FText::GetEmpty();
    const bool bCanUseArchive = bCanUseBuilding && Building.IsEmpty() && !Resident && Traversal.IsEmpty();
    const AABCatacombsArchive* Archive = bCanUseArchive ? Player->FindCatacombsArchive() : nullptr;
    const bool bCanUseLandmark = bCanUseArchive && !Archive;
    const AABDiscoveryMarker* Discovery = bCanUseLandmark ? Player->FindDiscovery() : nullptr;
    const AABWaystation* Station = bCanUseLandmark && !Discovery ? Player->FindWaystation() : nullptr;
    const AABTravelExit* Exit = bCanUseLandmark && !Discovery && !Station ? Player->FindTravelExit() : nullptr;
    if (Building.IsEmpty() && !Resident && Traversal.IsEmpty() && !Gathering && !Encounter && !Shop &&
        !Archive && !Discovery && !Station && !Exit)
    {
        return;
    }

    FText Message;
    if (!Building.IsEmpty())
    {
        Message = Building;
    }
    else if (Resident)
    {
        IInteractableInterface::Execute_GetInteractionWidgetInfo(Resident, Player->GetPawn(), Message);
    }
    else if (!Traversal.IsEmpty())
    {
        Message = Traversal;
    }
    else if (Gathering)
    {
        Message = Gathering->GetPrompt();
    }
    else if (Encounter)
    {
        Message = Player->DescribePartyEncounter(*Encounter);
    }
    else if (Shop)
    {
        Message = Player->DescribePartyShop(*Shop);
    }
    else if (Archive)
    {
        switch (Player->GetCatacombsProgress())
        {
            case EABCatacombsProgress::NotStarted:
                Message = LOCTEXT("AcceptWatch", "E / West   Read the archivist's request");
                break;
            case EABCatacombsProgress::WardDispelled:
                Message = LOCTEXT("ReportWatch", "E / West   Report to the Royal Archive");
                break;
            default:
                Message = LOCTEXT("ReadWatch", "E / West   Read The Silent Watch");
                break;
        }
    }
    else if (Discovery)
    {
        Message = Discovery->InteractionLabel.IsEmpty()
            ? FText::Format(LOCTEXT("ReadDiscovery", "E / West button   Examine {0}"), Discovery->Entry.Title)
            : FText::Format(LOCTEXT("UseDiscovery", "E / West button   {0}"), Discovery->InteractionLabel);
    }
    else if (Station)
    {
        Message = FText::Format(LOCTEXT("Waystation", "{0}    E / West   Check in    R / North   Rest until dawn"),
            Station->StationName);
    }
    else if (!Player->CanUseTravelExit(*Exit))
    {
        if (Exit->ExitId == TEXT("hometown.to-elderboom"))
        {
            Message = LOCTEXT("MeetFirst", "Meet the others at the fountain before leaving.");
        }
        else if (!Exit->RequiredDiscovery.IsNone() && !Player->HasDiscovered(Exit->RequiredDiscovery))
        {
            Message = Exit->LockedMessage.IsEmpty() ? LOCTEXT("RouteLocked", "This route is closed.")
                                                    : Exit->LockedMessage;
        }
        else
        {
            Message = Exit->bRequiresCatacombsClear ? LOCTEXT("WardStairClosed", "The Hollow Sentinel seals the Ward Stair.")
                                                   : LOCTEXT("CoachClosed", "Coach route closed until the River Dispatch is delivered.");
        }
    }
    else
    {
        Message = FText::Format(LOCTEXT("Travel", "E / West button   Travel to {0}"), Exit->DestinationName);
    }
    DrawInteraction(Message);
}

void AABExplorationHUD::DrawFieldSelection(const AABPlayerController& Player)
{
    const auto& Roster = GetDefault<AABFuriousFiveExplorer>()->Roster;
    const float Scale = FMath::Clamp(Canvas->ClipY / 720.0f, 0.75f, 1.5f);
    const float Width = FMath::Min(Canvas->ClipX * 0.44f, 392.0f * Scale);
    const float Left = Canvas->ClipX - Width - 34.0f * Scale;
    const float Top = (Canvas->ClipY - 375.0f * Scale) * 0.5f;
    const float Pad = 20.0f * Scale;
    const FLinearColor Text(0.97f, 0.93f, 0.84f);
    const FLinearColor Soft(0.74f, 0.80f, 0.78f);
    const FLinearColor Accent(0.50f, 0.86f, 0.79f);
    const FLinearColor Panel(0.022f, 0.035f, 0.045f, 0.97f);
    UFont* Medium = GEngine->GetMediumFont();
    UFont* Small = GEngine->GetSmallFont();
    DrawRect(Panel, Left, Top, Width, 375.0f * Scale);
    DrawRect(Accent, Left, Top, Width, 3.0f * Scale);
    DrawText(LOCTEXT("ChooseFieldLeader", "Choose a field leader").ToString(), Text,
        Left + Pad, Top + 22.0f * Scale, Medium, 1.35f * Scale);
    DrawText(LOCTEXT("FieldLeaderAppearance", "Who appears while the five travel").ToString(), Soft,
        Left + Pad, Top + 53.0f * Scale, Small, Scale);
    for (int32 Index = 0; Index < Roster.Num(); ++Index)
    {
        const bool bSelected = Index == Player.GetFieldSelectionIndex();
        const float Row = Top + (87.0f + 39.0f * Index) * Scale;
        if (bSelected)
        {
            DrawRect(FLinearColor(0.10f, 0.27f, 0.28f, 1.0f), Left + 10.0f * Scale, Row, Width - 20.0f * Scale, 32.0f * Scale);
            DrawRect(Accent, Left + 10.0f * Scale, Row, 3.0f * Scale, 32.0f * Scale);
        }
        DrawText(Roster[Index].DisplayName.ToString(), bSelected ? Text : Soft,
            Left + Pad, Row + 7.0f * Scale, Medium, Scale);
    }
    DrawText(LOCTEXT("FieldChooseControls", "Up / Down or D-pad    Select").ToString(),
        Soft, Left + Pad, Top + 292.0f * Scale, Small, Scale);
    DrawText(LOCTEXT("FieldConfirmControls", "Enter / South    Confirm").ToString(),
        Soft, Left + Pad, Top + 313.0f * Scale, Small, Scale);
    const FText Notice = Player.GetWaystationNotice();
    if (!Notice.IsEmpty())
    {
        DrawInteraction(Notice);
    }
    else if (!Player.GetFieldRepresentative().IsNone())
    {
        DrawText(LOCTEXT("FieldCancelControls", "Esc / East    Cancel").ToString(),
            Soft, Left + Pad, Top + 334.0f * Scale, Small, Scale);
    }
}

namespace
{
void DrawDialoguePanel(UCanvas& Canvas, const AABPlayerController& Player, const FText& Speaker,
    const FText& Body, const FText& Footer, const TArray<FText>& Topics, int32 SelectedTopic)
{
    if (Canvas.ClipX <= 36.f || Canvas.ClipY <= 36.f)
    {
        return;
    }
    const bool bHighContrast = Player.UsesHighContrastCampaignMenu();
    const FLinearColor Panel = bHighContrast ? FLinearColor::Black : FLinearColor(0.022f, 0.035f, 0.045f, 0.97f);
    const FLinearColor Accent = bHighContrast ? FLinearColor::White : FLinearColor(0.54f, 0.86f, 0.78f);
    const FLinearColor Ink = bHighContrast ? FLinearColor::White : FLinearColor(0.97f, 0.93f, 0.84f);
    const FLinearColor Secondary = bHighContrast ? FLinearColor::White : FLinearColor(0.74f, 0.80f, 0.78f);
    const FLinearColor Focus = bHighContrast ? FLinearColor(0.10f, 0.10f, 0.10f) : FLinearColor(0.135f, 0.29f, 0.29f, 0.93f);
    UFont* BodyFont = GEngine->GetMediumFont();
    UFont* FooterFont = GEngine->GetSmallFont();

    const float BaseScale = FMath::Clamp(FMath::Min(Canvas.ClipY / 720.f, Canvas.ClipX / 900.f), 0.60f, 1.50f);
    float Scale = BaseScale * (Player.UsesLargeCampaignMenuText() ? 1.50f : 1.f);
    constexpr float Margin = 18.f;
    constexpr float Padding = 22.f;
    constexpr float BodyLineHeight = 22.f;
    constexpr float FooterLineHeight = 17.f;
    constexpr float MaxWidth = 800.f;
    float Width = 0.f;
    float Height = 0.f;
    TArray<FWrappedStringElement> BodyLines;
    TArray<FWrappedStringElement> FooterLines;
    TArray<TArray<FWrappedStringElement>> TopicLines;
    for (;;)
    {
        Width = FMath::Min(Canvas.ClipX - Margin * 2.f, MaxWidth * Scale);
        const float WrapWidth = FMath::Max(1.f, Width - Padding * 2.f * Scale);
        const auto Wrap = [&Canvas, Scale, WrapWidth](const FText& Text, UFont* Font, TArray<FWrappedStringElement>& Lines)
        {
            Lines.Reset();
            FTextSizingParameters Bounds(0.f, 0.f, WrapWidth, 0.f, Font);
            Bounds.Scaling = FVector2D(Scale, Scale);
            Canvas.WrapString(Bounds, 0.f, Text.ToString(), Lines);
        };
        Wrap(Body, BodyFont, BodyLines);
        Wrap(Footer, FooterFont, FooterLines);
        TopicLines.SetNum(Topics.Num());
        float TopicHeight = 0.f;
        for (int32 Index = 0; Index < Topics.Num(); ++Index)
        {
            const FText Topic = Index == SelectedTopic
                ? FText::Format(LOCTEXT("DialogueTopicFocus", "> {0}"), Topics[Index]) : Topics[Index];
            Wrap(Topic, BodyFont, TopicLines[Index]);
            TopicHeight += BodyLineHeight * TopicLines[Index].Num() + 4.f;
        }
        Height = (62.f + BodyLineHeight * BodyLines.Num() + TopicHeight + FooterLineHeight * FooterLines.Num()) * Scale;
        if (Height <= Canvas.ClipY - Margin * 2.f)
        {
            break;
        }
        Scale *= 0.85f;
    }

    const float Left = (Canvas.ClipX - Width) * 0.5f;
    const float Top = Canvas.ClipY - Height - Margin;
    const float TextX = Left + Padding * Scale;
    const auto Rect = [&Canvas](float X, float Y, float W, float H, const FLinearColor& Color)
    {
        FCanvasTileItem Item(FVector2D(X, Y), FVector2D(W, H), Color);
        Item.BlendMode = SE_BLEND_Translucent;
        Canvas.DrawItem(Item);
    };
    const auto Draw = [&Canvas, TextX, Scale](float Y, const FString& Text, UFont* Font,
        const FLinearColor& Color, float Size = 1.f)
    {
        FCanvasTextItem Item(FVector2D(TextX, Y), FText::FromString(Text), Font, Color);
        Item.Scale = FVector2D(Size * Scale);
        Canvas.DrawItem(Item);
    };

    Rect(Left, Top, Width, Height, Panel);
    Rect(Left, Top, Width, 3.f * Scale, Accent);
    Draw(Top + 12.f * Scale, Speaker.ToString(), BodyFont, Accent, 1.12f);
    float Y = Top + 38.f * Scale;
    for (const FWrappedStringElement& Line : BodyLines)
    {
        Draw(Y, Line.Value, BodyFont, Ink);
        Y += BodyLineHeight * Scale;
    }
    Y += 4.f * Scale;
    for (int32 Index = 0; Index < TopicLines.Num(); ++Index)
    {
        const bool bSelected = Index == SelectedTopic;
        if (bSelected)
        {
            Rect(TextX - 9.f * Scale, Y - 1.f * Scale, Width - (2.f * Padding - 18.f) * Scale,
                (BodyLineHeight * TopicLines[Index].Num() + 1.f) * Scale, Focus);
        }
        for (const FWrappedStringElement& Line : TopicLines[Index])
        {
            Draw(Y, Line.Value, BodyFont, bSelected ? Accent : Ink);
            Y += BodyLineHeight * Scale;
        }
        Y += 4.f * Scale;
    }
    Y += 6.f * Scale;
    for (const FWrappedStringElement& Line : FooterLines)
    {
        Draw(Y, Line.Value, FooterFont, Secondary);
        Y += FooterLineHeight * Scale;
    }
}
}

void AABExplorationHUD::DrawOpeningGathering(const AABOpeningGathering& Gathering, const FText& Notice)
{
    const auto* Player = CastChecked<AABPlayerController>(GetOwningPlayerController());
    const FText Footer = Notice.IsEmpty() ? LOCTEXT("ContinueOpening", "E / West   Continue    J / View   History") : Notice;
    DrawDialoguePanel(*Canvas, *Player, Gathering.GetSpeaker(), Gathering.GetLine(), Footer, {}, INDEX_NONE);
}

void AABExplorationHUD::DrawInteraction(const FText& Message)
{
    if (Message.IsEmpty() || Canvas->ClipX <= 52.0f || Canvas->ClipY <= 62.0f)
    {
        return;
    }

    const auto* Player = CastChecked<AABPlayerController>(GetOwningPlayerController());
    const bool bHighContrast = Player->UsesHighContrastCampaignMenu();
    const FString Text = Message.ToString();
    UFont* Font = GEngine->GetMediumFont();
    float Width, Height;
    Canvas->StrLen(Font, Text, Width, Height);
    const float PreferredScale = Player->UsesLargeCampaignMenuText() ? 1.5f : 1.0f;
    const float Scale = FMath::Min(PreferredScale, (Canvas->ClipX - 52.0f) / FMath::Max(Width, 1.0f));
    Width *= Scale;
    Height *= Scale;
    const float Left = (Canvas->ClipX - Width) * 0.5f;
    const float Top = Canvas->ClipY - Height - 55.0f;
    const FLinearColor Background = bHighContrast ? FLinearColor::Black : FLinearColor(0.035f, 0.025f, 0.018f, 0.94f);
    const FLinearColor Ink = bHighContrast ? FLinearColor::White : FLinearColor(0.98f, 0.92f, 0.81f);
    DrawRect(Background, Left - 14.0f, Top - 7.0f,
        Width + 28.0f, Height + 14.0f);
    DrawText(Text, Ink, Left, Top, Font, Scale);
}

void AABExplorationHUD::DrawResidentConversation(const AABPlayerController& Player)
{
    const AABTownResident& Resident = *Player.GetActiveResident();
    TArray<FText> Topics;
    for (const FABResidentTopic& Topic : Resident.Topics)
    {
        Topics.Add(Topic.Question);
    }
    DrawDialoguePanel(*Canvas, Player, Resident.ResidentName, Player.GetResidentReply(),
        LOCTEXT("ResidentDialogueControls", "D-pad / arrows   Topics    Enter / West   Ask    Esc / East   Leave    J / View   History"),
        Topics, Player.GetResidentTopic());
}

void AABExplorationHUD::DrawEquipment(const AABPlayerController& Player)
{
    const auto& Roster = GetDefault<AABFuriousFiveExplorer>()->Roster;
    if (!Roster.IsValidIndex(Player.GetGearWarrior()))
    {
        return;
    }
    const FABFuriousFiveMember& Warrior = Roster[Player.GetGearWarrior()];
    const FABGearStats Gear = Player.GetBattleGear(Warrior.MemberId);
    const auto Items = Player.GetGearMenuItems();
    const float Scale = FMath::Clamp(FMath::Min(Canvas->ClipY / 720.0f, Canvas->ClipX / 960.0f), 0.62f, 1.4f);
    const float Width = FMath::Min(Canvas->ClipX - 24.0f, 780.0f * Scale);
    constexpr int32 RowsPerPage = 9;
    const int32 FirstRow = (Player.GetGearCursor() / RowsPerPage) * RowsPerPage;
    const float Height = (227.0f + 31.0f * FMath::Clamp(Items.Num(), 1, RowsPerPage)) * Scale;
    const float X = (Canvas->ClipX - Width) * 0.5f;
    const float Y = (Canvas->ClipY - Height) * 0.5f;
    const FLinearColor Ink(0.97f, 0.93f, 0.84f);
    const FLinearColor Muted(0.69f, 0.75f, 0.74f);
    const FLinearColor Accent(0.60f, 0.88f, 0.78f);
    DrawRect(FLinearColor(0.02f, 0.032f, 0.042f, 0.98f), X, Y, Width, Height);
    DrawRect(Accent, X, Y, Width, 3.0f * Scale);
    const auto Caption = [this, X, Y, Scale](FText Text, float Left, float Top, FLinearColor Color, bool bHeading = false)
    {
        DrawText(Text.ToString(), Color, X + Left * Scale, Y + Top * Scale,
            bHeading ? GEngine->GetMediumFont() : GEngine->GetSmallFont(), (bHeading ? 1.22f : 1.10f) * Scale);
    };
    Caption(Player.GetEquipmentTitle(), 22, 19, Ink, true);
    Caption(FText::Format(LOCTEXT("GearGold", "{0} gold"), Player.GetPartyGold()), 640, 24, Accent);
    Caption(FText::Format(LOCTEXT("GearRank", "Rank {0}  •  {1} XP"),
        Player.GetPartyRank(), Player.GetPartyExperience()), 555, 55, Accent);
    Caption(FText::Format(LOCTEXT("GearWarrior", "{0}  •  {1}"), Warrior.DisplayName,
        ABPartyGear::WeaponFamily(Warrior.MemberId)), 22, 54, Accent, true);
    Caption(FText::Format(LOCTEXT("GearTotal", "Power +{0}    Armor +{1}    Max HP +{2}"),
        Gear.Power, Gear.Armor, Gear.Health), 22, 85, Muted);
    Caption(Player.IsSelectingOffHand() ? LOCTEXT("SelectOffHand", "Off hand") : LOCTEXT("SelectPrimaryHand", "Main hand"),
        640, 85, Accent);
    if (Items.IsEmpty())
    {
        Caption(LOCTEXT("EmptyGear", "The shared inventory has no equipment yet."), 22, 138, Muted);
    }
    if (Items.IsValidIndex(Player.GetGearCursor()))
    {
        Caption(ABPartyGear::DescribeEffects(Items[Player.GetGearCursor()]->Stats), 22, Height / Scale - 84, Muted);
    }
    for (int32 Index = FirstRow; Index < FMath::Min(FirstRow + RowsPerPage, Items.Num()); ++Index)
    {
        const FABGearItem& Item = *Items[Index];
        const float Row = 134.0f + (Index - FirstRow) * 31.0f;
        if (Index == Player.GetGearCursor())
        {
            DrawRect(FLinearColor(0.095f, 0.215f, 0.235f, 1.0f), X + 12.0f * Scale,
                Y + Row * Scale, Width - 24.0f * Scale, 28.0f * Scale);
        }
        const FLinearColor Color = Item.CanEquip(Warrior.MemberId) ? Ink : Muted;
        Caption(Item.Name, 22, Row + 4, Color);
        Caption(FText::Format(LOCTEXT("GearEffect", "Power +{0}   Armor +{1}   HP +{2}"),
            Item.Stats.Power, Item.Stats.Armor, Item.Stats.Health), 280, Row + 4, Color);
        Caption(ABPartyGear::GripName(Item.Grip), 505, Row + 4, Muted);
        const bool bOffHandEquipped = Player.GetEquippedOffHand(Warrior.MemberId) == Item.Id;
        const bool bEquipped = Player.GetEquippedGear(Warrior.MemberId, Item.IsWeapon()) == Item.Id;
        FText Status = FText::Format(LOCTEXT("GearPrice", "{0} gold"), Item.Price);
        if (Player.OwnsGear(Item.Id))
        {
            Status = bOffHandEquipped ? LOCTEXT("EquippedOffHand", "Off hand")
                : bEquipped ? LOCTEXT("Equipped", "Equipped") : LOCTEXT("Owned", "Owned");
        }
        else if (Player.GetPartyRank() < Item.MinimumRank)
        {
            Status = FText::Format(LOCTEXT("GearRequiredRank", "Rank {0}"), Item.MinimumRank);
        }
        Caption(Status, 640, Row + 4, bEquipped || bOffHandEquipped ? Accent : Color);
    }
    if (!Player.GetWaystationNotice().IsEmpty())
    {
        Caption(Player.GetWaystationNotice(), 22, Height / Scale - 64, Accent);
    }
    Caption(LOCTEXT("GearKeys", "← / →  Warrior   ↑ / ↓  Item   Q / LB  Hand   Enter / West  Select   Esc / East  Close"),
        22, Height / Scale - 34, Muted);
}

void AABExplorationHUD::DrawJournal(const AABPlayerController& Player)
{
    const FABDiscoveryEntry* Page = Player.GetJournalEntry();
    if (!Page)
    {
        return;
    }

    UFont* BodyFont = GEngine->GetMediumFont();
    UFont* CaptionFont = GEngine->GetSmallFont();
    const FLinearColor Ink(0.97f, 0.93f, 0.84f);
    const FLinearColor Muted(0.75f, 0.79f, 0.75f);
    const FLinearColor Accent(0.66f, 0.86f, 0.76f);
    const float Scale = FMath::Clamp(Canvas->ClipY / 720.0f, 0.72f, 1.6f);
    const float Width = FMath::Min(Canvas->ClipX - 36.0f, 700.0f * Scale);
    const float Left = (Canvas->ClipX - Width) * 0.5f;
    const float Pad = 28.0f * Scale;
    const float TextX = Left + Pad;
    const FString Details = Page->Details.ToString();
    FTextSizingParameters Bounds(0.0f, 0.0f, Width - 2.0f * Pad, 0.0f, BodyFont);
    Bounds.Scaling = FVector2D(Scale, Scale);
    TArray<FWrappedStringElement> Lines;
    Canvas->WrapString(Bounds, 0.0f, Details, Lines);
    const float LineHeight = 24.0f * Scale;
    const float Height = FMath::Max(248.0f * Scale, (198.0f + 24.0f * Lines.Num()) * Scale);
    const float Top = (Canvas->ClipY - Height) * 0.5f;
    DrawRect(FLinearColor(0.018f, 0.024f, 0.025f, 0.96f), Left, Top, Width, Height);
    DrawRect(Accent, Left, Top, Width, 3.0f);

    const int32 Found = Player.GetEldervaleTrailCount();
    const int32 Total = Player.GetEldervaleTrailTotal();
    const FText Progress = Found == Total
        ? LOCTEXT("TrailComplete", "Eldervale trail complete")
        : FText::Format(LOCTEXT("TrailProgress", "Eldervale trail  {0} / {1}"), Found, Total);
    const FText PageStatus = Player.HasDiscovered(Player.GetJournalSelection())
        ? LOCTEXT("Discovered", "Recorded")
        : LOCTEXT("Clue", "Clue");
    DrawText(LOCTEXT("JournalTitle", "Wayfarer's Journal").ToString(), Ink,
        TextX, Top + 19.0f * Scale, BodyFont, 1.30f * Scale);
    DrawText(Progress.ToString(), Accent, TextX, Top + 55.0f * Scale, CaptionFont, 1.12f * Scale);
    DrawText(Page->Title.ToString(), Ink, TextX, Top + 86.0f * Scale, BodyFont, 1.16f * Scale);
    const FText Location = Player.IsCourierJournalPage() || Player.IsCatacombsJournalPage() ||
        Player.IsIronreachJournalPage() || Player.IsTidebreakJournalPage() || Player.IsNerathisJournalPage() ? Page->Location :
        FText::Format(LOCTEXT("JournalLocation", "{0}   |   {1}"), Page->Location, PageStatus);
    DrawText(Location.ToString(),
        Muted, TextX, Top + 114.0f * Scale, CaptionFont, 1.11f * Scale);
    float LineY = Top + 145.0f * Scale;
    for (const FWrappedStringElement& Line : Lines)
    {
        DrawText(Line.Value, Ink, TextX, LineY, BodyFont, Scale);
        LineY += LineHeight;
    }
    const FText Controls = Player.HasPendingExplorationSave()
        ? LOCTEXT("SavePending", "Save pending   |   J / View to close and retry")
        : FText::Format(LOCTEXT("JournalPages", "{0} / {1}   |   PgUp / PgDn or LB / RB   |   J / View to close"),
            Player.GetJournalPageIndex() + 1, Player.GetJournalPageCount());
    DrawText(Controls.ToString(), Muted, TextX, Top + Height - 34.0f * Scale, CaptionFont, Scale);
}

#undef LOCTEXT_NAMESPACE
