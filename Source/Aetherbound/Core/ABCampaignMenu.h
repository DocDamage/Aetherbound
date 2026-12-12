#pragma once

#include "JRPGUIScreen.h"
#include "ABCampaignMenu.generated.h"

UCLASS()
class UABCampaignMenu : public UJRPGUIScreen
{
    GENERATED_BODY()

public:
    int32 GetSelectedMemberIndex() const { return MemberIndex; }

protected:
    virtual void NativeOnInitialized() override;
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual FReply NativeOnFocusReceived(const FGeometry& Geometry, const FFocusEvent& Event) override;
    virtual FReply NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
    void SwitchMember(int32 Direction);
    int32 MemberIndex = 0;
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
