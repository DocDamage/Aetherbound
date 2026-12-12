#include "ABAudioSubsystem.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Components/AudioComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/PackageName.h"
#include "Sound/SoundCue.h"
#include "Sound/SoundNodeWavePlayer.h"
#include "Sound/SoundWave.h"

DEFINE_LOG_CATEGORY_STATIC(LogABAudio, Log, All);

namespace
{
constexpr const TCHAR* AudioRoot = TEXT("/Game/Aetherbound/Marketplace/Audio");
constexpr float MusicVolume = 0.34f;
constexpr float FadeSeconds = 0.4f;

// Track numbers follow the albums' original cue sheets. Each playlist starts with the room's own mood.
const TMap<FName, TArray<int32>> ExplorationTracks = {
    {TEXT("L_EldervaleOverworld"), {1, 6}},
    {TEXT("L_CoastalHometown"), {7, 1}},
    {TEXT("L_Elderboom"), {3, 7, 1}},
    {TEXT("L_ElderboomTownExterior"), {3, 7, 1}},
    {TEXT("L_ElderboomAlchemy"), {4, 5}},
    {TEXT("L_ElderboomChapel"), {5, 1}},
    {TEXT("L_ElderboomHall"), {3, 7}},
    {TEXT("L_ElderboomHallAlternate"), {3, 7}},
    {TEXT("L_ElderboomResidence"), {7, 1}},
    {TEXT("L_ElderboomResidenceAlternate"), {7, 1}},
    {TEXT("L_ElderboomTavern"), {8, 7}},
    {TEXT("L_ElderboomShop"), {4, 7}},
    {TEXT("L_ElderboomSmithy"), {4, 7}},
    {TEXT("L_ElderboomStorehouse"), {7, 4}},
    {TEXT("L_ElderboomStorehouseAlternate"), {7, 4}},
    {TEXT("L_ElderboomWorkshop"), {4, 7}},
    {TEXT("L_ElderboomWorkshopAlternate"), {4, 7}},
    {TEXT("L_Whisperwood"), {6, 5}},
    {TEXT("L_WhisperwoodHamlet"), {7, 8}},
    {TEXT("L_Faymere"), {7, 6}},
    {TEXT("L_FaymereDocks"), {4, 3, 7}},
    {TEXT("L_FaymereNetLoft"), {7, 4}},
    {TEXT("L_Crownfall"), {5, 7, 6}},
    {TEXT("L_CrownfallRuins"), {6, 5, 8}},
    {TEXT("L_ForgottenCatacombs"), {5, 14, 8}},
    {TEXT("L_BellkeepersUndercroft"), {5, 7, 13, 14}},
    {TEXT("L_Highcrest"), {3, 4}},
    {TEXT("L_HighcrestCastle"), {3, 5}},
    {TEXT("L_HighcrestKeep"), {7, 5}},
    {TEXT("L_HighcrestServiceWing"), {5, 7}},
    {TEXT("L_HighcrestServiceTunnels"), {5, 14}},
    {TEXT("L_ZeppelinStation"), {5, 3}},
    {TEXT("L_ZeppelinCabin"), {6, 5}},
    {TEXT("L_BrassportLanding"), {5, 7}},
    {TEXT("L_BrassportFreightOffice"), {7, 5}},
    {TEXT("L_RivetMarket"), {4, 7}},
    {TEXT("L_IronreachFoundry"), {7, 14}},
    {TEXT("L_BoilerTunnels"), {14, 7}},
    {TEXT("L_StormrailStation"), {6, 7}},
    {TEXT("L_MeridianObservatory"), {13, 8}},
    {TEXT("L_FarSideRoute"), {6, 8}},
    {TEXT("L_FarSideOutpost"), {3, 8}},
    {TEXT("L_FarSideObservatory"), {8, 13}},
    {TEXT("L_RelayDescent"), {3, 5}},
    {TEXT("L_LanternCamp"), {3, 7}},
    {TEXT("L_LanternDryRoom"), {8, 6, 4}},
    {TEXT("L_CrystalAquifer"), {8, 6}},
    {TEXT("L_Veinward"), {5, 7}},
    {TEXT("L_DeepwayGate"), {7, 14}},
    {TEXT("L_PressureVault"), {14, 13}},
    {TEXT("L_DustgatePass"), {6, 5}},
    {TEXT("L_SaffronBazaar"), {3, 8}},
    {TEXT("L_SunkenCistern"), {13, 7}},
    {TEXT("L_GlassDunes"), {6, 13}},
    {TEXT("L_SunspireCrossing"), {4, 6}},
    {TEXT("L_CanopyRoad"), {6, 5}},
    {TEXT("L_Rainmarket"), {4, 7}},
    {TEXT("L_RainmarketDyehouse"), {7, 4}},
    {TEXT("L_VinewaterBasin"), {6, 13}},
    {TEXT("L_RootTemple"), {5, 10}},
    {TEXT("L_EstuaryWatch"), {7, 6}},
    {TEXT("L_SaltwindApproach"), {6, 7}},
    {TEXT("L_Driftmarket"), {4, 7, 8}},
    {TEXT("L_TideglassMarsh"), {6, 13}},
    {TEXT("L_WreckwaterCove"), {13, 6}},
    {TEXT("L_BreakwaterCitadel"), {15, 10}},
    {TEXT("L_WreckLanding"), {6, 10}},
    {TEXT("L_SurveyHold"), {10, 14}},
    {TEXT("L_DrownedVestibule"), {10, 3, 14}},
    {TEXT("L_LanternSanctum"), {5, 14}},
    {TEXT("L_SnowlinePass"), {6, 7}},
    {TEXT("L_Ridgehold"), {7, 8}},
    {TEXT("L_RidgeholdForge"), {4, 7, 8}},
    {TEXT("L_GlacierVault"), {10, 13}},
    {TEXT("L_Cloudhaven"), {3, 6, 5, 10}},
    {TEXT("L_ResonanceWorks"), {5, 14}},
    {TEXT("L_BellRoad"), {4, 13, 14}},
    {TEXT("L_EclipseCrucible"), {14, 7, 5, 6}},
};

const TSet<FName> ChapterFinales = {
    TEXT("nerathis.sanctum.abyssal-custodian"),
    TEXT("frostheim.glacier-vault.frostbound-dragon"),
    TEXT("skyreach.cloudhaven.storm-warden"),
    TEXT("solkaris.resonance-works.resonance-engine"),
    TEXT("kenzora.bell-road.oathkeeper"),
    TEXT("ashlands.eclipse-crucible.calamity-heart"),
};

const TSet<FName> SecretBosses = {
    TEXT("ironreach.far-side-observatory.guardian"),
    TEXT("nerathis.vestibule.salvage-guardian"),
    TEXT("underdeep.pressure-vault.gauge-keeper"),
};

const TSet<FName> MemoryScenes = {
    TEXT("frostheim.ridgehold.keeper"),
    TEXT("ironreach.meridian.alignment-council"),
    TEXT("kenzora.bell-road.bellkeeper"),
    TEXT("tidebreak.driftmarket.tidekeeper"),
    TEXT("underdeep.lantern-camp.pressure-vault-request"),
};

const TSet<FName> SecretDiscoveries = {
    TEXT("faymere-net-loft.flood-record"),
    TEXT("undercroft.bellkeepers-ledger"),
    TEXT("ironreach.brassport.sealed-dispatches"),
    TEXT("ironreach.brassport.held-dispatches"),
    TEXT("rainmarket.dyehouse.flood-marks"),
    TEXT("underdeep.lantern-dry-room.watch-token"),
    TEXT("highcrest-service-wing.eclipse-ration-book"),
    TEXT("ridgehold-forge.watch-reserve"),
    TEXT("crownfall-ruins.watch-beacon"),
    TEXT("nerathis.survey-hold.sealed-ledger"),
};

struct FDiscoverySound
{
    const TCHAR* Category;
    const TCHAR* Match;
};

const TMap<FName, FDiscoverySound> DiscoverySounds = {
    {TEXT("faymere-net-loft.flood-record"), {TEXT("Objects"), TEXT("_open_chest_")}},
    {TEXT("rainmarket.dyehouse.flood-marks"), {TEXT("Objects"), TEXT("_open_box_")}},
    {TEXT("crownfall-ruins.bellkeepers-marks"), {TEXT("Doors"), TEXT("_giant_stone_")}},
    {TEXT("solkaris.resonance-works.switchboard"), {TEXT("Effect"), TEXT("_starting_up_")}},
    {TEXT("highcrest-service-wing.stewards-docket"), {TEXT("Wood"), TEXT("_moveable_pile_")}},
    {TEXT("highcrest-service-wing.eclipse-ration-book"), {TEXT("Objects"), TEXT("interactive_object_switch_")}},
    {TEXT("ridgehold-forge.makers-tally"), {TEXT("Wood"), TEXT("_moveable_pile_")}},
    {TEXT("ridgehold-forge.watch-reserve"), {TEXT("Objects"), TEXT("_open_chest_")}},
    {TEXT("crownfall-ruins.watch-beacon"), {TEXT("Fire"), TEXT("_sparkling_")}},
    {TEXT("nerathis.survey-hold.sealed-ledger"), {TEXT("Objects"), TEXT("_open_chest_")}},
};

struct FAmbientBed
{
    const TCHAR* Wave;
    float Volume;
};

const TMap<FName, FAmbientBed> AmbientBeds = {
    {TEXT("L_ZeppelinCabin"), {TEXT("cabin_metal_hum_quite_huge_moving_machine"), 0.13f}},
    {TEXT("L_IronreachFoundry"), {TEXT("lab_hum_white_noise_clean_huge_tech_quite"), 0.13f}},
    {TEXT("L_BoilerTunnels"), {TEXT("huming_lab_huge_white_noise_windy_howling"), 0.12f}},
    {TEXT("L_ForgottenCatacombs"), {TEXT("dungeon_hollow_dark_pad_bell_grave"), 0.10f}},
    {TEXT("L_BellkeepersUndercroft"), {TEXT("calm_mystery_pad_quite_sweep_morph_dark"), 0.08f}},
    {TEXT("L_CrystalAquifer"), {TEXT("suspense_spooky_dark_tremolo_scared_pad_crystal_metallic"), 0.08f}},
    {TEXT("L_LanternSanctum"), {TEXT("holy_holly_crystally_pad_bright_slow_01"), 0.08f}},
    {TEXT("L_SnowlinePass"), {TEXT("howling_ESM_MVG_cinematic_fx_wild_strong_howling_lonely_empty"), 0.10f}},
    {TEXT("L_EclipseCrucible"), {TEXT("space_noise_space_huge_pad_rise_empty_quite"), 0.09f}},
    {TEXT("L_HighcrestServiceTunnels"), {TEXT("piano_creepy_dark_suspense_panning"), 0.055f}},
    {TEXT("L_ElderboomChapel"), {TEXT("shiny_holy_glory_light_bright_bell"), 0.06f}},
    {TEXT("L_SunkenCistern"), {TEXT("spooky_morph_rise_build_dark_disturbing"), 0.07f}},
    {TEXT("L_PressureVault"), {TEXT("suspense_spooky_dark_tremolo_scared_pad_crystal_demonic"), 0.08f}},
    {TEXT("L_ResonanceWorks"), {TEXT("suspense_spooky_dark_tremolo_scared_pad_crystal_metallic_wav_po"), 0.07f}},
};

const TCHAR* GetPack(const FString& Map)
{
    if (Map.Contains(TEXT("/Tidebreak/")) || Map.Contains(TEXT("/Nerathis/"))) { return TEXT("Tideborn"); }
    if (Map.Contains(TEXT("/Underdeep/")) || Map.Contains(TEXT("ForgottenCatacombs"))) { return TEXT("The_Haunted_Manor"); }
    if (Map.Contains(TEXT("/Crownfall/")) || Map.Contains(TEXT("/Highcrest")) || Map.Contains(TEXT("/BellkeepersUndercroft/")))
    {
        return TEXT("Crimson_Nocturne");
    }
    if (Map.Contains(TEXT("/Ironreach/")) || Map.Contains(TEXT("/ZeppelinStation/"))) { return TEXT("Sky_Empire"); }
    if (Map.Contains(TEXT("/Skyreach/"))) { return TEXT("Stormreach"); }
    if (Map.Contains(TEXT("/Frostheim/")) || Map.Contains(TEXT("/Solkaris/"))) { return TEXT("Aetheria"); }
    if (Map.Contains(TEXT("/Ashara/")) || Map.Contains(TEXT("/Kenzora/"))) { return TEXT("Draconic_Dominion"); }
    if (Map.Contains(TEXT("/Ashlands/"))) { return TEXT("Astral_Horizons"); }
    return TEXT("Moonfall_Kingdom");
}
}

UABAudioSubsystem* UABAudioSubsystem::Get(const UObject* Context)
{
    UWorld* World = Context ? Context->GetWorld() : nullptr;
    UGameInstance* Instance = World ? World->GetGameInstance() : nullptr;
    return Instance ? Instance->GetSubsystem<UABAudioSubsystem>() : nullptr;
}

void UABAudioSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    GConfig->GetInt(TEXT("TheSunWeOwe.Audio"), TEXT("MusicLevel"), MusicLevel, GGameUserSettingsIni);
    MusicLevel = FMath::Clamp(MusicLevel, 0, 100);
    WorldTearDownHandle = FWorldDelegates::OnWorldBeginTearDown.AddUObject(this, &UABAudioSubsystem::OnWorldTearDown);
}

void UABAudioSubsystem::OnWorldTearDown(UWorld* World)
{
    if (AudioWorld.Get() == World)
    {
        RememberScore();
        FadeMusic();
        FadeAmbience();
        AudioWorld.Reset();
    }
}

void UABAudioSubsystem::EnterRegion(UWorld& World, bool bCampaignResolved)
{
    if (AudioWorld.Get() == &World)
    {
        return;
    }
    RememberScore();
    FadeMusic();
    FadeAmbience();
    AudioWorld = &World;
    RegionMap = UWorld::RemovePIEPrefix(World.GetOutermost()->GetName());
    Pack = GetPack(RegionMap);
    InteriorLevel = NAME_None;
    bUseEpilogueScore = bCampaignResolved && RegionMap.EndsWith(TEXT("/L_EclipseCrucible"));
    Playlist.Reset();
    PlayingLocation = NAME_None;
    SetMusic(EABMusic::Explore);
    StartAmbience();
}

void UABAudioSubsystem::EnterInterior(FName Level)
{
    if (Level.IsNone() || Level == InteriorLevel)
    {
        return;
    }
    InteriorLevel = Level;
    FadeAmbience();
    SetMusic(EABMusic::Explore);
    StartAmbience();
}

void UABAudioSubsystem::LeaveInterior()
{
    if (InteriorLevel.IsNone())
    {
        return;
    }
    InteriorLevel = NAME_None;
    FadeAmbience();
    SetMusic(EABMusic::Explore);
    StartAmbience();
}

FName UABAudioSubsystem::GetSoundscapeLevel() const
{
    return InteriorLevel.IsNone() ? FPackageName::GetShortFName(FStringView(RegionMap)) : InteriorLevel;
}

FName UABAudioSubsystem::ScoreLocation(EABMusic Scene) const
{
    switch (Scene)
    {
        case EABMusic::Explore: return FName(*RegionMap);
        case EABMusic::Interior: return FName(*(RegionMap + TEXT(":") + InteriorLevel.ToString()));
        case EABMusic::Epilogue: return FName(*(RegionMap + TEXT(":Epilogue")));
        default: return NAME_None;
    }
}

void UABAudioSubsystem::RememberScore()
{
    const UWorld* World = AudioWorld.Get();
    if (World && !PlayingLocation.IsNone() && IsValid(Music) && Playlist.IsValidIndex(PlayingTrackIndex))
    {
        const float Elapsed = static_cast<float>(World->GetAudioTimeSeconds() - TrackStartedAt);
        ScoreBookmarks.Add(PlayingLocation, {Playlist[PlayingTrackIndex], TrackStartSeconds + FMath::Max(0.0f, Elapsed)});
    }
}

TArray<int32> UABAudioSubsystem::TracksFor(EABMusic Scene) const
{
    const bool bTide = Pack == TEXT("Tideborn");
    const bool bTenIsDungeon = bTide || Pack == TEXT("Aetheria") || Pack == TEXT("Moonfall_Kingdom") || Pack == TEXT("Stormreach");
    switch (Scene)
    {
        case EABMusic::Menu: return {2, 1};
        case EABMusic::Shop: return bTenIsDungeon ? TArray<int32>{4, 9, 1} : TArray<int32>{10, 4, 9};
        case EABMusic::Story: return {1};
        case EABMusic::Memory: return {bTide ? 17 : 16, 1};
        case EABMusic::Battle: return {11};
        case EABMusic::Boss: return {12};
        case EABMusic::FinalBoss: return {bTide ? 16 : 15};
        case EABMusic::SecretBoss: return {20};
        case EABMusic::Defeat: return {bTide ? 19 : 18};
        case EABMusic::Ending: return {bTide ? 18 : 17};
        case EABMusic::Discovery: return {13};
        case EABMusic::Epilogue: return {bTide ? 18 : 19, 1};
        case EABMusic::ChapterClear: return bTide ? TArray<int32>{18, 1} : TArray<int32>{17, 19};
        case EABMusic::Explore:
        case EABMusic::Interior: break;
    }
    if (const TArray<int32>* Tracks = ExplorationTracks.Find(GetSoundscapeLevel()))
    {
        return *Tracks;
    }
    return {1, 6};
}

void UABAudioSubsystem::SetMusic(EABMusic Scene)
{
    if (Scene == EABMusic::Epilogue)
    {
        bUseEpilogueScore = true;
    }
    if (Scene == EABMusic::Explore)
    {
        if (!InteriorLevel.IsNone())
        {
            Scene = EABMusic::Interior;
        }
        else if (bUseEpilogueScore)
        {
            Scene = EABMusic::Epilogue;
        }
    }
    const FName Location = ScoreLocation(Scene);
    if (!AudioWorld.IsValid() || (Context == Scene && PlayingLocation == Location && !Playlist.IsEmpty()))
    {
        return;
    }
    RememberScore();
    TArray<int32> NextPlaylist = TracksFor(Scene);
    const FTrackBookmark* NextBookmark = ScoreBookmarks.Find(Location);
    const int32 ResumeIndex = NextBookmark ? NextPlaylist.IndexOfByKey(NextBookmark->Track) : INDEX_NONE;
    const int32 NextIndex = ResumeIndex != INDEX_NONE ? ResumeIndex : 0;
    const bool bContinue = !NextBookmark && (PlayingLocation.IsNone() || Location.IsNone() || PlayingLocation == Location) &&
        IsValid(Music) && Playlist.IsValidIndex(PlayingTrackIndex) &&
        NextPlaylist.IsValidIndex(NextIndex) && Playlist[PlayingTrackIndex] == NextPlaylist[NextIndex];
    Context = Scene;
    PlayingLocation = Location;
    Playlist = MoveTemp(NextPlaylist);
    MixAmbience();
    if (bContinue)
    {
        PlayingTrackIndex = NextIndex;
        TrackIndex = (NextIndex + 1) % Playlist.Num();
        UE_LOG(LogABAudio, Display, TEXT("Music %s/M_%02d scene=%d continued"), *Pack, Playlist[NextIndex], static_cast<int32>(Context));
        return;
    }
    FadeMusic();
    TrackIndex = NextIndex;
    StartTrack(ResumeIndex != INDEX_NONE ? NextBookmark->Seconds : 0.0f);
}

void UABAudioSubsystem::StartStoryMusic(FName StoryId)
{
    if (StoryId == TEXT("ashlands.calamity-resolved"))
    {
        SetMusic(EABMusic::Ending);
        return;
    }
    SetMusic(MemoryScenes.Contains(StoryId) ? EABMusic::Memory : EABMusic::Story);
}

void UABAudioSubsystem::StartBattleMusic(FName EncounterId, bool bRandomEncounter)
{
    if (bRandomEncounter || EncounterId.IsNone())
    {
        SetMusic(EABMusic::Battle);
        return;
    }
    if (SecretBosses.Contains(EncounterId))
    {
        SetMusic(EABMusic::SecretBoss);
        return;
    }
    SetMusic(ChapterFinales.Contains(EncounterId) ? EABMusic::FinalBoss : EABMusic::Boss);
}

void UABAudioSubsystem::PlayBattleVictory(FName EncounterId)
{
    if (ChapterFinales.Contains(EncounterId) && EncounterId != TEXT("ashlands.eclipse-crucible.calamity-heart"))
    {
        SetMusic(EABMusic::ChapterClear);
    }
}

void UABAudioSubsystem::PlayDiscovery(FName DiscoveryId, FVector Location, bool bJournal)
{
    const bool bSecret = bJournal && SecretDiscoveries.Contains(DiscoveryId);
    if (bSecret)
    {
        SetMusic(EABMusic::Discovery);
    }
    if (const FDiscoverySound* Sound = DiscoverySounds.Find(DiscoveryId))
    {
        PlayEffect(FName(Sound->Category), Sound->Match, Location, 0.43f);
    }
    else if (!bSecret)
    {
        PlayEffect(TEXT("UI"), bJournal ? TEXT("item_select") : TEXT("confirm_long"), {}, bJournal ? 0.34f : 0.33f);
    }
}

void UABAudioSubsystem::FinishDiscovery()
{
    if (Context == EABMusic::Discovery)
    {
        SetMusic(EABMusic::Explore);
    }
}

void UABAudioSubsystem::StartAmbience()
{
    UWorld* World = AudioWorld.Get();
    const FAmbientBed* Bed = AmbientBeds.Find(GetSoundscapeLevel());
    if (!World || !Bed)
    {
        return;
    }
    const FString WaveName = FString(TEXT("S_cinematic_fx_ambient_loops_")) + Bed->Wave;
    const FSoftObjectPath Path(FString::Printf(TEXT("%s/Effects/Ambient/%s.%s"), AudioRoot, *WaveName, *WaveName));
    USoundWave* Wave = TSoftObjectPtr<USoundWave>(Path).LoadSynchronous();
    if (!Wave)
    {
        return;
    }
    // Loop this playback without changing how the imported source can be used elsewhere.
    USoundCue* Cue = NewObject<USoundCue>(this);
    USoundNodeWavePlayer* Player = NewObject<USoundNodeWavePlayer>(Cue);
    Player->SetSoundWave(Wave);
    Player->bLooping = true;
    Cue->FirstNode = Player;
    Cue->VolumeMultiplier = 1.0f;
    Ambience = UGameplayStatics::CreateSound2D(World, Cue, Bed->Volume, 1.0f, 0.0f, nullptr, false, false);
    if (Ambience)
    {
        Ambience->FadeIn(FadeSeconds);
        UE_LOG(LogABAudio, Display, TEXT("Ambience %s in %s"), *WaveName, *GetSoundscapeLevel().ToString());
    }
}

void UABAudioSubsystem::FadeAmbience()
{
    if (IsValid(Ambience))
    {
        Ambience->bAutoDestroy = true;
        Ambience->FadeOut(FadeSeconds, 0.0f);
    }
    Ambience = nullptr;
}

void UABAudioSubsystem::MixAmbience()
{
    if (IsValid(Ambience))
    {
        const bool bBattle = Context == EABMusic::Battle || Context == EABMusic::Boss || Context == EABMusic::SecretBoss ||
            Context == EABMusic::FinalBoss || Context == EABMusic::Defeat;
        Ambience->AdjustVolume(FadeSeconds, bBattle ? 0.30f : 1.0f);
    }
}

void UABAudioSubsystem::SetMusicLevel(int32 Percent)
{
    MusicLevel = FMath::Clamp(Percent, 0, 100);
    if (IsValid(Music))
    {
        Music->SetVolumeMultiplier(MusicVolume * MusicLevel / 100.0f);
    }
    GConfig->SetInt(TEXT("TheSunWeOwe.Audio"), TEXT("MusicLevel"), MusicLevel, GGameUserSettingsIni);
    GConfig->Flush(false, GGameUserSettingsIni);
}

void UABAudioSubsystem::StartTrack(float StartSeconds)
{
    UWorld* World = AudioWorld.Get();
    if (!World || World->bIsTearingDown || Playlist.IsEmpty())
    {
        return;
    }
    for (int32 Tried = 0; Tried < Playlist.Num(); ++Tried)
    {
        const int32 Index = TrackIndex;
        const FString Name = FString::Printf(TEXT("M_%02d"), Playlist[Index]);
        TrackIndex = (TrackIndex + 1) % Playlist.Num();
        const FSoftObjectPath Path(FString::Printf(TEXT("%s/Music/%s/%s.%s"), AudioRoot, *Pack, *Name, *Name));
        if (USoundWave* Track = TSoftObjectPtr<USoundWave>(Path).LoadSynchronous())
        {
            Music = UGameplayStatics::CreateSound2D(World, Track, MusicVolume * MusicLevel / 100.0f, 1.0f, 0.0f, nullptr, false, false);
            if (Music)
            {
                PlayingTrackIndex = Index;
                TrackStartedAt = World->GetAudioTimeSeconds();
                TrackStartSeconds = Tried == 0 ? FMath::Clamp(StartSeconds, 0.0f, FMath::Max(0.0f, Track->GetDuration() - FadeSeconds)) : 0.0f;
                Music->OnAudioFinished.AddDynamic(this, &UABAudioSubsystem::AdvanceTrack);
                Music->FadeIn(FadeSeconds, 1.0f, TrackStartSeconds);
                UE_LOG(LogABAudio, Display, TEXT("Music %s/%s scene=%d start=%.2f"),
                    *Pack, *Name, static_cast<int32>(Context), TrackStartSeconds);
            }
            return;
        }
    }
}

void UABAudioSubsystem::FadeMusic()
{
    if (IsValid(Music))
    {
        Music->OnAudioFinished.RemoveDynamic(this, &UABAudioSubsystem::AdvanceTrack);
        Music->bAutoDestroy = true;
        Music->FadeOut(FadeSeconds, 0.0f);
    }
    Music = nullptr;
}

void UABAudioSubsystem::AdvanceTrack()
{
    if (IsValid(Music))
    {
        Music->OnAudioFinished.RemoveDynamic(this, &UABAudioSubsystem::AdvanceTrack);
        Music->DestroyComponent();
        Music = nullptr;
    }
    StartTrack();
}

void UABAudioSubsystem::PlayEffect(FName Category, const TCHAR* Match, TOptional<FVector> Location, float Volume)
{
    UWorld* World = AudioWorld.Get();
    if (!World || World->bIsTearingDown)
    {
        return;
    }
    TArray<FSoftObjectPath>* Paths = EffectsByCategory.Find(Category);
    if (!Paths)
    {
        const FName Folder(*FString::Printf(TEXT("%s/Effects/%s"), AudioRoot, *Category.ToString()));
        TArray<FAssetData> Assets;
        FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get().GetAssetsByPath(Folder, Assets);
        Assets.Sort([](const FAssetData& A, const FAssetData& B) { return A.AssetName.LexicalLess(B.AssetName); });
        Paths = &EffectsByCategory.Add(Category);
        for (const FAssetData& Asset : Assets)
        {
            Paths->Add(Asset.GetSoftObjectPath());
        }
    }
    TArray<const FSoftObjectPath*, TInlineAllocator<24>> Matching;
    for (const FSoftObjectPath& Path : *Paths)
    {
        if (*Match == 0 || Path.GetAssetName().Contains(Match, ESearchCase::IgnoreCase))
        {
            Matching.Add(&Path);
        }
    }
    if (Matching.IsEmpty())
    {
        return;
    }
    int32& Next = EffectIndices.FindOrAdd(Category.ToString() + TEXT("/") + Match);
    if (USoundWave* Effect = TSoftObjectPtr<USoundWave>(*Matching[Next % Matching.Num()]).LoadSynchronous())
    {
        Next = (Next + 1) % Matching.Num();
        if (Location.IsSet())
        {
            UGameplayStatics::PlaySoundAtLocation(World, Effect, Location.GetValue(), Volume);
        }
        else
        {
            UGameplayStatics::PlaySound2D(World, Effect, Volume);
        }
        UE_LOG(LogABAudio, Verbose, TEXT("Effect %s/%s"), *Category.ToString(), *Effect->GetName());
    }
}

void UABAudioSubsystem::Deinitialize()
{
    FWorldDelegates::OnWorldBeginTearDown.Remove(WorldTearDownHandle);
    if (IsValid(Ambience))
    {
        Ambience->DestroyComponent();
        Ambience = nullptr;
    }
    if (IsValid(Music))
    {
        Music->OnAudioFinished.RemoveDynamic(this, &UABAudioSubsystem::AdvanceTrack);
        Music->DestroyComponent();
        Music = nullptr;
    }
    Super::Deinitialize();
}
