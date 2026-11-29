"""ALL suites in one command, in parallel, compact output (about 2-3 minutes).
    python3 dev/tests/run_tests.py [bot.py] [gui.py]        (defaults: the bot.py and gui.py two folders up)
Expands the JPEG fixtures of data/ into the PNG layout the suites expect (once), gives every suite its own work folder /tmp/wbt_<name>
and prints one line per suite. Exit code 1 if anything fails."""
import glob, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
BOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "bot.py")
GUI = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(ROOT, "gui.py")
SUITES = [("final_qa.py", 280, []), ("gui_suite.py", 200, ["gui.py"]), ("ranked_test.py", 150, []), ("victory_watch_test.py", 150, []), ("vloop.py", 150, []),
          ("log_test.py", 120, []), ("tw_test.py", 120, []), ("tw_clear.py", 120, []), ("fight_count_test.py", 120, []), ("adb_test.py", 120, []),
          ("reconnect_test.py", 90, []), ("wb_late_test.py", 60, []), ("contract_test.py", 60, []), ("speed_test_test.py", 60, []), ("squad_test.py", 150, []), ("squad_loop_test.py", 150, []), ("wb_squad_test.py", 200, []), ("wind_test.py", 200, []), ("perf_test.py", 120, []), ("explore_test.py", 150, []), ("ocr_shell_test.py", 120, []), ("low_power_test.py", 120, []), ("wind_exit_test.py", 60, []), ("beast_test.py", 90, []), ("wind_wb_test.py", 60, []), ("static_check.py", 60, [])]

def expand():
    for jpg in glob.glob(DATA + "/**/*.jpg", recursive=True):
        rel = os.path.relpath(jpg, DATA)
        dst = "/tmp/uploads_fx/" + os.path.basename(jpg)[:-4] + ".png" if rel.startswith("uploads") else "/tmp/" + rel[:-4] + ".png"
        if not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            Image.open(jpg).convert("RGB").save(dst, "PNG")

def run(suite):
    name, limit, args = suite
    work = "/tmp/wbt_" + name[:-3]
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    for f in glob.glob(HERE + "/*.py"):
        shutil.copy(f, work)
    shutil.copy(BOT, os.path.join(work, "bot.py"))
    shutil.copy(GUI, os.path.join(work, "gui.py"))
    shutil.copy(os.path.join(DATA, "naruto_config.txt"), os.path.join(work, "naruto_config.txt"))
    shutil.copy(os.path.join(ROOT, "dev", "versions", "bot_released-1.2.0.py"), os.path.join(work, "bot_vold.py"))     # vloop compares with the released detector
    t0 = time.time()
    try:
        out = subprocess.run([sys.executable, "-W", "ignore", name, *args], cwd=work, env={**os.environ, "WBT": work, "PYTHONWARNINGS": "ignore"},
                             capture_output=True, text=True, timeout=limit)
        text = out.stdout + out.stderr
    except subprocess.TimeoutExpired:
        text = "FAIL timeout"
    shutil.rmtree(work, ignore_errors=True)
    fails = [l.strip()[:150] for l in text.splitlines() if l.startswith("FAIL")]
    m = re.findall(r"(\d+)/(\d+) (?:checks )?passed", text)
    ok, total = (int(m[-1][0]), int(m[-1][1])) if m else (0, 0)
    if name == "static_check.py":
        ok, total = (1, 1) if "STATIC OK" in text else (0, 1)
        fails = [l.strip()[:150] for l in text.splitlines() if l.startswith(("-", "!"))] if not ok else []
    if not m and name != "static_check.py":
        fails = fails or ["no summary line: " + " | ".join(text.strip().splitlines()[-2:])[:150]]
    return name, ok, total, fails, time.time() - t0

if __name__ == "__main__":
    t0 = time.time()
    expand()
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(run, SUITES))
    bad = 0
    for name, ok, total, fails, secs in results:
        good = total > 0 and ok == total and not fails
        bad += not good
        print(f"{'OK  ' if good else 'FAIL'} {name[:-3]:20} {ok}/{total}  ({secs:.0f} s)")
        for f in fails[:4]:
            print("       ", f)
    print(f"\n{'ALL GREEN' if not bad else str(bad) + ' SUITE(S) FAILED'}: {len(results)} suites, {sum(r[1] for r in results)}/{sum(r[2] for r in results)} checks, {time.time() - t0:.0f} s")
    sys.exit(1 if bad else 0)
