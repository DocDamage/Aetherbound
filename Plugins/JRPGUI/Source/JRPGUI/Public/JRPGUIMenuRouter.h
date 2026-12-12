#pragma once

#include "CoreMinimal.h"
#include "Subsystems/LocalPlayerSubsystem.h"
#include "JRPGUIScreen.h"
#include "JRPGUIMenuRouter.generated.h"

class APlayerController;
class UWorld;

/** Single-player menu stack. Only open when the caller owns gameplay input. */
UCLASS()
class JRPGUI_API UJRPGUIMenuRouter : public ULocalPlayerSubsystem
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category="JRPG UI|Menu")
    bool OpenRoot(TSubclassOf<UJRPGUIScreen> ScreenClass, bool bPauseWorld = true, bool bShowCursor = false);

    UFUNCTION(BlueprintCallable, Category="JRPG UI|Menu")
    bool Push(TSubclassOf<UJRPGUIScreen> ScreenClass);

    UFUNCTION(BlueprintCallable, Category="JRPG UI|Menu")
    void Back();

    UFUNCTION(BlueprintCallable, Category="JRPG UI|Menu")
    void CloseAll();

    UFUNCTION(BlueprintPure, Category="JRPG UI|Menu")
    UJRPGUIScreen* GetTop() const;

    UFUNCTION(BlueprintPure, Category="JRPG UI|Menu")
    int32 GetDepth() const { return Stack.Num(); }

    /** Use after an input device change if mouse navigation is requested. */
    UFUNCTION(BlueprintCallable, Category="JRPG UI|Menu")
    void SetMenuCursorVisible(bool bVisible);

    virtual void Deinitialize() override;

private:
    UPROPERTY(Transient)
    TArray<TObjectPtr<UJRPGUIScreen>> Stack;

    TWeakObjectPtr<APlayerController> SessionController;
    TWeakObjectPtr<UWorld> PauseWorld;
    bool bOwnsPause = false;
    bool bPreviousCursor = false;
    bool bMenuCursor = false;
    bool bSessionOpen = false;
    bool bTransitioning = false;

    APlayerController* ResolveController() const;
    bool AddScreen(TSubclassOf<UJRPGUIScreen> ScreenClass);
    void ActivateTop();
    void RestoreGameplay();
    void CloseAllInternal();
};
