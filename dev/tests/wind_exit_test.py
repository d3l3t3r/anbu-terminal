import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""go_to_village (World Boss leaving a mode): Call of the Wind asks 'leave?' (a Friendly Reminder) after Pause -> Exit. Cancel brought
the pause menu back 8 times and the World Boss was missed (user, 2026-11-17 21:59). After Exit the reminder gets Confirm; a reminder
that was not caused by Exit (the auction) still gets Cancel.  Expected: 'N/N checks passed'.  Usage: python3 wind_exit_test.py [old bot.py]"""
import os, sys, importlib.util, time
from PIL import Image
sys.path.insert(0, WBT)
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path):
    os.environ.pop("BOT_HERO_TAPS", None); sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("we" + str(time.time()).replace(".", ""), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
    return b
def trip(path, start, reminder="plain"):
    """A tiny game: fight -> (Pause) pause menu -> (Exit) reminder -> Confirm: village / Cancel: pause menu again.
    start='auction': an auction reminder on the fight, Cancel closes it -> village."""
    b = load(path)
    st = {"s": start}; taps = []; logs = []
    pic = Image.new("RGB", (40, 20))
    b.screenshot = lambda *a, **k: pic
    b._cands = lambda img: [img]
    b.log = logs.append
    b.LOG_FILE = os.path.join(WBT, "bot_log.txt"); b.Image.Image.save = lambda self, p, *a, **k: None
    time.sleep = lambda s: None
    for name in ("_offer_x_visible", "_statistics_visible", "_application_list_visible", "_victory_visible", "_challenge_again_visible"):
        setattr(b, name, lambda img: False)
    b._village_visible = lambda img: st["s"] == "village"
    b._battle_ui_visible = lambda img: st["s"] == "fight"
    b._is_pause_menu = lambda img: st["s"] == "pause"
    b._reminder_visible = lambda img: st["s"] in ("leave", "auction") and reminder == "plain"
    b._auction_popup_visible = lambda img: st["s"] in ("leave", "auction")
    def tap(pos, *a, **k):
        taps.append(pos); s = st["s"]
        if s == "fight" and pos == b.PAUSE: st["s"] = "pause"
        elif s == "pause" and pos == b.EXIT: st["s"] = "leave"
        elif s == "leave": st["s"] = "village" if pos == b.LT_REMINDER_CONFIRM else "pause"
        elif s == "auction": st["s"] = "village" if pos == b.WB_POPUP_CANCEL else "auction"
    b.tap = tap
    return b.go_to_village(), taps, logs, b
NEW = os.path.join(WBT, "bot.py"); OLD = sys.argv[1] if len(sys.argv) > 1 else None
if OLD:
    ok, taps, logs, b = trip(OLD, "fight")
    check("the OLD bot never reaches the village (Cancel -> pause menu -> Exit ...)", not ok, str(logs[-3:]))
for kind in ("plain", "auction-coloured"):
    ok, taps, logs, b = trip(NEW, "fight", "plain" if kind == "plain" else "other")
    check(f"Call of the Wind: Pause -> Exit -> 'leave?' reminder ({kind}) -> Confirm -> village", ok and taps.count(b.LT_REMINDER_CONFIRM) == 1
          and b.WB_POPUP_CANCEL not in taps and "Friendly Reminder after Exit -> Confirm" in logs, str(logs))
ok, taps, logs, b = trip(NEW, "pause")
check("started on the pause menu itself: Exit then Confirm", ok and taps == [b.EXIT, b.LT_REMINDER_CONFIRM], str(taps))
ok, taps, logs, b = trip(NEW, "auction")
check("a reminder NOT caused by Exit (the auction): still Cancel, never Confirm / Go", ok and taps == [b.WB_POPUP_CANCEL], str(taps))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
