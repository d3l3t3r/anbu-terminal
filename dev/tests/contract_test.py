import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""The launcher contract: adb.exe starts with its own folder as the working directory, and no file goes to the system temp folder.
Expected: 'N/N checks passed'.   Usage: python3 contract_test.py [another bot.py to compare, e.g. the old one]"""
import os, sys, re, ast, subprocess, importlib.util, time, tempfile, shutil
sys.path.insert(0, WBT)
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path):
    for k in ("BOT_HERO_TAPS", "BOT_BOSS_TIMES"): os.environ.pop(k, None)
    sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("ct" + str(abs(hash(path))) + str(time.time()), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
def capture(b):
    seen = []
    b.subprocess.run = lambda cmd, **kw: (seen.append((cmd, kw)), subprocess.CompletedProcess(cmd, 0, "ok", ""))[1]
    return seen
new = os.path.join(WBT, "bot.py"); old = sys.argv[1] if len(sys.argv) > 1 else None
adbdir = tempfile.mkdtemp(prefix="mumu_shell_")
if old:
    b = load(old); seen = capture(b); b.ADB = os.path.join(adbdir, "adb.exe"); b.adb("devices")
    check("the OLD bot starts adb.exe without cwd (it inherits app\\)", "cwd" not in seen[-1][1] or seen[-1][1]["cwd"] is None)
b = load(new); seen = capture(b)
b.ADB = os.path.join(adbdir, "adb.exe"); b.adb("devices")
check("adb.exe is started with cwd = the folder of adb.exe (the MuMu Player folder)", seen[-1][1].get("cwd") == adbdir, str(seen[-1][1].get("cwd")))
b._run_adb(["connect", "127.0.0.1:16384"], capture_output=True, text=True, timeout=5)
check("... also for 'adb connect' (the call that starts the ADB server)", seen[-1][1].get("cwd") == adbdir)
b.ADB = os.path.join(adbdir, "no_such_folder", "adb.exe"); b.adb("devices")
check("a folder that does not exist is not passed (no crash)", seen[-1][1].get("cwd") is None)
b.ADB = "adb"; b.adb("devices")
check("a bare 'adb' (found on PATH) has no folder to use: cwd is not set", seen[-1][1].get("cwd") is None)
b.ADB = os.path.join(adbdir, "adb.exe"); b._run_adb(["devices"], cwd="/tmp")
check("a caller can still choose another cwd explicitly", seen[-1][1].get("cwd") == "/tmp")
src = open(new, encoding="utf-8").read(); tree = ast.parse(src)
bad = []
for n in ast.walk(tree):
    if isinstance(n, ast.Call) and getattr(getattr(n.func, "value", None), "id", "") == "subprocess" and getattr(n.func, "attr", "") in ("run", "Popen"):
        if n.args and isinstance(n.args[0], ast.List) and n.args[0].elts and getattr(n.args[0].elts[0], "id", "") == "ADB":
            if not any(k.arg == "cwd" or k.arg is None for k in n.keywords): bad.append(n.lineno)
check("every place that starts adb.exe passes cwd (or goes through _run_adb, which sets it)", not bad and 'kwargs.setdefault("cwd", _adb_cwd())' in src, str(bad))
# OCR: the files go next to bot.py
b = load(new); botdir = os.path.dirname(new); shutil.rmtree(os.path.join(botdir, "_tmp"), ignore_errors=True)
calls = []
def boom(): raise AssertionError("the system temp folder was used")
tempfile.gettempdir = boom
b.subprocess.run = lambda cmd, **kw: (calls.append(cmd), subprocess.CompletedProcess(cmd, 0, "10\t20\t30\t40\tSage Mode\n", ""))[1]
from PIL import Image
try: out = b.ocr_lines(Image.new("RGB", (64, 64))); err = None
except AssertionError as e: out, err = None, str(e)
tmpdir = os.path.join(botdir, "_tmp")
ps1 = [a for a in (calls[-1] if calls else []) if str(a).endswith(".ps1")]
check("OCR does not touch the system temp folder", err is None, str(err))
check("OCR files are in the _tmp folder next to bot.py (bot_ocr.ps1 and bot_ocr_1.bmp)", sorted(os.listdir(tmpdir)) == ["bot_ocr.ps1", "bot_ocr_1.bmp"] and ps1 and os.path.dirname(ps1[0]) == tmpdir, str(ps1))
check("OCR still reads the answer", out and out[0]["text"] == "Sage Mode")
check("bot.py no longer mentions tempfile or the temp folder", "tempfile" not in src and "gettempdir" not in src and "%TEMP%" not in src)
shutil.rmtree(tmpdir, ignore_errors=True)
g = open(WBT + "/gui.py", encoding="utf-8").read()
check("Help: the MuMu Player folder is described without a fixed folder name", "Add the whole MuMu Player folder" not in g and "inside C:" in g and not re.search(r"(?<!\\)MuMuPlayer", g))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
