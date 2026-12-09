#include "ABExplorationHUD.h"

#include "ABPlayerController.h"
#include "../World/ABBuildingDoor.h"
#include "../World/ABRoomLamp.h"
#include "../World/ABTravelExit.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"

#define LOCTEXT_NAMESPACE "ABExplorationHUD"

void AABExplorationHUD::DrawHUD()
{
    Super::DrawHUD();
    const AABPlayerController* Player = Cast<AABPlayerController>(GetOwningPlayerController());
    const AABBuildingDoor* Door = Player ? Player->FindBuildingDoor() : nullptr;
    const AABRoomLamp* Lamp = Player && !Door ? Player->FindInteriorLamp() : nullptr;
    const AABTravelExit* Exit = Player && !Door && !Lamp ? Player->FindTravelExit() : nullptr;
    if (!Canvas || (!Door && !Lamp && !Exit))
    {
        return;
    }

    FText Message;
    if (Door)
    {
        Message = Door->bInteriorExit
            ? LOCTEXT("LeaveBuilding", "E / West button   Leave")
            : FText::Format(LOCTEXT("EnterBuilding", "E / West button   Enter {0}"), Door->BuildingName);
    }
    else if (Lamp)
    {
        Message = Lamp->IsLit() ? LOCTEXT("ExtinguishLamp", "E / West button   Extinguish lamp")
                                : LOCTEXT("LightLamp", "E / West button   Light lamp");
    }
    else
    {
        Message = FText::Format(LOCTEXT("Travel", "E / West button   Travel to {0}"), Exit->DestinationName);
    }
    const FString Text = Message.ToString();
    UFont* Font = GEngine->GetMediumFont();
    float Width, Height;
    Canvas->StrLen(Font, Text, Width, Height);
    const float Left = (Canvas->ClipX - Width) * 0.5f;
    const float Top = Canvas->ClipY - Height - 55.0f;
    DrawRect(FLinearColor(0.035f, 0.025f, 0.018f, 0.94f), Left - 14.0f, Top - 7.0f,
        Width + 28.0f, Height + 14.0f);
    DrawText(Text, FLinearColor(0.98f, 0.92f, 0.81f), Left, Top, Font);
}

#undef LOCTEXT_NAMESPACE
