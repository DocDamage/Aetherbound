"""Add ferrymen, railway families, and a second relief crossing to existing regions."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_boiler_stormrail as rail
import commission_faymere_docks as docks
import commission_ironreach_industry as industry
import commission_ironreach_story as story
import commission_tidebreak as coast
import commission_tidebreak_chapter as chapter
from commission_regional_sidequests import npc, talk, threshold, validate
from regional_trailheads import wait_for_navigation, world_for


DRIFTMARKET, WRECKWATER = coast.COAST[1], coast.COAST[3]
DOCK_REQUEST_AT, DOCK_DONE_AT = (-1205, 340, 0), (-985, 340, 0)
RAIL_REQUEST_AT, RAIL_DONE_AT = (-1410, 415, 0), (-1190, 415, 0)
COAST_REQUEST_AT, COAST_DONE_AT = (-2445, -2170, -48), (-2225, -2170, -48)
WHARF_GATE, WHARF_ARRIVAL = (-2520, -2765, -48), (-2520, -2395, -48)
WINCH_GATE, WINCH_ARRIVAL = (2050, -2765, 38), (2050, -2395, 38)

DOCK_REQUEST = "eldervale.faymere.second-mooring-request"
DOCK_DONE = "eldervale.faymere.second-mooring"
RAIL_REQUEST = "ironreach.rivet-market.late-shift-wages-request"
RAIL_DONE = "ironreach.rivet-market.late-shift-wages"
COAST_REQUEST = "tidebreak.driftmarket.lifeboat-request"
COAST_DONE = "tidebreak.driftmarket.lifeboat-ready"


def faymere_docks():
    npc("Faymere Ferryman Tev", "Pell", (-1100, 510, 0))
    talk("Tev's request", DOCK_REQUEST_AT, "Tev", "Faymere Docks", "The second mooring", DOCK_REQUEST,
         "Speak to Ferryman Tev", "Compare the Ferry Tally beside Faymere's road to Highcrest with the High-water "
         "Ledger on the north pier. Tev needs to know which mooring held during the last eclipse.", (
             (None, "The river reached the old notch this morning. I can tie a second line, but I need to know where it held last time."),
             (1, "We'll check the ferry tally on the Highcrest road and the high-water book on the north pier."),
         ))
    talk("Tev's turn-in", DOCK_DONE_AT, "Tev", "Faymere Docks", "The ferries are secured", DOCK_DONE,
         "Show Tev the two records", "The old stone cargo needed the higher pier. Tev secured the boats there "
         "with a second line and paid the party from his previous crossing wages.", (
             (0, "They carried the bridge stones from the higher pier. The second rise would have covered the lower ring."),
             (None, "Then the stone loading ring held. I'll double the lines there and send word to Highcrest."),
         ), after=(DOCK_REQUEST, "eldervale.faymere.ferry", docks.LEDGER), gold=48)


def rivet_market():
    npc("Rivet Market Pay Clerk Ona", "Shopkeeper", (-1300, 567, 0))
    talk("Ona's request", RAIL_REQUEST_AT, "Ona", "Rivet Market", "Pay for the late shift", RAIL_REQUEST,
         "Speak to Pay Clerk Ona", "Compare the Rivet Market workers' account with the Boiler Tunnels inspection "
         "ledger. Return after the pressure valve is restored so Ona can find the workers.", (
             (None, "The line closed before my pay list came back. I can tell which names are missing if I have the night ledger."),
             (2, "We can check the workers' account here and bring you the night-shift record when the line is safe."),
         ))
    talk("Ona's turn-in", RAIL_DONE_AT, "Ona", "Rivet Market", "Late-shift pay released", RAIL_DONE,
         "Give Ona the late-shift tally", "The market account and inspection ledger identified the crew that was "
         "missing from the pay list. Ona sent their wages with the first restored service.", (
             (None, "Now I have their names and a train to reach them. They can draw their pay on the far side."),
             (0, "Tell them to keep the relief lamp burning. The next crew may have to make the same trip on foot."),
             (None, "Take the spare hammer from the tack bench. I've already set aside their wages."),
         ), after=(RAIL_REQUEST, industry.MARKET_ACCOUNT_ID, story.INSPECTION, rail.PRESSURE_ID),
         gold=78, gear="ironreach.foundry-hammer")


def wharf():
    npc("Driftmarket Coxswain Lio", "Shopkeeper", (-2335, -1970, -48))
    talk("Lio's request", COAST_REQUEST_AT, "Lio", "Driftmarket", "The lifeboat lane", COAST_REQUEST,
         "Speak to Coxswain Lio", "Read the old Ferry Wharf tally and the Old Sluice record in Tideglass Marsh. "
         "Then inspect the Rescue Winch at Wreckwater and report to Lio.", (
             (None, "Sera says we could lose the causeway to a high tide. The rescue boat would give us another way home."),
             (4, "What keeps the boat from getting out?"),
             (None, "A closed sluice and a jammed winch. Read the old wharf tally, check the sluice up in Tideglass, and look over the winch."),
         ), after=(chapter.BRIEFING,))
    talk("Lio's turn-in", COAST_DONE_AT, "Lio", "Driftmarket", "Lifeboat crossing open", COAST_DONE,
         "Give Lio the lifeboat route", "Lio set the inner sluice for a boat and put a rescue crew at the winch. "
         "The two relief landings link Driftmarket's Ferry Wharf with Wreckwater Cove.", (
             (3, "The second notch opens the inner lane without dropping the harbor. The winch crew left a good spare line."),
             (None, "I'll have a boat at both landings. Take the crossing if you have to go back for supplies."),
         ), after=(COAST_REQUEST, "tidebreak.driftmarket.wharf", "tidebreak.tideglass-marsh.sluice",
                   "tidebreak.wreckwater-cove.winch"), gold=114, gear="ironreach.work-leather")
    threshold("Driftmarket Lifeboat Pier", "driftmarket.lifeboat-to-wreckwater", WHARF_GATE, WHARF_ARRIVAL,
              90, "Driftmarket", "Wreckwater Cove", WRECKWATER.package, "Driftmarket.FromWreckwaterLifeboat",
              "WreckwaterCove.FromDriftmarketLifeboat", unlocked_by=COAST_DONE,
              locked="Ask Coxswain Lio to open the lifeboat lane after checking the winch.")
    industry.prop("Driftmarket Relief Boat", chapter.BOAT, (-2515, -3125, -105), (410, 150, 129), 0)


def rescue_winch():
    threshold("Wreckwater Lifeboat Pier", "wreckwater-cove.lifeboat-to-driftmarket", WINCH_GATE, WINCH_ARRIVAL,
              90, "Wreckwater Cove", "Driftmarket", DRIFTMARKET.package, "WreckwaterCove.FromDriftmarketLifeboat",
              "Driftmarket.FromWreckwaterLifeboat", unlocked_by=COAST_DONE,
              locked="Coxswain Lio at Driftmarket is waiting for a report on the old winch.")
    industry.prop("Wreckwater Relief Boat", chapter.BOAT, (2050, -3090, -105), (410, 150, 129), 180)


def commission():
    maps = (
        (docks.DISTRICT, faymere_docks, ((docks.ROUTE[0][1], DOCK_REQUEST_AT), (DOCK_REQUEST_AT, DOCK_DONE_AT),
                                       (DOCK_DONE_AT, docks.ROUTE[3][1]))),
        (industry.MARKET, rivet_market, ((industry.MARKET_GATES[0].arrival, RAIL_REQUEST_AT),
                                         (RAIL_REQUEST_AT, RAIL_DONE_AT), (RAIL_DONE_AT, industry.MARKET_ACCOUNT))),
        (DRIFTMARKET.package, wharf, ((DRIFTMARKET.spine[2], COAST_REQUEST_AT), (COAST_REQUEST_AT, COAST_DONE_AT),
                                      (COAST_DONE_AT, WHARF_ARRIVAL), (WHARF_ARRIVAL, WHARF_GATE))),
        (WRECKWATER.package, rescue_winch, ((WRECKWATER.branches[-1].at, WINCH_ARRIVAL), (WINCH_ARRIVAL, WINCH_GATE))),
    )
    for package, build, routes in maps:
        world = world_for(package)
        yield from wait_for_navigation(world)
        build()
        yield from validate(world, routes)
    unreal.log("AB_REGIONAL_SIDEQUESTS_EXTENSION_OK")


if __name__ == "__main__":
    operation = commission()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_delta):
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
