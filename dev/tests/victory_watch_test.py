import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""Victory detection: real Victory screens pass; fight effects that look like one (a user counted 4 victories on a floor he cannot win) do not.
Expected: 'N/N checks passed'.   Usage: python3 victory_watch_test.py"""
import os, sys, glob, shutil, importlib.util, time
sys.path.insert(0, WBT)
from PIL import Image, ImageChops, ImageDraw
import fakegame as fg
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
rs = lambda im: im if im.size == (1920, 1080) else im.resize((1920, 1080))
op = lambda f: rs(Image.open(f).convert("RGB"))
b = fg.load_bot({}, ["bot.py"])
REAL = {"cultivation": "/tmp/cb/g_6.3.png", "cultivation f_027": "/tmp/cb/d/f_027.png", "cultivation f_035": "/tmp/cb/d/f_035.png", "ranked": "/tmp/rk/victory.png",
        "world boss": "/tmp/wb/k_victory_continue.png", "user arrow screen": "/tmp/uploads_fx/1793910924959_image.png", "user ranked": "/tmp/uploads_fx/1793715991790_image.png",
        "wbf f_129": "/tmp/cb/wbf/f_129.png", "wbf f_233": "/tmp/cb/wbf/f_233.png"}
V = op(REAL["cultivation"]); FIGHT = fg.real_fight
check("all 9 real Victory screens are recognised", all(b._victory_visible(op(f)) for f in REAL.values()), str([k for k, f in REAL.items() if not b._victory_visible(op(f))]))
others = [f for f in sorted(glob.glob("/tmp/cb/wbf/f_*.png") + glob.glob("/tmp/lt/d/f_*.png") + glob.glob("/tmp/nav/dense/*/f_*.png") + glob.glob("/tmp/cb/d/f_*.png") + glob.glob("/tmp/rk/*.png")
                         + glob.glob("/tmp/st/fr_*.png") + glob.glob("/tmp/wb/k_*.png") + glob.glob("/tmp/uploads_fx/*.png")) if f not in REAL.values() and "victory" not in os.path.basename(f)]
bad = [os.path.basename(f) for f in others if b._victory_visible(op(f))]
check(f"none of the other {len(others)} frames (fights, floor lists, menus, effects) is taken for a Victory", not bad, str(bad))
# the effects that fooled the detector (modelled on a real Victory screen)
def shifted(img, dx, dy=0):
    box = (620, 80, 1300, 330); out = img.copy(); out.paste(ImageChops.offset(img.crop(box), dx, dy), box); return out
portrait = V.copy(); ImageDraw.Draw(portrait).rectangle((0, 400, 760, 1000), fill=(235, 200, 170))            # a bright cut-in portrait under the dim layer
check("a dim screen with a big bright portrait (skill cut-in) is not a Victory", not b._victory_visible(portrait), str(b._lower_stats(portrait)))
half = Image.blend(V, FIGHT, 0.55)
check("a half-dim fight (orange title zone, dark only in part) is not a Victory", not b._victory_visible(half), str(b._lower_stats(half)))
flames = V.copy(); ImageDraw.Draw(flames).rectangle((0, 400, 1920, 1000), fill=(255, 140, 40))               # fire everywhere
check("a screen full of flames is not a Victory", not b._victory_visible(flames))
nofocus = V.copy(); ImageDraw.Draw(nofocus).rectangle((0, 90, 600, 330), fill=(250, 150, 20)); ImageDraw.Draw(nofocus).rectangle((780, 90, 1150, 250), fill=(0, 0, 0))
check("orange gathered at the side instead of the middle of the title zone is not a Victory", not b._victory_visible(nofocus))
# two looks: the title must stand still
W = b.VictoryWatch()
check("one look of a real Victory is not enough, the second look confirms it", W.confirmed([V], 100.0) is False and W.confirmed([V], 100.5) is True)
check("once confirmed it stays confirmed while the screen is there (never counted twice)", all(W.confirmed([V], 101 + i * 0.5) for i in range(8)))
W = b.VictoryWatch(); a_, b_ = shifted(V, 0), shifted(V, 90)
check("a title that moves between two looks (a skill name sliding in) is not confirmed", W.confirmed([a_], 1.0) is False and W.confirmed([b_], 1.5) is False and W.confirmed([a_], 2.0) is False)
W = b.VictoryWatch(); W.confirmed([V], 1.0)
check("two looks too far apart (more than 2.5 s) do not confirm", W.confirmed([V], 4.0) is False and W.confirmed([V], 4.5) is True)
W = b.VictoryWatch(); W.confirmed([V], 1.0); W.confirmed([FIGHT], 1.4)
check("a look that is not a Victory in between starts again", W.confirmed([V], 1.8) is False)
# the loop: Cultivation
def run(frames):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES"): os.environ.pop(k, None)
    bb = fg.load_bot({}, ["bot.py"]); clock = [1000.0]; logs = []; taps = []; it = iter(frames)
    bb.time.sleep = lambda s: clock.__setitem__(0, clock[0] + s); bb.time.time = lambda: clock[0]
    def shot():
        clock[0] += 0.4
        try: return next(it)
        except StopIteration: raise KeyboardInterrupt
    bb.screenshot = shot; bb.tap = lambda p, wait=1.5: (taps.append(tuple(p)), clock.__setitem__(0, clock[0] + wait)); bb._press = lambda *a: None; bb.log = lambda m: logs.append(m)
    loop = bb.CultivationLoop()
    try:
        while True: loop.step()
    except KeyboardInterrupt: pass
    return logs, taps, bb
FB = fg.real_fight_b
effect = [shifted(V, 0), shifted(V, 80), shifted(V, 0, 60), shifted(V, 120)]                    # four looks of a moving orange banner on a dim screen
logs, taps, bb = run([FIGHT, FB, FIGHT] + effect * 3 + [FB, FIGHT, FB])
check("Cultivation: a moving orange banner on a dim screen (12 looks) is NOT counted as a victory and the arrow is not pressed", not any("Victory" in l for l in logs) and bb.BLOOD_NEXT not in taps, str([l for l in logs if "Victory" in l]))
logs, taps, bb = run([FIGHT, FB, FIGHT] + [V] * 6)
check("Cultivation: a real Victory is counted exactly once, and the arrow is pressed", sum(l.startswith("Victory") for l in logs) == 1 and bb.BLOOD_NEXT in taps, str([l[:30] for l in logs if "Victory" in l]))
# the evidence for the next bug report
tmp = os.path.join(WBT, "_tmp"); shutil.rmtree(tmp, ignore_errors=True)
bb._victory_saves = 0; Wd = bb.VictoryWatch()
for i in range(3): Wd.reset(); Wd.confirmed([V], i * 10.0); Wd.confirmed([V], i * 10.0 + 0.5)
check("each confirmed Victory leaves its frame: _tmp/victory_1.jpg .. victory_3.jpg (the last three)", sorted(os.listdir(tmp)) == ["victory_1.jpg", "victory_2.jpg", "victory_3.jpg"], str(os.listdir(tmp)))
Wd.reset(); Wd.confirmed([V], 90.0); Wd.confirmed([V], 90.5)
check("a fourth one replaces the oldest (still three files)", len(os.listdir(tmp)) == 3)
shutil.rmtree(tmp, ignore_errors=True)
src = open(WBT+"/bot.py", encoding="utf-8").read()
check("Squad Assembly (one loop), Lost Tower and Call of the Wind use the same confirmation", src.count("vwatch.confirmed(cands, time.time())") == 3, str(src.count("vwatch.confirmed(cands, time.time())")))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
