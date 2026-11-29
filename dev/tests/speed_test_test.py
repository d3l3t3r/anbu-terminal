import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""Minor 3: the 'speed' tool must not hang when adb freezes (every call has ADB_TIMEOUT).  Expected: 'N/N checks passed'.
Usage: python3 speed_test_test.py [path of the old bot.py: the hang is reproduced on it]"""
import os, sys, subprocess, importlib.util, time
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES", "BOT_WB_RETURN"): os.environ.pop(k, None)
    sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("sp" + str(abs(hash(path))) + str(time.time()), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
def rigged(b, mode):
    """mode 'freeze': adb never answers (a call without timeout would hang: counted as a hang); 'ok': answers at once;
    'denied': adb.exe cannot be started."""
    st = {"calls": [], "logs": [], "hung": 0}
    b.log = lambda m: st["logs"].append(m); b.ADB = "adb"; b.time.sleep = lambda s: None
    def run(cmd, **kw):
        st["calls"].append(kw.get("timeout"))
        if mode == "denied": raise PermissionError(13, "Access is denied")
        if mode == "freeze":
            if kw.get("timeout") is None:
                st["hung"] += 1; return subprocess.CompletedProcess(cmd, 0, b"", b"")    # would hang forever in real life
            raise subprocess.TimeoutExpired(cmd, kw["timeout"])
        return subprocess.CompletedProcess(cmd, 0, "" if kw.get("text") else b"", "" if kw.get("text") else b"")
    b.subprocess.run = run
    return st
new = os.path.join(WBT, "bot.py"); old = sys.argv[1] if len(sys.argv) > 1 else None
if old:
    b = load(old); st = rigged(b, "freeze"); b.speed_test()
    check("the OLD speed tool calls adb without a timeout (hangs when adb freezes)", st["hung"] > 0, f"{st['hung']} calls without timeout")
b = load(new); st = rigged(b, "freeze"); b.speed_test()
check("frozen adb: no call without a timeout", st["hung"] == 0 and all(t == b.ADB_TIMEOUT for t in st["calls"]), str(st["calls"]))
check("frozen adb: the tool stops after the first call that times out", len(st["calls"]) == 1, f"{len(st['calls'])} calls")
check("frozen adb: the log says why and what to do", any(l.startswith("Speed test stopped: adb timed out after 20 s") and "Restart MuMu Player" in l for l in st["logs"]), str(st["logs"]))
b = load(new); st = rigged(b, "denied"); b.speed_test()
check("adb.exe cannot start: the tool stops with a message, no traceback", any("Speed test stopped: adb.exe could not be started" in l for l in st["logs"]), str(st["logs"][-1:]))
b = load(new); st = rigged(b, "ok"); b.speed_test()
check("adb answers: the three measurements are logged as before", sum("on average" in l for l in st["logs"]) == 2 and any("Raw screenshot: not usable" in l for l in st["logs"]) and not any("stopped" in l for l in st["logs"]), str(st["logs"]))
check("adb answers: every call has the timeout", all(t == b.ADB_TIMEOUT for t in st["calls"]), str(st["calls"]))
print(f"{sum(R)}/{len(R)} checks passed")
