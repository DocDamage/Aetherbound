#include "SWBPanel.h"

#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Editor.h"
#include "EngineUtils.h"
#include "Framework/Docking/TabManager.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/PlatformProcess.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "PlayInEditorDataTypes.h"
#include "Serialization/JsonSerializer.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SHyperlink.h"
#include "Widgets/Input/SSearchBox.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "AetherboundWorldBuilderPanel"

void SWBPanel::Construct(const FArguments&)
{
    ChildSlot
    [
        SNew(SVerticalBox)
        + SVerticalBox::Slot()
        .AutoHeight().Padding(8)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot()
            .FillWidth(1.0f)
            [
                SNew(SSearchBox)
                .HintText(LOCTEXT("Search", "Search by title, Fab ID, region or location"))
                .OnTextChanged_Lambda([this](const FText& Text) { SearchTerm = Text.ToString(); Filter(); })
            ]
            + SHorizontalBox::Slot()
            .AutoWidth().Padding(6, 0, 0, 0)
            [
                SNew(SButton).Text(LOCTEXT("Reload", "Reload catalog"))
                .OnClicked_Lambda([this] { ReloadCatalog(); return FReply::Handled(); })
            ]
        ]
        + SVerticalBox::Slot()
        .AutoHeight().Padding(8, 0, 8, 4)
        [
            SNew(STextBlock).AutoWrapText(true)
            .Text_Lambda([this]
            {
                return CatalogMessage.IsEmpty()
                    ? FText::Format(LOCTEXT("ListingCount", "{0} of {1} listings"), Filtered.Num(), Listings.Num())
                    : FText::FromString(CatalogMessage);
            })
        ]
        + SVerticalBox::Slot()
        .FillHeight(1.0f).Padding(8, 0, 8, 6)
        [
            SAssignNew(CatalogList, SListView<TSharedPtr<FWBListing>>)
            .ListItemsSource(&Filtered)
            .OnGenerateRow(this, &SWBPanel::GenerateListingRow)
            .SelectionMode(ESelectionMode::None)
        ]
        + SVerticalBox::Slot()
        .AutoHeight().Padding(8, 4)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot()
            .AutoWidth()
            [
                SNew(SButton).Text(LOCTEXT("Scan", "Scan open level"))
                .OnClicked(this, &SWBPanel::ScanOpenLevel)
            ]
            + SHorizontalBox::Slot()
            .AutoWidth().Padding(6, 0, 0, 0)
            [
                SNew(SButton).Text(LOCTEXT("Play", "Play open level"))
                .OnClicked(this, &SWBPanel::PlayOpenLevel)
                .IsEnabled_Lambda([] { return GEditor && !GEditor->PlayWorld; })
            ]
            + SHorizontalBox::Slot().AutoWidth().Padding(6, 0, 0, 0)
            [
                SNew(SButton).Text(LOCTEXT("Trailheads", "Trailhead editor"))
                .OnClicked_Lambda([]
                {
                    FGlobalTabmanager::Get()->TryInvokeTab(FName(TEXT("AetherboundTrailheadEditor")));
                    return FReply::Handled();
                })
            ]
        ]
        + SVerticalBox::Slot()
        .AutoHeight().Padding(8, 4, 8, 8)
        [
            SNew(STextBlock).AutoWrapText(true).Text_Lambda([this] { return LevelReport; })
        ]
    ];

    ReloadCatalog();
}

void SWBPanel::ReloadCatalog()
{
    Listings.Reset();
    CatalogMessage.Reset();

    FString Text;
    const FString CatalogPath = FPaths::Combine(FPaths::ProjectDir(), TEXT("AssetRegistry/Local/catalog.json"));
    if (!FFileHelper::LoadFileToString(Text, *CatalogPath))
    {
        CatalogMessage = LOCTEXT("MissingCatalog", "Import an ownership export with Scripts/fab_registry.py, then reload.").ToString();
        Filter();
        return;
    }

    TSharedPtr<FJsonObject> Root;
    const TArray<TSharedPtr<FJsonValue>>* Entries = nullptr;
    if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid()
        || !Root->TryGetArrayField(TEXT("assets"), Entries))
    {
        CatalogMessage = LOCTEXT("InvalidCatalog", "The local Fab catalog is unreadable. Reimport the export.").ToString();
        Filter();
        return;
    }

    for (const TSharedPtr<FJsonValue>& Entry : *Entries)
    {
        const TSharedPtr<FJsonObject>* Data = nullptr;
        if (!Entry.IsValid() || !Entry->TryGetObject(Data) || !Data->IsValid())
        {
            continue;
        }
        const FJsonObject& Object = **Data;
        const TSharedRef<FWBListing> Listing = MakeShared<FWBListing>();
        Object.TryGetStringField(TEXT("title"), Listing->Title);
        Object.TryGetStringField(TEXT("uid"), Listing->UID);
        Object.TryGetStringField(TEXT("url"), Listing->URL);
        Object.TryGetStringField(TEXT("assigned_region"), Listing->Region);
        Object.TryGetStringField(TEXT("assigned_location"), Listing->Location);
        Object.TryGetStringField(TEXT("download_status"), Listing->DownloadStatus);
        Object.TryGetStringField(TEXT("import_status"), Listing->ImportStatus);
        Listings.Add(Listing);
    }

    Filter();
}

void SWBPanel::Filter()
{
    Filtered.Reset();
    const FString Term = SearchTerm.TrimStartAndEnd();
    for (const TSharedPtr<FWBListing>& Listing : Listings)
    {
        if (Term.IsEmpty() || Listing->Title.Contains(Term) || Listing->UID.Contains(Term)
            || Listing->Region.Contains(Term) || Listing->Location.Contains(Term))
        {
            Filtered.Add(Listing);
        }
    }
    CatalogList->RequestListRefresh();
}

TSharedRef<ITableRow> SWBPanel::GenerateListingRow(TSharedPtr<FWBListing> Listing,
    const TSharedRef<STableViewBase>& Table) const
{
    const FText Status = FText::Format(LOCTEXT("Status", "{0}  |  {1}  |  {2}"),
        FText::FromString(Listing->DownloadStatus), FText::FromString(Listing->ImportStatus),
        FText::FromString(Listing->Location));
    return SNew(STableRow<TSharedPtr<FWBListing>>, Table)
    [
        SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(4, 4, 4, 0)
        [
            SNew(SHyperlink)
            .Text(FText::FromString(Listing->Title))
            .ToolTipText(FText::FromString(Listing->UID))
            .OnNavigate_Lambda([Listing]
            {
                if (Listing->URL.StartsWith(TEXT("https://www.fab.com/listings/")))
                {
                    FPlatformProcess::LaunchURL(*Listing->URL, nullptr, nullptr);
                }
            })
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(4, 0, 4, 4)
        [
            SNew(STextBlock).Text(Status)
        ]
    ];
}

FReply SWBPanel::ScanOpenLevel()
{
    UWorld* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!World)
    {
        LevelReport = LOCTEXT("NoLevel", "Open a level to inspect it.");
        return FReply::Handled();
    }

    int32 NumActors = 0;
    int32 NumStarts = 0;
    int32 NumMeshes = 0;
    int32 WithoutCollision = 0;
    int32 MissingMaterials = 0;
    for (TActorIterator<AActor> It(World); It; ++It)
    {
        ++NumActors;
        NumStarts += It->IsA<APlayerStart>() ? 1 : 0;
        TInlineComponentArray<UStaticMeshComponent*> Components(*It);
        for (const UStaticMeshComponent* Component : Components)
        {
            if (Component->GetStaticMesh())
            {
                ++NumMeshes;
                WithoutCollision += Component->IsCollisionEnabled() ? 0 : 1;
                for (int32 Slot = 0; Slot < Component->GetNumMaterials(); ++Slot)
                {
                    MissingMaterials += Component->GetMaterial(Slot) ? 0 : 1;
                }
            }
        }
    }

    LevelReport = FText::Format(
        LOCTEXT("ScanResults", "{0}\nActors {1}  |  Player starts {2}  |  Mesh components {3}\nMeshes with collision disabled {4}  |  Unassigned material slots {5}"),
        FText::FromString(World->GetMapName()), NumActors, NumStarts, NumMeshes, WithoutCollision, MissingMaterials);
    return FReply::Handled();
}

FReply SWBPanel::PlayOpenLevel()
{
    if (GEditor && !GEditor->PlayWorld)
    {
        FRequestPlaySessionParams Params;
        Params.SessionDestination = EPlaySessionDestinationType::InProcess;
        GEditor->RequestPlaySession(Params);
    }
    return FReply::Handled();
}

#undef LOCTEXT_NAMESPACE
