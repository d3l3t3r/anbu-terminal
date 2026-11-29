import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""'Fight #n' is logged once per fight (a user's Cultivation log had 127 fights for 28 results).  Expected: 'N/N checks passed'.
Usage: python3 fight_count_test.py [path of another bot.py to compare, e.g. the old one]"""
import os, sys
sys.path.insert(0, WBT)
import importlib.util, time
from PIL import Image
import fakegame as fg
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
FA, FB = fg.real_fight, fg.real_fight_b
VICTORY = Image.open("/tmp/cb/g_6.3.png").convert("RGB")
def load(path):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES", "BOT_WB_RETURN"): os.environ.pop(k, None)
    sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("fc" + str(abs(hash(path))) + str(time.time()), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
def run(path, frames, step=0.5):
    b = load(path); clock = [1000.0]; logs = []; it = iter(frames)
    b.time.sleep = lambda s: clock.__setitem__(0, clock[0] + s); b.time.time = lambda: clock[0]
    def shot():
        clock[0] += step
        try: return next(it)
        except StopIteration: raise KeyboardInterrupt
    b.screenshot = shot; b.tap = lambda p, wait=1.5: clock.__setitem__(0, clock[0] + wait); b._press = lambda *a: None; b.log = lambda m: logs.append(m)
    loop = b.CultivationLoop()
    try:
        while True: loop.step()
    except KeyboardInterrupt: pass
    return [l for l in logs if l.startswith("Fight #")], logs, loop, b
# one fight: it moves, freezes for a moment (the same frame twice = no motion), moves again, freezes again ...
one_fight = [FA, FB, FA, FB, FB, FB, FA, FB, FA, FA, FB, FA, FB, FB, FA, FB]
new = os.path.join(WBT, "bot.py")
old = sys.argv[1] if len(sys.argv) > 1 else None
if old:
    f_old, _, _, _ = run(old, one_fight)
    print(f"   (the old bot logs {len(f_old)} 'Fight #' lines for this single fight)")
    check("the old bot shows the bug: several 'Fight #' lines for one fight", len(f_old) >= 3, str(f_old))
f, logs, loop, b = run(new, one_fight)
check("one fight whose screen freezes now and then = ONE 'Fight #1' line", f == ["Fight #1"], str(f))
f, logs, loop, b = run(new, one_fight + [VICTORY, VICTORY] + one_fight)
check("fight, Victory, next fight = 'Fight #1', Victory (#1), 'Fight #2' (the count restarts after a result)", [l for l in logs if l.startswith(("Fight #", "Victory"))][:3] == ["Fight #1", "Victory (#1) -> arrow", "Fight #2"], str([l[:30] for l in logs if l.startswith(("Fight #", "Victory"))]))
tally = b.FightTally()
check("tally: first look = new fight, the next looks of the same fight are not", tally.look(0.0) and not tally.look(1.0) and not tally.look(3.0))
check("tally: after end() the next look is a new fight", (tally.end(), tally.look(4.0))[1])
check("tally: 8 s without a fight look = a new fight even without end()", tally.look(5.0) is False and tally.look(14.5) is True)
f, logs, loop, b = run(new, one_fight)
check("the fight counter in 'still running' stays equal to the logged fights", loop.fights == 1)
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
