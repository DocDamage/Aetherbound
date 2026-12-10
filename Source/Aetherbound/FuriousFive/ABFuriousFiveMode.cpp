#include "ABFuriousFiveMode.h"

#include "ABFuriousFiveExplorer.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"

#define LOCTEXT_NAMESPACE "ABFuriousFiveMode"

AABFuriousFiveMode::AABFuriousFiveMode()
{
    DefaultPawnClass = AABFuriousFiveExplorer::StaticClass();
    HUDClass = AABFuriousFiveHUD::StaticClass();
}

void AABFuriousFiveHUD::DrawHUD()
{
    Super::DrawHUD();
    const AABFuriousFiveExplorer* Party = Cast<AABFuriousFiveExplorer>(GetOwningPawn());
    if (!Canvas || !Party || Party->GetMemberCount() == 0)
    {
        return;
    }

    const FString Lines[] = {
        FText::Format(LOCTEXT("Member", "{0}   {1} / {2}      Q / LB  Previous      R / RB  Next"),
            Party->GetActiveMemberName(), Party->GetActiveMember() + 1, Party->GetMemberCount()).ToString(),
        LOCTEXT("Acrobatics", "1 / B  Cartwheel      2 / Y  Macaco Side      3 / RT  Au To Role").ToString(),
    };
    UFont* Font = GEngine->GetMediumFont();
    float Width = 0.0f;
    float LineHeight = 0.0f;
    for (const FString& Line : Lines)
    {
        float LineWidth, Height;
        Canvas->StrLen(Font, Line, LineWidth, Height);
        Width = FMath::Max(Width, LineWidth);
        LineHeight = FMath::Max(LineHeight, Height);
    }
    const float Left = 40.0f;
    const float Top = 36.0f;
    DrawRect(FLinearColor(0.035f, 0.025f, 0.018f, 0.94f), Left - 14.0f, Top - 7.0f,
        Width + 28.0f, LineHeight * 2.0f + 20.0f);
    DrawText(Lines[0], FLinearColor(0.98f, 0.92f, 0.81f), Left, Top, Font);
    DrawText(Lines[1], FLinearColor(0.86f, 0.80f, 0.70f), Left, Top + LineHeight + 6.0f, Font);
}

#undef LOCTEXT_NAMESPACE
