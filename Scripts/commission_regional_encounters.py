"""Populate the campaign's encounter zones with the imported enemy rosters."""

import json
import math
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_expedition_party import CHARACTERS, contact_foe, rig
from regional_trailheads import ACTORS, ASSETS, LEVELS, place, world_for


WORLD = "/Game/Aetherbound/World/"
ENCOUNTER = unreal.load_class(None, "/Script/Aetherbound.ABPartyBattleEncounter")
GUARDS = {"AxeGiant", "Dwarf", "FrostGiant", "Paladin", "Shieldmaiden",
          "HollowFisherman", "HollowGuard", "HollowHazmat", "HollowJumpsuit",
          "BloodboundBerserker", "CrimsonKnight", "IcebladeGuardian", "SkeletonKnight", "OrcBattleAxe", "ZombieMutant"}
CASTERS = {"Bogbaron", "Candlewight", "DesertDevil", "Emberlich", "Glasssaint", "Inquisitor", "Mothoracle", "Sporejester",
           "HollowAbbess", "HollowBeakDoctor", "HollowNun", "HollowPlagueDoctor", "HollowWidow",
           "AbyssLord", "AzureDeathlord", "CryptArchivist", "FireDemon", "GildedMonkeyKing", "ShadowbaneArchon",
           "ShardboundWraith", "SkullLich", "WailingHorror"}
SPELLS = {
    "Candlewight": "FIRE", "DesertDevil": "FIRE", "Emberlich": "FIRE", "FireDemon": "FIRE",
    "GildedMonkeyKing": "FIRE", "Inquisitor": "FIRE", "Glasssaint": "GLASS", "Mothoracle": "LIGHTNING",
    "AzureDeathlord": "FROST", "HollowWidow": "FROST", "CryptArchivist": "STONE",
}
VOICES = {
    "IronfangTiger": "FELINE", "CrimsonHellhound": "HOUND", "MutatedStalker": "HOUND",
    "AxeGiant": "GIANT", "LeatherGiant": "GIANT", "OgreGiant": "GIANT", "CyclopsGiant": "GIANT",
    "TrollGiant": "GIANT", "FrostGiant": "GIANT", "BeardedGiant": "GIANT",
    "HollowBoneHorror": "RESTLESS", "HeadlessHorseman": "RESTLESS", "WailingHorror": "RESTLESS",
    "HollowRisen": "RESTLESS", "ShardboundWraith": "RESTLESS", "FireDemon": "RESTLESS", "ZombieMutant": "RESTLESS",
    "Bogbaron": "AMPHIBIAN", "Brinewalker": "AMPHIBIAN", "Deepkin": "AMPHIBIAN",
}
AUTHORED_REACH = {
    "AbyssLord": 72, "AzureDeathlord": 94, "BlackOrc": 76, "BloodboundBerserker": 95,
    "CrimsonHellhound": 88, "CrimsonKnight": 62, "CrouchingGoblin": 62, "FireDemon": 69,
    "FourArmedWarlord": 84, "GildedMonkeyKing": 75, "HarvestButcher": 78, "HeadlessHorseman": 141,
    "HollowBoneHorror": 83, "IcebladeGuardian": 86, "IronfangTiger": 112, "MutatedStalker": 103,
    "OrcBattleAxe": 110, "OrcExecutioner": 83, "ScrapperWieh": 82, "ShadowbaneArchon": 83,
    "ShardboundWraith": 77, "SkeletonKnight": 76, "SkullLich": 88, "WailingHorror": 82, "WarbandOrco": 107,
    "ZombieMutant": 76,
}
# Style, projectile mesh, held launcher, gear mesh, and release point in the source take.
RANGED_ATTACKS = {
    "Assassin": ("THROW", "Hearthvale_ThrowingKnifeA", None, "Hearthvale_ThrowingKnifeA", .27),
    "Crossbowman": ("CROSSBOW", "Hyper_Arrow90Degrees", "IronreachRailCrossbow", "IronreachRailCrossbow", .31),
    "Huntress": ("THROW", "Hearthvale_ThrowingKnifeB", None, "Hearthvale_ThrowingKnifeB", .49),
    "Ranger": ("BOW", "Hyper_Arrow90Degrees", "AnimalSkinBow", "AnimalSkinBow", .48),
}

PROFILES = (
    ("Eldervale/CoastalHometown/L_CoastalHometown", "elders-road.troll-ambush", (
        ("Orc", "Roadside orc", 201, "Cleaver chop", "Driving cleave", "RiveterAxe"),
        ("Ranger", "Inland poacher", 180, "Poacher's arrow", "Poacher's volley", None),
        ("Assassin", "Roadside cutthroat", 176, "Broad knife throw", "Broad knife volley", None),
        ("Strawman", "Strawbound watcher", 194, "Wicker rake", "Threshing sweep", None),
        ("HollowMarty", "Calamity-touched poacher", 179, "Poacher's blow", "Flailing sweep", None),
        ("HollowDiana", "Calamity-touched wayfarer", 174, "Wayfarer's jab", "Desperate swing", None),
        ("CrouchingGoblin", "Road gully goblin", 109, "Gully rake", "Scramble", None),
        ("OrcPathfinder", "Orc pathfinder", 178, "Trail jab", "Trail sweep", None),
        ("ScrapperWieh", "Road scrapper", 190, "Spinning kick", "Boot sweep", None),
    )),
    ("Ironreach/FarSideRoute/L_FarSideRoute", "ironreach.far-side-route.pilgrim-ambush", (
        ("Dwarf", "Exiled forgehand", 157, "Forge blow", "Hammer sweep", "FoundryHammer"),
        ("IronSister", "Iron sister", 195, "Rivet thrust", "Iron arc", "RailSpear"),
        ("Cagebearer", "Cinder cagebearer", 218, "Cage bash", "Grate sweep", None),
        ("Bellknight", "Bell knight", 210, "Bell strike", "Tolling sweep", "FoundryHammer"),
        ("Stovebelly", "Stovebelly", 225, "Firedoor punch", "Ash blast", None),
        ("Crossbowman", "Railway deserter", 191, "Rail bolt", "Rail bolt volley", None),
        ("AxeGiant", "Quarry axe giant", 244, "Quarry axe blow", "Cleaving pass", None),
        ("LeatherGiant", "Ridgeway giant", 237, "Heavy punch", "Leatherguard sweep", None),
        ("HollowMasked", "Masked rail raider", 185, "Mask break", "Railyard sweep", None),
        ("HollowGuard", "Forsaken rail guard", 181, "Guard's hook", "Drill sweep", None),
        ("HollowHazmat", "Fume works enforcer", 183, "Gauntlet punch", "Fume surge", None),
        ("HollowJumpsuit", "Stricken boilerhand", 177, "Boilerhand's jab", "Rivet sweep", None),
        ("OgreGiant", "Slagheap ogre", 224, "Forge punch", "Slag sweep", None),
        ("IronfangTiger", "Ironfang furnace cat", 134, "Ironfang bite", "Claw rush", None),
        ("WarbandOrco", "Quarry warband bruiser", 226, "Club fall", "Ridge sweep", None),
        ("OrcBattleAxe", "Quarry axe breaker", 219, "Axe fall", "Ridge cleave", None),
        ("BlackOrc", "Blackplate rail bandit", 196, "Black axe blow", "Rail cleave", None),
    )),
    ("Tidebreak/TideglassMarsh/L_TideglassMarsh", "tidebreak.marsh.lurker", (
        ("Bogbaron", "Bog baron", 217, "Mire slap", "Bog surge", None),
        ("Rootwarden", "Sluice rootwarden", 224, "Root lash", "Briar sweep", None),
        ("Sporejester", "Spore jester", 186, "Sporing cut", "Spore cloud", None),
        ("Hivemother", "Marsh hivemother", 211, "Chitin rake", "Swarm rush", None),
        ("Thornmaiden", "Thorn maiden", 186, "Thorn thrust", "Bramble sweep", None),
        ("HollowPumpkin", "Harvest revenant", 186, "Harvest blow", "Reaping swing", None),
        ("HollowClown", "Mire masquerader", 179, "Jester's hook", "Flailing sweep", None),
        ("MutatedStalker", "Mudbank stalker", 207, "Stalking rake", "Sluice rush", None),
        ("HollowBoneHorror", "Sluice bone horror", 211, "Bone rake", "Bog sweep", None),
        ("OrcMarauder", "Mire marauder", 217, "Mire hook", "Silt sweep", None),
        ("HarvestButcher", "Hollow harvest butcher", 218, "Butcher's chop", "Harvest cleave", None),
        ("HeadlessHorseman", "Lantern rider", 253, "Saddle strike", "Marsh trampling", None),
    )),
    ("Tidebreak/WreckwaterCove/L_WreckwaterCove", "tidebreak.cove.hulker", (
        ("Gladiator", "Wreckwater duelist", 194, "Cutlass blow", "Wide cut", "WayfarerSword"),
        ("Ratcatcher", "Bilge ratcatcher", 180, "Hook strike", "Hook sweep", None),
        ("Lanternhead", "Lanternhead", 201, "Lantern swing", "Beacon surge", None),
        ("Nomad", "Wreck raider", 189, "Saber rush", "Spinning cut", "WayfarerSword"),
        ("Brinewalker", "Cove brinewalker", 198, "Brine claw", "Saltwater sweep", None),
        ("CyclopsGiant", "Wreckwater cyclops", 244, "Capstan punch", "Deck sweep", None),
        ("HollowFisherman", "Forsaken fisherman", 181, "Deckhand's blow", "Keel sweep", None),
        ("HollowBeakDoctor", "Wreckwater chirurgeon", 183, "Bitter jab", "Salt fever", None),
        ("HollowCasual", "Cove stowaway", 175, "Surprise jab", "Cornered swing", None),
        ("CrimsonHellhound", "Crimson wreck hound", 137, "Crimson bite", "Chain rush", None),
        ("OrcExecutioner", "Wreckwater executioner", 207, "Keel axe", "Keel cleave", None),
    )),
    ("Nerathis/DrownedVestibule/L_DrownedVestibule", "nerathis.vestibule.portico.marauder", (
        ("Deepkin", "Portico deepkin", 204, "Trident thrust", "Tidal sweep", "RailSpear"),
        ("Boneporter", "Drowned bone porter", 217, "Bone club", "Ribcage sweep", None),
        ("Mirrorknight", "Sluice mirror knight", 207, "Mirror cut", "Reflected blade", "WayfarerSword"),
        ("Revenant", "Silt revenant", 206, "Corroded slash", "Backwash cleave", "WayfarerSword"),
        ("Sexton", "Drowned sexton", 182, "Grave blow", "Undertow", None),
        ("TrollGiant", "Sluice troll giant", 238, "Troll fist", "Undertow swipe", None),
        ("HollowRisen", "Risen keeper", 178, "Drowned rake", "Surging grab", None),
        ("HollowPlagueDoctor", "Sunken plague doctor", 183, "Quarantine blow", "Silt fever", None),
        ("CrimsonKnight", "Crimson portico knight", 210, "Crimson thrust", "Portico sweep", None),
        ("SkeletonKnight", "Drowned shield knight", 202, "Sluice slash", "Shield rush", None),
        ("WailingHorror", "Portico wailing horror", 230, "Wailing rake", "Vault wail", None),
        ("ZombieMutant", "Zombie Mutant", 193, "Drowned claw", "Raking rush", None),
    )),
    ("Nerathis/LanternSanctum/L_LanternSanctum", "nerathis.sanctum.pillar-walk.automaton", (
        ("Glasssaint", "Glass saint", 196, "Glass talon", "Splinter rain", None),
        ("Mothoracle", "Lantern moth oracle", 201, "Wing rake", "Pale radiance", None),
        ("Paladin", "Drowned paladin", 203, "Processional cut", "Votive sweep", "WayfarerSword"),
        ("Puppetking", "Puppet king", 220, "Marionette strike", "Tangled court", None),
        ("Candlewight", "Candle wight", 190, "Wick rake", "Candle flare", None),
        ("HollowNun", "Drowned votary", 178, "Votive blow", "Brine prayer", None),
        ("HollowAbbess", "Lantern abbess", 185, "Lantern oath", "Drowned litany", None),
        ("ShardboundWraith", "Shardbound wraith", 223, "Shard rending", "Shattered lantern", None),
        ("SkullLich", "Lantern vault lich", 222, "Ossuary grasp", "Saltbone curse", None),
        ("CryptArchivist", "Lost archivist", 181, "Seal blow", "Forbidden verse", None),
        ("GildedMonkeyKing", "Gilded sanctum guardian", 177, "Gilded staff", "Gilded flare", None),
    )),
    ("Frostheim/SnowlinePass/L_SnowlinePass", "frostheim.snowline-pass.switchback.troll", (
        ("Berserker", "Snowline berserker", 220, "Ice axe chop", "Crossing axes", "RiveterAxe"),
        ("Jarl", "Winter jarl", 216, "Rime thrust", "Winter cleave", "WayfarerSword"),
        ("Shieldmaiden", "Snowline shieldmaiden", 190, "Frost spear", "Shield rush", "RailSpear"),
        ("Huntress", "Rime huntress", 188, "Narrow knife throw", "Narrow knife volley", None),
        ("Minotaur", "Pass minotaur", 251, "Horn rush", "Great axe sweep", "RiveterAxe"),
        ("FrostGiant", "Snowline frost giant", 250, "Rime fist", "Snowbreak sweep", None),
        ("BeardedGiant", "Snowbound giant", 239, "Heavy hook", "Whiteout sweep", None),
        ("HollowWidow", "Snowline widow", 177, "Frost jab", "Widow's lament", None),
        ("AzureDeathlord", "Azure grave lord", 245, "Frozen cleave", "Glacial shade", None),
        ("IcebladeGuardian", "Iceblade guardian", 249, "Iceblade drop", "Ice splinter", None),
        ("BloodboundBerserker", "Bloodbound winter raider", 232, "Rimewood axe", "Shield rush", None),
    )),
    ("Ashlands/EclipseCrucible/L_EclipseCrucible", "ashlands.grey-ford.cinder-sentinel", (
        ("Hellknight", "Ember hellknight", 225, "Ashen cleaver", "Burning arc", "WayfarerSword"),
        ("Executioner", "Crucible executioner", 237, "Overhead axe", "Headsman's sweep", "RiveterAxe"),
        ("Blademaster", "Ash blademaster", 193, "Draw cut", "Circle slash", "WayfarerSword"),
        ("Inquisitor", "Cinder inquisitor", 183, "Judgment", "Sentence of embers", "ConductorStaff"),
        ("PlagueHunter", "Ash plague hunter", 197, "Censer blow", "Ashfall", "FoundryHammer"),
        ("Emberlich", "Grey Ford emberlich", 211, "Cinder slash", "Ember storm", "ConductorStaff"),
        ("DesertDevil", "Ash dunes devil", 190, "Scorched talon", "Searing hex", None),
        ("DesertGhoul", "Ash dunes ghoul", 190, "Claw rush", "Searing rake", None),
        ("HornedGiant", "Cinder horned giant", 245, "Horned blow", "Crucible sweep", None),
        ("TwoHeadedGiant", "Grey Ford two-headed giant", 250, "Titan punch", "Twofold sweep", None),
        ("AbyssLord", "Abyss emissary", 260, "Abyss claw", "Abyssal flare", None),
        ("DesertTitan", "Dune titan", 247, "Dune hammer", "Grey Ford quake", None),
        ("FireDemon", "Firewing demon", 184, "Firewing rake", "Ashfall spell", None),
        ("ObsidianFiend", "Obsidian fiend", 201, "Obsidian talon", "Cinder slash", None),
        ("ShadowbaneArchon", "Shadowbane archon", 247, "Shadowblade", "Black sun", None),
        ("FourArmedWarlord", "Grey Ford warlord", 240, "Crossing blades", "Fourfold sweep", None),
    )),
)


def profile_id(template_id, model):
    return f"{template_id}.roster.{model.lower()}"


def identifier(actor):
    return str(actor.get_editor_property("encounter_id"))


def ranged_attack(model):
    style, projectile, launcher, gear, release = RANGED_ATTACKS[model]
    equipment = "/Game/Aetherbound/Marketplace/Equipment"
    shot = unreal.ABEnemyRangedAttack()
    shot.set_editor_property("style", getattr(unreal.ABEnemyRangedStyle, style))
    shot.set_editor_property("gear", unreal.Name(f"gear.{gear.lower()}"))
    shot.set_editor_property("release_fraction", release)
    for role, item in (("projectile", projectile), ("launcher", launcher)):
        if item:
            mesh = ASSETS.load_asset(f"{equipment}/{item}/SM_{item}")
            if not isinstance(mesh, unreal.StaticMesh):
                raise RuntimeError(f"Missing {model}'s {role} mesh {item}")
            shot.set_editor_property(role, mesh)
    clip = ASSETS.load_asset(f"{CHARACTERS}/Enemies/{model}/A_{model}_Ranged")
    if not isinstance(clip, unreal.AnimSequence):
        raise RuntimeError(f"Import {model}'s authored ranged clip before staging its encounter")
    shot.set_editor_property("animation", clip)
    return shot


def add_profile(template, ground, group, order, profile):
    model, label, height, focused_attack, party_attack, weapon = profile
    shot = ranged_attack(model) if model in RANGED_ATTACKS else unreal.ABEnemyRangedAttack()
    encounter = place(ENCOUNTER, f"Regional Encounter - {label}", template.get_actor_location(),
                      template.get_actor_rotation())
    for key in ("minimum_travel", "maximum_travel", "use_battle_camera", "enable_techniques", "experience_reward"):
        encounter.set_editor_property(key, template.get_editor_property(key))
    for key, value in {
        "encounter_id": profile_id(identifier(template), model),
        "random_group": group, "random_encounter": True,
        "enemy_authored_strike_reach": float(AUTHORED_REACH.get(model, 0)),
        "enemy_spell": getattr(unreal.ABEnemySpell, SPELLS.get(model, "SPECTRAL")),
        "enemy_voice": getattr(unreal.ABEnemyVoice, VOICES.get(model, "NONE")),
        "enemy_name": unreal.Text(label), "focused_attack_name": unreal.Text(focused_attack),
        "party_attack_name": unreal.Text(party_attack),
        "enemy_health": template.get_editor_property("enemy_health") + 4 * (order % 4 - 1),
        "enemy_power": max(1, template.get_editor_property("enemy_power") + order % 3 - 1 - (3 if model in RANGED_ATTACKS else 0)),
        "enemy_ranged_attack": shot,
        "enemy_weapon": None,
        "gold_reward": template.get_editor_property("gold_reward") + 2 * order,
    }.items():
        encounter.set_editor_property(key, value)
    encounter.get_editor_property("bounds").set_box_extent(
        template.get_editor_property("bounds").get_unscaled_box_extent())

    source_camera = template.get_editor_property("battle_camera")
    camera = encounter.get_editor_property("battle_camera")
    camera.set_relative_location_and_rotation(source_camera.get_editor_property("relative_location"),
        source_camera.get_editor_property("relative_rotation"), False, True)
    camera.set_field_of_view(source_camera.get_editor_property("field_of_view"))
    visual = rig(f"Regional Enemy - {label}", "Enemies", model, (ground.x, ground.y, ground.z), 90, height)
    visual.set_actor_hidden_in_game(True)
    encounter.set_editor_property("enemy_visual", visual)
    contact_foe(encounter, model, (weapon, 105) if weapon else None)
    for property_name, role, models in (("enemy_guard", "Guard", GUARDS), ("enemy_cast", "Cast", CASTERS)):
        if model in models:
            clip = ASSETS.load_asset(f"{CHARACTERS}/Enemies/{model}/A_{model}_{role}")
            if not clip:
                raise RuntimeError(f"Missing {model}'s {role.lower()} clip")
            encounter.set_editor_property(property_name, clip)
    marks = template.get_editor_property("party_marks")
    facing = ground - encounter.get_actor_location()
    midpoint = sum((mark.x for mark in marks)) / len(marks)
    backward = -1 if facing.x > midpoint else 1
    for offset in (0, 20, 40, 60, 80, 100):
        rows = [mark + unreal.Vector(backward * offset, 0, 0) for mark in marks]
        if not encounter.configure_party_stage(rows, facing):
            raise RuntimeError(f"Could not stage {label}")
        if spacing(encounter)["edge_gap_cm"] >= 100:
            break
    return encounter


def spacing(encounter):
    warriors = encounter.get_editor_property("party_meshes")
    opponents = [encounter.get_editor_property("enemy_visual")]
    opponents.extend(enemy.get_editor_property("visual") for enemy in encounter.get_editor_property("additional_enemies"))
    if len(warriors) != 5 or not all(opponents) or not encounter.get_editor_property("party_marks"):
        raise RuntimeError(f"{identifier(encounter)} lacks a full physical battle stage")
    center_gap = edge_gap = math.inf
    for visual in opponents:
        foe, foe_extent = visual.get_actor_bounds(False)
        for warrior in warriors:
            hero, hero_extent, _ = unreal.SystemLibrary.get_component_bounds(warrior)
            dx, dy = abs(hero.x - foe.x), abs(hero.y - foe.y)
            center_gap = min(center_gap, math.hypot(dx, dy))
            edge_gap = min(edge_gap, math.hypot(max(0, dx - hero_extent.x - foe_extent.x),
                                               max(0, dy - hero_extent.y - foe_extent.y)))
    return {"encounter": identifier(encounter), "center_gap_cm": round(center_gap, 1),
            "edge_gap_cm": round(edge_gap, 1)}


def commission():
    selected = os.environ.get("AB_REGIONAL_ENCOUNTERS_ONLY", "")
    selection = set(selected.split(",")) if selected else None
    rows = []
    for map_path, template_id, roster in PROFILES:
        local = [profile for profile in roster if selection is None or profile[0] in selection]
        if not local:
            continue
        world_for(WORLD + map_path)
        yield
        encounters = {identifier(actor): actor for actor in ACTORS.get_all_level_actors()
                      if actor.get_class() == ENCOUNTER and actor.get_editor_property("random_encounter")}
        template = encounters[template_id]
        group = str(template.get_editor_property("random_group"))
        if group == "None":
            group = template_id
            template.set_editor_property("random_group", group)
        original = template.get_editor_property("enemy_visual")
        original_center, original_extent = original.get_actor_bounds(False)
        ground = original.get_actor_location()
        ground.z = original_center.z - original_extent.z
        for order, profile in enumerate(roster):
            if profile in local and profile_id(template_id, profile[0]) not in encounters:
                new = add_profile(template, ground, group, order, profile)
                encounters[identifier(new)] = new
        for actor in encounters.values():
            row = {"map": map_path, **spacing(actor)}
            if row["edge_gap_cm"] < 100:
                raise RuntimeError(f"Less than one meter between battle ranks: {row}")
            rows.append(row)
            unreal.log(f"AB_REGIONAL_ENCOUNTER_SPACING {row}")
        if not LEVELS.save_current_level():
            raise RuntimeError(f"Could not save {map_path}")
        yield
    output = Path(os.environ.get("AB_REGIONAL_ENCOUNTER_REPORT",
                                str(Path(unreal.Paths.project_saved_dir()) / "RegionalEncounterSpacing.json")))
    output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_REGIONAL_ENCOUNTERS_OK {len(rows)} authored formations verified")


if __name__ == "__main__":
    operation = commission()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        if operation.gi_running:
            return
        try:
            next(operation)
            return
        except StopIteration:
            pass
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)
