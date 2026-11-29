import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""OcrShell: ONE PowerShell kept open for all OCR reads (it was started again for every read: about a second each time on Windows).
A stand-in 'PowerShell' written in Python speaks the same protocol (a picture path in, lines + __ANBU_OCR_END__ out), so the Python
side is tested here: one process for many reads, a restart when it dies, the one-shot fallback when it hangs, odd bytes, BMP.
Expected: 'N/N checks passed'."""
import sys, os, time, importlib.util, subprocess, textwrap
sys.path.insert(0, WBT)
from PIL import Image
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load():
    os.environ["BOT_BOSS_TIMES"] = ""; sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("oc" + str(time.time()), os.path.join(WBT, "bot.py"))
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
FAKE = os.path.join(WBT, "fake_ps.py"); STARTS = os.path.join(WBT, "fake_ps_starts.txt")
open(FAKE, "w").write(textwrap.dedent(r'''
    import sys, os
    open(sys.argv[1], "a").write("start\n")
    mode = sys.argv[2]
    if len(sys.argv) > 3:                               # one-shot: a picture path given -> one answer, end
        sys.stdout.write("10\t20\t30\t40\tOne shot\n"); sys.exit(0)
    n = 0
    for line in sys.stdin:
        n += 1
        path = line.strip()
        if mode == "hang":
            continue                                    # never answers
        if mode == "die" and n == 2:
            sys.exit(1)                                 # dies on the second picture
        ok = os.path.isfile(path) and path.endswith(".bmp")
        sys.stdout.buffer.write(("10\t20\t30\t40\tSage Mode " + str(n) + "\n").encode() if ok else b"ERR\tno picture\n")
        sys.stdout.buffer.write(b"300\t400\t50\t20\tGo \x86\n")      # a byte that is not UTF-8 (as on the user's PC)
        sys.stdout.buffer.write(b"__ANBU_OCR_END__\n"); sys.stdout.flush()
'''))
def setup(mode):
    b = load(); open(STARTS, "w").close()
    b._ocr_cmd = lambda script, m=mode: [sys.executable, FAKE, STARTS, m]
    b.log = lambda m: None
    return b
starts = lambda: open(STARTS).read().count("start")
img = Image.new("RGB", (1920, 1080))

b = setup("ok")
t0 = time.perf_counter(); outs = [b.ocr_lines(img) for _ in range(6)]; dt = time.perf_counter() - t0
check("6 OCR reads -> ONE PowerShell for all of them (it was started 6 times)", starts() == 1, str(starts()))
check("... every read gets its own answer, in order", [o[0]["text"] for o in outs] == [f"Sage Mode {i}" for i in range(1, 7)], str([o[0]["text"] for o in outs]))
check("... an odd byte (0x86) does not break it: the line is still read", all(o[1]["text"].startswith("Go") and o[1]["x"] == 300 for o in outs))
bmps = lambda: sorted(f for f in os.listdir(os.path.join(WBT, "_tmp")) if f.endswith(".bmp"))
check("... the picture is a BMP in _tmp (a few ms; the PNG took 100-300 ms), a NEW name at every read, only the last few are kept",
      len(bmps()) <= b.OCR_KEEP + 1 and "bot_ocr_6.bmp" in bmps(), str(bmps()))
nxt = os.path.join(WBT, "_tmp", f"bot_ocr_{b._ocr_picture.n + 1}.bmp"); os.mkdir(nxt)     # the next name cannot be written
try: o = b.ocr_lines(img); err = ""
except OSError as e: o, err = None, repr(e)
check("the user's [Errno 22]: a picture name that cannot be written is skipped, the read goes on", o and o[0]["text"].startswith("Sage Mode")
      and not err, err or str(o[:1]))
os.rmdir(nxt)
held = os.path.join(WBT, "_tmp", "bot_ocr_held.bmp"); open(held, "w").close(); b._ocr_picture.old.insert(0, held)
_rm = b.os.remove
b.os.remove = lambda p: (_ for _ in ()).throw(PermissionError(13, "in use")) if p == held else _rm(p)
for _ in range(3): b.ocr_lines(img)
check("... an old picture Windows still holds is not deleted now (no error) and is tried again later", held in b._ocr_picture.old)
b.os.remove = _rm
for _ in range(3): b.ocr_lines(img)
check("... and deleted once it is free", held not in b._ocr_picture.old and not os.path.exists(held))
b._ocr.close()

b = setup("die")
o1 = b.ocr_lines(img); o2 = b.ocr_lines(img); o3 = b.ocr_lines(img)
check("PowerShell dies -> that read falls back to one PowerShell for it, the next read starts the shell again", o1 and o3
      and o1[0]["text"] == "Sage Mode 1" and o2[0]["text"] == "One shot" and o3[0]["text"] == "Sage Mode 1", f"{starts()} {o2}")
b._ocr.close()

b = setup("hang"); b.OcrShell.WAIT_FIRST = b.OcrShell.WAIT = 0.6; used = []
real_run = b.subprocess.run
b.subprocess.run = lambda cmd, **kw: (used.append(cmd), subprocess.CompletedProcess(cmd, 0, "1\t2\t3\t4\tFallback\n", ""))[1]
outs = [b.ocr_lines(img) for _ in range(4)]
check("a PowerShell that never answers: each read gives up after its wait and uses one PowerShell for that read (the mode goes on)",
      all(o and o[0]["text"] == "Fallback" for o in outs[:3]) and len(used) >= 3, str(outs[:1]))
check("... it never answered at all (2 failures): the shell is left alone for the whole run (no more waiting at every read)",
      b._ocr.off_until == float("inf") and len(used) == 4, str((b._ocr.off_until, len(used))))
b._ocr.close()
b = setup("die"); b.ocr_lines(img)
for _ in range(3):                                              # it worked once, then breaks 3 times in a row
    b._ocr.close(); b._ocr_cmd = lambda script: [sys.executable, "-c", "import sys; sys.exit(1)"]; b.ocr_lines(img)
check("... it worked, then broke 3 times in a row: the old way for 10 minutes, then the shell is tried again",
      500 < b._ocr.off_until - time.time() < 700, str(b._ocr.off_until - time.time()))
b._ocr.close()
src = open(os.path.join(WBT, "bot.py"), encoding="utf-8").read()
ps = src[src.index('_OCR_PS1 = r"""'):src.index('"""', src.index('_OCR_PS1 = r"""') + 15)]
check("the PowerShell script: one-shot with a path, else a loop over stdin with the end marker and a flush after each picture; "
      "the picture is let go (Dispose in finally, GC)", "finally { $stream.Dispose() }" in ps and "[System.GC]::Collect()" in ps
      and "if ($Path) { Read-Picture $Path; exit }" in ps and "[Console]::In.ReadLine()" in ps and "__ANBU_OCR_END__" in ps
      and "[Console]::Out.Flush()" in ps and "TryCreateFromUserProfileLanguages" in ps and ps.count("OcrEngine]::TryCreate") == 1)
tmp = os.path.join(WBT, "_tmp"); b = setup("ok")
for name in ("bot_ocr_3.bmp", "bot_ocr_9.bmp", "bot_ocr.png"): open(os.path.join(tmp, name), "w").close()     # an earlier run's
b.ocr_lines(img)
left = sorted(f for f in os.listdir(tmp) if f.startswith("bot_ocr") and not f.endswith(".ps1"))
check("first read of a run: ALL OCR pictures of an earlier run are deleted (also 1.2.2's bot_ocr.png): 6 MB each, they piled up",
      left == ["bot_ocr_1.bmp"], str(left))
for _ in range(3): b.ocr_lines(img)
b._ocr_cleanup()
left = sorted(f for f in os.listdir(tmp) if f.startswith("bot_ocr") and not f.endswith(".ps1"))
check("... and at the end of the run (atexit) PowerShell is closed and the pictures are deleted", not left and b._ocr.proc is None
      and "atexit.register(_ocr_cleanup)" in src, str(left))
check("PowerShell and adb start without a console window (CREATE_NO_WINDOW)", "creationflags=NO_WINDOW" in src
      and 'kwargs.setdefault("creationflags"' in src)
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
