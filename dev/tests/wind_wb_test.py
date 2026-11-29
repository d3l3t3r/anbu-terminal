import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""World Boss from Call of the Wind, the way the user does it (video 2026-11-19): fight -> Pause -> Exit -> 'Your next challenge will
start from floor N. Continue to exit?' -> Confirm -> Victory 'Tap anywhere blank' -> Call of the Wind -> Back -> Realm Adventure map
-> Leaf Village Defense (no village trip). Afterwards: Back -> map -> Call of the Wind. The pause menu is found also with a bright
skill flash behind it.  Expected: 'N/N checks passed'.  Usage: python3 wind_wb_test.py [old bot.py]"""
import os, sys, time, importlib.util
sys.path.insert(0, WBT)
from PIL import Image
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES"): os.environ.pop(k, None)
    os.environ["BOT_WB_RETURN"] = "callwind"; sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("ww" + str(time.time()).replace(".", ""), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
D = "/tmp/windwb/"
P = lambda n: Image.open(D + n + ".png").convert("RGB")
S = {"fight": P("wb_fight"), "pause": P("wb_pause_bright"), "reminder": P("wb_reminder"), "victory": P("wb_victory"), "main": P("wb_main"),
     "realm": P("wb_realm"), "lobby": Image.open("/tmp/wb/k_lobby.png").convert("RGB").resize((1920, 1080)),
     "village": Image.open("/tmp/nav/dense/fire_trial/f_015.png").convert("RGB").resize((1920, 1080)),
     "lowpower": Image.open("/tmp/wind/low_power_fight.png").convert("RGB").resize((1920, 1080))}
LVD, COTW = (700, 790), (310, 790)                    # where the (mocked) OCR reads the two labels on the map
class Game:
    def __init__(self, b):
        self.b, self.s, self.taps, self.logs, self.fought = b, "fight", [], [], 0
    def shot(self, *a, **k): return S[self.s]
    def tap(self, p, *a, **k):
        B, s = self.b, self.s; self.taps.append((s, tuple(int(v) for v in p)))
        near = lambda q, r=45: abs(p[0] - q[0]) <= r and abs(p[1] - q[1]) <= r
        nxt = {("lowpower", B.LOW_POWER_TAP): "fight", ("fight", B.PAUSE): "pause", ("pause", B.EXIT): "reminder", ("reminder", B.LT_REMINDER_CONFIRM): "victory",
               ("reminder", B.WB_POPUP_CANCEL): "pause", ("main", B.BACK): "realm", ("lobby", B.BACK): "realm", ("realm", B.BACK): "village"}
        for (st, q), to in nxt.items():
            if s == st and near(q): self.s = to; return
        if s == "victory": self.s = "main"                                  # tap anywhere blank
        elif s == "realm" and near((LVD[0], LVD[1] - 110)): self.s = "lobby"
        elif s == "realm" and near((COTW[0], COTW[1] - 110)): self.s = "main"
def trip(path, start="fight"):
    b = load(path); g = Game(b); g.s = start
    b._screenshot_once = g.shot; b.tap = g.tap; b.log = g.logs.append; b.close_offer_popup = lambda: None
    b.ocr_lines = lambda img: ([{"text": "Leaf Village Defense", "x": LVD[0] - 100, "y": LVD[1] - 15, "w": 200, "h": 30},
                                {"text": "Call of the Wind", "x": COTW[0] - 100, "y": COTW[1] - 15, "w": 200, "h": 30}] if g.s == "realm" else [])
    def fight(deadline):
        g.fought += 1; return "defeated" if g.s == "lobby" else "not_started"
    b.world_boss_fight = fight
    b.LOG_FILE = os.path.join(WBT, "bot_log.txt"); b.Image.Image.save = lambda self, p, *a, **k: None
    real = time.sleep; time.sleep = lambda s: None
    try: b.world_boss_routine({}, 600, [])
    finally: time.sleep = real
    return g, b
NEW = os.path.join(WBT, "bot.py"); OLD = sys.argv[1] if len(sys.argv) > 1 else None
if OLD:
    o = load(OLD)
    check("the OLD bot does not see the pause menu behind a bright skill flash", not o._is_pause_menu(S["pause"]))
g, b = trip(NEW)
seq = [s for s, _t in g.taps]
check("the pause menu with a bright flash behind it is recognised", b._is_pause_menu(S["pause"]))
check("Pause -> Exit -> Confirm (never Cancel) -> tap out of Victory", ("fight", b.PAUSE) in g.taps and ("pause", b.EXIT) in g.taps
      and ("reminder", b.LT_REMINDER_CONFIRM) in g.taps and ("reminder", b.WB_POPUP_CANCEL) not in g.taps and "victory" in seq, str(g.taps))
check("Call of the Wind -> Back -> the map -> Leaf Village Defense, the village is never visited", g.fought == 1 and "village" not in seq
      and "Realm Adventure map -> Leaf Village Defense" in g.logs, str(g.logs))
check("after the boss: Back -> the map -> Call of the Wind (its first screen is recognised)", g.s == "main" and "Back on its first screen" in g.logs
      and any("from the Realm Adventure map" in l for l in g.logs), str(g.logs[-4:]))
check("no screen was left unrecognised (no Back on the fight / pause / reminder / Victory)",
      not any(t == b.BACK for s, t in g.taps if s in ("fight", "pause", "reminder", "victory")), str(g.taps))
g, b = trip(NEW, "lowpower")
check("Low Power Mode when the boss is due: woken up first (its tap), then the same trip", g.taps[0] == ("lowpower", b.LOW_POWER_TAP)
      and g.fought == 1 and g.s == "main" and not any(s == "lowpower" and t != b.LOW_POWER_TAP for s, t in g.taps), str(g.taps[:3]))

def frames(path, seq, **kw):
    """go_to_village over a fixed list of looks (one picture per look; the last one repeats); returns the taps (look, xy)."""
    b = load(path); n = {"i": 0}; taps = []
    def shot(*a, **k):
        i = min(n["i"], len(seq) - 1); n["i"] += 1
        if n["i"] > 60: raise KeyboardInterrupt
        return seq[i]
    b._screenshot_once = shot; b.tap = lambda p, *a, **k: taps.append((n["i"] - 1, tuple(int(v) for v in p))); b.log = lambda m: None
    b.LOG_FILE = os.path.join(WBT, "bot_log.txt"); b.Image.Image.save = lambda self, p, *a, **k: None
    real = time.sleep; time.sleep = lambda s: None
    try: b.go_to_village(**kw)
    except KeyboardInterrupt: pass
    finally: time.sleep = real
    return taps, b
taps, b = frames(NEW, [S["fight"], S["pause"], S["fight"], S["fight"], S["village"]])
check("a pause-menu frame seen only ONCE (an animation in between) is not tapped: no Exit", not any(t == b.EXIT for i, t in taps), str(taps))
taps, b = frames(NEW, [S["reminder"], S["fight"], S["village"]])
check("a Friendly Reminder seen only once is not tapped (no Cancel / Confirm)", not any(t in (b.WB_POPUP_CANCEL, b.LT_REMINDER_CONFIRM) for i, t in taps), str(taps))
taps, b = frames(NEW, [S["victory"], S["fight"], S["fight"], S["village"]])
check("a result frame seen only once is not tapped", not any(t == b.WB_BLANK for i, t in taps), str(taps))
moving = [Image.open("/tmp/wb/k_wb_vs.png").convert("RGB").resize((1920, 1080)), S["lobby"]] * 6 + [S["village"]]
taps, b = frames(NEW, moving)
check("an unknown screen that keeps changing (a loading / VS animation): no Back while it moves", not any(t == b.BACK for i, t in taps), str(taps))
taps, b = frames(NEW, [S["lobby"]] * 3 + [S["village"]])
check("... an unknown screen that stands still: Back after the second look", [t for i, t in taps] == [b.BACK] and taps[0][0] == 1, str(taps))
taps, b = frames(NEW, [S["pause"], S["pause"], S["reminder"], S["reminder"], S["victory"], S["victory"], S["main"], S["main"], S["realm"]], realm_ok=True)
check("the user's way, each screen seen twice: Exit, Confirm, tap out, Back - one tap each", [t for i, t in taps] == [b.EXIT, b.LT_REMINDER_CONFIRM, b.WB_BLANK, b.BACK], str(taps))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
