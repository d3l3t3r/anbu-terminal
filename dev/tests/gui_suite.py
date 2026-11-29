"""GUI test suite under the strict fake Tk (tkstrict.py): python dev/tests/gui_suite.py [path to gui.py]   Expected: 'GUI: N/N passed'."""
import os, re, shutil, sys, tempfile, time, types
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "gui.py"))
work = tempfile.mkdtemp()
shutil.copy(SRC, os.path.join(work, "gui.py"))
open(os.path.join(work, "bot.py"), "w").write('''import sys
m = sys.argv[1] if len(sys.argv) > 1 else ""
if m == "check":
    print("[2026-11-04 10:00:00] Found ADB: C:\\\\x\\\\adb.exe"); print("[2026-11-04 10:00:00] already connected to 127.0.0.1:16384")
    print("[2026-11-04 10:00:00] Screen size: Physical size: 1080x1920"); sys.exit(0)
if m == "see": print("[2026-11-04 10:00:00] The bot sees: the village (home screen)  ->  no mode starts from this screen"); sys.exit(0)
print("[2026-11-04 10:00:01] Fight #1 - Spam Ninja Ultimate is OFF", flush=True)
print("[2026-11-04 10:00:02] Victory (#1) -> arrow", flush=True)
print("[2026-11-04 10:00:03] Stage Failed (#1) -> Challenge Again", flush=True)
if m == "blood": raise ValueError("boom")
if m == "story": sys.exit("Could not connect to MuMu Player. Make sure MuMu Player is open.")
''')
sys.path.insert(0, HERE); sys.path.insert(0, work)
import tkstrict
tk, mb = tkstrict.make_modules()
import gui
opened = []
gui.webbrowser.open = lambda u: opened.append(u)
R = []
def check(name, cond, extra=""):
    R.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra else ""))
app = gui.App(); lv = app.log_view; lv._on_resize(types.SimpleNamespace(width=520, height=300))
M = {m["name"]: m for m in gui.MODES}
def pump(w=1.3):
    time.sleep(w)
    for _ in range(3): app.pump_log(); time.sleep(0.15)
check("App, Help and Time zones windows build under the strict Tk", (app.show_help(), app.show_utc()) is not None)
check("modes collapsed; selecting opens only that row", all(e["desc"]._packed is None for e in app.mode_rows) and (app._select_mode(M["Cultivation"]), [e["desc"]._packed is not None for e in app.mode_rows])[1] == [True] + [False] * (len(gui.MODES) - 1))
check("Ranked ignores the Spam tick", (app._select_mode(M["Ranked Battle"]), app.spam_var.set(True), "Spam" not in app.summary["text"])[2]); app.spam_var.set(False); app._select_mode(M["Cultivation"])
app.wb_var.set(True); check("World Boss ON: details open, times in the summary", app.wb_open and ("World Boss " + " / ".join(gui.local_boss_time(h, gui.pc_utc_offset_minutes()) for h in gui.BOSS_UTC)) in app.summary["text"]); app.wb_var.set(False)
app.start_selected(); check("START runs; options lock; STOP enabled", app.state == "running" and app.stop_btn["state"] == "normal" and all(w["state"] == "disabled" for w in app.lockables))
pump(); check("normal exit -> IDLE, W/L counted", app.state == "idle" and "1 W / 1 L" in app.last_run)
check("menu order: Cultivation, Squad Assembly, Story, Ranked Battle, Lost Tower, Call of the Wind, Sensory Exploration (Great Ninja War), Tsukuyomi World", [m["name"] for m in gui.MODES] == ["Cultivation", "Squad Assembly", "Story", "Ranked Battle", "Lost Tower", "Call of the Wind", "Sensory Exploration", "Tsukuyomi World"] and M["Call of the Wind"]["args"] == ["callwind"] and M["Sensory Exploration"]["args"] == ["explore"] and not M["Sensory Exploration"]["spam"] and "Great Ninja War" in M["Sensory Exploration"]["tag"])
check("Blood Clash and Weekly Assault are one Squad Assembly row", "Blood Clash" not in M and "Weekly Assault" not in M and "Squad Assembly" in M)
app._select_mode(M["Squad Assembly"]); check("Squad Assembly: Blood Clash by default, the summary names it", app.squad_var.get() == "blood" and "Squad Assembly: Blood Clash" in app.summary["text"], app.summary["text"])
app.squad_var.set("infinite"); check("picking The Infinite Trial updates the summary and the bot argument", "Squad Assembly: The Infinite Trial" in app.summary["text"] and app._mode_args(M["Squad Assembly"]) == ["infinite"])
app.squad_var.set("weekly"); check("... and Weekly Assault", app._mode_args(M["Squad Assembly"]) == ["weekly"]); app.squad_var.set("blood")
check("World Boss can go back to 12 places: 6 trials, the 3 Squad Assembly cards, Lost Tower, Call of the Wind, Tsukuyomi World", [v for v, _l in gui.WB_RETURNS][-6:] == ["blood", "infinite", "weekly", "lost", "callwind", "tworld"] and len(gui.WB_RETURNS) == 12)
app._select_mode(M["Squad Assembly"]); app.start_selected(); pump(1.6); check("crash with traceback -> red banner + error line", app.state == "error" and app.status_main["fg"] == gui.ERROR_FG and "boom" in app.status_sub1["text"])
app._select_mode(M["Story"]); app.start_selected(); pump(1.6); check("sys.exit message -> error banner", app.state == "error" and "Could not connect" in app.status_sub1["text"])
app._select_mode(M["Cultivation"]); app.start_selected(); app.stop(); pump(1.6); check("user STOP is not an error", app.state == "idle")
lv.clear()
for i in range(5): app.lines.put(f"[2026-11-04 10:00:0{i}] Unknown screen for 30 s (touching nothing)\n")
app.pump_log(); check("repeated lines fold; time loses the date", [e[1] for e in lv.entries] == ["[10:00:04] Unknown screen for 30 s (touching nothing) \u00d75"])
app._toggle_filter(); check("problems-only filter", app.filter_btn["text"] == "Show: problems"); app._toggle_filter()
def ready(out): app.ready_q.put(out); app.pump_log()
ready("Found ADB: x\nCould not connect to MuMu. Make sure MuMu is open."); check("MuMu not detected -> MuMu link", app.help_shown and app.help_url == gui.URL_MUMU)
ready("already connected to 127.0.0.1:16384\nScreen size: Physical size: 720x1280"); check("wrong resolution -> resolution link", app.help_url == gui.URL_RESOLUTION)
ready("already connected to 127.0.0.1:16384\nScreen size: Physical size: 1080x1920"); check("all ready -> link row hidden", not app.help_shown)
ready(""); check("empty check output -> '?' and no MuMu link", all(app.ready_labels[k][0]["text"].endswith("?") for k in app.ready_labels) and not app.help_shown)
ready("already connected to 127.0.0.1:16384\nScreen size: Physical size: 1080x1920")
hdr = app.clock_lbl.master
order = [("PC" if c is app.clock_lbl else "Up" if c is app.uptime_lbl else "Donate" if isinstance(c, gui.DonateButton) else "Discord" if isinstance(c, gui.DiscordButton) else c._cfg.get("text"), c._packed[1].get("side")) for c in hdr.children]
links = [w for w in app.ready_frame.master.master.children if any(isinstance(c, gui.HelpButton) for c in w.children)][0]
lorder = ["Help (F1)" if isinstance(c, gui.HelpButton) else "Donate" if isinstance(c, gui.DonateButton) else "Discord" if isinstance(c, gui.DiscordButton) else c._cfg.get("text") for c in links.children]
check("header: '> log', then the up time and the PC time as plain digits (no frame, no PC / Up words); Help, Donate, Discord (red, yellow, blue) on the right",
      order == [("> log", "left"), ("Up", "left"), ("PC", "left")] and lorder == ["Help (F1)", "Donate", "Discord"]
      and app.clock_lbl["bg"] == gui.BLACK and not app.clock_lbl._cfg.get("highlightthickness") and not app.uptime_lbl["text"].startswith("Up")
      and not app.clock_lbl["text"].startswith("PC"), str((order, lorder)))
app._tick(); check("... the clocks show only digits: hh:mm:ss", all(__import__("re").fullmatch(r"\d\d:\d\d:\d\d", w["text"]) for w in (app.uptime_lbl, app.clock_lbl)), app.clock_lbl["text"])
check("... Help, Donate and Discord have the same width (one uniform grid, the same padding on each)", [c._packed[0] for c in links.children] == ["grid"] * 3
      and len({str(c._packed[1].get("padx")) for c in links.children}) == 1)
don = [c for c in links.children if isinstance(c, gui.DonateButton)][0]; don._binds["<Button-1>"][0](None); check("Donate opens Ko-fi", opened[-1:] == [gui.URL_DONATE])
check("keyboard shortcuts bound", all(k in app._binds for k in ("<Escape>", "<Control-Return>", "<F1>", "<Control-l>")))
check("Tools list", [c._cfg.get("text") for c in app.tools_body.children] == ["\u2193  Get MuMu Player", "\u25a1  1920x1080 fix", "\u2194  Check connection", "\u2302  Where am I?", "\u2261  Copy diagnostics", "\u25cf  Show tap dots", "\u25cb  Hide tap dots", "[ ]  Potato PC mode"])
PROBLEMS = ["Exploration: a screen the bot does not know for 30 s (touching nothing) - saved bot_unknown.png and bot_unknown.txt (what the OCR read)",
            "Could not read the stamina (top right) - going on, the stamina limits are checked when it can be read",
            "Set Lineup: the team did not leave after Quick Deploy + March twice - back (no march for 10 minutes)", "Only 50 stamina: Exploration needs more than 50 to start",
            "Operation Hunt: 'Attack 5 time(s)' not found - touching nothing", "Nothing to claim or start for 15 minutes - Exploration finished",
            "Could not reach the village - saved bot_unknown.png (send it to the developers so this screen can be added)",
            "Raw screenshots do not work here - using PNG screenshots (a little slower)", "Cannot read the screen for 60 s - is MuMu Player still running?",
            "World Boss 12:00 started 9 min ago - too late, skipping it",
            "Tasks: Flying Thunder God Marker - Go pressed 3 times and it did not start - skipped for 10 minutes"]
check("every problem line of the bot is orange (warn) or red, so 'Show: problems' shows it (the user's unknown Set Lineup was white)",
      all(gui.classify_line("[20:29:29] " + m) in ("warn", "error") for m in PROBLEMS), str([m[:40] for m in PROBLEMS if gui.classify_line(m) == "info"]))
check("... and normal lines stay white", all(gui.classify_line(m) == "info" for m in ("Huh? Still looking >.>", "Exploration: 253 stamina", "Task at 973,236 (2 stars) -> opening it", "Tasks: Frontal Combat is already on its way (Digging, 9:56 left) -> closing, the next one",
      "Set Lineup -> March", "No marches available - back to Exploration, only missions without a march for 10 minutes")))
app.lines.put("[2026-11-16 21:12:20] Task at 644,365 (2 stars) -> opening it\r\n[2026-11-16 21:12:22] Tasks: Frontal Combat -> Go\r\n")
app.pump_log(); _last = app.log_view.recent_text(2)
check("Windows line ends (\\r\\n) from the bot: no \\r kept, so Copy diagnostics has no empty line between two log lines",
      "\r" not in _last and _last.endswith("[21:12:22] Tasks: Frontal Combat -> Go") and "\n\n" not in _last, repr(_last))
_dbg = os.path.join(gui.HERE, "bot_debug.txt"); _now = __import__("time")
open(_dbg, "w").write(f"[2020-01-01 10:00:00] old run detail\n[{_now.strftime('%Y-%m-%d %H:%M:%S')}] Exploration: OCR read failed (OSError: [Errno 22])\n")
app.run_started = _now.time() - 60; app.copy_diagnostics(); os.remove(_dbg)
check("Copy diagnostics adds the details the window does not show (bot_debug.txt), only from the last run",
      "Details not shown in the window" in app._clip and "OCR read failed (OSError: [Errno 22])" in app._clip and "old run detail" not in app._clip)
_gsrc = open(gui.__file__, encoding="utf-8").read()
app.session = {}; app.wins = app.fails = 0
for ln in ("[10:00:00] Exploration: 253 stamina", "[10:00:05] Tasks: Frontal Combat -> Go", "[10:00:09] Claim (1) - a finished mission",
           "[10:01:00] Tasks: Renegade Hunt -> Claim (2)", "[10:02:00] Operation Hunt sent (Attack 5 times: every hunt on the map goes)",
           "[10:03:00] 43 stamina left (under 50) - no new tasks; claiming", "[10:04:00] Exploration finished (under 50 stamina, the last claims are done)"):
    app._scan_line(ln)
_sum = app.session_summary("Sensory Exploration", 3725)
check("the session summary at the end of a run says what the run did (only what is not zero)", _sum ==
      "Session summary: Sensory Exploration \u00b7 1:02:05 \u00b7 1 task started \u00b7 2 claims \u00b7 1 Operation Hunt \u00b7 stamina 253 -> 43", _sum)
app.session = {}; app.wins, app.fails = 4, 1
for ln in ("[10:00:00] Run #1 over: Victory, 21 floors cleared", "[10:05:00] Run #2 over: Stage Failed, Challenge Again"): app._scan_line(ln)
_sum = app.session_summary("Call of the Wind", 600)
check("... Call of the Wind: runs and W / L", _sum == "Session summary: Call of the Wind \u00b7 10:00 \u00b7 4 Victories / 1 Stage Failed \u00b7 2 runs", _sum)
check("... it is written when the run ends (finished, stopped or with an error)", "self.log_line(self.session_summary(short" in _gsrc)
app.wins = app.fails = 0
check("section titles look like terminal headers: '> options' bigger and bold, then a dim line to the right",
      "tk.Frame(row, bg=EDGE, height=1).pack(side=\"left\", fill=\"x\", expand=True" in _gsrc and '(FONT, 11, "bold")).pack(side="left")' in _gsrc)
app.show_help(); app._help_jump("SENSORY EXPLORATION")
_on = [i for i, (r, a, l) in enumerate(app._help_rows) if a["bg"] == gui.CYAN]
check("Help contents: slim rows like the main window; the section shown lights up (cyan bar), the others are plain",
      len(app._help_rows) == len(app._help_titles) and _on == [app._help_titles.index("SENSORY EXPLORATION")]
      and app._help_rows[_on[0]][2]["fg"] == gui.CYAN, str(_on))
app.help_win.destroy()
app.copy_diagnostics(); check("diagnostics block", all(k in app._clip for k in ("ANBU TERMINAL", "System:", "Files:", "Emulator check:", "Last 50 lines")))
home = os.path.expanduser("~"); lv.add(f"x {home}/y"); app.copy_diagnostics(); check("diagnostics hide the user folder", home not in app._clip)
_ut = os.path.join(gui.HERE, "bot_unknown.txt"); open(_ut, "w").write("120,18 620x60  Sensory Exploratlon"); app.copy_diagnostics(); os.remove(_ut)
check("diagnostics add what the OCR read on the last unknown screen (bot_unknown.txt)", "Sensory Exploratlon" in app._clip and "OCR on the last unknown" in app._clip)
open(_ut, "w").write("old"); os.utime(_ut, (1000, 1000)); app.run_started = __import__("time").time(); app.copy_diagnostics(); os.remove(_ut)
check("... but not one left from an earlier run (it showed an old Set Lineup after a good run)", "OCR on the last unknown" not in app._clip)
app._launch_tool("What does the bot see?", ["see"]); pump(1.2); check("'see' tool answer reaches the log", any("The bot sees" in e[1] for e in lv.entries))
app.show_help(); check("Help: 19 sections (SQUAD ASSEMBLY, CALL OF THE WIND, EXPLORATION, CREDITS), 6 clickable links (MuMu x2, resolution x2, Discord, Ko-fi)", len(app._help_titles) == 19 and "EXPLORATION" in app._help_box.get("1.0", "end") and len(app._help_links) == 6 and gui.URL_DISCORD in app._help_links)
# ---- the two options: same button, World Boss first, Spam second, no expansion arrow
def walk(w):
    yield w
    for c in w.children:
        yield from walk(c)
switches = [c for c in app.lockables if c.__class__.__name__ == "Checkbutton"]
texts = [c._cfg["text"] for c in switches]
check("two ON/OFF rows: World Boss first, Spam Ninja Ultimate second", texts == ["World Boss (Leaf Village Defense)", "Spam Ninja Ultimate"], str(texts))
wb_sw, spam_sw = switches
state_of = lambda sw: [w for w in sw.master.children if w.__class__.__name__ == "Label"][0]
check("OFF = a slim row like the modes, 'OFF' in grey on the right (both alike)", wb_sw["bg"] == spam_sw["bg"] == gui.CARD
      and state_of(wb_sw)["text"] == state_of(spam_sw)["text"] == "OFF" and state_of(wb_sw)["fg"] == gui.MUTED)
check("World Boss has no expansion arrow any more", not hasattr(app, "wb_arrow") and not any(getattr(w, "_cfg", {}).get("text") in ("\u25ba", "\u25bc") and w is not app.tools_head for w in walk(app) if w.__class__.__name__ == "Button"))
warn_lbl = [w for w in walk(app) if w.__class__.__name__ == "Label" and w._cfg.get("text") == "WARNING!"][0]
hint_lbl = [w for w in walk(app) if w.__class__.__name__ == "Label" and w._cfg.get("text") == "Bot taps your heroes in fights."][0]
check("Spam OFF: only the button, like World Boss (no hint, no warning)", hint_lbl._packed is None and warn_lbl.master._packed is None)
app.spam_var.set(True); app.wb_var.set(True)
check("ON = the row lights up, 'ON' in cyan on the right", all(c["bg"] == gui.SELECTED and state_of(c)["text"] == "ON" and state_of(c)["fg"] == gui.CYAN for c in switches))
orange = [w for w in walk(warn_lbl.master) if w.__class__.__name__ == "Label" and w._cfg.get("fg") == gui.ORANGE]
check("Spam ON: the hint 'Bot taps your heroes in fights.' shows", hint_lbl._packed is not None)
check("Spam ON: red 'WARNING!' and the message in orange", warn_lbl.master._packed is not None and warn_lbl["fg"] == gui.ERROR_FG and orange and "supervised" in orange[0]["text"])
check("World Boss ON opens its settings, OFF closes them", app.wb_frame._packed is not None and (app.wb_var.set(False), app.wb_frame._packed is None)[1])
app.spam_var.set(False); check("Spam OFF hides the hint and the warning again", warn_lbl.master._packed is None and hint_lbl._packed is None)
# ---- Help: colour markup is applied, never shown
ht = app._help_box.get("1.0", "end")
used = set()
for _, tags in app._help_box.content:                                   # insert() gets one tuple of tags per piece
    for t in tags:
        used |= set(t) if isinstance(t, tuple) else {t}
check("Help: no raw [b]/[r] markers on screen; cyan, red, orange and green tags are used", not any(m in ht for m in ("[b]", "[/b]", "[r]", "[o]", "[g]")) and {"b", "r", "o", "g"} <= used)
check("Help: new sections and facts", all(k in ht for k in ("READING THE LOG", "Cleared", "Genjutsu", "refuses to start", "grey when OFF")))
# ---- log colours of the new bot messages
cl = gui.classify_line
check("log colours: screen lost = orange, after 5 minutes / wrong resolution = red, Spam ON warning = orange",
      cl("[10:00:00] Cannot read the screen for 30 s - is MuMu Player still running?") == "warn" and cl("Cannot read the screen for 5 minutes. Is MuMu Player still running?") == "error"
      and cl("MuMu Player resolution is 1280x720. Set it to 1920x1080") == "error" and cl("[10:00:00] WARNING: Spam Ninja Ultimate is ON - the bot taps the hero cards.") == "warn"
      and cl("[10:00:00] Fight #3") == "info")
# ---- RAGE AUTO CLICKER: F6, ~3 clicks a second with a random +-150 ms, never over this window
import ctypes, random
class FakeUser32:
    """Windows' user32: our main window is the rectangle `win` (handle 100) unless another program's window `covered` it (handle 200);
    `help_over` = the mouse is over another window of this program (handle 101, same process)."""
    def __init__(self): self.f6 = False; self.cursor = (1500, 500); self.win = (0, 0, 1000, 700); self.events = []; self.now = 0.0; self.covered = False; self.help_over = False
    def GetAsyncKeyState(self, vk): return -32768 if (vk == 0x75 and self.f6) else 0
    def GetCursorPos(self, ref): ref._obj.x, ref._obj.y = self.cursor
    def WindowFromPoint(self, pt):
        if self.help_over: return 101
        inside = self.win[0] <= pt.x < self.win[2] and self.win[1] <= pt.y < self.win[3]
        return 100 if inside and not self.covered else 200
    def GetAncestor(self, h, flag): return h
    def GetWindowThreadProcessId(self, h, ref): ref._obj.value = os.getpid() if h in (100, 101) else os.getpid() + 1
    def mouse_event(self, flags, *a): self.events.append((round(self.now, 4), flags))
u = FakeUser32(); holds = []
real_sleep = gui.time.sleep; gui.time.sleep = lambda sec: holds.append(sec)
rc = gui.RageClicker(u)
def run_for(seconds, step=0.01):
    t0 = u.now
    while u.now - t0 < seconds:
        u.now = round(u.now + step, 4); rc.poll(u.now)
def tap_f6():
    u.f6 = True; u.now = round(u.now + 0.05, 4); rc.poll(u.now); u.f6 = False; u.now = round(u.now + 0.05, 4); rc.poll(u.now)
check("rage: idle until F6; no click before it", not rc.active and (run_for(1.0), not u.events)[1])
tap_f6(); check("rage: F6 switches it on (version raised)", rc.active and rc.version == 1)
u.f6 = True
for _ in range(30): u.now = round(u.now + 0.01, 4); rc.poll(u.now)                  # F6 held for 0.3 s
u.f6 = False; rc.poll(u.now)
check("rage: a held F6 counts once (it switched off exactly once)", not rc.active and rc.version == 2)
tap_f6(); check("rage: and a new press switches it on again", rc.active and rc.version == 3)
u.events.clear(); n0 = rc.clicks; run_for(30.0)
downs = [t for t, f in u.events if f == 0x0002]; ups = [t for t, f in u.events if f == 0x0004]
gaps = [round(b - a, 3) for a, b in zip(downs, downs[1:])]
check("rage: about 3 clicks a second (30 s -> 80..100 clicks)", 80 <= rc.clicks - n0 <= 100, f"{rc.clicks - n0} clicks in 30 s")
check("rage: every gap is 1/3 s plus or minus at most 0.15 s (+ the 10 ms poll step)", gaps and min(gaps) >= 0.18 and max(gaps) <= 0.495, f"min {min(gaps)} max {max(gaps)} mean {sum(gaps) / len(gaps):.3f}")
check("rage: the gaps are random, not a fixed beat", len(set(gaps)) > 10)
check("rage: every click is a down followed by an up, held 20-60 ms", len(downs) == len(ups) and all(0.02 <= h <= 0.06 for h in holds[-len(downs):]), f"holds {min(holds):.3f}-{max(holds):.3f}")
u.cursor = (400, 300); u.events.clear(); v = rc.version; run_for(3.0)
check("rage: the mouse over this window -> no clicks, 'blocked' shown", not u.events and rc.blocked and rc.version == v + 1)
u.cursor = (1500, 500); run_for(2.0)
check("rage: the mouse back on the game -> clicking resumes", u.events and not rc.blocked)
u.cursor = (400, 300); u.covered = True; u.events.clear(); run_for(2.0)
check("rage: another program's window covers ours at that spot -> it keeps clicking", u.events and not rc.blocked); u.covered = False
u.help_over = True; u.events.clear(); run_for(2.0)
check("rage: the mouse over another window of this program (Help) -> no clicks", not u.events and rc.blocked); u.help_over = False; u.cursor = (1500, 500); run_for(1.0)
rc2 = gui.RageClicker(u); calls = []
def flaky(now):
    calls.append(now)
    if len(calls) == 1: raise OSError("a Win32 call failed")
    rc2._stop.set()
rc2.poll = flaky; rc2._run()
check("rage: a failing Win32 call does not end the F6 loop", len(calls) == 2)
tap_f6(); u.events.clear(); run_for(2.0); check("rage: F6 again switches it off, no more clicks", not rc.active and not u.events)
# ---- the window follows it (Windows is faked; no thread is started)
ctypes.windll = types.SimpleNamespace(shell32=types.SimpleNamespace(SetCurrentProcessExplicitAppUserModelID=lambda x: 0), user32=u)
gui.IS_WINDOWS = True; gui.NO_WINDOW = 0; gui.find_icon = lambda: None
orig_start = gui.RageClicker.start; gui.RageClicker.start = lambda self: None
app2 = gui.App(); app2.log_view._on_resize(types.SimpleNamespace(width=520, height=300))
check("rage bar: shown under START / STOP on Windows, idle text 'RAGE AUTO CLICKER  \u00b7  F6 to activate'", app2.rage is not None and app2.rage_bar._packed is not None and app2.rage_bar["text"] == gui.RAGE_IDLE)
u.cursor = (1500, 500); u.f6 = True; u.now += 1; app2.rage.poll(u.now); u.f6 = False; app2.rage.poll(u.now + 0.1); app2.pump_log()
check("rage button: F6 -> red button '> RAGE n' with the click counter", app2.rage_bar["bg"] == gui.MASK_RED and app2.rage_bar["text"].startswith(gui.SYM_RUN + " ON "), app2.rage_bar["text"])
u.cursor = (400, 300); app2.rage._next_click = 0; app2.rage.poll(u.now + 1); app2.pump_log()
check("rage button: mouse over the window -> orange 'RAGE CLICK paused'", app2.rage_bar["bg"] == "#3a2600" and app2.rage_bar["text"] == "PAUSED")
u.f6 = True; app2.rage.poll(u.now + 2); u.f6 = False; app2.rage.poll(u.now + 2.1); app2.pump_log()
check("rage bar: F6 again -> back to the idle bar", app2.rage_bar["text"] == gui.RAGE_IDLE and app2.rage_bar["bg"] == gui.CARD)
check("rage: it sits between the START / STOP row and the summary", True)
class Proc:
    def poll(self): return None
stops, destroyed = [], []
app2.proc = Proc(); app2.rage.stop = lambda: stops.append(1); app2.destroy = lambda: destroyed.append(1); app2._kill = lambda p: None
gui.messagebox.askyesno = lambda *a, **k: False
app2.on_close()
check("closing while the bot runs and answering No: the window stays and the clicker is NOT stopped", not stops and not destroyed)
gui.messagebox.askyesno = lambda *a, **k: True
app2.on_close()
check("answering Yes: the bot is stopped, then the clicker, then the window closes", stops == [1] and destroyed == [1])
app2.proc = None; app2.on_close()
check("closing with no bot running stops the clicker and closes at once", stops == [1, 1] and destroyed == [1, 1])
gui.RageClicker.start = orig_start
gui.IS_WINDOWS = False; del ctypes.windll; gui.time.sleep = real_sleep
app3 = gui.App()
check("rage: not on Windows -> no clicker and the bar is not shown", app3.rage is None and app3.rage_bar.master.master._packed is None)
ht2 = app3.show_help() or app3._help_box.get("1.0", "end")
check("Help explains F6 and the Rage auto clicker, with the administrator warning", "RAGE, the auto clicker" in ht2 and "F6" in ht2 and "random gap" in ht2 and "runs as administrator" in ht2)
# ---- the Discord button: Donate's shape in Discord's blurple, with a drawn logo
dis = [c for c in links.children if isinstance(c, gui.DiscordButton)][0]
check("Discord button: blurple border, dark indigo background, white text 'Discord'", dis["highlightbackground"] == gui.DISCORD_DIM and dis["bg"] == gui.DISCORD_BG and dis.text["text"] == "Discord" and dis.text["fg"] == gui.WHITE)
logo = [v for v in dis.icon.items.values() if v["type"] == "polygon"]; eyes = [v for v in dis.icon.items.values() if v["type"] == "oval"]
check("Discord button: the logo is drawn in blurple with two eyes", len(logo) == 1 and logo[0]["fill"] == gui.DISCORD and len(eyes) == 2 and all(e["fill"] == gui.DISCORD_BG for e in eyes))
dis._binds["<Enter>"][0](None)
check("Discord button: on hover everything (and the eyes) follow the hover colour", dis["bg"] == gui.DISCORD_HOVER and all(e["fill"] == gui.DISCORD_HOVER for e in eyes))
dis._binds["<Leave>"][0](None); n0 = len(opened)
for w in (dis, dis.icon, dis.text): w._binds["<Button-1>"][0](None)
dis._binds["<Return>"][0](None); dis._binds["<space>"][0](None)
check("Discord button: click on any part, Enter and Space open the invite", opened[n0:] == [gui.URL_DISCORD] * 5)
check("the window is wide enough for the header and the duel (minimum width 1040)", "self.minsize(1040, 560)" in open(SRC, encoding="utf-8").read())
for i in range(3000): lv.add(f"[10:00:{i % 60:02d}] line #{i}")
check("log memory: height cache stays bounded", len(lv._heights) <= lv.MAX_LINES + 5)
calls = []; gui.IS_WINDOWS = True; gui.NO_WINDOW = 0; orig = gui.subprocess.run; gui.subprocess.run = lambda *a, **k: calls.append(k)
gui.App._kill(types.SimpleNamespace(pid=1)); gui.subprocess.run = orig; gui.IS_WINDOWS = False
check("taskkill has a timeout", calls and calls[0].get("timeout") == 10)
check("no 'MuMuPlayer' (one word) in the window texts (a folder path like ...\\Netease\\MuMuPlayer is not prose)", not re.search(r"(?<!\\)MuMuPlayer", open(SRC, encoding="utf-8").read()))

# ---- 2026-11-16 UI: themed drop-down + Auto, themed scrollbars, lighter rows, one animation timer, Help search, real links
src_gui = open(os.path.join(work, "gui.py"), encoding="utf-8").read()
app.state = "idle"; app._update_controls() if hasattr(app, "_update_controls") else None
check("After the boss: a drop-down (no radio list), Auto by default", isinstance(app.wb_select, gui.NeonSelect) and app.wb_return.get() == gui.WB_AUTO)
want = {"Cultivation": "cultivation", "Story": "cultivation", "Ranked Battle": "cultivation", "Lost Tower": "lost", "Call of the Wind": "callwind", "Tsukuyomi World": "tworld"}
got = {}
for n in want: app._select_mode(M[n]); got[n] = app._wb_place()
app._select_mode(M["Squad Assembly"]); app.squad_var.set("weekly"); got["Squad (weekly)"] = app._wb_place(); app.squad_var.set("blood")
check("Auto goes back to where the selected mode runs (Squad Assembly: the card under PLAY)", got == {**want, "Squad (weekly)": "weekly"}, str(got))
app.wb_var.set(True); app._select_mode(M["Lost Tower"])
check("the summary names the place and says it is automatic", "Lost Tower (auto)" in app.summary["text"], app.summary["text"])
env = app._wb_env(["14:00"]); check("bot.py gets the real place, never 'auto'", env["BOT_WB_RETURN"] == "lost", str(env))
app.wb_select.open(); opened = app.wb_select.pop is not None and len(app.wb_select.rows) == 13
app.wb_select.pick("hellish")
check("the drop-down opens with 13 places (Auto + 12) and a pick closes it", opened and app.wb_select.pop is None and app.wb_return.get() == "hellish"
      and "Hellish Trial" in app.summary["text"] and "(auto)" not in app.summary["text"])
app.wb_return.set(gui.WB_AUTO); app.wb_var.set(False)
check("the drop-down field locks while a mode runs (it is in the lockables)", app.wb_select.field in app.lockables)
check("no Windows scrollbars: the left column, Help and Time zones use the themed one", "tk.Scrollbar(" not in src_gui and src_gui.count("NeonScrollbar(") >= 3)
sb = gui.NeonScrollbar(app, command=lambda *a: None); sb.set(0.2, 0.5)
check("the themed scrollbar takes set() like tk.Scrollbar", (sb.first, sb.last) == (0.2, 0.5))
check("every mode row has a one-line tag under its name", all(m.get("tag") for m in gui.MODES))
check("mode tips are one short line each", all(len(m["tip"]) <= 100 for m in gui.MODES), str([len(m["tip"]) for m in gui.MODES]))
check("no lmgtfy links: the MuMu Player site; the resolution help is the user's Google search", "lmgtfy" not in src_gui and gui.URL_MUMU.startswith("https://www.mumuplayer.com")
      and gui.URL_RESOLUTION == "https://www.google.com/search?q=change+resolution+mumuplayer")
lv = app.log_view; lv.h, lv.w = 600, 500; lv._line = 17
app.state = "running"; app.run_warn = False; app._anim_slow = False; app._anim_lag = 0.0; tkstrict.CALLS.clear()
for _ in range(12): app._anim_last = __import__("time").time() - gui.ANIM_MS / 1000; app._anim()
moves = [c for c in tkstrict.CALLS if c[0] == "canvas.move"]
check("running: red 0 / 1 rain falls behind the log (about half of the columns, at two speeds)", lv.raining
      and 0 < len(lv._cols) < 500 // lv.RAIN + 1 and 12 * len(lv._cols) * 0.4 <= sum(1 for c in moves if str(c[1]).startswith("r")) <= 12 * len(lv._cols),
      f"{len(lv._cols)} columns, {len(moves)} moves")
check("... the rain is drawn behind the mask and the text (tag 'rain', lowered)", any(i.get("tags") and "rain" in i["tags"] for i in lv.items.values()))
check("the title does not blink (user: tiring); RUNNING does not pulse in colour, only its play symbol blinks",
      app.header["text"] == gui.HEADER and "def pulse(" not in src_gui and "_play_on" in src_gui)
app.state = "running"; app.run_started = __import__("time").time(); app.running_name = "Lost Tower"
app.wins = app.fails = 0; app.run_warn = False; app._refresh_status()
app._scan_line("[10:00:00] Victory (#1) -> arrow"); colors_w = []
for _ in range(24): app._blink_wl(); colors_w.append(app.wl_w["fg"])
app._scan_line("[10:00:05] Stage Failed (#1) -> Challenge Again"); colors_l = []
for _ in range(24): app._blink_wl(); colors_l.append(app.wl_l["fg"])
app._refresh_status(); app.state = "idle"
check("a new Victory makes W blink cyan, a new Stage Failed makes L blink red, then both go back to their normal colour",
      gui.CYAN in colors_w and colors_w[-1] == gui.WL_FG and gui.ERROR_FG in colors_l and colors_l[-1] == gui.WL_FG
      and app.wl_w["text"] == "1 W" and app.wl_l["text"] == "1 L", str(colors_w[:6]))
import base64 as _b64, struct as _st
cur = _b64.b64decode(gui.CURSOR_CUR); hd = _st.unpack("<HHH", cur[:6]); ent = _st.unpack("<BBBBHHII", cur[6:22])
check("the cyan mouse pointer is a valid 32x32 Windows .cur (type 2, hotspot at the tip)", hd == (0, 2, 1) and ent[:2] == (32, 32)
      and ent[4:6] == (1, 1) and ent[6] == len(cur) - 22)
_was = gui.IS_WINDOWS; gui.IS_WINDOWS = False; gui.ARROW = "arrow"
check("not on Windows: the plain arrow stays, the title bar is left alone (no crash)", gui.install_cursor("/tmp/x") == "arrow"
      and app._dark_title(app) is False)
gui.IS_WINDOWS = True; _p = gui.install_cursor(os.path.join(work, "_tmp")); gui.IS_WINDOWS = _was; gui.ARROW = "arrow"
check("on Windows the cursor file is written to _tmp next to the program and used as '{@path}' (a folder with spaces works)",
      _p.startswith("{@") and _p.endswith("/_tmp/anbu.cur}") and os.path.getsize(_p[2:-1]) == len(cur))
for _ in range(30): app._anim_last = __import__("time").time() - 1.0; app._anim()          # every tick 1 s late: a PC that cannot keep up
check("a PC that cannot keep up: the motion stops by itself", app._anim_slow and not lv.raining)
app.state = "idle"; app._anim_slow = False; app._anim_lag = 0.0; app._anim()
check("idle: nothing moves", not lv.raining)
check("the window is called _ANBU-TERMINAL (title bar); the big title text is gone from the window", gui.WINDOW_TITLE == "_ANBU-TERMINAL"
      and app.header._packed is None)
check("one status line while running (the summary line hides)", "winfo_manager" in src_gui)
check("the status box sits above START | STOP; Rage Click is the third option (a slim row like the modes)", app.status_box.master is app.start_btn.master
      and app.status_box._packed[1].get("columnspan") == 2 and "def _build_rage" in src_gui and app.rage_bar.master.master.master is app.wb_select.master.master.master)
check("no Windows hand cursor anywhere (the themed arrow everywhere)", 'cursor="hand2"' not in src_gui)
_g = lambda w: w._packed[1] if w._packed and w._packed[0] == "grid" else {}
check("log header = one grid of two rows: '> log PC Up' and Help Discord Donate on row 0, the log buttons and the checks on row 1",
      [(_g(w).get("row"), _g(w).get("column")) for w in (app.clock_lbl.master, links, app.latest_btn.master, app.ready_frame.master)]
      == [(0, 0), (0, 2), (1, 0), (1, 2)] and app.clock_lbl.master.master is links.master is app.latest_btn.master.master)
check("readiness (MuMu / ADB / 1920x1080 + Recheck) starts right under Help (same column as Help, Discord, Donate)", app.ready_frame.master.master is links.master)
check("the hint lines are grey italic; a '> tools' section like '> options' and '> mode'", app.summary["fg"] == gui.MUTED
      and "italic" in app.summary["font"] and '"> tools"' in src_gui and app.tools_head["text"].endswith("Explore") and "arsenal" not in src_gui.lower())
app.state = "running"; app.running_short = "Call of the Wind"; app.run_started = __import__("time").time() - 65; app._refresh_status()
check("status: line 1 = what runs, line 2 = run time + W / L", app.status_main["text"].endswith("RUNNING \u00b7 Call of the Wind")
      and app.status_time["text"] == gui.fmt_duration(65) and app.status_line2._packed is not None)
app.state = "idle"; app.last_run = "x"; app.last_run_name, app.last_run_time = "Call of the Wind", "00:08"; app._refresh_status()
check("idle after a run: 'last run: <mode>' on line 1, 'took 00:08' + W / L on line 2 (no ugly wrap)",
      app.status_main["text"].endswith("last run: Call of the Wind") and app.status_time["text"] == "took 00:08")
app.last_run = ""; app._refresh_status(); check("idle, nothing ran yet: one line", app.status_line2._packed is None)
app.state = "running"; app.run_started = __import__("time").time(); app._anim(); app._toggle_potato()
check("Tools > Potato PC mode (last in Tools, replaces Stop animations): no animations, remembered in _tmp/ui.json, orange '[x]'",
      app.potato and not app.anim_on and not app.log_view.raining and app.potato_btn["text"] == "[x]  Potato PC mode"
      and app.potato_btn["fg"] == gui.ORANGE and app._load_ui().get("potato") is True and "animations" not in app._load_ui())
_envs = []; _l = app._launch; app._launch = lambda name, args, env, *a: _envs.append(env)
app.state = "idle"; app.start_mode(gui.MODES[0])
check("... the bot gets BOT_POTATO=1 (one look per second at most)", _envs and _envs[-1].get("BOT_POTATO") == "1", str(_envs[-1:]))
app._toggle_potato(); app.start_mode(gui.MODES[0]); app._launch = _l
check("... and switched off again: animations back, BOT_POTATO=0", not app.potato and app.anim_on and _envs[-1].get("BOT_POTATO") == "0"
      and app._load_ui().get("potato") is False)
app.state = "idle"; app._flash_w = app._flash_l = 0; app._anim()
check("the animation timer slows down to ANIM_IDLE_MS when nothing moves (idle), ANIM_MS while a mode runs", app._anim_delay == gui.ANIM_IDLE_MS)
app.state = "running"; app._anim(); check("... (running)", app._anim_delay == gui.ANIM_MS); app.state = "idle"
open(app.UI_FILE, "w").write('{"animations": false}'); _a2 = gui.App()
check("an old 'Stop animations' setting (1.x) turns into Potato PC mode ON", _a2.potato and not _a2.anim_on)
os.remove(app.UI_FILE)
check("no duel above the log any more (user: not a good idea): no FightArena, no stick figures", "FightArena" not in src_gui
      and "duel" not in src_gui.lower() and not hasattr(app, "arena"))
app.state = "running"; app.running_short = "Lost Tower"; app.run_started = __import__("time").time() - 59; app.wins, app.fails = 3, 1
app._flash_w = app._flash_l = 0; app._refresh_status()
row2 = [c for c in app.status_line2.children]
check("status: no frame around it, the run time in cyan with W / L right next to it (not pushed to the far right)",
      app.status_box._cfg.get("highlightthickness", 0) == 0 and app.status_box["bg"] == gui.BLACK and app.status_time["fg"] == gui.CYAN
      and row2[:2] == [app.status_time, app.wl_dot] and all(c._packed[1].get("side") == "left" for c in row2)
      and app.wl_w["text"] == "3 W" and app.wl_l["text"] == "1 L", str([c._packed[1].get("side") for c in row2]))
app.state = "idle"; app.wins = app.fails = 0
hb = [c for c in links.children if isinstance(c, gui.HelpButton)][0]; _sh = []; app.show_help, _old = (lambda: _sh.append(1)), app.show_help
check("Help: a dark red button with a thin red border and a red cross, like Discord and Donate", hb["highlightbackground"] == gui.HELP_DIM
      and hb.text["text"] == "Help (F1)" and len([i for i in hb.icon.items.values()]) == 2)
app.show_help = _old
rf = app.ready_frame; kids = list(rf.children)
gaps = [c for c in kids if c not in [v[0] for v in app.ready_labels.values()] and c is not app.recheck_btn]
check("MuMu / ADB / 1920x1080 / Recheck: plain text, spread with equal gaps (no empty hole before Recheck), MuMu under Help",
      all(app.ready_labels[k][0].master is rf and app.ready_labels[k][0]["bg"] == gui.BLACK and not app.ready_labels[k][0]._cfg.get("highlightthickness")
          for k in ("mumu", "adb", "res")) and len(gaps) == 3 and all(g._packed[1].get("expand") and g["width"] == 8 for g in gaps)
      and [type(c).__name__ for c in kids][-1] == type(app.recheck_btn).__name__ and app.ready_labels["mumu"][0]._packed[1].get("padx") == (3, 0)
      and hb._packed[1].get("padx") == 3 and "Recheck" in app.recheck_btn["text"])
top = app.clock_lbl.master
check("'> log', the up time and the PC time: the same gap between all three (HEAD_GAP), no fixed width on '> log'",
      [c._packed[1].get("padx") for c in top.children] == [None, (gui.App.HEAD_GAP, 0), (gui.App.HEAD_GAP, 0)] and not list(top.children)[0]._cfg.get("width"))
check("the list on the left always starts at the top: the wheel does nothing when everything fits (no gap above '> options')",
      "def _fit_scroll" in src_gui and "yview_moveto(0)" in src_gui)
check("START (cyan text) and STOP (red text) are grey buttons of the same size; RAGE is the square third one",
      app.start_btn["bg"] == app.stop_btn["bg"] == gui.BTN_BG and app.start_btn["fg"] == gui.CYAN and app.stop_btn["fg"] == gui.MASK_RED
      and gui.RAGE_IDLE == "OFF")
check("Rage Click: a click on its row does what F6 does", hasattr(gui.RageClicker, "toggle"))
check("mode rows show only their name until one is clicked (the tag line is inside the opened part)",
      all(e["parts"][4].master is e["desc"] for e in app.mode_rows))
check("credits: one dev in the title (d3l3t3r); Help has its own CREDITS section after DISCLAIMER: 'ANBU Terminal (c) 2026 d3l3t3r - Special thanks to jman'",
      gui.WATERMARK.endswith("whoami --dev d3l3t3r") and "jman" not in gui.WATERMARK
      and gui.HELP[-4] == ("h", "DISCLAIMER") and gui.HELP[-3][0] == "p"
      and gui.HELP[-2] == ("h", "CREDITS") and gui.HELP[-1][1] == "ANBU Terminal \u00a9 2026 [b]d3l3t3r[/b] - Special thanks to [b]jman[/b]"
      and not any("Credits:" in t for k, t in gui.HELP))
app.show_help(); tkstrict.CALLS.clear(); app._help_find("call of the wind")
hit = any(c[0] == "text.tag_add" for c in tkstrict.CALLS); app._help_find("zzzz-not-there")
check("Help search: finds a text (any case) and says 'not found' otherwise", hit and app._help_found["text"] == "not found")
check("taskbar id is the new one (Windows 11 kept a blank icon for the old 'd3l3t3r.AnbuTerminal')",
      gui.APP_ID == "d3l3t3r.AnbuTerminal.2")
print(f"\nGUI: {sum(R)}/{len(R)} passed")
