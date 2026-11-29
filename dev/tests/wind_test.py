import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""Call of the Wind (mode 'callwind') and the World Boss going back to Lost Tower / Call of the Wind through Realm Adventure.
Expected: 'N/N checks passed'."""
import sys, os, glob, time, datetime, importlib.util
sys.path.insert(0, WBT)
from PIL import Image
import fakegame as fg
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(env=None, argv=None):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES", "BOT_WB_RETURN"): os.environ.pop(k, None)
    for k, v in ({"BOT_BOSS_TIMES": ""} | (env or {})).items(): os.environ[k] = v
    sys.argv = argv or ["bot.py"]
    spec = importlib.util.spec_from_file_location("w" + str(time.time()), os.path.join(WBT, "bot.py"))
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
P = lambda n: Image.open(f"/tmp/wind/{n}.png").convert("RGB")
b = load()
W = {n: P(n) for n in ("main_ticked", "main_ticked_b", "main_after", "main_unticked", "prebattle", "failed", "victory", "lost_tower", "realm_mid")}
check("Call of the Wind main screen recognised (4 captures)", all(b._wind_main_visible(W[n]) for n in ("main_ticked", "main_ticked_b", "main_after", "main_unticked")))
check("Auto-select bonuses: ticked on 3 captures, not ticked on the unticked one", all(b._wind_auto_ticked(W[n]) for n in ("main_ticked", "main_ticked_b", "main_after"))
      and not b._wind_auto_ticked(W["main_unticked"]))
st = {n: b._wind_state([W[n]], None)[0] for n in W}
check("Pre-Battle / Stage Failed / Victory screens of Call of the Wind recognised",
      st["prebattle"] == "prebattle" and st["failed"] == "lose" and st["victory"] == "victory", str(st))
check("the Call of the Wind main screen is NOT taken for a Cultivation floor list (and the floor lists still are)",
      not any(b._cult_main_visible(W[n]) for n in ("main_ticked", "main_unticked")) and b._cult_main_visible(Image.open("/tmp/wb/k_cult_floors.png").convert("RGB")))
fp = []
for f in glob.glob("/tmp/**/*.png", recursive=True):
    if f.startswith("/tmp/wbt") or "/wind/main" in f or f.endswith("/windwb/wb_main.png"): continue     # real main screens
    try: x = Image.open(f).convert("RGB")
    except Exception: continue
    if x.width < x.height: x = x.rotate(90, expand=True)
    if b._wind_main_visible(x.resize((1920, 1080))): fp.append(f)
check("no other screen is taken for the Call of the Wind main screen", not fp, str(fp[:3]))

class Script:
    """main_unticked -> (tick) main_ticked -> Challenge -> prebattle -> Challenge -> fight -> victory -> blank -> main -> ... -> failed -> again."""
    def __init__(s, b, plan, tick_works=True):
        s.b, s.plan, s.i, s.clock, s.taps, s.logs, s.left, s.fi, s.tick_works = b, plan, 0, 1000.0, [], [], None, 0, tick_works
    def scr(s): return s.plan[s.i][0] if s.i < len(s.plan) else "end"
    def shot(s):
        s.clock += 0.6; n = s.scr()
        if n == "end" or s.clock > 2500: raise KeyboardInterrupt
        k = s.plan[s.i][1]
        if k is not None:
            s.left = k if s.left is None else s.left; s.left -= 1
            if s.left < 0: s.left = None; s.i += 1; return s.shot()
        if n == "fight": s.fi += 1; return fg.FRAMES["fight"][s.fi % 2]
        return W[n]
    def tap(s, p):
        B, n = s.b, s.scr(); s.taps.append((n, tuple(int(v) for v in p)))
        near = lambda q, r=40: abs(p[0] - q[0]) <= r and abs(p[1] - q[1]) <= r
        if (n == "main_unticked" and near(B.WIND_AUTO_TICK) and s.tick_works) or (n == "main_ticked" and near(B.WIND_CHALLENGE)) \
           or (n == "prebattle" and near(B.PREBATTLE_CHALLENGE)) or (n == "victory" and near(B.WIND_BLANK)) or (n == "failed" and near(B.WIND_AGAIN)):
            s.i += 1; s.left = None
def run(b, plan, tick_works=True, ocr=None):
    g = Script(b, plan, tick_works); real_time, real_sleep = time.time, time.sleep
    b.screenshot = g.shot; b.time.time = lambda: g.clock; time.sleep = lambda x: setattr(g, "clock", g.clock + x)
    b.tap = lambda p, wait=1.5: (g.tap(p), setattr(g, "clock", g.clock + wait)); b._press = lambda x, y, h: g.tap((x, y)); b.log = lambda m: g.logs.append(m)
    if ocr is not None: b.ocr_lines = ocr
    err = None
    try: b.run_wind({}, [], b.VictoryWatch())
    except KeyboardInterrupt: pass
    except SystemExit as e: err = str(e)
    finally: time.sleep, time.time = real_sleep, real_time
    return g, err
b = load()
plan = [("main_unticked", None), ("main_ticked", None), ("prebattle", None), ("fight", 6), ("victory", None), ("main_ticked", None), ("prebattle", None),
        ("fight", 6), ("failed", None), ("main_ticked", None), ("prebattle", None), ("fight", 3), ("victory", None), ("main_ticked", 3)]
g, err = run(b, plan)
seq = [t for t in g.taps]
first_ch = next(i for i, t in enumerate(seq) if t[0] == "main_ticked")
check("Auto-select bonuses OFF: ticked BEFORE the first Challenge", seq[0] == ("main_unticked", b.WIND_AUTO_TICK) and first_ch > 0
      and any("Auto-select bonuses is OFF" in l for l in g.logs), str(seq[:3]))
ch_main = sum(1 for t in seq if t[0] == "main_ticked"); ch_pre = sum(1 for t in seq if t[0] == "prebattle")
check("Challenge is pressed twice per round (main screen + Pre-Battle): 3 rounds, then the 4th starts", ch_main == 4 and ch_pre == 3, f"main {ch_main}, pre-battle {ch_pre}")
check("Victory -> 'Tap anywhere blank to exit'", seq.count(("victory", b.WIND_BLANK)) >= 2 and "Run #3 over: Victory" in g.logs, str([l for l in g.logs if "over" in l]))
check("Stage Failed -> Challenge Again, then the main screen and Challenge twice again", ("failed", b.WIND_AGAIN) in seq and "Run #2 over: Stage Failed, Challenge Again" in g.logs)
check("the log counts runs, not fights: 'Run #n - ninjas ascend!', no 'Fight #n' lines, no W/L for the window",
      [l for l in g.logs if l.startswith("Run #") and "ascend" in l] == [f"Run #{i} - ninjas ascend!" for i in (1, 2, 3, 4)]
      and not any(l.startswith("Fight #") or "Victory (#" in l or "Stage Failed (#" in l for l in g.logs), str([l for l in g.logs if l.startswith(("Run", "Fight"))]))
check("... without OCR it says once that the floor cannot be read", sum("could not be read" in l for l in g.logs) == 1)
def ocr(img):                                           # what the game shows: the next start floor on the main screen, the cleared floors on Victory
    if b._wind_main_visible(img): return [{"text": "Best Record: 5494 floors", "x": 0, "y": 0, "w": 1, "h": 1}, {"text": "Your next challenge will start from floor 5489.", "x": 0, "y": 0, "w": 1, "h": 1}]
    if b._victory_visible(img): return [{"text": "You cleared 6 floors during this challenge.", "x": 0, "y": 0, "w": 1, "h": 1}]
    return []
b = load()
g, err = run(b, [("main_ticked", None), ("prebattle", None), ("fight", 5), ("victory", None), ("main_ticked", 3)], ocr=ocr)
check("with OCR: 'Run #1 from floor 5489' and 'Victory, 6 floors cleared (floor 5489 -> 5495)'", "Run #1 from floor 5489 - ninjas ascend!" in g.logs
      and "Run #1 over: Victory, 6 floors cleared (floor 5489 -> 5495)" in g.logs, str([l for l in g.logs if l.startswith("Run")]))
check("nothing else was tapped", all(t[1] in (b.WIND_AUTO_TICK, b.WIND_CHALLENGE, b.PREBATTLE_CHALLENGE, b.WIND_BLANK, b.WIND_AGAIN)
      or abs(t[1][0] - b.WIND_CHALLENGE[0]) <= 8 or abs(t[1][0] - b.PREBATTLE_CHALLENGE[0]) <= 8 for t in seq), str(set(t[1] for t in seq)))
b = load()
g, err = run(b, [("main_unticked", None), ("main_ticked", None)], tick_works=False)
check("the tick does not take: the bot stops with a message, it never presses Challenge without it", err and "Auto-select bonuses" in err
      and not any(t[0] == "main_ticked" for t in g.taps) and sum(1 for t in g.taps if t[0] == "main_unticked") == 2, str(err)[:80])

# World Boss: back to Lost Tower / Call of the Wind through Realm Adventure
def trip(dest, ocr=None):
    b = fg.load_bot({"BOT_WB_RETURN": dest}); g = fg.Game(b, screen="fight"); logs, r = fg.install(b, g)
    if ocr is not None: b.ocr_lines = ocr
    try: b.world_boss_routine({}, 900, [])
    finally: time.sleep = r
    return g, logs
res = {d: trip(d)[0].dest for d in ("lost", "callwind")}
check("World Boss -> Lost Tower / Call of the Wind without OCR (the usual pages of Realm Adventure)", res == {"lost": "lost", "callwind": "callwind"}, str(res))
def ocr_mid(img):                                   # the map opened scrolled: Call of the Wind on screen, read at its real place
    return [{"text": "Call of the Wind", "x": 820, "y": 892, "w": 210, "h": 36}, {"text": "Leaf Village Defense", "x": 1170, "y": 835, "w": 290, "h": 36}]
b = load(); taps = []; b.screenshot = lambda: W["realm_mid"]; b.ocr_lines = ocr_mid
check("Realm Adventure scrolled: the label read on screen gives the tap (the building above it)", b._realm_label_tap("Call of the Wind") == (925, 800), str(b._realm_label_tap("Call of the Wind")))
check("... a place that is not on screen gives no tap (fixed spot / next page instead)", b._realm_label_tap("Lost Tower") is None)
slot = (datetime.datetime.now() + datetime.timedelta(minutes=1)).strftime("%H:%M"); ok = {}
for mode, dest, start in (("callwind", "callwind", "wind_main"), ("lost", "lost", "lost_main")):
    b = fg.load_bot({"BOT_BOSS_TIMES": slot, "BOT_WB_RETURN": dest}, ["bot.py", mode]); g = fg.Game(b, screen=start); logs, r = fg.install(b, g)
    b.find_adb = lambda: "adb"
    class RR: stdout = "connected to 127.0.0.1:16384"; stderr = ""; returncode = 0
    b.subprocess.run = lambda *a, **k: RR(); b.adb = lambda *a: RR(); after = {"n": 0}; orig = g.shot
    def shot(logs=logs, after=after, orig=orig, g=g):
        if any("Back on its first screen" in l for l in logs): after["n"] += 1
        if after["n"] > 4 or g.clock > 4000: raise KeyboardInterrupt
        return orig()
    b.screenshot = shot
    try: b.main()
    except KeyboardInterrupt: pass
    finally: time.sleep = r
    ok[mode] = (any("World Boss over" in l for l in logs) and g.dest == dest and after["n"] > 0, g.dest, [l for l in logs if "World Boss" in l or "Return" in l][-3:])
check("World Boss from Call of the Wind and from Lost Tower: boss fought, back on the mode's screen, the loop goes on",
      all(v[0] for v in ok.values()), str(ok)[:300])
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
