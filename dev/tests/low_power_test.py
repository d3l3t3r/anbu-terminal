import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""Low Power Mode: after 5-10 minutes without a touch the game dims everything and shows a clock ('Tap anywhere to turn off low power
mode.'); the user's Call of the Wind stood there over a Victory. screenshot() now sees it, taps the middle and looks again - for EVERY
mode. Expected: 'N/N checks passed'."""
import sys, os, time, glob, importlib.util
sys.path.insert(0, WBT)
from PIL import Image
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
os.environ["BOT_BOSS_TIMES"] = ""; sys.argv = ["bot.py"]
spec = importlib.util.spec_from_file_location("lp", os.path.join(WBT, "bot.py")); b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
P = lambda n: Image.open(f"/tmp/wind/{n}.png").convert("RGB")
fight, victory = P("low_power_fight"), P("low_power_victory")
check("the user's two Low Power screens are recognised (over a fight, over a Victory)", b._low_power_visible(fight) and b._low_power_visible(victory))
others = [f for f in glob.glob("/tmp/*/*.png") + glob.glob("/tmp/uploads_fx/*.png")         # the test pictures (run_tests.py)
          if "low_power" not in f and not f.startswith(("/tmp/wbt", "/tmp/claude"))]
spent, wrong = 0.0, []
for f in others:
    im = Image.open(f).convert("RGB")
    if im.size[0] < 900: continue
    t0 = time.perf_counter(); hit = b._low_power_visible(im); spent += time.perf_counter() - t0
    if hit: wrong.append(os.path.basename(f))
per = spent / max(1, len(others)) * 1000
check(f"no other screen of the tests is taken for it ({len(others)} pictures)", not wrong and len(others) > 100, str(wrong[:5]))
check("... and the test costs only a few ms per look (cheap test first)", per < 40, f"{per:.1f} ms")
shots, taps, logs = [fight, fight, P("low_power_victory").copy()], [], []
normal = Image.new("RGB", (1920, 1080), (90, 60, 40))
seq = iter([fight, normal])
b._screenshot_once = lambda: next(seq)
b.tap = lambda p, wait=1.5: taps.append(tuple(p)); b.log = logs.append
img = b.screenshot()
check("screenshot() on Low Power Mode: ONE tap in the middle (as the game asks), then the new look is returned", img is normal
      and taps == [b.LOW_POWER_TAP] and logs == ["The game went into Low Power Mode - tapping the middle to wake it up"], f"{taps} {logs}")
taps.clear(); seq = iter([victory, victory, victory])
img = b.screenshot()
check("... still dimmed after the first tap: a second tap (never more than two per look)", taps == [b.LOW_POWER_TAP] * 2, str(taps))
taps.clear(); seq = iter([normal])
check("... an ordinary screen: no tap at all", b.screenshot() is normal and not taps)
check("the tap is in the empty middle-bottom (below the clock), not on a button", b.LOW_POWER_TAP == (960, 800))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
