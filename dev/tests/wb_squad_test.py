import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""World Boss from the Squad Assembly modes, end to end through main(): every mode (blood / infinite / weekly) x every Squad Assembly
(2 cards, 3 cards with The Infinite Trial locked, 3 cards with it open), leaving from a fight and from the mode's first screen.
The boss is fought, the bot comes back to the right card and the mode loop goes on.  Expected: 'N/N checks passed'."""
import sys, os, time, datetime
sys.path.insert(0, WBT)
import fakegame as fg
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
slot = (datetime.datetime.now() + datetime.timedelta(minutes=1)).strftime("%H:%M")
def run(mode, layout, start):
    b = fg.load_bot({"BOT_BOSS_TIMES": slot, "BOT_WB_RETURN": mode}, ["bot.py", mode])
    g = fg.Game(b, screen=start); g.squad_screen = layout; logs, r = fg.install(b, g); b.find_adb = lambda: "adb"
    class RR: stdout = "connected to 127.0.0.1:16384"; stderr = ""; returncode = 0
    b.subprocess.run = lambda *a, **k: RR(); b.adb = lambda *a: RR(); after = {"n": 0}; orig = g.shot
    def shot():
        if any("Back on its first screen" in l for l in logs): after["n"] += 1
        if after["n"] > 6 or g.clock > 1000 + 3000: raise KeyboardInterrupt
        return orig()
    b.screenshot = shot
    try: b.main()
    except KeyboardInterrupt: pass
    finally: time.sleep = r
    return g, logs, after["n"]
want = {("blood", "squad"): "blood", ("infinite", "squad"): "blood", ("weekly", "squad"): "weekly",
        ("blood", "squad3"): "blood", ("infinite", "squad3"): "blood", ("weekly", "squad3"): "weekly",
        ("blood", "squad3_open"): "blood", ("infinite", "squad3_open"): "infinite", ("weekly", "squad3_open"): "weekly"}
for start in ("fight", "first"):
    bad = {}
    for (mode, layout), dest in want.items():
        st = start if start == "fight" else ("weekly_first" if mode == "weekly" else "blood_first")
        g, logs, after = run(mode, layout, st)
        ok = (any("World Boss over" in l for l in logs) and g.dest == dest and after > 0
              and (layout == "squad3_open" or g.infinite_taps == 0))
        if not ok: bad[(mode, layout)] = (g.dest, after, [l for l in logs if "World Boss" in l or "Squad" in l or "Infinite" in l][-4:])
    check(f"World Boss from every Squad Assembly mode and both game versions, leaving from {'a fight' if start == 'fight' else 'the first screen'}: "
          "boss fought, back on the right card, the loop goes on (9 cases)", not bad, str(bad)[:400])
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
