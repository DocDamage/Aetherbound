#pragma once

#include "WBTrailheadTools.h"
#include "Widgets/SCompoundWidget.h"

class SWBTrailheadPanel final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SWBTrailheadPanel) {}
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);

private:
    TSharedRef<SWidget> BuildEndpoint(int32 Index);
    FReply UseSelection(int32 Index, bool bArrival);
    FReply Stage(int32 Index);
    FReply Preview();
    FReply Create();
    FReply Save();
    bool ReadDraft();
    void InvalidatePreview(int32 Index = INDEX_NONE);
    const FWBTrailheadPreview& VisiblePreview(int32 Index) const;

    FString RouteId;
    FWBTrailheadEndpoint Draft[2];
    FString ArrivalText[2];
    FString DepartureText[2];
    FWBTrailheadPreview Staged[2];
    FWBTrailheadPreview Previews[2];
    FWBTrailheadEndpoint Created[2];
    FString CreatedId;
    FText Status;
    bool bHasPreview = false;
};
