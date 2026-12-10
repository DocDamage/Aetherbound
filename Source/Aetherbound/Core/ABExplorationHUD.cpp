#include "ABExplorationHUD.h"

#include "ABPlayerController.h"
#include "../Combat/ABCatacombsWard.h"
#include "../Movement/ABExplorer.h"
#include "../World/ABBuildingDoor.h"
#include "../World/ABDiscoveryMarker.h"
#include "../World/ABRoomLamp.h"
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
    if (!Canvas || !Player)
    {
        return;
    }
    if (Player->IsJournalOpen())
    {
        DrawJournal(*Player);
        return;
    }
    const AABCatacombsWard* ActiveWard = Player->GetActiveCatacombsWard();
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
            const FText ClockLabel = ActiveWard ? LOCTEXT("Clock", "Day {0}  {1}")
                : LOCTEXT("ClockAndJournal", "Day {0}  {1}    |    J / View   Journal");
            DrawCaption(FText::Format(ClockLabel,
                Clock->GetDay() + 1, Time), 27.0f);
        }
        DrawCaption(Player->GetWaystationNotice(), 50.0f);
    }
    const AABBuildingDoor* Door = Player->FindBuildingDoor();
    const AABRoomLamp* Lamp = !Door ? Player->FindInteriorLamp() : nullptr;
    const AABExplorer* Explorer = Cast<AABExplorer>(Player->GetPawn());
    if (ActiveWard)
    {
        DrawWardCombat(*ActiveWard, Explorer);
        return;
    }
    const FText Traversal = Explorer && !Door && !Lamp ? Explorer->GetTraversalPrompt() : FText::GetEmpty();
    const bool bCanInteract = !Door && !Lamp && Traversal.IsEmpty();
    const AABCatacombsArchive* Archive = bCanInteract ? Player->FindCatacombsArchive() : nullptr;
    const AABCatacombsWard* Ward = bCanInteract && !Archive ? Player->FindCatacombsWard() : nullptr;
    const AABDiscoveryMarker* Discovery = bCanInteract && !Archive && !Ward ? Player->FindDiscovery() : nullptr;
    const AABWaystation* Station = bCanInteract && !Discovery ? Player->FindWaystation() : nullptr;
    const AABTravelExit* Exit = bCanInteract && !Archive && !Ward && !Discovery && !Station ? Player->FindTravelExit() : nullptr;
    if (!Door && !Lamp && Traversal.IsEmpty() && !Archive && !Ward && !Discovery && !Station && !Exit)
    {
        return;
    }

    FText Message;
    if (Door)
    {
        Message = Door->bInteriorExit
            ? LOCTEXT("LeaveBuilding", "E / West button   Leave")
            : FText::Format(LOCTEXT("EnterBuilding", "E / West button   Enter {0}"), Door->BuildingName);
    }
    else if (Lamp)
    {
        Message = Lamp->IsLit() ? LOCTEXT("ExtinguishLamp", "E / West button   Extinguish lamp")
                                : LOCTEXT("LightLamp", "E / West button   Light lamp");
    }
    else if (!Traversal.IsEmpty())
    {
        Message = Traversal;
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
    else if (Ward)
    {
        Message = Player->GetCatacombsProgress() == EABCatacombsProgress::Investigating
            ? LOCTEXT("WakeWard", "E / West   Touch the Ward Seal")
            : LOCTEXT("WardLocked", "The Ward Seal awaits a request from the Royal Archive.");
    }
    else if (Discovery)
    {
        Message = FText::Format(LOCTEXT("ReadDiscovery", "E / West button   Examine {0}"), Discovery->Entry.Title);
    }
    else if (Station)
    {
        Message = FText::Format(LOCTEXT("Waystation", "{0}    E / West   Check in    R / North   Rest until dawn"),
            Station->StationName);
    }
    else if (!Player->CanUseTravelExit(*Exit))
    {
        Message = Exit->bRequiresCatacombsClear ? LOCTEXT("WardStairClosed", "The Hollow Sentinel seals the Ward Stair.")
                                               : LOCTEXT("CoachClosed", "Coach route closed until the River Dispatch is delivered.");
    }
    else
    {
        Message = FText::Format(LOCTEXT("Travel", "E / West button   Travel to {0}"), Exit->DestinationName);
    }
    DrawInteraction(Message);
}

void AABExplorationHUD::DrawInteraction(const FText& Message)
{
    const FString Text = Message.ToString();
    UFont* Font = GEngine->GetMediumFont();
    float Width, Height;
    Canvas->StrLen(Font, Text, Width, Height);
    const float Left = (Canvas->ClipX - Width) * 0.5f;
    const float Top = Canvas->ClipY - Height - 55.0f;
    DrawRect(FLinearColor(0.035f, 0.025f, 0.018f, 0.94f), Left - 14.0f, Top - 7.0f,
        Width + 28.0f, Height + 14.0f);
    DrawText(Text, FLinearColor(0.98f, 0.92f, 0.81f), Left, Top, Font);
}

void AABExplorationHUD::DrawWardCombat(const AABCatacombsWard& Ward, const AABExplorer* Explorer)
{
    const float Left = (Canvas->ClipX - 314.0f) * 0.5f;
    DrawRect(FLinearColor(0.018f, 0.024f, 0.025f, 0.92f), Left, 25.0f, 314.0f, 54.0f);
    UFont* Font = GEngine->GetSmallFont();
    const FLinearColor Ink(0.99f, 0.94f, 0.84f);
    DrawText(LOCTEXT("PlayerWardHealth", "Explorer").ToString(), Ink, Left + 14.0f, 34.0f, Font);
    DrawText(LOCTEXT("SentinelHealth", "Hollow Sentinel").ToString(), Ink, Left + 164.0f, 34.0f, Font);
    for (int32 Index = 0; Index < AABCatacombsWard::MaxHealth; ++Index)
    {
        const FLinearColor Empty(0.16f, 0.18f, 0.18f);
        DrawRect(Index < Ward.GetPlayerHealth() ? FLinearColor(0.68f, 0.86f, 0.68f) : Empty,
            Left + 14.0f + 42.0f * Index, 57.0f, 35.0f, 8.0f);
        DrawRect(Index < Ward.GetWardHealth() ? FLinearColor(1.0f, 0.61f, 0.32f) : Empty,
            Left + 164.0f + 42.0f * Index, 57.0f, 35.0f, 8.0f);
    }
    DrawInteraction(Ward.GetPrompt(Explorer));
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
    const FText Location = Player.IsCourierJournalPage() || Player.IsCatacombsJournalPage() ? Page->Location :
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
