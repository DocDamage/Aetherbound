#include "ABPlayerController.h"

#include "../Audio/ABAudioSubsystem.h"
#include "../Movement/ABExplorer.h"
#include "../World/ABBuildingSaveGame.h"
#include "../World/ABTownResident.h"
#include "CometforgeSettings.h"
#include "CometforgeSubsystem.h"
#include "Engine/GameInstance.h"
#include "HAL/FileManager.h"
#include "Interfaces/IPluginManager.h"
#include "InteractionComponent.h"
#include "Misc/Paths.h"
#include "TimerManager.h"

#define LOCTEXT_NAMESPACE "ABResidents"

namespace
{
const FName OathSworn(TEXT("oath-sworn"));

bool EnsureLocalModel(UCometforgeSubsystem& Brain)
{
    if (Brain.IsModelLoaded())
    {
        return true;
    }
    const UCometforgeSettings* Settings = GetDefault<UCometforgeSettings>();
    FString ModelPath = Settings->ModelPath.FilePath;
    if (ModelPath.IsEmpty())
    {
        const TSharedPtr<IPlugin> Plugin = IPluginManager::Get().FindPlugin(TEXT("CometforgeNPC"));
        if (!Plugin)
        {
            return false;
        }
        const FString Directory = Plugin->GetContentDir() / TEXT("Models");
        TArray<FString> Files;
        IFileManager::Get().FindFiles(Files, *(Directory / TEXT("*.gguf")), true, false);
        Files.Sort();
        if (const FString* ChatModel = Files.FindByPredicate([](const FString& File)
            { return !File.Contains(TEXT("MiniLM")) && !File.Contains(TEXT("embed")); }))
        {
            ModelPath = Directory / *ChatModel;
        }
    }
    else if (FPaths::IsRelative(ModelPath))
    {
        ModelPath = FPaths::ProjectDir() / ModelPath;
    }
    return !ModelPath.IsEmpty() && Brain.LoadModel(FPaths::ConvertRelativePathToFull(ModelPath), Settings->ContextSize);
}
}

void AABPlayerController::RecordDialogueLine(const FText& Speaker, const FText& Line)
{
    if (Line.IsEmpty())
    {
        return;
    }
    constexpr int32 MaxLines = 80;
    if (DialogueHistory.Num() == MaxLines)
    {
        DialogueHistory.RemoveAt(0);
    }
    DialogueHistory.Emplace(Speaker, Line);
}

bool AABPlayerController::CanTalkToResident(const AABTownResident& Resident) const
{
    const AABExplorer* Explorer = Cast<AABExplorer>(GetPawn());
    return BuildingSave && Explorer && !Explorer->IsTraversing() && !IsJournalOpen() &&
        !IsPartyInputModal() && !bResidentReplyPending && Resident.Dialogue && !Resident.ResidentId.IsNone() &&
        !Resident.Topics.IsEmpty() && Explorer->IsOverlappingActor(&Resident);
}

AABTownResident* AABPlayerController::GetActiveResident() const
{
    return ActiveResident.Get();
}

AABTownResident* AABPlayerController::FindTownResident() const
{
    const APawn* Explorer = GetPawn();
    if (!Explorer)
    {
        return nullptr;
    }
    if (const UInteractionComponent* Interaction = Explorer->FindComponentByClass<UInteractionComponent>())
    {
        if (AABTownResident* Focus = Cast<AABTownResident>(Interaction->CurrentInteractableActor.Get());
            Focus && CanTalkToResident(*Focus))
        {
            return Focus;
        }
    }
    TArray<AActor*> Overlaps;
    Explorer->GetOverlappingActors(Overlaps, AABTownResident::StaticClass());
    AABTownResident* Nearest = nullptr;
    double NearestDistance = TNumericLimits<double>::Max();
    for (AActor* Actor : Overlaps)
    {
        AABTownResident* Candidate = CastChecked<AABTownResident>(Actor);
        const double Distance = FVector::DistSquared(Actor->GetActorLocation(), Explorer->GetActorLocation());
        if (Distance < NearestDistance && CanTalkToResident(*Candidate))
        {
            Nearest = Candidate;
            NearestDistance = Distance;
        }
    }
    return Nearest;
}

bool AABPlayerController::TryTalkToResident()
{
    if (AABTownResident* Resident = FindTownResident())
    {
        UInteractionComponent* Interaction = GetPawn()->FindComponentByClass<UInteractionComponent>();
        Interaction->CurrentInteractableActor = Resident;
        Interaction->PrimaryInteract();
        return true;
    }
    return false;
}

void AABPlayerController::OpenResidentConversation(AABTownResident& Resident)
{
    if (!IsLocalController() || !CanTalkToResident(Resident))
    {
        return;
    }
    UCometforgeSubsystem* Brain = GetGameInstance()->GetSubsystem<UCometforgeSubsystem>();
    const FString Id = Resident.ResidentId.ToString();
    Brain->RegisterDialogue(Id, Resident.Dialogue, ECometTightness::Anchored, Resident.Persona);
    if (HasCompletedOpening())
    {
        Brain->SetStoryFlag(Id, OathSworn);
    }
    ActiveResident = &Resident;
    ResidentTopic = 0;
    ResidentReply = FText::FromString(Brain->OpenConversation(Id));
    RecordDialogueLine(Resident.ResidentName, ResidentReply);
    SetPartyMenuMovementLock(true);
    SaveResidentMemory();
}

void AABPlayerController::SelectResidentTopic()
{
    AABTownResident* Resident = GetActiveResident();
    if (!Resident || bResidentReplyPending || !Resident->Topics.IsValidIndex(ResidentTopic))
    {
        return;
    }
    const FABResidentTopic& Topic = Resident->Topics[ResidentTopic];
    RespondingResident = Resident;
    bResidentReplyPending = true;
    ResidentReply = LOCTEXT("Thinking", "Thinking…");
    if (UABAudioSubsystem* Audio = UABAudioSubsystem::Get(this))
    {
        Audio->PlayEffect(TEXT("UI"), TEXT("basic_confirm"), {}, 0.32f);
    }
    RecordDialogueLine(LOCTEXT("DialogueTraveler", "Traveler"), Topic.Question);
    const FString Question = Topic.Question.ToString();
    const bool bUsesLocalModel = Topic.bUsesLocalModel;
    const auto Dispatch = [this, Question, bUsesLocalModel]()
    {
        AABTownResident* Speaker = RespondingResident.Get();
        if (!Speaker || !GetActiveResident())
        {
            bResidentReplyPending = false;
            RespondingResident.Reset();
            return;
        }
        UCometforgeSubsystem* Brain = GetGameInstance()->GetSubsystem<UCometforgeSubsystem>();
        if (bUsesLocalModel && !EnsureLocalModel(*Brain))
        {
            ReceiveResidentReply(FString());
            return;
        }
        FCometforgeReplyDelegate Completion;
        Completion.BindDynamic(this, &AABPlayerController::ReceiveResidentReply);
        Brain->ConverseAsync(Speaker->ResidentId.ToString(), TEXT("Traveler"), Question, Completion);
    };
    if (bUsesLocalModel)
    {
        GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, Dispatch));
    }
    else
    {
        Dispatch();
    }
}

void AABPlayerController::ReceiveResidentReply(const FString& Reply)
{
    AABTownResident* Resident = RespondingResident.Get();
    RespondingResident.Reset();
    bResidentReplyPending = false;
    if (!Resident || IsActorBeingDestroyed())
    {
        return;
    }
    if (Resident == GetActiveResident())
    {
        ResidentReply = Reply.IsEmpty() || Reply.StartsWith(TEXT("[Cometforge]"))
            ? Resident->SmallTalkFallback : FText::FromString(Reply);
        RecordDialogueLine(Resident->ResidentName, ResidentReply);
    }
    SaveResidentMemory();
}

void AABPlayerController::SaveResidentMemory()
{
    BuildingSave->ResidentMemory = GetGameInstance()->GetSubsystem<UCometforgeSubsystem>()->GetMemorySnapshot();
    bExplorationSaveDirty = true;
    FlushExplorationSave();
}

void AABPlayerController::CloseResidentConversation()
{
    ActiveResident.Reset();
    ResidentReply = FText::GetEmpty();
    SetPartyMenuMovementLock(false);
}

#undef LOCTEXT_NAMESPACE
