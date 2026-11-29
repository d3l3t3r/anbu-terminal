import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""Performance and log clean-up: ONE adb shell for all taps (TapShell), the screenshot orientation remembered (_cands), Leaf Village
Defense found by its label on a scrolled map, friendly place names and one result-line format.  Expected: 'N/N checks passed'.
Usage: python3 perf_test.py [old bot.py: one adb.exe per tap is reproduced on it]"""
import sys, os, time, threading, subprocess, importlib.util
sys.path.insert(0, WBT)
from PIL import Image
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path, env=None):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES", "BOT_WB_RETURN", "BOT_POTATO"): os.environ.pop(k, None)
    for k, v in ({"BOT_BOSS_TIMES": ""} | (env or {})).items(): os.environ[k] = v
    sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("p" + str(time.time()), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
NEW = os.path.join(WBT, "bot.py"); OLD = sys.argv[1] if len(sys.argv) > 1 else None

class FakeShell:
    """adb shell: runs each line it gets ('cmd; echo marker'), answers the marker after `delay` s; dies after `die_after` lines."""
    started = 0
    def __init__(self, cmd, delay=0.01, die_after=None, **kw):
        FakeShell.started += 1; self.cmd, self.kw, self.delay, self.die_after = cmd, kw, delay, die_after
        self.got, self.out, self.dead, self.cv = [], [], False, threading.Condition()
        me = self
        class In:
            def write(s, t):
                if me.dead: raise BrokenPipeError()
                for line in t.splitlines():
                    me.got.append(line); cmd_, marker = line.rsplit("; echo ", 1)
                    if me.die_after is not None and len(me.got) > me.die_after: me.dead = True; me._put(None); return
                    threading.Timer(me.delay, me._put, (marker,)).start()
            def flush(s): pass
        class Out:
            def __iter__(s):
                while True:
                    with me.cv:
                        while not me.out: me.cv.wait()
                        v = me.out.pop(0)
                    if v is None: return
                    yield v + "\n"
        self.stdin, self.stdout = In(), Out()
    def _put(self, v):
        with self.cv: self.out.append(v); self.cv.notify()
    def poll(self): return 1 if self.dead else None
    def kill(self): self.dead = True; self._put(None)

if OLD:
    o = load(OLD); calls = []
    o.subprocess.run = lambda cmd, **k: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", ""); o.ADB = "adb"
    for i in range(10): o._press(100 + i, 200, 60)
    check("the OLD bot starts one adb.exe per tap (10 taps = 10 processes)", len(calls) == 10, str(len(calls)))

b = load(NEW); runs = []
b.ADB = "adb"; b.subprocess.run = lambda cmd, **k: runs.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")
shells = []
b.subprocess.Popen = lambda cmd, **k: shells.append(FakeShell(cmd, **k)) or shells[-1]
for i in range(10): b._press(100 + i, 200, 60)
check("10 taps = ONE adb shell, no extra adb.exe", len(shells) == 1 and not runs and len(shells[0].got) == 10, f"{len(shells)} shells, {len(runs)} runs")
check("... started with cwd = adb's folder (launcher contract)", "cwd" in shells[0].kw and shells[0].cmd[:3] == ["adb", "-s", b.DEVICE] and shells[0].cmd[3] == "shell")
check("... each tap is the same input swipe as before", shells[0].got[0].startswith("input swipe 100 200 100 200 60; echo __anbu"))
# no pile-up: a slow device (0.2 s per tap) and 3 threads tapping: every call waits for its own marker
b = load(NEW); b.ADB = "adb"; shells = []
b.subprocess.Popen = lambda cmd, **k: shells.append(FakeShell(cmd, delay=0.2, **k)) or shells[-1]
t0 = time.monotonic(); th = [threading.Thread(target=lambda: [b._press(1, 1, 50) for _ in range(3)]) for _ in range(3)]
[t.start() for t in th]; [t.join() for t in th]; took = time.monotonic() - t0
check("taps never pile up: each waits until the device ran it (9 taps x 0.2 s, 3 threads = ~1.8 s)", 1.6 <= took < 3.5 and len(shells[0].got) == 9, f"{took:.2f} s")
# the shell dies: started again; 3 failures in a row -> one adb call per tap for 60 s
b = load(NEW); b.ADB = "adb"; shells = []; runs = []
b.subprocess.run = lambda cmd, **k: runs.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")
b.subprocess.Popen = lambda cmd, **k: shells.append(FakeShell(cmd, die_after=2, **k)) or shells[-1]
for i in range(6): b._press(5, 5, 50)
check("a shell that ends is started again by itself; the lost tap goes through adb.exe", len(shells) >= 2 and len(runs) >= 1, f"{len(shells)} shells, {len(runs)} runs")
b = load(NEW); b.ADB = "adb"; runs = []
b.subprocess.run = lambda cmd, **k: runs.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")
def broken(cmd, **k): raise FileNotFoundError("adb")
b.subprocess.Popen = broken
for i in range(8): b._press(5, 5, 50)
check("adb shell cannot start at all: every tap still goes through (one adb.exe each), no crash", len(runs) == 8 and b._taps.off_until > time.time())

# orientation: a portrait screenshot is turned the right way once two looks agree, then only that way is used
b = load(NEW)
land = Image.open("/tmp/uploads_fx/1793715998819_image.png").convert("RGB").resize((1920, 1080)); port = land.rotate(-90, expand=True)   # a fight
c1 = b._cands(port); c2 = b._cands(port); c3 = b._cands(port)
check("portrait screenshots: both ways for the first looks, then ONE (the right one)", len(c1) == 2 and len(c3) == 1 and b._battle_ui_visible(c3[0])
      and b._orient["angle"] == 90, f"{len(c1)}, {len(c2)}, {len(c3)}, angle {b._orient['angle']}")
t = time.perf_counter(); [b._squad_state(b._cands(port), None) for _ in range(5)]; one = (time.perf_counter() - t) / 5
b._orient["angle"] = None; b._orient["votes"] = {90: 0, -90: 0}
blank = Image.new("RGB", (1080, 1920), (5, 5, 5)); t = time.perf_counter(); [b._squad_state(b._cands(blank), None) for _ in range(5)]; both = (time.perf_counter() - t) / 5
check("... a look costs about half as much afterwards", one < both * 0.8, f"{one*1000:.0f} ms vs {both*1000:.0f} ms")
check("landscape screenshots are used as they are", b._cands(land) == [land])

# Leaf Village Defense by its label (the map can open scrolled), the fixed pages as before without OCR
b = load(NEW); taps = []; b.tap = lambda p, wait=1.5: taps.append(tuple(p)); b.log = lambda m: None
mid = Image.open("/tmp/wind/realm_mid.png").convert("RGB"); b.screenshot = lambda: mid
b.ocr_lines = lambda img: [{"text": "Leaf Village Defense", "x": 1170, "y": 835, "w": 290, "h": 36}]
b.close_offer_popup = lambda: None
b.home_to_leaf_defense()
check("World Boss, map scrolled: Leaf Village Defense is opened where its label is (no page arrow)", taps == [b.HOME_REALM_ADVENTURE, (1315, 743)], str(taps))
taps.clear(); b.ocr_lines = lambda img: []
b.home_to_leaf_defense()
check("... label not read: the usual pages (Realm Adventure, next page, Leaf Village Defense)", taps == [b.HOME_REALM_ADVENTURE, b.REALM_NEXT_PAGE, b.REALM_LEAF_DEFENSE], str(taps))

# the log: names the player knows, the real boss time, one result format
b = load(NEW, {"BOT_WB_RETURN": "callwind"}); logs = []; b.log = lambda m: logs.append(m)
check("place names in the log: callwind -> Call of the Wind, weekly -> Weekly Assault, tworld -> Tsukuyomi World",
      (b.place_name("callwind"), b.place_name("weekly"), b.place_name("tworld")) == ("Call of the Wind", "Weekly Assault", "Tsukuyomi World"))
class S:
    def due(self): return (21, 59)
b.world_boss_routine = lambda *a: None; b.wb_check(S(), {}, [])
check("the World Boss line shows the boss time (22:00), not the early start", logs == ["World Boss at 22:00 - leaving the mode now"], str(logs))
logs.clear(); b.log_result("Victory", "arrow"); b.log_result("Victory", "arrow"); b.log_result("Stage Failed", "Challenge Again")
check("one result format: 'Victory (#2) -> arrow', 'Stage Failed (#1) -> Challenge Again'", logs[1:] == ["Victory (#2) -> arrow", "Stage Failed (#1) -> Challenge Again"])
src = open(NEW, encoding="utf-8").read()
check("no '[n victories, m fails]' tails left in the result lines", "victories, {self.fails} fails]" not in src)
import glob as _glob, random as _random
b = load(NEW)
def slow_count(img, box, cond):                                 # the old way: cond asked for every pixel
    w, h = img.size; sx, sy = w / 1920, h / 1080; px = img.load(); n = 0
    for y in range(int(box[1] * sy), int(box[3] * sy)):
        for x in range(int(box[0] * sx), int(box[2] * sx)):
            if cond(*px[x, y]): n += 1
    return n / (sx * sy)
pics = [Image.open(f).convert("RGB") for f in sorted(_glob.glob("/tmp/*/*.png"))[:30] if not f.startswith("/tmp/wbt")]
pics.append(pics[0].resize((1280, 720)))                       # a smaller screen too (scaled boxes)
_random.seed(7); same = True; t_new = t_old = 0.0
for im in pics:
    for _ in range(6):
        x0, y0 = _random.randint(0, 1700), _random.randint(0, 900)
        box = (x0, y0, x0 + _random.randint(5, 220), y0 + _random.randint(5, 180))
        cond = lambda r, g, b: r > 150 and g < 200 and b > r - 20
        t = time.perf_counter(); a1 = b._count(im, box, cond); t_new += time.perf_counter() - t
        t = time.perf_counter(); a2 = slow_count(im, box, cond); t_old += time.perf_counter() - t
        same = same and abs(a1 - a2) < 1e-6
check(f"_count (most of the bot's CPU on every look) asks once per colour: exactly the same numbers on {len(pics) * 6} boxes", same and len(pics) > 20)
check("... and it is faster than asking every pixel", t_new < t_old, f"{t_new * 1000:.0f} ms vs {t_old * 1000:.0f} ms")
navy_s = lambda r, g, b: r < 90 and g < 100 and 70 < b < 170 and b > r + 15
navy_a = lambda r, g, b: r < 70 and g < 80 and 70 < b < 150
bad = []
for i, im in enumerate(pics):                                   # a cheap gate may say "no" only when the full test says "no" too
    if b._sampled(im, 300, 1560, (100, 120, 140), navy_s) < 0.4 and b._count(im, (300, 90, 1560, 150), navy_s) >= 50000: bad.append(("stat", i))
    if b._sampled(im, 280, 1500, (105, 122, 140), navy_a) < 0.35 and b._count(im, (280, 95, 1500, 150), navy_a) >= 40000: bad.append(("app", i))
navy = Image.new("RGB", (1920, 1080), (40, 50, 120))
src_b = open(NEW, encoding="utf-8").read()
check("the offer's X gate counts the same centre box the full test needs 150 of (gate: 100)", "cx - 12, cy - 12, cx + 13, cy + 13" in src_b)
check("cheap gates (Statistics, Application List) never hide a screen the full test would see; a navy screen passes them",
      not bad and b._sampled(navy, 300, 1560, (100, 120, 140), navy_s) == 1.0, str(bad))
b = load(NEW, {"BOT_POTATO": "1"}); looks = []
b._screenshot_once = lambda: (looks.append(time.monotonic()), Image.new("RGB", (1920, 1080), (90, 60, 40)))[1]
for _ in range(3): b.screenshot()
gaps = [round(looks[i + 1] - looks[i], 2) for i in range(len(looks) - 1)]
check("Potato PC mode (BOT_POTATO=1): at most one look per second", b.POTATO and all(g >= 0.95 for g in gaps), str(gaps))
b = load(NEW); looks.clear(); b._screenshot_once = lambda: (looks.append(time.monotonic()), Image.new("RGB", (1920, 1080), (90, 60, 40)))[1]
for _ in range(3): b.screenshot()
check("... without it: no wait at all", not b.POTATO and looks[-1] - looks[0] < 0.3)
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
