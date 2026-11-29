import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""adb.exe that cannot be started for a moment (PermissionError: [WinError 5] Access is denied, from a user's crash).  Expected: 'N/N checks passed'.
Usage: python3 adb_test.py [path of another bot.py to compare, e.g. the old one: the crash is reproduced on it]"""
import os, sys, subprocess, types, importlib.util, time
sys.path.insert(0, WBT)
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES", "BOT_WB_RETURN"): os.environ.pop(k, None)
    sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("ab" + str(abs(hash(path))) + str(time.time()), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
DENIED = lambda: PermissionError(13, "Access is denied")            # str(e) = "[WinError 5] Access is denied" on Windows
def rigged(b, fails, error=DENIED):
    """subprocess.run that raises `error()` the first `fails` times (None = always), then answers like adb."""
    st = {"calls": 0, "logs": [], "clock": 1000.0}
    b.time.time = lambda: st["clock"]; b.time.sleep = lambda s: st.__setitem__("clock", st["clock"] + s)
    b.log = lambda m: st["logs"].append(m); b.ADB = "adb"
    def run(cmd, **kw):
        st["calls"] += 1
        if fails is None or st["calls"] <= fails: raise error()
        return subprocess.CompletedProcess(cmd, 0, b"" if not kw.get("text") else "ok", b"" if not kw.get("text") else "")
    b.subprocess.run = run
    return st
new = os.path.join(WBT, "bot.py"); old = sys.argv[1] if len(sys.argv) > 1 else None
if old:
    b = load(old); st = rigged(b, None)
    try: b.adb("shell", "wm", "size"); crashed = False
    except PermissionError: crashed = True
    check("the OLD bot crashes with the PermissionError (the user's traceback)", crashed)
b = load(new); st = rigged(b, 2)
r = b.adb("shell", "wm", "size")
check("two refusals in a row, then it works: the call succeeds, nothing crashes", r.returncode == 0 and st["calls"] == 3, f"{st['calls']} tries")
check("the log says it once, and when it works again", st["logs"] == ["Could not start adb.exe (Access is denied) - trying again", "adb.exe starts again"], str(st["logs"]))
b = load(new); st = rigged(b, None)
r = b.adb("shell", "wm", "size")
check("adb.exe never starts: adb() answers 'could not be started' (return code 1) instead of crashing", r.returncode == 1 and "could not be started (Access is denied)" in r.stderr and st["calls"] == 5, f"{st['calls']} tries | {r.stderr}")
check("... and the log does not repeat itself on every try", sum("Could not start adb.exe" in l for l in st["logs"]) == 1)
check("the screenshot gives None, not an exception", b._screenshot_once() is None)
b = load(new); st = rigged(b, None, error=lambda: FileNotFoundError(2, "The system cannot find the file specified"))
check("a missing adb.exe (FileNotFoundError) is handled the same way", b.adb("devices").returncode == 1 and "cannot find the file" in b._adb_error)
b = load(new); st = rigged(b, 0)
b.subprocess.run = lambda cmd, **kw: (_ for _ in ()).throw(subprocess.TimeoutExpired(cmd, 20))
check("a timeout is still answered as before ('adb timed out')", "timed out" in b.adb("shell", "x").stderr)
# the watchdog: refusals for 30 s -> warning that names adb.exe; for 5 minutes -> stop with the antivirus advice
b = load(new); st = rigged(b, None); said = []
b.screenshot_calls = 0
msgs = []
try:
    for _ in range(200):
        b.screenshot()
        st["clock"] += 1
except SystemExit as e:
    msgs.append(str(e))
warn = [l for l in st["logs"] if l.startswith("Cannot read the screen for")]
check("after 30 s the log says adb.exe cannot be started (not 'is MuMu still running?')", warn and "adb.exe cannot be started (Access is denied)" in warn[0], str(warn[:1]))
check("after 5 minutes it stops with a clear message that names the antivirus and the fix", msgs and msgs[0].startswith("adb.exe could not be started for 5 minutes (Access is denied)") and "exclusions" in msgs[0], str(msgs)[:150])
# START: the connect call
b = load(new); st = rigged(b, None); b.find_adb = lambda: "adb"
try: b.main(); out = "no exit"
except SystemExit as e: out = str(e)
check("START with adb.exe blocked: a clear message, no traceback", out.startswith("adb.exe could not be started (Access is denied)") and "antivirus" in out, out[:120])
# the window colours the new lines
sys.path.insert(0, WBT)
import tkstrict; tk, mb = tkstrict.make_modules()
import gui
cl = gui.classify_line
check("window colours: 'Could not start adb.exe' orange, 'adb.exe could not be started for 5 minutes' red",
      cl("[10:00:00] Could not start adb.exe (Access is denied) - trying again") == "warn" and cl("adb.exe could not be started for 5 minutes (Access is denied). An antivirus ...") == "error")
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
