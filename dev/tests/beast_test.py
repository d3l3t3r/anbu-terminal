import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""Squad Assembly: a game bug sometimes takes the spiritual beasts off after a Stage Failed. Set Lineup -> Confirm then shows the
Friendly Reminder 'You can still deploy spiritual beasts'. ONLY after a Stage Failed the bot puts them back: X -> Beasts (paw) ->
1 -> Save -> Confirm again (user, 2026-11-19). Elsewhere it touches nothing.  Expected: 'N/N checks passed'.
Usage: python3 beast_test.py [old bot.py]"""
import sys, os, time, importlib.util
sys.path.insert(0, WBT)
from PIL import Image
import fakegame as fg
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES", "BOT_WB_RETURN"): os.environ.pop(k, None)
    os.environ["BOT_BOSS_TIMES"] = ""; sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("bt" + str(abs(hash((path, time.time())))), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
P = lambda p: Image.open(p).convert("RGB").resize((1920, 1080))
F = {"lose": P("/tmp/st/fr_A_failed.png"), "lineup": P("/tmp/squad/lineup_beasts0.png"), "lineup_ok": P("/tmp/squad/lineup_beasts1.png"),
     "reminder": P("/tmp/squad/beast_reminder.png"), "beasts": P("/tmp/squad/beast_window.png"), "beasts1": P("/tmp/squad/beast_window1.png")}

class Game:
    """lose -(Challenge Again)-> lineup -(Confirm)-> reminder -(X)-> lineup -(paw)-> beasts -(1)-> beasts1 -(Save)-> lineup_ok
    -(Confirm)-> fight -> end.  broken=True: Save does not help (lineup again, the reminder comes back)."""
    def __init__(self, b, start, broken=False):
        self.b, self.s, self.broken, self.clock, self.taps, self.logs, self.saved, self.fi = b, start, broken, 1000.0, [], [], [], 0
    def shot(self):
        self.clock += 0.6
        if self.clock > 1400: raise KeyboardInterrupt
        if self.s == "fight":
            self.fi += 1
            if self.fi > 8: raise KeyboardInterrupt
            return fg.FRAMES["fight"][self.fi % 2]
        return F[self.s]
    def tap(self, p):
        B, s = self.b, self.s; self.taps.append((s, tuple(int(v) for v in p)))
        near = lambda q, r=40: abs(p[0] - q[0]) <= r and abs(p[1] - q[1]) <= r
        if s == "lose" and near(B.BLOOD_AGAIN): self.s = "lineup"
        elif s == "lineup" and near(B.BLOOD_BUTTON): self.s = "reminder"
        elif s == "lineup" and near((1647, 68)): self.s = "beasts"
        elif s == "reminder" and near((1251, 340)): self.s = "lineup"
        elif s in ("beasts", "beasts1") and near((231, 212)): self.s = "beasts1"
        elif s == "beasts1" and near((958, 929)): self.s = "lineup" if self.broken else "lineup_ok"
        elif s == "lineup_ok" and near(B.BLOOD_BUTTON): self.s = "fight"

def run(path, start, broken=False):
    b = load(path); g = Game(b, start, broken)
    real_time, real = time.time, time.sleep
    b.screenshot = g.shot; b.time.time = lambda: g.clock
    time.sleep = lambda s: setattr(g, "clock", g.clock + s)
    b.tap = lambda p, wait=1.5: (g.tap(p), setattr(g, "clock", g.clock + wait)); b._press = lambda x, y, h: g.tap((x, y))
    b.log = g.logs.append; b._squad_start = lambda dest: False
    b.LOG_FILE = os.path.join(WBT, "bot_log.txt"); b.Image.Image.save = lambda self, p, *a, **k: g.saved.append(p)
    try: b.run_squad("blood", {}, [], b.VictoryWatch())
    except KeyboardInterrupt: pass
    finally: time.sleep, time.time = real, real_time
    return g, b
NEW = os.path.join(WBT, "bot.py"); OLD = sys.argv[1] if len(sys.argv) > 1 else None
PAW, ONE, SAVE, X = (1647, 68), (231, 212), (958, 929), (1251, 340)
if OLD:
    g, b = run(OLD, "lose")
    check("the OLD bot stays on the beasts reminder (never opens Beasts) and never fights again", ("lineup", PAW) not in [(s, t) for s, t in g.taps]
          and g.fi == 0, str(g.taps[:6]))
g, b = run(NEW, "lose")
order = [t for s, t in g.taps if t in (X, PAW, ONE, SAVE)]
check("after Stage Failed: the reminder -> X, Beasts, 1, Save (in that order, once)", order == [X, PAW, ONE, SAVE], str(g.taps))
check("... then Confirm on Set Lineup and the fight starts", g.fi > 0 and any(s == "lineup_ok" and abs(t[0] - b.BLOOD_BUTTON[0]) <= 40 for s, t in g.taps), str(g.logs[-4:]))
check("... the log says it ('Spiritual beasts were taken off' / '1 -> Save'), one Stage Failed counted (the window's Save is not a fail)",
      any("Spiritual beasts were taken off" in l for l in g.logs) and "Spiritual Beast Deployment -> 1 -> Save" in g.logs
      and sum(l.startswith("Stage Failed") for l in g.logs) == 1, str(g.logs))
g, b = run(NEW, "lineup")
check("the same reminder WITHOUT a Stage Failed before it: Beasts is not touched (old behaviour)", not any(t in (X, PAW, ONE, SAVE) for s, t in g.taps)
      and any("touching nothing" in l for l in g.logs), str(g.taps[:6]))
g, b = run(NEW, "lose", broken=True)
check(f"the beasts do not stay on: at most {b.BEAST_FIX_TRIES} tries, then it touches nothing",
      sum(t == PAW for s, t in g.taps) == b.BEAST_FIX_TRIES and sum(t == SAVE for s, t in g.taps) == b.BEAST_FIX_TRIES
      and any("touching nothing" in l for l in g.logs), str([t for s, t in g.taps][:14]))
check("the Spiritual Beast Deployment window is recognised (both tabs) and is never taken for Stage Failed",
      all(b._squad_state([F[k]], None)[0] == "beasts" for k in ("beasts", "beasts1")) and b._squad_state([F["reminder"]], None)[0] == "reminder")
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
