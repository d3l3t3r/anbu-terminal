# ANBU Terminal - working notes (read AFTER dev/START_HERE.md; keep this file current: replace, do not append; max ~120 lines)

Hashes (sha256, first 12): bot.py 671d6ee6432d | gui.py 974a5d1f39e6 | anbu_bg.jpg 15e9a384a08e   -> verify with `sha256sum bot.py gui.py` at the start of every chat.
Published: up to 2.0.0 (2026-11-17, zip 335234 B, sha 0ad5402c3016). Exact copies in dev/versions/*_released-2.0.0.py. Next version must be > 2.0.0.

## User rules
- Chat in Romanian; everything in the app (code, comments, logs, GUI, README, CHANGELOG) in English; "MuMu Player" (two words, no version). Follow claude/coding-session-prompt.md.
- NEVER start release steps (prepare-release, activate-release, Version-upload blocks) unless the user says so. Drive uploads only when asked, only changed files.
- Never use Google Drive as a source of code. Never touch installer\, releases\, website\. Cowork sessions linked to the PC commit the changed files
  to C:\DEV\Anbu Terminal (bot.py, gui.py, dev\...); the full dev kit lives in anbu-dev.zip (`pack`).
- Short answers, complete code in files (not in chat), no intros / summaries / congratulations. Say STAMINA (never rice) in Exploration.
- Never draw known franchise characters (a Naruto/Sasuke duel was declined; the original stick-figure duel was later removed by the user).

## Layout and commands
- bot.py (engine), gui.py (window), start_gui.bat, anbu_bg.jpg (the mask). dev/NOTES.md, dev/START_HERE.md, dev/pack.py, dev/versions/,
  dev/tests/ (suites + data/ = ~160 JPEG fixtures).
- `python3 dev/tests/run_tests.py` = ALL 23 suites in parallel (~110 s). Expected: "ALL GREEN: 23 suites, 437/437 checks".
  Flaky under heavy load (seen once, passed on rerun): log_test 'Fight #1', tw_clear look counts.
- Every fix gets a test that FAILS on the old code (compare with dev/versions or a /tmp backup); a new suite goes into SUITES.
- `python3 dev/pack.py` = anbu-dev.zip (bot.py, gui.py, start_gui.bat, anbu_bg.jpg, dev/). Sandbox: Python 3.12/3.13, Pillow, no tkinter
  (tests use tkstrict.py; a real Tk render: uv python 3.12 + xvfb-run, no Pillow there), no PowerShell, no Windows. tesseract exists.

## Released in 2.0.0 (after 1.2.2) - each has a test
- Squad Assembly = ONE mode for Blood Clash / The Infinite Trial / Weekly Assault (squad_test, squad_loop_test, wb_squad_test):
  3 cards (Blood 310 / Infinite 968 / Weekly 1625, y 520) or 2 on older games (_squad_layout); Infinite only when its frame is cream,
  else Blood Clash. Same loop for all: Victory BLOOD_NEXT, Stage Failed BLOOD_AGAIN (lineup kept), offers/dialogs closed, unknown
  20 s -> ONE tap (960,200) + bot_unknown.png, "Limit reached" -> stop (or wait for the boss). Weekly no longer uses naruto_config.
  HeroTapper(watched=True) here: taps pause when the fight was not seen for 1.5 s.
- Call of the Wind = mode 'callwind' (wind_test): ticks 'Auto-select bonuses', Challenge, Pre-Battle (2 looks), climbs; the log
  counts RUNS ("Run #n from floor F" / "Run #n over: Victory, K floors cleared"), no W/L lines on purpose.
- World Boss: "go back to" Lost Tower / Call of the Wind / Tsukuyomi (REALM_PLACES, OCR finds the label on the Realm map; fixed spots
  as fallback); Auto = back to the mode (_wb_place). Leaf Village Defense found by OCR when the map is scrolled.
- Sensory Exploration = mode 'explore' (explore_test; Great Ninja War; WB Auto -> cultivation, no WB return to it yet). ALL by OCR:
  _exp_screen = nostamina | tasks ('Tasks') | lineup ('Set Lineup' + Quick Deploy / Ninjas Allowed) | congrats (centred title, no
  comma: the server banner 'Congratulations, [X] ...' is NOT it) | map ('sensory'/'exploration' top-left or Stored Clues / Clues
  restore / Sensitivity improved / Reward Preview) | popup | world. _exp_clean drops Android's Pointer-location bar.
  Map order: (1) claim every red ! (pixels); (2) 'Sensitivity improved!' ONLY when OCR shows 'Free'; (3) every task in READING ORDER
  (the green flag is NOT trusted): the Tasks window decides - Go -> start; Claim -> claim; Digging / countdown -> X, skipped until
  the countdown ends (_exp_countdown) or 5 min; a known name that is not Operation Hunt -> normal task, spot in not_hunt;
  (4) Operation Hunt (the fans 0/1..0/5): when nothing else is left and stamina >= 50, ONE hunt with the MOST STARS, 'Attack 5
  time(s)' sends every hunt; claimed later, the bot goes on; no new hunt for 10 min. Under 50 = FINALE (_finale): no new tasks,
  the last hunt if >= 25, then claims only (<= 10 min) and stop. 'Restore Stamina' -> X (EXP_RESTORE_X 1250,337), NEVER Use ->
  stamina 0 -> finale. Empty map 2 looks -> "Exploration is finished - no tasks left on the map". Start <= 50 -> refuses.
  World map = ONLY Explore; a task window's button (Scout / Marker / Assault / Attack / Attack 5) only in EXP_BUTTON_BOX
  (60,840)-(1300,1020) (place names on the map say 'Marker' too) and only when it stood still for 2 looks (the window slides);
  Go > 3 times on one task -> skipped 10 min. Set Lineup: ALWAYS Quick Deploy, then March (EXP_MARCH 120,940 when unread);
  2 rounds without leaving -> BACK, no march 10 min. 'No marches available' -> march tasks skipped 10 min. Never Reset.
  Stamina: full OCR -> _exp_stamina_pixels (EXP_DIGITS 8x12 templates from 7 real maps: 0 1 2 3 4 5 7; 6 8 9 unseen -> an
  unknown first digit of two counts as 8) -> cleaned corner OCR (ocr_box white_text) -> the pixel guess. TODO: add 6 / 8 / 9
  templates when a map with them comes. Waits: looks every 6 s when idle, taps 1.2-2.5 s.
- Low Power Mode (low_power_test): the game dims itself after 5-10 min without a touch; screenshot() -> _wake_up(): clock pixels
  (860,580-1060,650) first, no warm colours, pale emblem -> tap (960,800), look again, max 2 taps. ALL modes.
- OCR (ocr_shell_test, contract_test): OcrShell = ONE PowerShell for all reads (stdin = picture path; lines + __ANBU_OCR_END__);
  waits 20 s first / 10 s next; broken -> one-shot for that read; 3 failures -> one-shot 10 min; never answered -> one-shot for
  the run. Picture = a NEW bot_ocr_<n>.bmp every read (Windows keeps the last one open: [Errno 22] on reuse); the last 4 kept, an
  earlier run's all deleted at the first read, all deleted at exit (atexit _ocr_cleanup). PS1: UTF8 out/in, Dispose in finally, GC.
  Every text=True subprocess has errors='replace' (a 0x86 byte once stopped the mode). CREATE_NO_WINDOW on adb and PowerShell.
  A failed read in Exploration -> hiccup(): window shows "Huh? Still looking >.>" (white, max every 20 s), details -> bot_debug.txt
  (debug()); Copy diagnostics adds bot_debug.txt and bot_unknown.txt lines of the LAST run only.
- Speed: TapShell = ONE `adb shell` for all taps; _cands learns the screen rotation; _count asks cond once per COLOUR (getcolors),
  the same numbers 2x faster (perf_test checks equality with the per-pixel way).
- 2.0.0 extras: cheap gates before the expensive checks (_sampled navy title for Statistics / Application List, the offer X centre box
  via _count) - same answers, perf_test checks; Potato PC mode (Tools, last; ui.json "potato"; old "animations": false -> ON):
  no animations + BOT_POTATO=1 -> screenshot() at most once per POTATO_GAP 1 s; the animation timer runs at ANIM_IDLE_MS 400 when
  nothing moves; section titles '> x' bigger with a dim rule; Help contents = slim rows that follow the scroll (_help_follow);
  'Session summary: ...' at the end of every run (_count_session / session_summary: W/L, runs, tasks, claims, hunts, WB trips,
  stamina start -> end). GUI stop = taskkill /T /F (kills PowerShell + adb shell too); a normal end runs atexit _ocr_cleanup.
- Log colours: _WARN_RE also catches 'does not know', 'saved bot_unknown', 'not found - touching nothing', 'did not fill', 'did not
  leave after', 'did not start - skipped', 'do not work here', 'Speed test stopped', 'needs more than N to start', 'Nothing to claim
  or start', 'Could not reach', 'too late'. gui_suite checks a list (and that normal lines stay white).
- GUI (gui_suite; looks approved by the user on Windows): no title label (title bar "_ANBU-TERMINAL", dark DWM bar, cyan cursor
  '{@path}' from _tmp/anbu.cur, never the Windows hand). Left: status lines without a frame (RUNNING/IDLE + mode; run time in
  CYAN, then W / L next to it, W blinks cyan / L red) over START | STOP; grey italic summary; '> options' (World Boss with a
  NeonSelect "go back to", Spam Ninja Ultimate, Rage Click F6 as slim rows); '> mode' (Cultivation, Squad Assembly, Story, Ranked
  Battle, Lost Tower, Call of the Wind, Sensory Exploration, Tsukuyomi World; name only until selected); '> tools' with the
  toggle 'Explore'; watermark "whoami --dev d3l3t3r". _fit_scroll: the list always starts at the top when it fits.
  Log header = ONE grid, 2 rows of 36 px: [> log, up time (white), PC time (grey), plain digits, gap 14] ... [Help (red cross),
  Donate, Discord = red yellow blue (the user's flag easter egg), equal widths] / [Latest, Show, Folder, Clear] ... [MuMu ADB
  1920x1080 Recheck spread with equal gaps, MuMu under Help]. Nothing between the halves (the duel was removed: no animation there).
  Log over the neon mask (anbu_bg.jpg, MASK_OPACITY 175, BG_DIM 0.34, see-through black); red 0/1 rain only while a mode runs;
  ONE animation timer (ANIM_MS 60) that stops itself on a slow PC / minimised; 'Stop animations' in Tools (saved in _tmp/ui.json).
  The bot's \r\n endings are stripped (no doubled lines in Copy diagnostics). URL_RESOLUTION = the user's Google search.
  Help: 19 sections, search (Ctrl+F), last two DISCLAIMER and CREDITS ("ANBU Terminal (c) 2026 d3l3t3r - Special thanks to jman").

## Changelog: see CHANGELOG.md ([2.0.0] published). Draft for the next release: Fixed - Windows 11: the taskbar button showed a blank page instead of the mask
  (Windows kept a broken icon for the old taskbar id; new APP_ID d3l3t3r.AnbuTerminal.2 - a pinned button must be pinned again once).
  Fixed - World Boss from Call of the Wind: after Pause -> Exit the game asks 'leave?' (Friendly Reminder); the bot pressed Cancel
  in a loop and missed the boss. go_to_village now presses Confirm on a reminder right after Exit (max 2); other reminders still Cancel (wind_exit_test).
  Added - Squad Assembly: after a Stage Failed the game sometimes takes the spiritual beasts off ('You can still deploy spiritual
  beasts' reminder after Confirm). Only then: X (1251,340) -> paw (1647,68) -> tab 1 (231,212) -> Save (958,929) -> Confirm; max 2 per
  Stage Failed; elsewhere touch nothing. States 'beasts' (checked before 'lose': its Save passes Challenge Again) / 'reminder' (beast_test).
  Changed - World Boss from Call of the Wind / Lost Tower / Tsukuyomi: go_to_village(realm_ok=True) stops on the Realm Adventure map
  (_realm_map_visible: gold title + green) -> Leaf Village Defense by OCR label; after the boss Back -> map -> the mode by label.
  Label not read -> Back to the village, the old route. Pause menu also behind a bright skill flash (mean <= 80 + cream labels);
  Low Power never fires on a pause menu (its tap). wind_wb_test, data/windwb.
  go_to_village taps pause menu / reminder / result / unknown (Back) only when the same screen is seen in 2 looks in a row (unknown: also
  standing still); 40 looks max. Low Power is woken by screenshot() itself (tested on the WB trip).

## Why it is built this way (do not undo without a reason)
- Taps are fixed 1920x1080 coordinates; recognition = Pillow pixels + OCR (Windows OCR through PowerShell; rapidocr optional). No OpenCV
  (decisions.md); the only templates are the stamina digits. On an unknown screen the bot touches NOTHING (Squad / Wind: one tap after 20 s).
- Pre-Battle must be seen in 2 looks (3 right after a fight): bright fight frames fool the title test. The Statistics window is closed
  with X (1599,122) in every mode.
- fighting = moving + battle UI, so a freeze inside a fight is a "wait" state: never count states, count fights (FightTally).
- The Victory title is orange and so are skill names/fire: single-frame orange failed twice. Ranked taps Skip repeatedly; its result
  screen closes on any tap.
- adb: always with cwd = its own folder (else the ADB server locks app\ and updates fail, WinError 32); temp files only in _tmp.
- Calibrate only on DIRECT captures (remote-desktop recordings shift colours). Fixtures are JPEG; frames whose detector answer
  changes under JPEG were dropped.
- Updates: launcher.py replaces files one by one; user data (bot_log.txt, bot_debug.txt, bot_unknown.*, _tmp) is not in the release.
- Help text markup [b] cyan, [r] red, [o] orange, [g] green (help_segments); HELP is data in gui.py.
- Rage Auto Clicker (F6, Windows only): GetAsyncKeyState polling, 3 clicks/s +-150 ms, never over the program's own windows.

## Open
- NEVERIFICAT on real PCs: The Infinite Trial card when open; Realm map positions when scrolled; Rage clicker; adb blocked by a real
  antivirus; Exploration: 'No marches available' text, the Congratulations tap (960,1010), busy labels other than Digging.
- False victories: if they come back, ask for the three _tmp\victory_*.jpg files.
- Release: user commands prepare-release / activate-release / Version upload "release". See claude/release-process.md.
