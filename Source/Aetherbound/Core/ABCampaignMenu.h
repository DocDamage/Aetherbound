#pragma once

#include "JRPGUIScreen.h"
#include "ABCampaignMenu.generated.h"

UCLASS()
class UABCampaignMenu : public UJRPGUIScreen
{
    GENERATED_BODY()

public:
    int32 GetHelpTopicIndex() const { return HelpTopicIndex; }
    int32 GetJournalIndex() const { return JournalIndex; }
    int32 GetSelectedMemberIndex() const { return MemberIndex; }

protected:
    virtual void NativeOnInitialized() override;
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual FReply NativeOnFocusReceived(const FGeometry& Geometry, const FFocusEvent& Event) override;
    virtual FReply NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
    void SwitchMember(int32 Direction);
    void TurnJournalPage(int32 Direction);
    TArray<FName> JournalEntries;
    int32 JournalIndex = 0;
    int32 MemberIndex = 0;
    int32 HelpTopicIndex = 0;
    int32 DialogueHistoryIndex = 0;
    FName SelectedShopSale;
    FText TitleNotice;
    FText SaveNotice;
    FText RouteNotice;
    int32 FormationOrigin = INDEX_NONE;
    FText FormationNotice;
    bool bOffHand = false;
    FText EquipmentNotice;
    TWeakPtr<SWidget> FirstAction;
};

UCLASS()
class UABInventoryScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABEquipmentScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABStatusScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABSkillsScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABJournalScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABStatisticsScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABEncyclopediaScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABRecordedLoreScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABEncyclopediaItemsScreen : public UABInventoryScreen
{
    GENERATED_BODY()
};

UCLASS()
class UABAccessibilityScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABSettingsScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABControlsScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABAudioSettingsScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABFormationScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABSaveScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABOverwriteSaveScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABLoadSaveScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABWorldMapScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABTitleScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABNewCampaignScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABFieldGuideScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABShopScreen : public UABCampaignMenu
{
    GENERATED_BODY()

protected:
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
};

UCLASS()
class UABShopSellScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABShopBuybackScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};

UCLASS()
class UABDialogueHistoryScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};
