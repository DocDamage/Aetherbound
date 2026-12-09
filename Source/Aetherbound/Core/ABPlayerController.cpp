#include "ABPlayerController.h"
#include "../Camera/ABCameraManager.h"

AABPlayerController::AABPlayerController()
{
    PlayerCameraManagerClass = AABCameraManager::StaticClass();
    bShowMouseCursor = false;
}
