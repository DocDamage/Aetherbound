#include "JRPGUIScreen.h"
#include "Components/Widget.h"

UWidget* UJRPGUIScreen::GetInitialFocusTarget_Implementation() const
{
    return const_cast<UJRPGUIScreen*>(this);
}

void UJRPGUIScreen::RememberFocus(UWidget* Target)
{
    RememberedFocus = IsValid(Target) ? Target : nullptr;
}

UWidget* UJRPGUIScreen::ResolveFocusTarget() const
{
    if (UWidget* Saved = RememberedFocus.Get())
    {
        if (Saved->GetIsEnabled() && Saved->IsVisible())
        {
            return Saved;
        }
    }
    if (UWidget* Initial = GetInitialFocusTarget())
    {
        if (IsValid(Initial) && Initial->GetIsEnabled() && Initial->IsVisible())
        {
            return Initial;
        }
    }
    return const_cast<UJRPGUIScreen*>(this);
}
