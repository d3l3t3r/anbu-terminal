import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""The bot's own log lines: short, and Spam Ninja Ultimate is only mentioned when it is ON.  Expected: 'N/N checks passed'."""
import os, sys, time
sys.path.insert(0, WBT)
from PIL import Image
import fakegame as fg
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
fight, fight_b = fg.real_fight, fg.real_fight_b
def run(mode, hero=False, boss=None, frames=None, size="Physical size: 1080x1920"):
    env = {"BOT_HERO_TAPS": "1" if hero else "0"}
    if boss: env["BOT_BOSS_TIMES"] = boss
    b = fg.load_bot(env, ["bot.py"] + ([mode] if mode else []))
    logs = []; clock = [1000.0]
    b.time.sleep = lambda s: clock.__setitem__(0, clock[0] + s); b.time.time = lambda: clock[0]
    b.log = lambda m: logs.append(m); b.find_adb = lambda: "adb"
    class RR:
        def __init__(s, o): s.stdout = o; s.stderr = ""; s.returncode = 0
    b.subprocess.run = lambda *a, **k: RR("already connected to 127.0.0.1:16384"); b.adb = lambda *a: RR(size)
    seq = iter(frames or [fight, fight_b, fight, fight_b])
    def shot():
        clock[0] += 0.5
        try: return next(seq)
        except StopIteration: raise KeyboardInterrupt
    b.screenshot = shot; b.tap = lambda p, wait=1.5: None; b._press = lambda *a: None
    class T:
        def __init__(s, *a, **k): pass
        def start(s): pass
        def stop(s): pass
        def feed(s): pass
    b.HeroTapper = T
    try: b.main()
    except (KeyboardInterrupt, SystemExit): pass
    return logs
off = run(None)
check("Spam OFF: the text 'Spam Ninja Ultimate' is not in the log at all", not any("Spam Ninja Ultimate" in l for l in off), str([l for l in off if "Spam" in l]))
check("start-up is short: 'Connected to MuMu Player', 'Screen 1920x1080 OK', one Cultivation line", "Connected to MuMu Player (127.0.0.1:16384)" in off and "Screen 1920x1080 OK" in off and sum("Cultivation started" in l for l in off) == 1, str(off[:3]))
check("no 'Started.' and no raw 'Screen size' line in a normal run", not any(l.startswith("Started") or l.startswith("Screen size") for l in off))
check("fight line is just 'Fight #1' when Spam is OFF", "Fight #1" in off, str([l for l in off if "Fight" in l]))
on = run(None, hero=True)
check("Spam ON: one orange-worthy WARNING line, and 'Fight #1 - tapping heroes'", sum(l.startswith("WARNING: Spam Ninja Ultimate is ON") for l in on) == 1 and "Fight #1 - tapping heroes" in on)
wb = run(None, boss="14:00,22:00")
check("World Boss ON: one line with the times and the place to go back to", sum(l.startswith("World Boss ON: 14:00, 22:00") for l in wb) == 1 and not any("Started" in l for l in wb), str([l for l in wb if "World Boss" in l]))
for mode in ("blood", "infinite", "weekly", "lost", "callwind", "story", "tworld", "ranked"):
    lg = run(mode, hero=(mode != "ranked"))
    check(f"{mode}: one short start line, Spam warning only where Spam applies", sum(" started (" in l for l in lg) == 1 and sum(l.startswith("WARNING: Spam") for l in lg) == (0 if mode == "ranked" else 1), str([l[:50] for l in lg if " started (" in l]))
chk = run("check")
check("the 'check' tool keeps the raw answers the window reads (connected / Physical size)", "already connected to 127.0.0.1:16384" in chk and any("Physical size: 1080x1920" in l for l in chk))
bad = run(None, size="Physical size: 1280x720")
check("wrong resolution: no 'OK' line, the bot stops (no start line)", "Screen 1920x1080 OK" not in bad and not any("started" in l for l in bad))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
