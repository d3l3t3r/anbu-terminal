import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""Ranked Battle on a slow PC (the Discord report: results not seen, 'Match did not start' refunding the attempts).
Expected: 'N/N checks passed'."""
import sys, time
sys.path.insert(0, WBT)
from PIL import Image
import fakegame as fg
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
load = lambda n: Image.open(f"/tmp/rk/{n}.png").convert("RGB").resize((1920, 1080))
MENU, VS, FIGHT, FADE, VICTORY = load("menu"), load("vs"), load("fight"), load("fade"), load("victory")
import numpy as np
DARK = Image.fromarray((np.asarray(FIGHT).astype(float) * 0.30).astype("uint8"))      # a fight in a dark arena (steadily dark)

def play(variant, matches, screen_start=26, max_t=600, tamper=None):
    """variant: 'dimguard' (the result screen fades in for 1.2 s, any tap during the fade closes it like the old bug),
    'unseen' (the game goes straight back to the Ranked screen, no result screen at all), 'nostart' (Match does nothing)."""
    b = fg.load_bot({}, ["bot.py", "ranked"])
    clock = [1000.0]; logs = []; taps = []
    g = {"phase": "menu", "t": clock[0], "attempts": screen_start}
    b.time.time = lambda: clock[0]; b.time.sleep = lambda s: clock.__setitem__(0, clock[0] + s); b.log = lambda m: logs.append(m)
    orig_ui = b._battle_ui_visible
    b._battle_ui_visible = lambda im: im is FADE or im is DARK or orig_ui(im)           # the fight buttons stay visible under the fading result screen
    b.read_daily_attempts = lambda img: g["attempts"]
    def set_phase(p): g["phase"], g["t"] = p, clock[0]
    def on_tap(x, y, hold=0):
        near = lambda p: abs(x - p[0]) <= 20 and abs(y - p[1]) <= 20
        taps.append((round(clock[0] - 1000, 1), g["phase"], "match" if near(b.RANKED_MATCH) else "skip" if near(b.RANKED_SKIP) else "blank" if near(b.RANKED_BLANK) else "other"))
        kind = taps[-1][2]
        if g["phase"] == "menu" and kind == "match" and variant != "nostart":
            g["attempts"] -= 1; set_phase("vs")
        elif g["phase"] == "fight" and kind == "skip": set_phase("skipped")
        elif g["phase"] == "fade": set_phase("menu")                           # a tap on the fading result screen closes it ("tap anywhere blank to exit")
        elif g["phase"] == "victory" and kind == "blank": set_phase("menu")
    b._press = on_tap; b.tap = lambda p, wait=1.5: on_tap(p[0], p[1])
    def shot():
        clock[0] += 0.4                                                        # a slow PC: 0.4 s per screenshot
        ph, age = g["phase"], clock[0] - g["t"]
        if ph == "vs" and age >= 3.0: set_phase("fight"); ph = "fight"
        if ph == "skipped" and age >= 0.8:
            set_phase("menu" if variant == "unseen" else "fade"); ph = g["phase"]
        if ph == "fade" and age >= 1.2: set_phase("victory"); ph = "victory"
        return {"menu": MENU, "vs": VS, "fight": FIGHT, "skipped": FIGHT, "fade": FADE, "victory": VICTORY}[ph]
    b.screenshot = shot
    loop = b.RankedLoop(); n = 0
    while clock[0] - 1000 < max_t and loop.matches < matches + (0 if variant != "nostart" else 99):
        if tamper: tamper(loop, g)
        if not loop.step(): break
        n += 1
        if n > 4000: break
    return loop, logs, taps, g

loop, logs, taps, g = play("dimguard", 3)
fade_skips = [t for t in taps if t[1] == "fade" and t[2] == "skip"]
check("slow PC, result fading in: no Skip tap lands on the fading result screen", not fade_skips, str(fade_skips[:2]))
check("slow PC, result fading in: every result is seen and counted (3 victories, nothing 'not seen')", loop.victories >= 2 and loop.unseen == 0 and not any("Result not seen" in l for l in logs), f"{loop.victories} victories, {loop.unseen} unseen")
check("slow PC: the attempts left follow the real count (26 -> 25 -> 24 -> 23)", [l for l in logs if l.startswith("Match #")][:3] == ["Match #1, 25 attempts left", "Match #2, 24 attempts left", "Match #3, 23 attempts left"], str([l for l in logs if l.startswith("Match #")][:3]))
loop, logs, taps, g = play("unseen", 3)
ms = [l for l in logs if l.startswith("Match #")]
check("result never shown: 'Result not seen', and NO 'Match did not start' refund", sum("Result not seen" in l for l in logs) >= 2 and not any("did not start" in l for l in logs), str([l[:40] for l in logs if "not seen" in l or "did not" in l][:3]))
check("result never shown: attempts left keep counting down (25, 24, 23) and Match numbers are not repeated", ms[:3] == ["Match #1, 25 attempts left", "Match #2, 24 attempts left", "Match #3, 23 attempts left"], str(ms[:4]))
check("the game's real attempts equal the bot's count", g["attempts"] == loop.remaining, f"game {g['attempts']} | bot {loop.remaining}")
check("the summary says how many results were not seen", "results not seen" in loop.summary(), loop.summary())
loop, logs, taps, g = play("nostart", 1)
check("Match really does nothing: 'did not start' still refunds the attempt, and 3 tries in a row stop the bot", sum("did not start" in l for l in logs) == 2 and any("3 tries in a row" in l for l in logs) and loop.remaining == 26, f"{sum('did not start' in l for l in logs)} retries, remaining {loop.remaining}")
def tamper(loop, g):                                                          # the bot's own count drifts 8 too high after match 2
    if loop.matches == 2 and not getattr(loop, "_t", False): loop.remaining += 8; loop._t = True
loop, logs, taps, g = play("unseen", 6, tamper=tamper)
check("every 5 matches the number on the screen corrects a drifting count", any("using the screen" in l for l in logs) and loop.remaining == g["attempts"], str([l for l in logs if "using the screen" in l][:1]))
# a DARK arena (steadily dark from the first look) must still be skipped: only a sudden darkening counts as a result screen
FIGHT_ORIG = FIGHT
FIGHT = DARK
loop, logs, taps, g = play("unseen", 2)
FIGHT = FIGHT_ORIG
check("a dark arena (steadily dark) is still skipped", any(t[2] == "skip" for t in taps) and loop.fights >= 1 and "Skip" in logs, str([t for t in taps if t[2] == "skip"][:2]))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
