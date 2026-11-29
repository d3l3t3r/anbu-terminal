import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""Exploration (Sensory Exploration): the missions found on real captures, and the whole loop against a model of the game that answers
with OCR lines (claims first, Sensitivity only when Free, Go -> the mission's button -> Quick Deploy -> March -> Explore, only
Explore on the world map, no marches -> missions without a march, Operation Hunt last and once, stamina limits).
Expected: 'N/N checks passed'."""
import sys, os, time, importlib.util, math
sys.path.insert(0, WBT)
from PIL import Image
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load():
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES", "BOT_WB_RETURN"): os.environ.pop(k, None)
    os.environ["BOT_BOSS_TIMES"] = ""
    sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("ex" + str(time.time()), os.path.join(WBT, "bot.py"))
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
b = load()
P = lambda n: Image.open(f"/tmp/explore/{n}.png").convert("RGB")
got = {n: [(m["x"], m["y"], m["stars"], m["claim"], m["busy"], m["hunt"]) for m in b._exp_missions(P(n))] for n in ("map_badges", "map_now", "map_flags_50")}
check("real map with 6 missions: 3 ready to claim (red !), 1 hunt on its way (flag), 2 free", got["map_badges"] == [
    (661, 825, 2, False, False, False), (789, 195, 3, True, False, False), (831, 885, 3, False, True, True), (1147, 195, 2, False, False, False),
    (1148, 399, 2, True, False, False), (1302, 960, 1, True, False, False)], str(got["map_badges"]))
check("two more real maps: 6 missions each, the flagged one is 'on its way', the stars are counted",
      len(got["map_now"]) == 6 and len(got["map_flags_50"]) == 6 and sum(m[4] for m in got["map_now"]) == 1
      and sorted(m[2] for m in got["map_now"]) == [1, 1, 2, 4, 4, 5], str(got["map_now"]))
fans = [(m["x"], m["y"], m["stars"]) for m in b._exp_missions(P("map_fans")) if m["hunt"]]
check("the user's map with 3 fans (Operation Hunt 0/1, 0/3, 0/2): all found as hunts with 1, 3, 2 stars",
      sorted(st for _x, _y, st in fans) == [1, 2, 3] and max(fans, key=lambda f: f[2])[:2] == (742, 633), str(fans))
L = lambda text, x, y, w=120, h=30: {"text": text, "x": x, "y": y, "w": w, "h": h}
check("screens told apart by their texts", [b._exp_screen(x) for x in (
    [L("Sensory Exploration", 100, 20, 500, 50), L("215", 1700, 45, 60, 30)],
    [L("Tasks", 170, 110), L("Frontline Scout", 1300, 220), L("Go", 1360, 880, 60, 40), L("Sensory Exploration", 100, 20, 500, 50)],
    [L("Frontline Scout", 350, 300), L("Scout", 460, 920, 90, 36), L("Explore", 1700, 1000, 120, 30)],
    [L("Set Lineup", 80, 30), L("Ninjas Allowed: 0/3", 80, 760, 260), L("Quick Deploy", 1760, 650), L("March", 80, 830)],
    [L("Congratulations!", 760, 70, 400, 50)], [L("Explore", 1700, 1000, 120, 30)], [L("Victory", 900, 400)])]
    == ["map", "tasks", "popup", "lineup", "congrats", "world", "unknown"])

OVER = [L("P: 0 / 1", 0, 2, 60, 16), L("dX: 0.0", 275, 2, 60, 16), L("Prs: 1.0", 1370, 2, 70, 16), L("Size: 0.0", 1645, 2, 70, 16)]
real = OVER + [L("Sensory Exploratlon (!)", 120, 18, 620, 60), L("253", 1698, 50, 55, 30), L("Lv.5", 1424, 165, 50, 26),
               L("Stored Clues: 31/50", 1428, 200, 222, 30), L("50", 1590, 884, 30, 24), L("Sensitivity improved!", 1446, 935, 268, 42),
               L("Clues restore in: 00:04:16", 1430, 1005, 288, 30), L("Reward", 78, 288, 96, 30), L("Preview", 74, 320, 100, 30)]
check("the real map (pointer-location bar on top, title read badly) is still the map; stamina 253 (not the 'Size: 0.0' of the bar)",
      b._exp_screen(real) == "map" and b._exp_stamina(real) == 253, b._exp_screen(real))
check("... the map is known by its other texts too, even with no title read at all",
      all(b._exp_screen(OVER + [x]) == "map" for x in (L("Stored Clues: 31/50", 1428, 200, 222, 30), L("Sensitivity improved!", 1446, 935, 268, 42),
          L("Clues restore in: 00:04:16", 1430, 1005, 288, 30))) and b._exp_screen(OVER) == "unknown")
got = [(m["x"], m["y"], m["stars"], m["busy"]) for m in b._exp_missions(P("map_user_overlay"))]
check("the user's map: 6 tasks, the 3 with a green flag are on their way, the others free (2 / 2 / 4 stars)",
      len(got) == 6 and all(abs(a[0] - e[0]) <= 4 and abs(a[1] - e[1]) <= 4 and a[2:] == e[2:] for a, e in zip(got, [(659, 817, 2, False),
      (816, 428, 3, True), (973, 236, 2, False), (1003, 917, 2, True), (1308, 335, 4, True), (1325, 746, 4, False)])), str(got))

USER_LINEUP = """2,5 47x13  p: 0/1
276,4 48x13  dk 0.0
114,28 289x60  Set Lineup
96,655 59x20  Save
67,743 265x29  Ninjas Allowed: 0/3
550,4 48x13  dY: 0.0
682,90 86x21  245M
824,4 47x13  xv: 0.0
923,83 75x33  Fight
790,136 264x31  L ja Corps:AvailabJe.
1097,4 48x13  Yv: 0.0
1102,137 49x20  037
1372,5 52x12  Prs: 0.0
1656,4 49x14  ize: 1.0
1739,652 170x28  Quick Deploy"""
def _parse(t):
    out = []
    for ln in t.splitlines():
        xy, wh, text = ln.split(" ", 2)
        out.append(L(text.strip(), int(xy.split(",")[0]), int(xy.split(",")[1]), int(wh.split("x")[0]), int(wh.split("x")[1])))
    return out
ul = b._exp_clean(_parse(USER_LINEUP))
check("the stamina is read even with a bit of the icon or a dot around it ('| 253', '253.'), never from the bar on top",
      [b._exp_stamina([L(t, 1690, 50, 70, 30)]) for t in ("253", "| 253", "253.")] == [253] * 3 and b._exp_stamina([L("12", 1700, 4, 20, 13)]) is None)
check("the Pointer-location bar is dropped from what the OCR read (P:, dX:, Prs:, Size: ...), the game texts stay",
      not any(l["y"] < 20 for l in ul) and any(l["text"] == "Set Lineup" for l in ul) and len(ul) == 8, str([l["text"] for l in ul]))
check("the user's Set Lineup (the fancy 'March' NOT read) is still Set Lineup", b._exp_screen(ul) == "lineup", b._exp_screen(ul))
tl = b._exp_clean(OVER + [L("Tasks", 180, 112, 100, 34), L("Renegade Hunt", 1290, 228, 200, 32), L("Go", 1370, 882, 50, 36)])
check("Tasks with the bar on is still Tasks", b._exp_screen(tl) == "tasks", b._exp_screen(tl))
b4 = load(); taps4, logs4 = [], []
b4.tap = lambda p, wait=1.5: taps4.append(tuple(p)); b4.log = logs4.append
lp4 = b4.ExplorationLoop(); lp4._on_tasks(None, tl, 1000.0)
check("... the task name in the log is 'Renegade Hunt' (not 'Prs: 0.0')", any("Renegade Hunt -> Go" in m for m in logs4) and not any("Prs" in m for m in logs4), str(logs4))
lp4 = b4.ExplorationLoop(); full = [l for l in ul if "Allowed" not in l["text"]] + [L("Ninjas Allowed: 3/3", 67, 743, 265, 29)]
n0 = len(taps4); lp4._on_lineup(None, full, 1000.0); lp4._on_lineup(None, full, 1001.0)
check("Set Lineup: ALWAYS Quick Deploy first (even when it reads 3/3: '0/3' is misread), then March at the real button (120,940)",
      len(taps4[n0:]) == 2 and abs(taps4[n0][0] - 1824) < 5 and abs(taps4[n0][1] - 580) < 5 and taps4[n0 + 1] == (120, 940) and logs4[-2:] == ["Set Lineup -> Quick Deploy", "Set Lineup -> March"], str(taps4[n0:]))
lp4 = b4.ExplorationLoop(); n0 = len(taps4)
for i in range(5): lp4._on_lineup(None, ul, 1000.0 + i)
check("... still on Set Lineup after Quick Deploy + March twice: back, and no march for 10 minutes (orange in the log)",
      taps4[n0:][-1] == b4.BACK and lp4.no_march_until > 1500 and "did not leave" in logs4[-1], str(logs4[-1:]))
dig = OVER + [L("Tasks", 180, 112, 100, 34), L("Flying Thunder God Marker", 1210, 228, 400, 32), L("Digging", 1330, 880, 140, 40),
              L("Excavation Countdown:", 400, 840, 300, 30), L("00:09:56", 712, 840, 110, 30), L("Time Left:06:36:11", 470, 920, 250, 30)]
lp4 = b4.ExplorationLoop(); lp4.opened = (660, 820); lp4._on_tasks(None, b4._exp_clean(dig), 1000.0)
check("Tasks shows Digging (already on its way): X top right, the next task; it is opened again when its countdown (9:56) is over",
      taps4[-1] == b4.EXP_TASKS_X and abs(lp4.skip[(660, 820)] - (1000 + 596 + 5)) < 2 and "already on its way (Digging, 9:56 left)" in logs4[-1]
      and b4._exp_countdown(b4._exp_clean(dig)) == 596, str(logs4[-1:]))

KINDS = {"scout": ("Frontline Scout", "Scout", False), "marker": ("Flying Thunder God Marker", "Marker", False),
         "assault": ("Operation Assault", "Assault", True), "combat": ("Frontal Combat", "Attack", True),
         "renegade": ("Renegade Hunt", "Attack", True), "hunt": ("Operation Hunt", None, True)}
class Game:
    def __init__(g, rice, missions, free=True, marches=5, march_s=120):
        g.rice, g.free, g.marches, g.march_s = rice, free, marches, march_s
        g.m = [dict(x=300 + 150 * i, y=300 + (i % 3) * 200, kind=k, claim=c, busy=False, done_at=None) for i, (k, c) in enumerate(missions)]
        g.screen, g.open, g.clock, g.log, g.taps, g.toast = "map", None, 1000.0, [], [], False
        g.spent, g.claimed, g.sens, g.hunt5 = [], 0, 0, 0
        g.filled = False; g.delays = []; g.hunt_states = []
    def tick(g):
        for m in g.m:
            if m["busy"] and m["done_at"] and g.clock >= m["done_at"]:
                m["busy"], m["claim"], m["ready_at"], m["done_at"] = False, True, m["done_at"], None
                g.marches += KINDS[m["kind"]][2]
    def lines(g):
        g.tick(); s = g.screen
        if s == "map":
            return [L("Sensory Exploration", 100, 20, 500, 50), L(str(g.rice), 1700, 45, 60, 30),
                    L("Free" if g.free else "50", 1575, 885, 50, 24), L("Sensitivity improved!", 1460, 935, 240, 40)]
        if s == "tasks":
            o = g.open
            if o["busy"]:                                     # already on its way: Digging and a countdown, no Go
                left = int(max(0, (o["done_at"] or g.clock) - g.clock))
                return [L("Tasks", 170, 110), L(KINDS[o["kind"]][0], 1300, 220, 300), L("Digging", 1330, 880, 140, 40),
                        L(f"Excavation Countdown:{left // 3600:02d}:{left % 3600 // 60:02d}:{left % 60:02d}", 400, 840, 420, 30)]
            return [L("Tasks", 170, 110), L(KINDS[o["kind"]][0], 1300, 220, 300), L("Go", 1360, 880, 60, 40)]
        if s == "popup":
            k = g.open["kind"]
            btn = [L("Attack 5 time(s)", 300, 920, 200, 36), L("Attack", 620, 920, 100, 36)] if k == "hunt" else [L(KINDS[k][1], 460, 920, 100, 36)]
            return [L(KINDS[k][0], 350, 300, 300)] + btn + [L("Explore", 1700, 1000)] + ([L("No marches available", 760, 500, 400)] if g.toast else [])
        if s == "lineup":
            return [L("Set Lineup", 80, 30), L(f"Ninjas Allowed: {3 if g.filled else 0}/3", 80, 760, 260), L("Quick Deploy", 1760, 650), L("March", 80, 830)]
        if s == "congrats":
            return [L("Congratulations!", 760, 70, 400, 50)]
        return [L("Explore", 1700, 1000)]                        # world map
    def tap(g, p):
        s = g.screen; g.taps.append((s, tuple(int(v) for v in p)))
        near = lambda q, r=45: math.hypot(p[0] - q[0], p[1] - q[1]) <= r
        if s == "map":
            if near((1580, 955), 60) and g.free:
                g.sens += 1; g.free = False; g.m += [dict(x=1200, y=800, kind="scout", claim=False, busy=False, done_at=None)]
                return
            for m in g.m:
                if near((m["x"], m["y"])):
                    if m["claim"]:
                        g.claimed += 1; g.m.remove(m); g.screen = "congrats"; g.delays.append(g.clock - m.get("ready_at", g.clock))
                        g.m.append(dict(x=m["x"], y=m["y"], kind="marker", claim=False, busy=False, done_at=None))
                    else:
                        g.open, g.screen = m, "tasks"
                    return
        elif s == "congrats": g.screen = "map"
        elif s == "tasks":
            if near((1390, 900)) and not g.open["busy"]: g.screen = "popup"
            elif near((1704, 127)): g.screen, g.open = "map", None
        elif s == "popup":
            k = g.open["kind"]
            if near((400, 938), 90) and k == "hunt":
                g.hunt_states.append((g.rice, any(not m["busy"] and m["kind"] != "hunt" for m in g.m), g.open.get("stars", 1), len(g.log)))
                g.hunt5 += 1; g.hunt_rice = g.rice; g.spent.append(25); g.rice -= 25; g.screen = "lineup"; g.hunting = True
                for m in g.m:
                    if m["kind"] == "hunt": m["busy"], m["done_at"] = True, g.clock + 300
            elif near((510, 938), 60) and k != "hunt":
                if KINDS[k][2] and g.marches == 0: g.toast = True; return
                g.spent.append(10); g.rice -= 10; g.open["busy"] = True; g.open["done_at"] = g.clock + g.march_s
                if KINDS[k][2]: g.marches -= 1; g.screen = "lineup"
                else: g.screen = "world"
            elif near((1760, 970), 60): g.screen, g.toast = "map", False
        elif s == "lineup":
            if near((1820, 580), 60): g.filled = True
            elif near((140, 846), 60) and g.filled: g.screen, g.filled = "world", False
        elif s == "world":
            if near((1760, 970), 60): g.screen = "map"
def run(g, limit=4000):
    b = load(); real_time, real_sleep = time.time, time.sleep
    b.screenshot = lambda: Image.new("RGB", (1920, 1080))
    b.ocr_lines = lambda img: g.lines()
    b._exp_missions = lambda img: [dict(x=m["x"], y=m["y"], stars=m.get("stars", 1), claim=m["claim"], busy=m["busy"] or getattr(g, "all_flagged", False),
                                        hunt=m["kind"] == "hunt") for m in g.m]
    b.time.time = lambda: g.clock; time.sleep = lambda s: setattr(g, "clock", g.clock + s)
    b.tap = lambda p, wait=1.5: (g.tap(p), setattr(g, "clock", g.clock + wait)); b.log = lambda m: g.log.append(m)
    loop = b.ExplorationLoop(); n = 0; done = False
    try:
        while n < limit:
            n += 1; g.clock += 2
            if not loop.step(): done = True; break
    finally: time.time, time.sleep = real_time, real_sleep
    return loop, done

g = Game(50, [("scout", False)]); loop, done = run(g)
check("start with 50 stamina: it does not start and says why", done and not g.taps and any("Only 50 stamina" in l for l in g.log), str(g.log[-1:]))

g = Game(200, [("scout", True), ("combat", True), ("assault", False), ("scout", False), ("marker", False), ("hunt", False)], free=True,
         march_s=600)                                       # (long digs: the bot runs out of tasks and the hunt comes)
loop, done = run(g)
first_two = [t for t in g.taps if t[0] == "map"][:2]
check("claims come first: both red ! missions are claimed before anything else", g.log[1].startswith("Claim (1)") and g.log[2].startswith("Claim (2)"), str(g.log[:4]))
check("Sensitivity improved pressed once, only while it said Free", g.sens == 1 and sum(1 for t in g.taps if t[0] == "map" and abs(t[1][0] - 1580) < 60 and abs(t[1][1] - 955) < 60) == 1)
check("missions sent with their own button: Scout / Marker (no march), Assault / Attack (Quick Deploy + March)",
      any("-> Scout" in l for l in g.log) and any("-> Marker" in l for l in g.log) and any("-> Assault" in l for l in g.log)
      and any("Quick Deploy" in l for l in g.log) and any("-> March" in l for l in g.log), str([l for l in g.log if "->" in l][:8]))
world_taps = {t[1] for t in g.taps if t[0] == "world"}
check("on the world map the bot taps nothing but Explore", world_taps and all(abs(x - 1760) < 60 and abs(y - 970) < 60 for x, y in world_taps), str(world_taps))
check("Operation Hunt: only when nothing else was free to start, with 50+ stamina, 'Attack 5 time(s)' (25 stamina)",
      g.hunt5 >= 1 and all(not other_free and st >= 50 for st, other_free, _s, _i in g.hunt_states) and 25 in g.spent, str(g.hunt_states))
check("after the hunt it goes on: new tasks and claims (it no longer stops after the hunt); it stops only under 50 stamina",
      any(l.startswith("Task at ") for l in g.log[g.hunt_states[0][3]:]) and done and "under 50" in g.log[-1], str(g.log[-2:]))

g = Game(120, [("combat", False), ("scout", False), ("marker", False)], free=False, marches=0)
loop, done = run(g, 300)
check("no marches available: back to Explore, then only missions without a march (Scout, Marker)",
      any("No marches available" in l for l in g.log) and any("-> Scout" in l for l in g.log) and any("-> Marker" in l for l in g.log)
      and not any("-> Attack" in l for l in g.log[next(i for i, l in enumerate(g.log) if "No marches available" in l):]), str([l for l in g.log if "->" in l or "march" in l.lower()][:6]))
check("Sensitivity improved is NOT pressed when it costs 50", g.sens == 0)

g = Game(75, [("scout", False), ("scout", False), ("scout", False)], free=False)
loop, done = run(g)
check("stops when the rice falls under 50 and says so", done and g.rice < 50 and any("under 50" in l for l in g.log), f"{g.rice} | {g.log[-1:]}")

g = Game(150, [("hunt", False), ("combat", False)], free=False)
loop, done = run(g)
i_c = next(i for i, l in enumerate(g.log) if "-> Attack" in l and "5" not in l); i_h = next(i for i, l in enumerate(g.log) if "Operation Hunt" in l and "opening" in l)
check("stamina 150: the other task first, the hunt only when nothing else is left", i_c < i_h and g.hunt5 >= 1
      and not g.hunt_states[0][1], str(g.log[:6]))
g = Game(70, [("scout", False), ("marker", False), ("scout", False)], free=False)
g.m[0]["stars"], g.m[1]["stars"], g.m[2]["stars"] = 1, 2, 5
loop, done = run(g)
sent = [l for l in g.log if l.startswith("Task at ")]
order = [tuple(int(v) for v in l.split()[2].split(",")) for l in sent[:3]]
check("tasks are opened in reading order: top to bottom, then left to right", order == sorted(order, key=lambda p: (p[1] // 100, p[0])), str(sent[:3]))
import tempfile
b2 = load(); d = tempfile.mkdtemp(); b2.LOG_FILE = os.path.join(d, "bot_log.txt"); clock = [0.0]
b2.screenshot = lambda: Image.new("RGB", (1920, 1080)); b2.ocr_lines = lambda img: OVER + [L("Something", 500, 500)]
b2.log = lambda m: None; rt, rs = time.time, time.sleep; b2.time.time = lambda: clock[0]; time.sleep = lambda x: clock.__setitem__(0, clock[0] + x)
try:
    lp = b2.ExplorationLoop()
    for _ in range(40): clock[0] += 2; lp.step()
finally: time.time, time.sleep = rt, rs
txt = open(os.path.join(d, "bot_unknown.txt")).read() if os.path.exists(os.path.join(d, "bot_unknown.txt")) else ""
check("an unknown screen for 30 s: bot_unknown.txt keeps what the OCR read (goes into Copy diagnostics)", "Something" in txt and "Size: 0.0" in txt, txt[:80])
g = Game(248, [("scout", False), ("combat", False), ("hunt", False)], free=False, march_s=200)
loop, done = run(g, 400)
started = [l for l in g.log if l.startswith("Task at ")]
check("248 stamina, the 2 tasks on their way, only the hunt free: the hunt goes (nothing else to do), then the claims and the new "
      "tasks go on (before, the bot only watched after the hunt)", g.hunt5 >= 1 and len(started) >= 4 and g.claimed >= 2
      and any(l.startswith("Task at ") for l in g.log[g.hunt_states[0][3]:]), f"hunt {g.hunt5}, started {len(started)}, claims {g.claimed}")
check("... a finished mission is claimed within seconds (it waited 20-30 s between looks before)", g.delays and max(g.delays) <= 12, str(g.delays[:5]))
g = Game(70, [("scout", False), ("scout", False), ("scout", False), ("hunt", False), ("hunt", False)], free=False, march_s=200)
g.m[3]["stars"], g.m[4]["stars"] = 2, 4
loop, done = run(g)
i_low = next(i for i, l in enumerate(g.log) if "under 50" in l)
check("the user's run: under 50 stamina it STOPS starting tasks and goes for the fans: the last Operation Hunt, the one with the "
      "most stars (4)", g.hunt5 == 1 and g.hunt_states[0][2] == 4 and g.hunt_states[0][0] < 50 and "the last Operation Hunt" in g.log[i_low]
      and not any(l.startswith("Task at ") for l in g.log[i_low:]), str(g.log[i_low:i_low + 3]))
check("... then only the claims of what is on its way, then it ends (it did not stop at 43 before)", done
      and "Exploration finished (under 50" in g.log[-1] and g.claimed >= 3 and g.rice < 50, str(g.log[-3:]))
g = Game(300, [("hunt", False), ("hunt", False), ("hunt", False), ("marker", False)], free=False, march_s=900)
for m, st in zip(g.m, (1, 3, 2)): m["stars"] = st
loop, done = run(g, 120)
check("several hunts (fans 0/1, 0/3, 0/2): ONE 'Attack 5 time(s)', on the one with the most stars (3), then every hunt is on its way",
      g.hunt5 == 1 and g.hunt_states[0][2] == 3 and all(m["busy"] or m["claim"] for m in g.m if m["kind"] == "hunt"), str(g.hunt_states))
g = Game(200, [("combat", False), ("scout", False), ("marker", False)], free=False); g.all_flagged = True
loop, done = run(g, 120)
check("every task has a green flag, yet the Tasks window shows Go: they are all started (the flag is not trusted)",
      sum(1 for l in g.log if l.startswith("Tasks: ") and l.endswith("-> Go")) >= 3, str([l for l in g.log if l.startswith("Tasks")][:4]))
b5 = load(); taps5, logs5 = [], []
b5.tap = lambda p, wait=1.5: taps5.append(tuple(p)); b5.log = logs5.append; b5.time.sleep = lambda x: None
lp5 = b5.ExplorationLoop(); lp5.expect_popup = 2000.0; lp5.mission_name = "Flying Thunder God Marker"
mid = [L("Flying Thunder God Marker", 780, 300, 300), L("Marker", 760, 920, 100, 36), L("Explore", 1700, 1000)]
left = [L("Flying Thunder God Marker", 140, 300, 300), L("Marker", 130, 920, 100, 36), L("Explore", 1700, 1000)]
for ls in (mid, left, left): lp5._on_popup(None, ls, 1000.0)
check("the user's video: the Marker window slides from the middle to the left - the bot taps only when the button stands still "
      "(one tap, on the left, not on the empty map where it was)", taps5 == [(180, 938)], str(taps5))
taps5.clear(); lp5 = b5.ExplorationLoop(); lp5.opened = (985, 451)
cl = OVER + [L("Tasks", 180, 112, 100, 34), L("Renegade Hunt", 1290, 228, 200, 32), L("Claim", 1350, 882, 90, 36)]
lp5._on_tasks(None, b5._exp_clean(cl), 1000.0)
check("Tasks with a Claim button (it was taken for 'already on its way'): Claim is pressed", taps5 == [(1395, 900)] and "-> Claim" in logs5[-1], str(logs5[-1:]))
taps5.clear(); lp5 = b5.ExplorationLoop(); lp5.opened = (985, 451)
go = OVER + [L("Tasks", 180, 112, 100, 34), L("Flying Thunder God Marker", 1210, 228, 400, 32), L("Go", 1370, 882, 50, 36)]
for i in range(4): lp5._on_tasks(None, b5._exp_clean(go), 1000.0 + i * 30)
check("Go pressed 3 times on the same task and it never starts (the user's endless loop): skipped for 10 minutes, orange in the log",
      taps5[:3] == [(1395, 900)] * 3 and taps5[3] == b5.EXP_TASKS_X and lp5._skipped({"x": 985, "y": 451}, 1200.0)
      and "did not start - skipped" in logs5[-1], str(logs5[-1:]))
taps5.clear(); lp5 = b5.ExplorationLoop(); lp5.expect_popup = 2000.0; lp5.mission_name = "Flying Thunder God Marker"
world_label = [L("Flying Thunder God", 700, 440, 200, 22), L("Marker", 765, 466, 70, 22), L("Operation Assault", 520, 420, 200, 22),
               L("Explore", 1700, 1000)]
lp5._on_popup(None, world_label, 1000.0); lp5._on_popup(None, world_label, 1001.0)
win = world_label + [L("Flying Thunder God Marker", 300, 230, 300), L("Marker", 418, 917, 100, 36)]
lp5._on_popup(None, win, 1002.0); lp5._on_popup(None, win, 1003.0)
check("the user's 7th run: the place name 'Flying Thunder God / Marker' on the world map is NOT the button - nothing is tapped "
      "until the window's own Marker button (bottom left) is there, then only that one", taps5 == [(468, 935)], str(taps5))
import tempfile as _tf
b6 = load(); logs6 = []; b6.log = logs6.append; b6.time.sleep = lambda x: None; d6 = _tf.mkdtemp(); b6.LOG_FILE = os.path.join(d6, "bot_log.txt")
b6.screenshot = lambda: Image.new("RGB", (1920, 1080))
def _boom(img): raise PermissionError(13, "The process cannot access the file because it is being used by another process")
b6.ocr_lines = _boom; lp6 = b6.ExplorationLoop()
r1, r2 = lp6.step(), lp6.step()
dbg = open(os.path.join(d6, "bot_debug.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(d6, "bot_debug.txt")) else ""
check("one failed OCR read does not stop Exploration: the window only says 'Huh? Still looking >.>' (white, once), the details go "
      "to bot_debug.txt", r1 and r2 and logs6 == ["Huh? Still looking >.>"] and "OCR read failed (PermissionError" in dbg, str(logs6[:2]))
try: lp6.step(); ex = ""
except SystemExit as e: ex = str(e)
check("... 3 in a row: it stops and says what the error was (not just 'install the language pack')", "3 times in a row" in ex
      and "being used by another process" in ex, ex[:120])
banner = [L("Sensory Exploration", 100, 20, 500, 50), L("Congratulations, [Indrål l]t- obtained", 600, 150, 700, 30), L("Stored Clues: 23/50", 1428, 200, 222, 30)]
check("the server banner 'Congratulations, [player] ...' over the map is NOT the reward window (it made the bot tap the bottom of the map)",
      b._exp_screen(banner) == "map" and b._exp_screen([L("Congratulations!", 760, 70, 400, 50)]) == "congrats", b._exp_screen(banner))
b7 = load(); logs7 = []; b7.tap = lambda p, wait=1.5: None; b7.log = logs7.append
lp7 = b7.ExplorationLoop(); lp7.opened = (500, 500)
lp7._on_tasks(None, [L("Tasks", 180, 112, 100, 34), L("Congratulations, [Indrål l]t-", 1100, 200, 500, 30),
                     L("Flying Thunder God Marker", 1210, 228, 400, 32), L("Go", 1370, 882, 50, 36)], 1000.0)
check("... and in the Tasks window the banner is not taken for the task name", logs7 == ["Tasks: Flying Thunder God Marker -> Go"], str(logs7))
b8 = load(); b8.log = lambda m: None; b8.tap = lambda p, wait=1.5: None; b8.time.sleep = lambda x: None
b8._exp_missions = lambda img: [dict(x=600, y=300, stars=2, claim=False, busy=False, hunt=False)]; asked = []
b8.ocr_box = lambda img, box, **kw: (asked.append((box, kw.get("white_text"))), [L("34", 1700, 50, 40, 30)])[1]
lp8 = b8.ExplorationLoop(); lp8.started = True; lp8.stamina = 60
lp8._on_map(Image.new("RGB", (1920, 1080)), [L("Sensory Exploration", 100, 20, 500, 50)], 1000.0)
check("the stamina not read on the whole screen (the user's 43 was missed): its corner is read alone, enlarged -> 34, under 50",
      asked == [(b8.EXP_STAMINA_BOX, True)] and lp8.stamina == 34 and lp8.finale is not None, f"{asked} {lp8.stamina}")
b9 = load(); seen9 = []
def _ocr9(pic, size=None):
    seen9.append(pic); return [L("130", 40 + 6 * 4, 40 + 18 * 4, 120, 80)]
b9.ocr_lines = _ocr9
got9 = b9._exp_stamina(b9.ocr_box(P("map_fans"), b9.EXP_STAMINA_BOX, white_text=True))
pic9 = seen9[0]; px = list(pic9.convert("L").getdata()); clean = sum(1 for v in px if v < 40 or v > 215) / len(px); cols = len(set(px))
dark = sum(1 for v in pic9.convert("L").getdata() if v < 128)
check("the stamina corner is cleaned before OCR: white digits -> black on white (only 2 colours), enlarged x4 with a white margin; "
      "the number comes back where it is on the screen", clean > 0.95 and 2000 < dark < 40000 and pic9.size == ((1840 - 1692) * 4 + 80, (96 - 30) * 4 + 80)
      and got9 == 130, f"{clean:.3f} clean, {dark} dark, {pic9.size}, {got9}")
b10 = load(); logs10, taps10 = [], []; b10.log = logs10.append; b10.tap = lambda p, wait=1.5: taps10.append(tuple(p)); b10.time.sleep = lambda x: None
restore = [L("Restore Stamina", 520, 320, 300, 40), L("Clear Ninja's Path chapters to earn Stamina supplies.", 660, 395, 600, 30),
           L("2/225", 925, 515, 80, 30), L("Use", 940, 725, 60, 36), L("Scout", 430, 920, 100, 36), L("Explore", 1700, 1000)]
lp10 = b10.ExplorationLoop(); lp10.expect_popup = 9e9; lp10.started = True
check("the user's run: 'Restore Stamina' (no stamina left) is its own screen, not the Scout window behind it", b10._exp_screen(restore) == "nostamina")
lp10._on_nostamina(None, restore, 1000.0)
check("... the bot closes it with its X (never 'Use': no stamina items), and knows it has 0 stamina", taps10 == [b10.EXP_RESTORE_X]
      and lp10.out_of_stamina and lp10.stamina == 0 and "Out of stamina" in logs10[0] and "Use" not in str(taps10), str(logs10))
b10._exp_missions = lambda img: [dict(x=600, y=300, stars=2, claim=False, busy=False, hunt=False)]
r = lp10._on_map(Image.new("RGB", (1920, 1080)), [L("Sensory Exploration", 100, 20, 500, 50), L("75", 1700, 50, 40, 30)], 1010.0)
check("... back on the map it starts nothing new (even if the number is misread as 75): claims only, then it ends",
      lp10.finale is not None and not any(l.startswith("Task at") for l in logs10), str(logs10[-1:]))
from PIL import ImageDraw as _D
reads = {n: b._exp_stamina_pixels(P(n)) for n in ("map_34", "map_225", "map_fans", "map_badges", "map_now", "map_user_overlay")}
check("the stamina read from the digits' own pixels (no OCR) on 6 real maps: 34, 225, 130, 215, 177, 253",
      [reads[n] for n in reads] == [(34, True), (225, True), (130, True), (215, True), (177, True), (253, True)], str(reads))
one = P("map_34"); _D.Draw(one).rectangle((1700, 50, 1715, 80), fill=(30, 30, 30))
check("... a single digit ('4': what Windows OCR missed, so the bot started with 4 stamina) is read too", b._exp_stamina_pixels(one) == (4, True),
      str(b._exp_stamina_pixels(one)))
odd = P("map_34"); _D.Draw(odd).rectangle((1700, 50, 1715, 80), fill=(30, 30, 30)); _D.Draw(odd).rectangle((1702, 56, 1714, 75), fill=(255, 255, 255))
check("... an unknown first digit of two (6, 8, 9 not seen yet) is guessed as 8x, never as 'under 50'", b._exp_stamina_pixels(odd) == (84, False),
      str(b._exp_stamina_pixels(odd)))
b11 = load(); logs11 = []; b11.log = logs11.append; b11.tap = lambda p, wait=1.5: None
b11.ocr_box = lambda *a, **k: []; b11._exp_missions = lambda img: []
lp11 = b11.ExplorationLoop(); r11 = lp11._on_map(one, [L("Sensory Exploration", 100, 20, 500, 50)], 1000.0)
check("the user's run: 4 stamina and OCR reads nothing -> it does not start ('Only 4 stamina')", r11 is False
      and logs11 == ["Only 4 stamina: Exploration needs more than 50 to start"], str(logs11))
check("the user's empty map (every task done, Stored Clues 0/50): no task found on it", b._exp_missions(P("map_empty")) == [])
b12 = load(); logs12 = []; b12.log = logs12.append; b12.tap = lambda p, wait=1.5: None; b12.time.sleep = lambda x: None
lp12 = b12.ExplorationLoop(); lp12.started = True
empty_lines = [L("Sensory Exploration", 100, 20, 500, 50), L("75", 1700, 50, 40, 30), L("50", 1590, 884, 30, 24),
               L("Sensitivity improved!", 1446, 935, 268, 42), L("Stored Clues: 0/50", 1428, 200, 222, 30)]
r1 = lp12._on_map(P("map_empty"), empty_lines, 1000.0); r2 = lp12._on_map(P("map_empty"), empty_lines, 1004.0)
check("... the bot says 'Exploration is finished - no tasks left on the map' and stops (it stood there before)", r1 is True and r2 is False
      and logs12[-1] == "Exploration is finished - no tasks left on the map", str(logs12[-2:]))
b13 = load(); logs13, taps13 = [], []; b13.log = logs13.append; b13.tap = lambda p, wait=1.5: taps13.append(tuple(p)); b13.time.sleep = lambda x: None
lp13 = b13.ExplorationLoop(); lp13.plan, lp13.opened = "hunt", (742, 633)
lp13._on_tasks(None, [L("Tasks", 180, 112, 100, 34), L("Operation Assault", 1250, 228, 300, 32), L("Go", 1370, 882, 50, 36)], 1000.0)
check("the user's mix-up: a purple icon taken for a hunt is 'Operation Assault' in the Tasks window -> a normal task, that spot is "
      "no hunt any more", lp13.plan is None and lp13.not_hunt == [(742, 633)] and "is not an Operation Hunt" in logs13[0], str(logs13))
assault = [L("Operation Assault", 140, 300, 300), L("Assault", 418, 917, 100, 36), L("Explore", 1700, 1000)]
lp13._on_popup(None, assault, 1001.0); lp13._on_popup(None, assault, 1002.0)
check("... in its window it presses Assault (not 'Attack 5 time(s)')", taps13[-1] == (468, 935) and logs13[-1] == "Operation Assault -> Assault", str(logs13[-1:]))
lp14 = b13.ExplorationLoop(); lp14.plan, lp14.expect_popup, lp14.mission_name = "hunt", 9e9, "a mission"
lp14._on_popup(None, assault, 1001.0); lp14._on_popup(None, assault, 1002.0)
check("... even when the name was not read: no 'Attack 5' but an Assault button -> Assault", logs13[-1] == "a mission -> Assault", str(logs13[-1:]))
b13._exp_missions = lambda img: [dict(x=744, y=631, stars=3, claim=False, busy=False, hunt=True)]
lp13.started, lp13.stamina = True, 200; logs13.clear()
lp13._on_map(Image.new("RGB", (1920, 1080)), [L("Sensory Exploration", 100, 20, 500, 50), L("200", 1700, 50, 60, 30)], 1100.0)
check("... next time that spot is opened as a normal task (in reading order), not kept for the hunt", logs13 and logs13[-1].startswith("Task at 744,631"), str(logs13))
import subprocess as _sp
b3 = load(); _real_run = b3.subprocess.run
def _fake_ps(cmd, **kw):                                       # Windows OCR answering with a byte that is not UTF-8 (0x86, as on the user's PC)
    return _real_run([sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'1300\\t220\\t300\\t40\\tRenegade Hunt\\n1360\\t880\\t60\\t40\\tGo \\x86\\n')"], **kw)
b3.subprocess.run = _fake_ps
try:
    got_ocr = b3.ocr_lines(Image.new("RGB", (1920, 1080))); err = ""
except Exception as e:                                         # noqa: BLE001
    got_ocr, err = [], type(e).__name__
check("an odd byte in the OCR answer (UnicodeDecodeError on the user's PC) no longer stops the mode: the lines are still read",
      [l["text"][:2] for l in got_ocr] == ["Re", "Go"] and b3._exp_screen(got_ocr + [L("Tasks", 170, 110)]) == "tasks", err or str(got_ocr))
check("... every adb / OCR text answer is decoded with errors='replace'", "_OCR_PS1" in open(os.path.join(WBT, "bot.py")).read()
      and all('errors="replace"' in ln for ln in open(os.path.join(WBT, "bot.py")).read().splitlines() if __import__("re").search(r"(?<![\w])text=True", ln)))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
