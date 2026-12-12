#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "ABAudioSubsystem.generated.h"

class UAudioComponent;

enum class EABMusic : uint8
{
    Explore, Menu, Shop, Story, Battle, Boss, FinalBoss, Defeat, Ending, Discovery, Epilogue,
    Interior, ChapterClear, Memory, SecretBoss
};

UCLASS()
class AETHERBOUND_API UABAudioSubsystem : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    static UABAudioSubsystem* Get(const UObject* Context);

    void EnterRegion(UWorld& World, bool bCampaignResolved);
    void EnterInterior(FName Level);
    void LeaveInterior();
    void SetMusic(EABMusic Scene);
    int32 GetMusicLevel() const { return MusicLevel; }
    void SetMusicLevel(int32 Percent);
    void StartStoryMusic(FName StoryId);
    void StartBattleMusic(FName EncounterId, bool bRandomEncounter);
    void PlayBattleVictory(FName EncounterId);
    void PlayDiscovery(FName DiscoveryId, FVector Location, bool bJournal = true);
    void FinishDiscovery();
    void PlayEffect(FName Category, const TCHAR* Match, TOptional<FVector> Location = {},
        float Volume = 0.7f);
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

private:
    void StartTrack(float StartSeconds = 0.0f);
    void FadeMusic();
    void StartAmbience();
    void FadeAmbience();
    void MixAmbience();
    void RememberScore();
    void OnWorldTearDown(UWorld* World);
    FName GetSoundscapeLevel() const;
    FName ScoreLocation(EABMusic Scene) const;
    TArray<int32> TracksFor(EABMusic Scene) const;

    UFUNCTION()
    void AdvanceTrack();

    UPROPERTY(Transient)
    TObjectPtr<UAudioComponent> Music;

    UPROPERTY(Transient)
    TObjectPtr<UAudioComponent> Ambience;

    TWeakObjectPtr<UWorld> AudioWorld;
    FString RegionMap;
    FString Pack;
    FName InteriorLevel;
    EABMusic Context = EABMusic::Explore;
    TArray<int32> Playlist;
    int32 MusicLevel = 100;
    int32 TrackIndex = 0;
    int32 PlayingTrackIndex = INDEX_NONE;
    double TrackStartedAt = 0.0;
    float TrackStartSeconds = 0.0f;
    struct FTrackBookmark
    {
        int32 Track = INDEX_NONE;
        float Seconds = 0.0f;
    };
    FName PlayingLocation;
    TMap<FName, FTrackBookmark> ScoreBookmarks;
    FDelegateHandle WorldTearDownHandle;
    bool bUseEpilogueScore = false;
    TMap<FName, TArray<FSoftObjectPath>> EffectsByCategory;
    TMap<FString, int32> EffectIndices;
};
