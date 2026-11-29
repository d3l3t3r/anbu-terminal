import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""One loop for Blood Clash / The Infinite Trial / Weekly Assault (run_squad): the same Victory arrow, Challenge Again, offer pop-up,
one tap after 20 s on an unknown screen, "Limit reached" stops, hero taps that pause when the fight is not seen, no naruto_config.
Expected: 'N/N checks passed'.  Usage: python3 squad_loop_test.py [old bot.py: Weekly without the 'infinity' config is reproduced]"""
import sys, os, time, threading, importlib.util
sys.path.insert(0, WBT)
from PIL import Image
import fakegame as fg
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path, env=None):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES", "BOT_WB_RETURN"): os.environ.pop(k, None)
    for k, v in ({"BOT_BOSS_TIMES": ""} | (env or {})).items(): os.environ[k] = v     # "" = World Boss OFF (as the window sends it)
    sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("sl" + str(abs(hash((path, time.time())))), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
NEW = os.path.join(WBT, "bot.py"); OLD = sys.argv[1] if len(sys.argv) > 1 else None
P = lambda p: Image.open(p).convert("RGB").resize((1920, 1080))
F = {"weekly_first": P("/tmp/nav/dense/weekly_assault/f_025.png"), "blood_first": P("/tmp/squad/blood_first.png"),
     "limit": P("/tmp/squad/weekly_limit.png"), "lose": P("/tmp/st/fr_A_failed.png"), "unknown": P("/tmp/nav/dense/weekly_assault/f_001.png"),
     "victory": fg.FRAMES["victory_final"][0], "squad3": P("/tmp/squad/squad3_locked.png"), "offer": Image.new("RGB", (1920, 1080), (9, 9, 9))}
F["offer"].info["offer"] = True

class Script:
    """The screen follows a list of (screen, looks); taps on the right button move to the next step."""
    def __init__(self, b, steps, first="weekly_first"):
        self.b, self.steps, self.i, self.left = b, steps, 0, None
        self.clock, self.taps, self.logs, self.saved, self.first = 1000.0, [], [], [], first
        self.fight_i = 0
    def screen(self):
        return self.steps[self.i][0] if self.i < len(self.steps) else "end"
    def shot(self):
        self.clock += 0.6
        s = self.screen()
        if s == "end" or self.clock > 2500: raise KeyboardInterrupt      # the end of the script (or a stuck bot: the check fails)
        n = self.steps[self.i][1]
        if n is not None:                                   # a screen shown for n looks, then the next step by itself
            self.left = n if self.left is None else self.left
            self.left -= 1
            if self.left < 0: self.left = None; self.i += 1; return self.shot()
        if s == "fight":
            self.fight_i += 1; return fg.FRAMES["fight"][self.fight_i % 2]
        return F[s]
    def tap(self, p):
        self.taps.append((self.screen(), tuple(int(v) for v in p)))
        B, s = self.b, self.screen()
        near = lambda q, r=40: abs(p[0] - q[0]) <= r and abs(p[1] - q[1]) <= r
        if (s.endswith("_first") and near(B.BLOOD_BUTTON)) or (s == "victory" and near(B.BLOOD_NEXT)) or (s == "lose" and near(B.BLOOD_AGAIN)) \
           or (s == "offer" and near(B.OFFER_X)):
            self.i += 1; self.left = None

def run(b, mode, steps, until=None):
    g = Script(b, steps)
    real_time = time.time
    b.screenshot = g.shot; b.time.time = lambda: g.clock
    real = time.sleep; time.sleep = lambda s: setattr(g, "clock", g.clock + s)
    b.tap = lambda p, wait=1.5: (g.tap(p), setattr(g, "clock", g.clock + wait)); b._press = lambda x, y, h: g.tap((x, y))
    b.log = lambda m: g.logs.append(m)
    orig_offer = b._offer_x_visible; b._offer_x_visible = lambda im: bool(im.info.get("offer")) or orig_offer(im)
    b.LOG_FILE = os.path.join(WBT, "bot_log.txt"); b.Image.Image.save = lambda self, p, *a, **k: g.saved.append(p)
    done = False
    try:
        b.run_squad(mode, {}, [], b.VictoryWatch()); done = True
    except KeyboardInterrupt: pass
    finally: time.sleep = real; time.time = real_time
    return g, done

if OLD:
    o = load(OLD); o.sys.argv = ["bot.py", "weekly"]; o.load_configs = lambda: {}; o.find_adb = lambda: "adb"
    class RR: stdout = "connected to 127.0.0.1:16384 Physical size: 1920x1080"; stderr = ""; returncode = 0
    o.subprocess.run = lambda *a, **k: RR(); o.adb = lambda *a: RR(); o.log = lambda m: None
    try: o.main(); msg = ""
    except SystemExit as e: msg = str(e)
    except Exception as e: msg = type(e).__name__ + str(e)
    check("the OLD Weekly Assault cannot start without the 'infinity' config of naruto_config.txt", "infinity" in msg or "connect" in msg.lower(), msg[:90])

b = load(NEW)
cyc = [("weekly_first", None), ("fight", 6), ("victory", None), ("weekly_first", None), ("fight", 6), ("lose", None), ("fight", 6),
       ("offer", None), ("weekly_first", None), ("fight", 4), ("victory", None), ("limit", 6)]
g, done = run(b, "weekly", cyc)
check("Weekly Assault runs with no naruto_config (empty configs)", any(l.startswith("Weekly Assault started") for l in g.logs))
check("Weekly: Victory -> the Blood Clash arrow (counted)", ("victory", b.BLOOD_NEXT) in g.taps and "Victory (#2) -> arrow" in g.logs, str([l for l in g.logs if "Vict" in l]))
check("Weekly: Stage Failed -> Challenge Again (counted, the old empty-spot tap is gone)", ("lose", b.BLOOD_AGAIN) in g.taps and "Stage Failed (#1) -> Challenge Again" in g.logs
      and not any(t[1] == (250, 650) for t in g.taps))
check("Weekly: the special-offer pop-up is closed", ("offer", b.OFFER_X) in g.taps)
check("Weekly: one 'Fight #n' per fight", sum(l.startswith("Fight #") for l in g.logs) == 4, str([l for l in g.logs if l.startswith("Fight")]))
check("'Limit reached' (two looks): it says so and stops, Team Hall is not pressed", done and any("limit reached for this event" in l for l in g.logs)
      and not any(t[0] == "limit" for t in g.taps), str(g.logs[-2:]))

b = load(NEW)
g, done = run(b, "blood", [("blood_first", None), ("fight", 5), ("offer", None), ("blood_first", None), ("fight", 5), ("lose", None), ("unknown", 120)])
check("Blood Clash: the special-offer pop-up is closed now too", ("offer", b.OFFER_X) in g.taps)
check("Blood Clash: Stage Failed -> Challenge Again, as before", ("lose", b.BLOOD_AGAIN) in g.taps)
unk = [t for t in g.taps if t[0] == "unknown"]
check("unknown screen: ONE tap on the empty spot after 20 s, then nothing (72 s on it)", unk == [("unknown", b.SQUAD_UNKNOWN_TAP)]
      and g.saved and g.saved[-1].endswith("bot_unknown.png"), str(unk))

b = load(NEW)
g, done = run(b, "infinite", [("blood_first", None), ("fight", 4), ("victory", None), ("blood_first", 1)])
check("The Infinite Trial runs the same loop with its own name in the log", g.logs[0].startswith("The Infinite Trial started") and "Victory (#1) -> arrow" in g.logs)

b = load(NEW, {"BOT_BOSS_TIMES": "03:00"})
g, done = run(b, "weekly", [("limit", 30)])
check("'Limit reached' with World Boss ON: it waits for the boss instead of stopping, touching nothing", not done and not g.taps
      and any("waiting here for the boss" in l for l in g.logs), str(g.logs[-2:]))

b = load(NEW)
g, done = run(b, "blood", [("squad3", 20)])
check("Squad Assembly on screen: the card is opened, at most 3 tries, then it touches nothing",
      sum(1 for t in g.taps if t[0] == "squad3") == 3 and any("did not open after 3 tries" in l for l in g.logs), str(g.taps))

b = load(NEW); taps = []
b._press = lambda x, y, h: taps.append(time.monotonic())
t = b.HeroTapper(b.BLOOD_HEROES, 1.0, watched=True); t.start()
for _ in range(5): t.feed(); time.sleep(0.2)
n_fed = len(taps); time.sleep(b.HERO_FEED_MAX + 0.3); n_mid = len(taps); time.sleep(1.0); n_end = len(taps); t.stop()
check("Spam Ninja Ultimate: hero taps run while the fight is seen", n_fed >= 4, f"{n_fed} taps in 1 s")
check("... and pause when the fight has not been seen for 1.5 s (a slow screenshot: no blind taps)", n_end == n_mid and t.paused > 0, f"{n_mid} -> {n_end}")
t = b.HeroTapper(b.BLOOD_HEROES, 1.0); taps.clear(); t.start(); time.sleep(2.2); t.stop()
check("... other modes (not watched) tap as before", len(taps) >= 8, f"{len(taps)} taps")
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
