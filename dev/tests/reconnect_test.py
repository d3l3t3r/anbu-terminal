import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""The ADB server is restarted (taskkill /f /im adb.exe) and forgets the emulator: the bot must connect again by itself.
Expected: 'N/N checks passed'.   Usage: python3 reconnect_test.py [another bot.py to compare, e.g. the old one: it never recovers]"""
import os, sys, subprocess, importlib.util, time
sys.path.insert(0, WBT)
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES"): os.environ.pop(k, None)
    sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("rc" + str(abs(hash(path))) + str(time.time()), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
W = H = 100
RAW = W.to_bytes(4, "little") + H.to_bytes(4, "little") + (1).to_bytes(4, "little") + bytes(W * H * 4)       # a 12 byte header + RGBA pixels
def world(b):
    """A fake adb: `known` = the ADB server knows the emulator; `mumu` = MuMu Player is really running."""
    w = {"known": True, "mumu": True, "connects": 0, "logs": [], "clock": 1000.0, "ok_out": "connected to 127.0.0.1:16384\n"}
    b.time.time = lambda: w["clock"]; b.time.sleep = lambda s: w.__setitem__("clock", w["clock"] + s); b.log = lambda m: w["logs"].append(m); b.ADB = "adb"
    def run(cmd, **kw):
        if "connect" in cmd:
            w["connects"] += 1
            if w["mumu"]:
                w["known"] = True
                return subprocess.CompletedProcess(cmd, 0, w["ok_out"] if kw.get("text") else w["ok_out"].encode(), "")
            return subprocess.CompletedProcess(cmd, 0, "cannot connect to 127.0.0.1:16384: No connection could be made", "")
        if w["known"] and w["mumu"]:
            return subprocess.CompletedProcess(cmd, 0, RAW if cmd[-1] == "screencap" else b"", b"")
        return subprocess.CompletedProcess(cmd, 1, b"", b"error: device '127.0.0.1:16384' not found")
    b.subprocess.run = run
    return w
def look(b, w, seconds, step=0.5):
    """screenshot() every `step` s for `seconds`; returns [(time since start, got an image)]"""
    out, t0 = [], w["clock"]
    while w["clock"] - t0 < seconds:
        w["clock"] += step
        out.append((round(w["clock"] - t0, 1), b.screenshot() is not None))
    return out
new = os.path.join(WBT, "bot.py"); old = sys.argv[1] if len(sys.argv) > 1 else None
if old:
    b = load(old); w = world(b); look(b, w, 5); w["known"] = False
    res = look(b, w, 120)
    check("the OLD bot never recovers after the ADB server is restarted (and never runs adb connect again)", not any(ok for _, ok in res) and w["connects"] == 0, f"{w['connects']} connects in 120 s")
b = load(new); w = world(b)
res = look(b, w, 5); check("normal: every look gives an image", all(ok for _, ok in res))
w["known"] = False                                                            # taskkill /f /im adb.exe: the new server is empty
res = look(b, w, 20)
first_ok = next((t for t, ok in res if ok), None)
check("after the restart the bot connects again by itself and sees the screen within 5 seconds", first_ok is not None and first_ok <= 5.0, f"first image {first_ok} s after the restart")
check("the log says it once and says it worked", w["logs"] == ["Lost the connection to MuMu Player - connecting again (127.0.0.1:16384)", "Connected to MuMu Player again (127.0.0.1:16384)"], str(w["logs"]))
check("one reconnect was enough, and the 'Cannot read the screen for 30 s' warning never appeared", w["connects"] == 1 and not any("Cannot read" in l for l in w["logs"]))
check("raw screenshots keep working (no switch to the slow PNG way)", b._raw_failures == 0 and not any("Raw screenshots" in l for l in w["logs"]))
w["known"] = False; w["logs"].clear(); res = look(b, w, 10)
check("a second restart later is handled the same way", any(ok for _, ok in res) and w["logs"][-1].startswith("Connected to MuMu Player again"))
# MuMu Player is really closed
b = load(new); w = world(b); look(b, w, 3); w["known"] = False; w["mumu"] = False
try:
    for _ in range(1000):
        w["clock"] += 0.5; b.screenshot()
    ended = None
except SystemExit as e: ended = str(e)
check("MuMu really closed: it stops after 5 minutes with the same message as before", ended and ended.startswith("Cannot read the screen for 5 minutes. Is MuMu Player still running?"), str(ended)[:90])
check("... trying to connect again only every 10 seconds (about 30 times in 5 minutes, not hundreds)", 25 <= w["connects"] <= 33, f"{w['connects']} connects")
check("... and the log says 'Lost the connection' once, plus the 30 s warnings", sum("Lost the connection" in l for l in w["logs"]) == 1 and any(l.startswith("Cannot read the screen for 30 s") for l in w["logs"]), str([l[:50] for l in w["logs"]][:4]))
# adb.exe itself cannot start: no reconnect tries (they could not start either; that case has its own message)
b = load(new); w = world(b); tries = []
def refuse(cmd, **kw): raise PermissionError(13, "Access is denied")
b.subprocess.run = refuse; b._reconnect = lambda: tries.append(1) or False
res = look(b, w, 15)
check("adb.exe that cannot be started: no reconnect attempts", tries == [] and not any(ok for _, ok in res))
# what counts as connected
b = load(new); w = world(b)
for text, want in (("connected to 127.0.0.1:16384", True), ("already connected to 127.0.0.1:16384", True), ("failed to connect to '127.0.0.1:16384'", False),
                   ("cannot connect to 127.0.0.1:16384: No connection could be made", False), ("", False)):
    w["clock"] += 100; w["mumu"] = True; w["ok_out"] = text
    b.subprocess.run = lambda cmd, t=text, **kw: subprocess.CompletedProcess(cmd, 0, t if kw.get("text") else t.encode(), "")
    check(f"adb connect says '{text or '(nothing)'}' -> {'connected' if want else 'not connected'}", b._reconnect() is want)
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
