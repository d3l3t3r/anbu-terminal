import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""Squad Assembly with 2 or 3 cards (the game added The Infinite Trial in the middle, 2026-11). The World Boss trip used to tap the
old 2-card spots, which fall between the cards on the new screen.  Expected: 'N/N checks passed'.
Usage: python3 squad_test.py [path of the old bot.py: the miss is reproduced on it]"""
import sys, os, glob, time, importlib.util
sys.path.insert(0, WBT)
from PIL import Image
import fakegame as fg
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path, env=None, argv=None):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES", "BOT_WB_RETURN"): os.environ.pop(k, None)
    for k, v in (env or {}).items(): os.environ[k] = v
    sys.argv = argv or ["bot.py"]
    spec = importlib.util.spec_from_file_location("sq" + str(abs(hash((path, time.time())))), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
NEW = os.path.join(WBT, "bot.py"); OLD = sys.argv[1] if len(sys.argv) > 1 else None

def trip(path, dest, squad_screen, opens=True):
    """The whole World Boss trip from a fight; returns the fake game (its dest = the place really opened) and the log."""
    b = load(path, {"BOT_WB_RETURN": dest}); g = fg.Game(b, screen="fight"); g.squad_screen = squad_screen; g.infinite_opens = opens
    logs, r = fg.install(b, g)
    try: b.world_boss_routine({}, 900, [])
    finally: time.sleep = r
    return g, logs

if OLD:
    g, _l = trip(OLD, "blood", "squad3")
    check("the OLD bot does not open Blood Clash on the 3-card Squad Assembly (the user's stuck World Boss return)", g.dest is None, str(g.dest))

b = load(NEW)
im = lambda p: Image.open(p).convert("RGB").resize((1920, 1080))
s3, s2a, s2b = im("/tmp/squad/squad3_locked.png"), im("/tmp/squad/squad2_old.png"), im("/tmp/nav/dense/bc/f_017.png")
check("3-card Squad Assembly recognised, The Infinite Trial locked", b._squad_layout(s3) == 3 and not b._infinite_open(s3))
check("2-card Squad Assembly recognised on two captures", b._squad_layout(s2a) == 2 and b._squad_layout(s2b) == 2)
check("3-card Squad Assembly with an open The Infinite Trial (painted frame)", b._squad_layout(fg.FRAMES["squad3_open"][0]) == 3
      and b._infinite_open(fg.FRAMES["squad3_open"][0]))
files = [f for f in glob.glob("/tmp/**/*.png", recursive=True) if "/squad/" not in f and "/bc/f_017" not in f and "/bc/f_01" not in f
         and not f.startswith("/tmp/wbt")]
fp = []
for f in files:
    try: x = Image.open(f).convert("RGB")
    except Exception: continue
    if x.width < x.height: x = x.rotate(90, expand=True)
    if b._squad_layout(x.resize((1920, 1080))): fp.append(f)
check(f"no other screen is taken for Squad Assembly ({len(files)} frames)", not fp and len(files) > 100, str(fp[:3]))

res = {d: trip(NEW, d, "squad")[0].dest for d in ("blood", "weekly", "infinite")}
check("2 cards (game without The Infinite Trial): World Boss returns to Blood Clash / Weekly Assault; The Infinite Trial -> Blood Clash",
      res == {"blood": "blood", "weekly": "weekly", "infinite": "blood"}, str(res))
out = {d: trip(NEW, d, "squad3") for d in ("blood", "weekly", "infinite")}
res = {d: g.dest for d, (g, _l) in out.items()}
check("3 cards, The Infinite Trial locked: Blood Clash / Weekly Assault open; The Infinite Trial -> Blood Clash",
      res == {"blood": "blood", "weekly": "weekly", "infinite": "blood"}, str(res))
check("... the locked card is never tapped", all(g.infinite_taps == 0 for g, _l in out.values()))
check("... and the log says why", any("still locked on this account" in l for l in out["infinite"][1]), str(out["infinite"][1][-4:]))
g, logs = trip(NEW, "infinite", "squad3_open")
check("3 cards, The Infinite Trial open: the World Boss returns to it", g.dest == "infinite" and any("Back on its first screen" in l for l in logs),
      str(logs[-3:]))
g, logs = trip(NEW, "infinite", "squad3_open", opens=False)
check("The Infinite Trial looks open but does not open: Blood Clash instead, tapped only once", g.dest == "blood" and g.infinite_taps == 1, str(logs[-4:]))

for start, dest, want in (("squad3", "weekly", "weekly_first"), ("squad", "blood", "blood_first"), ("squad3", "infinite", "blood_first")):
    b = load(NEW); g = fg.Game(b, screen=start); logs, r = fg.install(b, g)
    try: b._squad_start(dest)
    finally: time.sleep = r
    check(f"a mode started on Squad Assembly ({start}, {dest}) opens its card first", g.screen == want, f"{g.screen} | {logs[-2:]}")
b = load(NEW); g = fg.Game(b, screen="blood_first"); logs, r = fg.install(b, g)
try: b._squad_start("blood")
finally: time.sleep = r
check("started on the Blood Clash first screen: nothing is tapped", not g.taps and g.screen == "blood_first")

b = load(NEW); g = fg.Game(b, screen="vs"); logs, r = fg.install(b, g)
saved = []
b.LOG_FILE = os.path.join(WBT, "bot_log.txt"); b.Image.Image.save = lambda self, p, *a, **k: saved.append(p)
try: ok = b.go_to_village()
finally: time.sleep = r
check("an unknown screen on the way to the village: the bot says so and saves bot_unknown.png", not ok and saved and saved[-1].endswith("bot_unknown.png")
      and any("Could not reach the village" in l for l in logs), str(logs[-2:]))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
