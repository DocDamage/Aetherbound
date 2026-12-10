"""Verdanth’s authored floor levels, detours, and reciprocal route contract in centimetres."""

from dataclasses import dataclass


WORLD = "/Game/Aetherbound/World"


@dataclass(frozen=True)
class Place:
    region: str
    key: str
    slug: str
    name: str

    @property
    def path(self):
        return f"{WORLD}/{self.region}/{self.key}/L_{self.key}"

    def from_place(self, origin):
        return f"{self.key}.From{origin.key}"

    def exit_to(self, destination):
        return f"{self.slug}.to-{destination.slug}"


@dataclass(frozen=True)
class SideArea:
    slug: str
    title: str
    summary: str
    at: tuple
    connects: tuple
    character: str


@dataclass(frozen=True)
class District:
    place: Place
    main: tuple
    route_width: int
    court_width: int
    side_areas: tuple
    water: bool
    light: tuple


SUNSPIRE = Place("Ashara", "SunspireCrossing", "sunspire-crossing", "Sunspire Crossing")
CANOPY = Place("Verdanth", "CanopyRoad", "canopy-road", "Canopy Road")
MARKET = Place("Verdanth", "Rainmarket", "rainmarket", "Rainmarket")
BASIN = Place("Verdanth", "VinewaterBasin", "vinewater-basin", "Vinewater Basin")
TEMPLE = Place("Verdanth", "RootTemple", "root-temple", "Root Temple")
WATCH = Place("Verdanth", "EstuaryWatch", "estuary-watch", "Estuary Watch")
SALTWIND = Place("Tidebreak", "SaltwindApproach", "saltwind-approach", "Saltwind Approach")
CHAIN = (SUNSPIRE, CANOPY, MARKET, BASIN, TEMPLE, WATCH, SALTWIND)
THRESHOLDS = (
    ("Cutstone Sill", "stone"), ("Rain Gate", "wood"), ("Reed Sluice", "wood"),
    ("Root Stair", "stone"), ("River Bell Gate", "stone"), ("Saltwater Bar", "dock"),
)

DISTRICTS = (
    District(CANOPY, ((-4580, -505, 0), (-3390, -505, 0), (-1760, -210, 45), (-90, 390, 160),
                      (1760, 265, 275), (3340, -390, 320), (4540, -390, 320)), 760, 1190, (
        SideArea("fern-well", "Fern Well", "Old trail crews carved water marks beside the well. Scores rise sharply after the last eclipse.",
                 (-2140, -1570, 28), (1, 2), "well"),
        SideArea("orchid-shelf", "Orchid Shelf", "White orchids open here several hours before sunset, even under the canopy.",
                 (-425, 1840, 325), (3, 4), "garden"),
        SideArea("survey-perch", "Survey Perch", "Sight lines cut through the vines point toward the temple and an old river crossing.",
                 (2100, -1660, 230), (4, 5), "lookout"),
    ), False, (255, 227, 181)),
    District(MARKET, ((-4460, 430, 40), (-3270, 430, 40), (-1700, 320, 40), (140, -185, 40),
                      (1840, 150, 90), (3280, 515, 90), (4470, 515, 90)), 980, 1410, (
        SideArea("dyers-court", "Dyers’ Court", "A fresh indigo tally records which families sent supplies to the river watch.",
                 (-2100, -1570, 40), (1, 3), "dyes"),
        SideArea("seed-exchange", "Seed Exchange", "Market keepers trade seed from villages upstream so they can replant after a bad flood.",
                 (260, 1740, 40), (2, 4), "market"),
        SideArea("rain-ledger", "Rain Ledger", "The glass gauges record rain at regular intervals. This season’s dry spaces tell their own story.",
                 (2290, -1670, 90), (4, 5), "ledger"),
    ), False, (255, 203, 150)),
    District(BASIN, ((-4640, -380, 50), (-3460, -380, 50), (-1870, 120, 50), (-110, 680, 76),
                     (1500, 220, 28), (3210, -420, 85), (4460, -420, 85)), 650, 990, (
        SideArea("flood-gauge", "Flood Gauge", "The lowest marks are polished by the current. The highest is scratched at the level of an old doorway.",
                 (-2370, -1410, 36), (1, 3), "ledger"),
        SideArea("stillwater-isle", "Stillwater Isle", "Root mats hold this island together. A band of white sediment marks where the stream once ran.",
                 (-210, 2150, 66), (3, 4), "garden"),
        SideArea("chain-platform", "Chain Platform", "A rusted link on the island records the original landing depth when the sluice was open.",
                 (2260, -1750, 40), (4, 5), "dock"),
    ), True, (181, 223, 239)),
    District(TEMPLE, ((-4380, 410, 45), (-3210, 410, 45), (-1660, 90, 115), (90, -240, 305),
                       (1710, 310, 385), (3340, 560, 445), (4520, 560, 445)), 745, 1290, (
        SideArea("root-archive", "Root Archive", "The lower court names earlier companies of five. Entry stones were cut every fifth generation.",
                 (-2150, -1510, 118), (1, 3), "archive"),
        SideArea("sunken-choir", "Sunken Choir", "When this court floods, the pillars send voices back to the road in groups of five.",
                 (-120, 1640, 195), (2, 4), "choir"),
        SideArea("eclipse-court", "Eclipse Court", "A brass ring aligns with notches for the three days of the oldest eclipse.",
                 (2230, -1610, 450), (4, 5), "orrery"),
    ), False, (232, 198, 142)),
    District(WATCH, ((-4420, -565, 45), (-3210, -565, 45), (-1620, -200, 50), (205, 440, 64),
                      (1920, 180, 86), (3260, -435, 50), (4450, -435, 50)), 765, 1190, (
        SideArea("pilot-landing", "Pilot Landing", "The pilot’s post records the hour the river reverses and the warning call for ships outside the bar.",
                 (-2180, -1520, 36), (1, 3), "dock"),
        SideArea("bell-terrace", "Bell Terrace", "One bell guides ships home. The other calls wardens to the river stairs during an eclipse.",
                 (100, 1800, 257), (3, 4), "bell"),
        SideArea("reed-blind", "Reed Blind", "A warden’s sketch charts a safe channel through the reeds as far as Saltwind’s south flats.",
                 (2200, -1640, 44), (4, 5), "lookout"),
    ), True, (255, 210, 171)),
)


def neighbors(place):
    index = CHAIN.index(place)
    return ((CHAIN[index-1], *THRESHOLDS[index-1]), (CHAIN[index+1], *THRESHOLDS[index]))


def discovery_id(district, side):
    return f"verdanth.{district.place.slug}.{side.slug}"
