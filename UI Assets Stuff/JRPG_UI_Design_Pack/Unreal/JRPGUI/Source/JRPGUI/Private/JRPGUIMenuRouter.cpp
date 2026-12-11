#include "JRPGUIMenuRouter.h"
#include "Components/Widget.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

APlayerController* UJRPGUIMenuRouter::ResolveController() const
{
    ULocalPlayer* LP = GetLocalPlayer();
    if (!LP || !LP->GetWorld())
    {
        return nullptr;
    }
    return LP->GetPlayerController(LP->GetWorld());
}

UJRPGUIScreen* UJRPGUIMenuRouter::GetTop() const
{
    return Stack.IsEmpty() ? nullptr : Stack.Last().Get();
}

bool UJRPGUIMenuRouter::OpenRoot(TSubclassOf<UJRPGUIScreen> ScreenClass, bool bPauseWorld, bool bShowCursor)
{
    if (bTransitioning || bSessionOpen || !Stack.IsEmpty() || !ScreenClass)
    {
        return false;
    }
    TGuardValue<bool> Guard(bTransitioning, true);
    APlayerController* PC = ResolveController();
    UWorld* World = PC ? PC->GetWorld() : nullptr;
    if (!IsValid(PC) || !World || World->GetNetMode() != NM_Standalone)
    {
        return false;
    }

    SessionController = PC;
    PauseWorld = World;
    bPreviousCursor = PC->bShowMouseCursor;
    bMenuCursor = bShowCursor;
    bSessionOpen = true;

    if (bPauseWorld && !UGameplayStatics::IsGamePaused(World))
    {
        if (!UGameplayStatics::SetGamePaused(World, true))
        {
            RestoreGameplay();
            return false;
        }
        bOwnsPause = true;
    }

    if (!AddScreen(ScreenClass))
    {
        RestoreGameplay();
        return false;
    }
    return true;
}

bool UJRPGUIMenuRouter::Push(TSubclassOf<UJRPGUIScreen> ScreenClass)
{
    if (bTransitioning || !bSessionOpen || Stack.IsEmpty() || !ScreenClass)
    {
        return false;
    }
    TGuardValue<bool> Guard(bTransitioning, true);
    return AddScreen(ScreenClass);
}

bool UJRPGUIMenuRouter::AddScreen(TSubclassOf<UJRPGUIScreen> ScreenClass)
{
    APlayerController* PC = SessionController.Get();
    if (!IsValid(PC) || PC->GetWorld() != PauseWorld.Get() || !ScreenClass)
    {
        return false;
    }
    UJRPGUIScreen* Screen = CreateWidget<UJRPGUIScreen>(PC, ScreenClass);
    if (!IsValid(Screen))
    {
        return false;
    }
    UJRPGUIScreen* Previous = GetTop();
    if (!Screen->AddToPlayerScreen(100 + Stack.Num()))
    {
        Screen->RemoveFromParent();
        return false;
    }
    if (IsValid(Previous))
    {
        Previous->OnScreenDeactivated();
        Previous->SetVisibility(ESlateVisibility::Collapsed);
    }
    Stack.Add(Screen);
    ActivateTop();
    return true;
}

void UJRPGUIMenuRouter::ActivateTop()
{
    UJRPGUIScreen* Screen = GetTop();
    APlayerController* PC = SessionController.Get();
    if (!IsValid(Screen) || !IsValid(PC))
    {
        return;
    }
    Screen->SetVisibility(ESlateVisibility::Visible);
    Screen->OnScreenActivated();
    UWidget* Focus = Screen->ResolveFocusTarget();
    if (!IsValid(Focus))
    {
        Focus = Screen;
    }
    FInputModeUIOnly Input;
    Input.SetWidgetToFocus(Focus->TakeWidget());
    Input.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    PC->SetInputMode(Input);
    PC->bShowMouseCursor = bMenuCursor;
    Focus->SetUserFocus(PC);
}

void UJRPGUIMenuRouter::SetMenuCursorVisible(bool bVisible)
{
    if (!bSessionOpen)
    {
        return;
    }
    bMenuCursor = bVisible;
    if (APlayerController* PC = SessionController.Get())
    {
        PC->bShowMouseCursor = bVisible;
    }
}

void UJRPGUIMenuRouter::Back()
{
    if (bTransitioning || Stack.IsEmpty())
    {
        return;
    }
    TGuardValue<bool> Guard(bTransitioning, true);
    UJRPGUIScreen* Top = GetTop();
    Stack.Pop();
    if (IsValid(Top))
    {
        Top->OnScreenDeactivated();
        Top->RemoveFromParent();
    }
    if (Stack.IsEmpty())
    {
        RestoreGameplay();
    }
    else
    {
        ActivateTop();
    }
}

void UJRPGUIMenuRouter::RestoreGameplay()
{
    APlayerController* PC = SessionController.Get();
    UWorld* World = PauseWorld.Get();
    if (IsValid(PC) && PC->GetWorld() == World)
    {
        FInputModeGameOnly Input;
        PC->SetInputMode(Input);
        PC->bShowMouseCursor = bPreviousCursor;
    }
    if (bOwnsPause && IsValid(World) && UGameplayStatics::IsGamePaused(World))
    {
        UGameplayStatics::SetGamePaused(World, false);
    }
    bOwnsPause = false;
    bSessionOpen = false;
    SessionController.Reset();
    PauseWorld.Reset();
}

void UJRPGUIMenuRouter::CloseAllInternal()
{
    while (!Stack.IsEmpty())
    {
        UJRPGUIScreen* Screen = GetTop();
        const bool bWasActive = Screen && Screen->IsVisible();
        Stack.Pop();
        if (IsValid(Screen))
        {
            if (bWasActive)
            {
                Screen->OnScreenDeactivated();
            }
            Screen->RemoveFromParent();
        }
    }
    if (bSessionOpen)
    {
        RestoreGameplay();
    }
}

void UJRPGUIMenuRouter::CloseAll()
{
    if (bTransitioning)
    {
        return;
    }
    TGuardValue<bool> Guard(bTransitioning, true);
    CloseAllInternal();
}

void UJRPGUIMenuRouter::Deinitialize()
{
    CloseAll();
    Super::Deinitialize();
}
