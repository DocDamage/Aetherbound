#include "ABCampaignMenu.h"

#include "ABPlayerController.h"
#include "../FuriousFive/ABFuriousFiveExplorer.h"
#include "../Party/ABPartyGear.h"
#include "Engine/LocalPlayer.h"
#include "InputCoreTypes.h"
#include "JRPGUIMenuRouter.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "ABCampaignMenu"

void AABPlayerController::OpenCampaignMenu()
{
    if (IsJournalAvailable() && !IsJournalOpen() && !IsPartyInputModal() && !GetActiveResident() && GetLocalPlayer())
    {
        GetLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>()->OpenRoot(UABCampaignMenu::StaticClass(), true, true);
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
    TSharedRef<SVerticalBox> Body = SNew(SVerticalBox);
    const FLinearColor Brass(FColor::FromHex(TEXT("C1A064")));
    const FLinearColor Ink(FColor::FromHex(TEXT("E9DFCA")));
    const auto Label = [&Body, Ink](const FText& Text, bool bHeading = false)
    {
        Body->AddSlot().AutoHeight().Padding(0, 6)[SNew(STextBlock).Text(Text).ColorAndOpacity(Ink)
            .Font(FCoreStyle::GetDefaultFontStyle(bHeading ? "Bold" : "Regular", bHeading ? 34 : 19))];
    };
    FirstAction.Reset();
    const auto Button = [this, &Body](const FText& Text, FOnClicked Action)
    {
        TSharedRef<SButton> Row = SNew(SButton).ContentPadding(FMargin(14, 8)).OnClicked(Action)
            [SNew(STextBlock).Text(Text).Font(FCoreStyle::GetDefaultFontStyle("Bold", 18))];
        if (!FirstAction.IsValid())
        {
            FirstAction = Row;
        }
        Body->AddSlot().AutoHeight().Padding(0, 4)[Row];
    };
    Label(bInventory ? LOCTEXT("InventoryTitle", "Inventory") : LOCTEXT("MainTitle", "Aetherbound"), true);
    Label(FText::Format(LOCTEXT("PartyTotals", "Party rank {0}   |   Gold {1}"),
        Player->GetPartyRank(), Player->GetPartyGold()));
    if (bInventory)
    {
        TSharedRef<SScrollBox> Items = SNew(SScrollBox);
        int32 Count = 0;
        for (const FABGearItem& Item : ABPartyGear::Catalog())
        {
            if (Player->OwnsGear(Item.Id))
            {
                Items->AddSlot().Padding(8, 4)[SNew(STextBlock).AutoWrapText(true)
                    .Font(FCoreStyle::GetDefaultFontStyle("Regular", 18)).ColorAndOpacity(Ink)
                    .Text(FText::Format(LOCTEXT("Item", "{0}   {1}"), Item.Name, ABPartyGear::DescribeEffects(Item.Stats)))];
                ++Count;
            }
        }
        if (Count == 0)
        {
            Label(LOCTEXT("Empty", "No equipment in inventory."));
        }
        Body->AddSlot().AutoHeight()[SNew(SBox).MaxDesiredHeight(300)[Items]];
    }
    else
    {
        for (const FABFuriousFiveMember& Member : GetDefault<AABFuriousFiveExplorer>()->Roster)
        {
            Label(Member.DisplayName);
        }
        Button(LOCTEXT("Inventory", "Inventory"), FOnClicked::CreateWeakLambda(this, [Router]
        {
            Router->Push(UABInventoryScreen::StaticClass());
            return FReply::Handled();
        }));
        Button(LOCTEXT("Equipment", "Equipment"), FOnClicked::CreateWeakLambda(this, [Player, Router]
        {
            Router->CloseAll();
            Player->ToggleEquipment();
            return FReply::Handled();
        }));
    }
    Button(bInventory ? LOCTEXT("Back", "Back") : LOCTEXT("Resume", "Resume"),
        FOnClicked::CreateWeakLambda(this, [Router] { Router->Back(); return FReply::Handled(); }));
    return SNew(SBorder).HAlign(HAlign_Center).VAlign(VAlign_Center)
        .BorderBackgroundColor(FLinearColor(FColor::FromHex(TEXT("101010ED"))))
        [SNew(SBox).WidthOverride(760)
            [SNew(SBorder).Padding(2).BorderBackgroundColor(Brass)
                [SNew(SBorder).Padding(30).BorderBackgroundColor(FLinearColor(FColor::FromHex(TEXT("242323"))))[Body]]]];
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
    if (!IsA<UABInventoryScreen>() && (Key == EKeys::Enter || Key == EKeys::Gamepad_FaceButton_Bottom) &&
        HasKeyboardFocus())
    {
        GetOwningLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>()->Push(UABInventoryScreen::StaticClass());
        return FReply::Handled();
    }
    if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right || Key == EKeys::Gamepad_Special_Right)
    {
        GetOwningLocalPlayer()->GetSubsystem<UJRPGUIMenuRouter>()->Back();
        return FReply::Handled();
    }
    return Super::NativeOnPreviewKeyDown(Geometry, Event);
}

#undef LOCTEXT_NAMESPACE
