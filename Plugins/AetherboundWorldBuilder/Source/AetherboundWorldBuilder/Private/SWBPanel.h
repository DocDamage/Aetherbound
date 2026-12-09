#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/Views/SListView.h"

struct FWBListing
{
    FString Title;
    FString UID;
    FString URL;
    FString Region;
    FString Location;
    FString DownloadStatus;
    FString ImportStatus;
};

class SWBPanel final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SWBPanel) {}
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);

private:
    void ReloadCatalog();
    void Filter();
    FReply ScanOpenLevel();
    FReply PlayOpenLevel();
    TSharedRef<ITableRow> GenerateListingRow(TSharedPtr<FWBListing> Listing,
        const TSharedRef<STableViewBase>& Table) const;

    TSharedPtr<SListView<TSharedPtr<FWBListing>>> CatalogList;
    TArray<TSharedPtr<FWBListing>> Listings;
    TArray<TSharedPtr<FWBListing>> Filtered;
    FString SearchTerm;
    FString CatalogMessage;
    FText LevelReport;
};
