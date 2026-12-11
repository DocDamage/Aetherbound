#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "JRPGUIScreen.generated.h"

class UWidget;

/** Base for menu widgets authored in UMG. Set the initial target to a focusable child. */
UCLASS(Abstract, Blueprintable)
class JRPGUI_API UJRPGUIScreen : public UUserWidget
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category="JRPG UI|Focus")
    UWidget* GetInitialFocusTarget() const;
    virtual UWidget* GetInitialFocusTarget_Implementation() const;

    /** Call from focus changes in each UMG list/tab, not simply on pointer hover. */
    UFUNCTION(BlueprintCallable, Category="JRPG UI|Focus")
    void RememberFocus(UWidget* Target);

    UWidget* ResolveFocusTarget() const;

    UFUNCTION(BlueprintImplementableEvent, Category="JRPG UI|Lifecycle")
    void OnScreenActivated();

    UFUNCTION(BlueprintImplementableEvent, Category="JRPG UI|Lifecycle")
    void OnScreenDeactivated();

private:
    TWeakObjectPtr<UWidget> RememberedFocus;
};
