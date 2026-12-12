#pragma once

#include "JRPGUIScreen.h"
#include "ABCampaignMenu.generated.h"

UCLASS()
class UABCampaignMenu : public UJRPGUIScreen
{
    GENERATED_BODY()

protected:
    virtual void NativeOnInitialized() override;
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual FReply NativeOnFocusReceived(const FGeometry& Geometry, const FFocusEvent& Event) override;
    virtual FReply NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
    TWeakPtr<SWidget> FirstAction;
};

UCLASS()
class UABInventoryScreen : public UABCampaignMenu
{
    GENERATED_BODY()
};
