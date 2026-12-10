#include "SWBTrailheadPanel.h"

#include "Algo/AnyOf.h"
#include "AssetRegistry/AssetData.h"
#include "Editor.h"
#include "Engine/Selection.h"
#include "Engine/World.h"
#include "PropertyCustomizationHelpers.h"
#include "Rendering/DrawElements.h"
#include "Styling/AppStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "WBTrailheadPanel"

namespace
{
const FLinearColor ArrivalColor(0.33f, 0.84f, 0.62f);
const FLinearColor DepartureColor(0.98f, 0.69f, 0.30f);

FString PositionString(const FVector& Point)
{
    return FString::Printf(TEXT("%.1f, %.1f, %.1f"), Point.X, Point.Y, Point.Z);
}

FText PositionText(const FVector& Point)
{
    return FText::FromString(PositionString(Point));
}

bool ReadPosition(const FString& Text, FVector& Point)
{
    TArray<FString> Parts;
    Text.ParseIntoArray(Parts, TEXT(","), false);
    if (Parts.Num() != 3)
    {
        return false;
    }
    for (int32 Axis = 0; Axis < 3; ++Axis)
    {
        const FString Part = Parts[Axis].TrimStartAndEnd();
        if (!Part.IsNumeric() || !Algo::AnyOf(Part, [](TCHAR C) { return FChar::IsDigit(C); }))
        {
            return false;
        }
        Point[Axis] = FCString::Atod(*Part);
        if (!FMath::IsFinite(Point[Axis]))
        {
            return false;
        }
    }
    return true;
}

class SWBTrailheadDiagram : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SWBTrailheadDiagram) {}
        SLATE_ATTRIBUTE(TArray<FVector>, Path)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args) { Path = Args._Path; }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(250, 110); }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle&, bool) const override
    {
        const TArray<FVector>& Points = Path.Get();
        FSlateDrawElement::MakeBox(Elements, Layer, Geometry.ToPaintGeometry(),
            FAppStyle::GetBrush(TEXT("Brushes.Recessed")), ESlateDrawEffect::None);
        if (Points.Num() < 2)
        {
            return Layer;
        }

        FBox2D Bounds(ForceInit);
        for (const FVector& Point : Points)
        {
            Bounds += FVector2D(Point.X, -Point.Y);
        }
        const FVector2D Size = Geometry.GetLocalSize();
        const FVector2D Span = Bounds.GetSize();
        const double Scale = FMath::Min(FMath::Max(1.0, Size.X - 28.0) / FMath::Max(1.0, Span.X),
            FMath::Max(1.0, Size.Y - 28.0) / FMath::Max(1.0, Span.Y));

        TArray<FVector2f> Line;
        for (const FVector& Point : Points)
        {
            Line.Add(FVector2f((FVector2D(Point.X, -Point.Y) - Bounds.GetCenter()) * Scale + Size * 0.5));
        }

        FSlateDrawElement::MakeLines(Elements, Layer + 1, Geometry.ToPaintGeometry(), Line,
            ESlateDrawEffect::None, FLinearColor(0.7f, 0.78f, 0.89f), true, 2.0f);
        for (const bool bArrival : {true, false})
        {
            const FVector2f Center = bArrival ? Line[0] : Line.Last();
            const FLinearColor Tint = bArrival ? ArrivalColor : DepartureColor;
            const TArray<FVector2f> Marker = { Center + FVector2f(0, -5), Center + FVector2f(5, 0),
                Center + FVector2f(0, 5), Center + FVector2f(-5, 0), Center + FVector2f(0, -5) };
            FSlateDrawElement::MakeLines(Elements, Layer + 2, Geometry.ToPaintGeometry(), Marker,
                ESlateDrawEffect::None, Tint, true, 3.0f);
        }
        return Layer + 2;
    }

private:
    TAttribute<TArray<FVector>> Path;
};
}

void SWBTrailheadPanel::Construct(const FArguments&)
{
    ChildSlot
    [
        SNew(SScrollBox)
        + SScrollBox::Slot().Padding(12)
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
            [
                SNew(SEditableTextBox).HintText(LOCTEXT("RouteId", "Route ID, e.g. river-crossing"))
                .OnTextChanged_Lambda([this](const FText& Text)
                {
                    RouteId = Text.ToString().TrimStartAndEnd();
                    InvalidatePreview();
                })
            ]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 4, 0)[BuildEndpoint(0)]
                + SHorizontalBox::Slot().FillWidth(1.0f).Padding(4, 0, 0, 0)[BuildEndpoint(1)]
            ]
            + SVerticalBox::Slot().AutoHeight()
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                [
                    SNew(SButton).Text(LOCTEXT("Preview", "Preview route")).OnClicked(this, &SWBTrailheadPanel::Preview)
                ]
                + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0)
                [
                    SNew(SButton).Text(LOCTEXT("Create", "Create both ends"))
                    .IsEnabled_Lambda([this] { return bHasPreview && GEditor && !GEditor->PlayWorld; })
                    .OnClicked(this, &SWBTrailheadPanel::Create)
                ]
                + SHorizontalBox::Slot().AutoWidth()
                [
                    SNew(SButton).Text(LOCTEXT("Save", "Save both maps"))
                    .IsEnabled_Lambda([this] { return !CreatedId.IsEmpty() && GEditor && !GEditor->PlayWorld; })
                    .OnClicked(this, &SWBTrailheadPanel::Save)
                ]
            ]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)
            [
                SNew(STextBlock).AutoWrapText(true).Text_Lambda([this] { return Status; })
            ]
        ]
    ];
}

TSharedRef<SWidget> SWBTrailheadPanel::BuildEndpoint(int32 Index)
{
    return SNew(SBorder).BorderImage(FAppStyle::GetBrush(TEXT("Brushes.Panel"))).Padding(8)
    [
        SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
        [
            SNew(STextBlock).Text(Index == 0 ? LOCTEXT("EndA", "End A") : LOCTEXT("EndB", "End B"))
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
        [
            SNew(SObjectPropertyEntryBox).AllowedClass(UWorld::StaticClass()).DisplayBrowse(false)
            .ObjectPath_Lambda([this, Index] { return Draft[Index].Map.ToSoftObjectPath().ToString(); })
            .OnShouldFilterAsset_Lambda([](const FAssetData& Asset)
            {
                return !Asset.PackageName.ToString().StartsWith(TEXT("/Game/Aetherbound/World/"));
            })
            .OnObjectChanged_Lambda([this, Index](const FAssetData& Asset)
            {
                Draft[Index] = {};
                Draft[Index].Map = TSoftObjectPtr<UWorld>(Asset.GetSoftObjectPath());
                FString Name = Asset.IsValid() ? Asset.AssetName.ToString() : FString();
                Name.RemoveFromStart(TEXT("L_"));
                Draft[Index].Name = FText::FromString(Name);
                ArrivalText[Index].Reset();
                DepartureText[Index].Reset();
                InvalidatePreview(Index);
            })
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
        [
            SNew(SEditableTextBox).HintText(LOCTEXT("DestinationName", "Destination name shown in game"))
            .Text_Lambda([this, Index] { return Draft[Index].Name; })
            .OnTextChanged_Lambda([this, Index](const FText& Value)
            {
                Draft[Index].Name = Value;
                InvalidatePreview(Index);
            })
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(STextBlock).Text(LOCTEXT("Arrival", "Arrival (X, Y, Z in cm)")).ColorAndOpacity(ArrivalColor)
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 4)
        [
            SNew(SEditableTextBox).Text_Lambda([this, Index] { return FText::FromString(ArrivalText[Index]); })
            .OnTextChanged_Lambda([this, Index](const FText& Value)
            {
                ArrivalText[Index] = Value.ToString();
                InvalidatePreview(Index);
            })
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
        [
            SNew(SButton).Text(LOCTEXT("SetArrival", "Use selected actor for arrival"))
            .OnClicked(this, &SWBTrailheadPanel::UseSelection, Index, true)
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(STextBlock).Text(LOCTEXT("Departure", "Departure (X, Y, Z in cm)")).ColorAndOpacity(DepartureColor)
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 4)
        [
            SNew(SEditableTextBox).Text_Lambda([this, Index] { return FText::FromString(DepartureText[Index]); })
            .OnTextChanged_Lambda([this, Index](const FText& Value)
            {
                DepartureText[Index] = Value.ToString();
                InvalidatePreview(Index);
            })
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
        [
            SNew(SButton).Text(LOCTEXT("SetDeparture", "Use selected actor for departure"))
            .OnClicked(this, &SWBTrailheadPanel::UseSelection, Index, false)
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
        [
            SNew(SButton).Text(LOCTEXT("Stage", "Validate in open map"))
            .OnClicked(this, &SWBTrailheadPanel::Stage, Index)
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(STextBlock).AutoWrapText(true)
            .Visibility_Lambda([this, Index]
            {
                return VisiblePreview(Index).Path.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible;
            })
            .Text_Lambda([this, Index]
            {
                const FWBTrailheadPreview& End = VisiblePreview(Index);
                return FText::Format(LOCTEXT("EndpointPreview", "{0} m walk\nArrival {1}\nDeparture {2}"),
                    FText::AsNumber(FMath::RoundToDouble(End.DistanceCm / 10.0) / 10.0),
                    PositionText(End.Arrival), PositionText(End.Departure));
            })
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)
        [
            SNew(SWBTrailheadDiagram).Path_Lambda([this, Index] { return VisiblePreview(Index).Path; })
            .Visibility_Lambda([this, Index]
            {
                return VisiblePreview(Index).Path.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible;
            })
        ]
    ];
}

FReply SWBTrailheadPanel::UseSelection(int32 Index, bool bArrival)
{
    AActor* Actor = GEditor && !GEditor->PlayWorld && GEditor->GetSelectedActors()->Num() == 1
        ? Cast<AActor>(GEditor->GetSelectedActors()->GetSelectedObject(0)) : nullptr;
    if (!Actor || Actor->GetWorld() != GEditor->GetEditorWorldContext().World())
    {
        Status = LOCTEXT("SelectActor", "Select one actor in the open editor map.");
        return FReply::Handled();
    }
    if (!Draft[Index].Map.IsNull() && Draft[Index].Map.ToSoftObjectPath() != FSoftObjectPath(Actor->GetWorld()))
    {
        Status = LOCTEXT("SelectionMap", "Select an actor in this endpoint’s map.");
        return FReply::Handled();
    }

    if (Draft[Index].Map.IsNull())
    {
        Draft[Index].Map = TSoftObjectPtr<UWorld>(Actor->GetWorld());
        FString Name = Actor->GetWorld()->GetName();
        Name.RemoveFromStart(TEXT("L_"));
        Draft[Index].Name = FText::FromString(Name);
    }
    (bArrival ? ArrivalText[Index] : DepartureText[Index]) = PositionString(Actor->GetActorLocation());
    if (bArrival)
    {
        Draft[Index].ArrivalYaw = Actor->GetActorRotation().Yaw;
    }
    InvalidatePreview(Index);
    return FReply::Handled();
}

bool SWBTrailheadPanel::ReadDraft()
{
    for (int32 Index = 0; Index < 2; ++Index)
    {
        if (!ReadPosition(ArrivalText[Index], Draft[Index].Arrival) ||
            !ReadPosition(DepartureText[Index], Draft[Index].Departure))
        {
            Status = LOCTEXT("Coordinates", "Enter three comma-separated coordinates for each arrival and departure.");
            return false;
        }
    }
    return true;
}

void SWBTrailheadPanel::InvalidatePreview(int32 Index)
{
    if (Index != INDEX_NONE)
    {
        Staged[Index] = {};
    }
    bHasPreview = false;
    Status = FText::GetEmpty();
}

const FWBTrailheadPreview& SWBTrailheadPanel::VisiblePreview(int32 Index) const
{
    return bHasPreview ? Previews[Index] : Staged[Index];
}

FReply SWBTrailheadPanel::Stage(int32 Index)
{
    InvalidatePreview(Index);
    if (!ReadPosition(ArrivalText[Index], Draft[Index].Arrival) ||
        !ReadPosition(DepartureText[Index], Draft[Index].Departure))
    {
        Status = LOCTEXT("StageCoordinates", "Enter both coordinates for this end.");
        return FReply::Handled();
    }

    Status = UWBTrailheadTools::StageTrailheadEndpoint(Draft[Index], Staged[Index]);
    if (Status.IsEmpty())
    {
        Status = LOCTEXT("EndValidated", "This walk is reachable. Open the other map to validate its end.");
    }
    return FReply::Handled();
}

FReply SWBTrailheadPanel::Preview()
{
    bHasPreview = false;
    if (!ReadDraft())
    {
        return FReply::Handled();
    }
    Status = UWBTrailheadTools::PreviewTrailheadPair(Draft[0], Draft[1], Staged[0], Staged[1], RouteId,
        Previews[0], Previews[1]);
    bHasPreview = Status.IsEmpty();
    if (bHasPreview)
    {
        Status = LOCTEXT("Validated", "Both walks are reachable. Green marks arrival and amber marks departure.");
    }
    return FReply::Handled();
}

FReply SWBTrailheadPanel::Create()
{
    bHasPreview = false;
    Status = UWBTrailheadTools::CreateTrailheadPair(Draft[0], Draft[1], Staged[0], Staged[1], RouteId);
    if (Status.IsEmpty())
    {
        Created[0] = Draft[0];
        Created[1] = Draft[1];
        CreatedId = RouteId;
        Status = LOCTEXT("Created", "Both trailheads were created. Save both maps before testing travel.");
    }
    return FReply::Handled();
}

FReply SWBTrailheadPanel::Save()
{
    Status = UWBTrailheadTools::SaveTrailheadMaps(Created[0], Created[1], CreatedId);
    if (Status.IsEmpty())
    {
        Status = LOCTEXT("Saved", "Both maps saved.");
    }
    return FReply::Handled();
}

#undef LOCTEXT_NAMESPACE
