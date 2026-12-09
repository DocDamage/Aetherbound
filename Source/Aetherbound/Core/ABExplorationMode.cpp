#include "ABExplorationMode.h"
#include "ABExplorationHUD.h"
#include "ABPlayerController.h"
#include "../Movement/ABExplorer.h"

AABExplorationMode::AABExplorationMode()
{
    PlayerControllerClass = AABPlayerController::StaticClass();
    DefaultPawnClass = AABExplorer::StaticClass();
    HUDClass = AABExplorationHUD::StaticClass();
}
