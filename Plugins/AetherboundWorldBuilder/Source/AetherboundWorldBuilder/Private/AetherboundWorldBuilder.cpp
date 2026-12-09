#include "Modules/ModuleManager.h"
#include "SWBPanel.h"
#include "ToolMenus.h"
#include "Framework/Docking/TabManager.h"
#include "Widgets/Docking/SDockTab.h"

#define LOCTEXT_NAMESPACE "AetherboundWorldBuilder"

namespace
{
    const FName WorldBuilderTabId(TEXT("AetherboundWorldBuilder"));
}

class FAetherboundWorldBuilderModule final : public IModuleInterface
{
public:
    virtual void StartupModule() override
    {
        if (IsRunningCommandlet())
        {
            return;
        }

        FGlobalTabmanager::Get()->RegisterNomadTabSpawner(
            WorldBuilderTabId, FOnSpawnTab::CreateRaw(this, &FAetherboundWorldBuilderModule::SpawnTab))
            .SetDisplayName(LOCTEXT("Title", "Aetherbound World Builder"))
            .SetTooltipText(LOCTEXT("Tooltip", "Browse the local Fab catalog and inspect the current level."));

        UToolMenus::RegisterStartupCallback(FSimpleMulticastDelegate::FDelegate::CreateRaw(
            this, &FAetherboundWorldBuilderModule::RegisterMenus));
    }

    virtual void ShutdownModule() override
    {
        UToolMenus::UnRegisterStartupCallback(this);
        UToolMenus::UnregisterOwner(this);
        FGlobalTabmanager::Get()->UnregisterNomadTabSpawner(WorldBuilderTabId);
    }

private:
    TSharedRef<SDockTab> SpawnTab(const FSpawnTabArgs&)
    {
        return SNew(SDockTab).TabRole(ETabRole::NomadTab)[SNew(SWBPanel)];
    }

    void RegisterMenus()
    {
        FToolMenuOwnerScoped Owner(this);
        UToolMenu* Menu = UToolMenus::Get()->ExtendMenu(TEXT("LevelEditor.MainMenu.Tools"));
        FToolMenuSection& Section = Menu->FindOrAddSection(TEXT("Aetherbound"));
        Section.AddMenuEntry(WorldBuilderTabId, LOCTEXT("Title", "Aetherbound World Builder"),
            LOCTEXT("Open", "Open the Fab catalog and level tools."), FSlateIcon(),
            FUIAction(FExecuteAction::CreateLambda([] { FGlobalTabmanager::Get()->TryInvokeTab(WorldBuilderTabId); })));
    }
};

IMPLEMENT_MODULE(FAetherboundWorldBuilderModule, AetherboundWorldBuilder)

#undef LOCTEXT_NAMESPACE
