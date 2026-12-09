#include "ABExplorationMode.h"
#include "ABPlayerController.h"
#include "../Movement/ABExplorer.h"

AABExplorationMode::AABExplorationMode()
{
    PlayerControllerClass = AABPlayerController::StaticClass();
    DefaultPawnClass = AABExplorer::StaticClass();
}
