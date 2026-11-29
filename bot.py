"""Anbu Terminal - game automation engine (bot.py)

Automates the daily routines of the game on MuMu Player over ADB: Cultivation Trip, Blood Clash, Weekly Assault,
Lost Tower, Ranked Battle, Story, Tsukuyomi World and an optional World Boss trip. Start it from the Anbu Terminal
window (gui.py) or from a console, as shown under "Usage".

How it works
  * The bot takes a screenshot, works out which screen it is on and presses only the buttons of that screen.
    On a screen it does not recognise it touches nothing.
  * Fights are left to the in-game Auto. With Spam Ninja Ultimate on (BOT_HERO_TAPS=1) the bot also taps the
    five hero cards during fights, in every mode except Ranked Battle and in the World Boss fights.
  * Cultivation, what "python bot.py" runs: floor list -> Challenge -> Pre-Battle -> Challenge -> fight ->
    Victory: arrow / Stage Failed: Challenge Again -> repeat.
  * World Boss (optional, still in test, works with every mode): at the times in BOT_BOSS_TIMES the bot backs out of the mode
    to the village, goes to Leaf Village Defense and attacks (Challenge -> fight -> Continue ...) until the boss is
    defeated or 15 minutes are over, then goes back to the place in BOT_WB_RETURN and the mode carries on.

Settings are the constants below, plus environment variables that the GUI sets for each run:
  BOT_HERO_TAPS=1             Spam Ninja Ultimate: tap the hero cards during fights
  BOT_POTATO=1                Potato PC mode: at most one look at the screen per second (less CPU, reacts up to 1 s later)
  BOT_BOSS_TIMES=14:00,22:00  World Boss start times on this PC's clock (empty = no World Boss)
  BOT_WB_RETURN=cultivation   where to go after the World Boss: cultivation, hellish, wind, fire, water, lightning, blood, infinite,
                              weekly, lost (Lost Tower) or callwind (Call of the Wind)

naruto_config.txt (an Auto Clicker export) must sit next to this file: its recorded taps are used by the 'click' tool.
Set USE_AUTOCLICKER_APP = True to let the Auto Clicker app do the tower clicking instead.

Usage  (python bot.py <mode>)
  (no mode)      Cultivation (start on its floor list)
  ranked         Ranked Battle: Match -> Skip -> tap out. Counts victories and fails and stops when Daily Attempts
                 reaches 0 (the number above Match is read with OCR; at most 30 matches if it cannot be read)
  blood          Squad Assembly modes, one loop for all three (start on Squad Assembly or on the mode's first screen):
  infinite       Challenge -> Confirm -> fight -> Victory arrow / Stage Failed: Challenge Again -> repeat.
  weekly         blood = Blood Clash, infinite = The Infinite Trial (Blood Clash while it is locked), weekly = Weekly
                 Assault (stops at "Limit reached")
  explore        Exploration (start on the Sensory Exploration map): claims finished missions, 'Sensitivity improved!' only
                 when Free, starts missions (Go -> Scout / Marker / Assault / Attack -> Quick Deploy -> March -> Explore), Operation
                 Hunt when nothing else is left (Attack 5 times on the one with most stars). Stops under 50 stamina.
  callwind       Call of the Wind (start on its main screen): ticks Auto-select bonuses if needed -> Challenge ->
                 Pre-Battle Challenge -> fight -> Victory: tap anywhere blank / Stage Failed: Challenge Again -> repeat
  lost           Lost Tower (start on the Lost Tower screen): Challenge -> Challenge -> Skip when the game offers it.
                 Ticks "don't show again" and presses Confirm on the first-time reminder
  story          Story (start on a stage's Pre-Battle screen or inside a fight): Challenge -> fight -> Victory: the
                 game starts the next stage by itself / Stage Failed: Challenge Again. Counts victories and fails
  tworld         Tsukuyomi World (start on its main screen): fights, then picks the bonus (Rage > highest ATK >
                 first card; scroll rewards: Sage Mode > Izanagi > any Genjutsu). Stops by itself when everything is
                 cleared. Needs OCR: test it first with "ocr" and "bonus"

Tools and tests
  test [SEC]     run the World Boss trip once, right now, from the current screen (at most SEC seconds, default 20)
  ocr            print the text the OCR reads on the current screen (checks that OCR works)
  bonus          on a Select Bonus screen: show what it reads and what it WOULD pick (presses nothing)
  click NAME [SEC]   replay one config like the Auto Clicker app, until Ctrl+C or for SEC seconds,
                 e.g.  python bot.py click infinity      or      python bot.py click WB 300
  tap X Y        send one tap (e.g. python bot.py tap 1759 928) to see whether taps work
  touches        show a dot and coordinates in MuMu wherever a tap lands (touches-off to undo)
  diag           long-press 5 spots one by one (with touches ON) to see which taps reach the game
  popup          say whether the special-offer pop-up is showing (clicks nothing)
  popup-test     wait up to 90 s for the pop-up to appear, then close it and report the result
  check          print the emulator's screen size and rotation (for troubleshooting)
  see            say which screen the bot recognises right now, and which mode starts from it (clicks nothing)
  speed          measure how long a screenshot and an adb call take on this PC (clicks nothing)
"""
import atexit
import base64
import datetime
import io
import json
import os
import random
import re
import subprocess
import sys
import threading
import time

try:
    from PIL import Image          # pip install pillow: lets the bot see the screen
except ImportError:
    Image = None

# ------------------------------------------------------------------- SETTINGS
ADB = ""                                                           # full path of MuMu Player's adb.exe; empty = the bot finds it in Program Files (see find_adb)
DEVICE = "127.0.0.1:16384"                                         # MuMu's ADB address (older MuMu: 127.0.0.1:7555; other emulators: see 'adb devices')
CONFIG_FILE = "naruto_config.txt"                                  # Auto Clicker export, next to this file (it must contain the TOWER_CONFIG and BOSS_CONFIG configs)

# World Boss start times on THIS PC's clock (24 h, HH:MM, comma separated). The GUI sets them per run through
# BOT_BOSS_TIMES; when bot.py is run by hand the default below is used. Empty = no World Boss.
BOSS_TIMES_DEFAULT = "14:00,22:00"
BOSS_LEAD_MIN = 1                   # the bot leaves the tower this many minutes BEFORE the boss time, so it is already there when the boss starts


def _parse_boss_times(text):
    """Turn '22:00, 14:00' (or '10:00 PM') into [(hour, minute), ...]: the moments the routine must start,
    i.e. each boss time minus BOSS_LEAD_MIN."""
    out = []
    for part in text.replace(";", ",").split(","):
        part = part.strip().upper()
        if not part:
            continue
        t = None
        for fmt in ("%H:%M", "%I:%M %p", "%I:%M%p"):
            try:
                t = datetime.datetime.strptime(part, fmt)
                break
            except ValueError:
                pass
        if t is None:
            sys.exit(f"Bad World Boss time '{part}'. Use 24 h HH:MM, for example 22:00")
        start = t - datetime.timedelta(minutes=BOSS_LEAD_MIN)
        out.append((start.hour, start.minute))
    return out


BOSS_TIMES = _parse_boss_times(os.environ.get("BOT_BOSS_TIMES", BOSS_TIMES_DEFAULT))
BOSS_LATE_MIN = 15                  # the bot goes to a boss only up to this many minutes AFTER its time (the time you set, on this PC's clock):
                                    # later the boss is almost surely dead, so a mode started that late is not pulled into the World Boss
BOSS_SECONDS = 15 * 60              # how long to stay at the World Boss (seconds)
TOWER_CONFIG = "infinity"           # hero-tap config that must exist in the export (the Auto Clicker app mode also uses it for the tower)
BOSS_CONFIG = "WB"
WB_RETURN = os.environ.get("BOT_WB_RETURN", "cultivation")   # where the bot goes after the World Boss: a TRIAL_CARDS name (the GUI sets it per run)
WB_START_WAIT_MIN = 5               # minutes to wait in Leaf Village Defense for the boss to start (its Challenge button is grey until then)

# False = the bot replays the config taps itself over ADB (no Auto Clicker app needed)
# True  = the Auto Clicker app does the tower clicking; the bot only switches its config for the World Boss
USE_AUTOCLICKER_APP = False

# Navigation taps, in 1920x1080 screen coordinates.
# Measured on the game itself (screen recordings and pointer-location readouts).
BACK = (50, 45)                     # yellow back arrow at the top left of every menu
OFFER_X = (1828, 333)               # X of the "Limited-Time Special Offer" pop-up (only tapped when the pop-up is detected)
STORY_TAP_NEXT = False              # Story Victory: False = wait for the game's own "Enter the next stage in 4 seconds"; True = tap the arrow at once
STORY_NEXT_WAIT = 8                 # seconds to wait on Victory before tapping the arrow anyway (blank space is never tapped: it would exit Story)
LT_CHALLENGE = (1578, 950)          # Lost Tower: Challenge on the Lost Tower screen
LT_PREBATTLE_CHALLENGE = (1746, 960)  # Lost Tower: Challenge on Pre-Battle Preparation
LT_REMINDER_CHECKBOX = (805, 628)   # "Don't show this again today" box of the first-time Friendly Reminder
LT_REMINDER_CONFIRM = (1092, 721)   # Confirm button of that reminder
LT_CLAIM_DISMISS = (1578, 950)      # empty spot below the gold band of the "Congratulations!" reward screen (where Challenge sits behind it);
                                    # it was (400, 650), which is ON the band
TW_CHALLENGE = (990, 843)           # Tsukuyomi World: the middle one of the 3 Challenge buttons (any of them works)
TW_SELECT_X = [609, 990, 1369]      # x of the 3 "Select" buttons on the Select Bonus screen (their y is TW_SELECT_Y)
TW_SELECT_Y = 904
TW_BLANK = (1538, 591)              # empty spot for "Tap anywhere blank to exit" on the Tsukuyomi World Victory screen
LT_SKIP = (460, 895)                # Skip button next to Pause / Speed Up / Auto (only some fights have it)
LT_SKIP_EVERY = 1.5                 # seconds before Skip may be pressed again (it was 3, and the press itself waited 1.5 more)
BLOOD_BUTTON = (1760, 940)          # Squad Assembly modes: round Challenge button (first screen) / Confirm button (Set Lineup)
SQUAD_UNKNOWN_TAP = (960, 200)      # Squad Assembly modes: the empty spot tapped ONCE after 20 s on a screen the bot does not know
BEAST_REMINDER_X = (1251, 340)      # Squad Assembly: X of the 'You can still deploy spiritual beasts' Friendly Reminder
BEASTS_BUTTON = (1647, 68)          # Set Lineup: the Spiritual Beasts button (paw, top right)
BEAST_PRESET_1 = (231, 212)         # Spiritual Beast Deployment: tab '1'
BEAST_SAVE = (958, 929)             # Spiritual Beast Deployment: Save
BEAST_FIX_TRIES = 2                 # times the beasts are put back after one Stage Failed (then: touch nothing)
SQUAD_UNKNOWN_AFTER = 20            # seconds on an unknown screen before that one tap
HERO_FEED_MAX = 1.5                 # Spam Ninja Ultimate: the hero taps pause when the fight was last SEEN longer ago than this
BLOOD_HEROES = [(1327, 962), (1435, 973), (1566, 943), (1682, 939), (1849, 929)]   # the 5 hero cards, in order (measured on the fight screen)
BLOOD_AGAIN = (939, 873)            # "Challenge Again" on the Stage Failed screen (shared by most modes)
BLOOD_NEXT = (1538, 591)            # the arrow on the Victory screen (shared by most modes)
# Hero taps during fights (every mode except Ranked Battle). OFF by default: the in-game Auto fights instead.
# ON = the bot taps the hero cards itself. A late tap can open a menu or block the bot,
# so with this ON the bot must be SUPERVISED. The GUI sets it per run through the BOT_HERO_TAPS environment variable ("1" = ON).
HERO_TAPS = os.environ.get("BOT_HERO_TAPS", "0") == "1"
POTATO = os.environ.get("BOT_POTATO", "0") == "1"   # Tools > Potato PC mode: at most one look at the screen per POTATO_GAP s
POTATO_GAP = 1.0


class FightTally:
    """Counts fights, not looks. The fight state can flicker inside ONE fight (a skill animation freezes the screen for a moment, so the
    bot briefly stops seeing a fight and then sees it again) and every return used to be logged as a new "Fight #n": 127 fights for 28
    results. A new fight is counted only after something that ends a fight was handled (a result screen, Pre-Battle, the floor list,
    ...) or after 8 s without a fight look."""
    GAP = 8

    def __init__(self):
        self.open = False
        self.last = 0.0

    def look(self, now):
        """A fight look. True when it starts a new fight."""
        new = (not self.open) or (now - self.last > self.GAP)
        self.last = now
        self.open = True
        return new

    def end(self):
        self.open = False


def fight_tag():
    """' - tapping heroes' when Spam Ninja Ultimate is ON, nothing when the in-game Auto fights (the usual case)."""
    return " - tapping heroes" if HERO_TAPS else ""
# Ranked Battle taps, from pointer-location readouts: device (X, Y) -> game (x = Y, y = 1080 - X)
RANKED_MATCH = (1571, 802)          # yellow "Match" button on the Ranked Battle screen
RANKED_SKIP = (247, 892)            # "Skip" during a fight, bottom left (the round x4 "Speed Up" button is the one beside it)
RANKED_BLANK = (960, 935)           # empty spot used to leave the Victory / Stage Failed screen ("Tap anywhere blank to exit")
RANKED_SKIP_DELAY = 0.0             # seconds between the start of the fight and the first Skip tap (0 = as soon as the fight is seen)
RANKED_SKIP_RETRY = 1.0             # seconds between Skip taps until the fight ends (a tap that comes too early is ignored by the game)
RANKED_SPAM = 3                     # taps on the result screen, 0.3 s apart (so it closes at once)
RANKED_MAX_MATCHES = 30             # matches per run when the "Daily Attempts" number on screen cannot be read (= the daily attempts)
BLOOD_HERO_SPEED = 1.0              # hero-tap speed of HeroTapper (1.0 = normal, 0.5 = twice as fast)
APPLICATION_X = (1708, 128)         # X of the "Application List" dialog (only tapped when that dialog is detected)
STATISTICS_X = (1599, 122)          # X of the "Statistics" window (only tapped when that window is detected)
WEEKLY_MOTION = 8                   # the screen counts as "moving" (a fight is running) when two looks differ by at least this much
WEEKLY_DELAY = 1.0                  # seconds between button taps in Weekly mode and Blood Clash (it was 1.5)
CHALLENGE_SETTLE = 2.0              # seconds to wait after pressing Challenge before looking again: the next screen shows up in about 1 s (it was 3)
RESULT_SETTLE = 1.2                 # seconds to wait after the Victory arrow / Challenge Again (it was 2)
CHECK_OFFER_EVERY = 120             # seconds between pop-up checks while the Auto Clicker app clicks the tower (0 = never)
CLEAR_SCREEN_TAP = (960, 895)       # "Challenge Again" on Stage Failed / empty area on Victory; harmless during a fight
PAUSE = (144, 900)                  # pause button during a fight (bottom left)
EXIT = (672, 513)                   # "Exit" in the pause menu
HOME_REALM_ADVENTURE = (316, 659)   # village -> Realm Adventure
REALM_NEXT_PAGE = (1830, 540)       # yellow arrow on the right edge of Realm Adventure
REALM_LEAF_DEFENSE = (520, 738)     # Leaf Village Defense building on the 2nd page
# Realm Adventure places the World Boss can go back to: (label read with OCR, page 1 tap or None, page 2 tap or None). The map can open
# scrolled (it remembers where you were), so the label is looked for first and the fixed taps are only the fallback.
REALM_PLACES = {"lost": ("Lost Tower", (585, 430), None), "callwind": ("Call of the Wind", None, (200, 790)),
                "tworld": ("Tsukuyomi World", None, (1160, 240))}   # ("wind" = Wind Trial)
REALM_LABEL_TO_BUILDING = 110       # the building stands this far above its label
WIND_CHALLENGE = (1783, 951)        # Call of the Wind: the round Challenge button on its main screen
WIND_AUTO_TICK = (985, 1006)        # Call of the Wind: the "Auto-select bonuses" tick box (bottom middle)
WIND_BLANK = (960, 938)             # Call of the Wind Victory: the "Tap anywhere blank to exit" text
WIND_AGAIN = (962, 893)             # Call of the Wind Stage Failed: Challenge Again
WB_LOBBY_CHALLENGE = (1573, 972)    # Leaf Village Defense: the gold Challenge button (grey when the boss is not there)
WB_CONTINUE = (961, 905)            # "Continue" on the World Boss Victory screen while the boss is still alive
WB_POPUP_CANCEL = (830, 722)        # Cancel on a "Friendly Reminder" dialog (e.g. the auction pop-up; Go is never pressed)
WB_BLANK = (300, 760)               # empty spot used to leave a result screen ("Tap anywhere blank to exit")
HOME_CULTIVATION_TRIP = (1385, 738) # village -> Cultivation Trip
HOME_SQUAD_ASSEMBLY = (1075, 620)   # village -> Squad Assembly (the screen with the Blood Clash and Weekly Assault cards)
SQUAD_CARDS_2 = {"blood": (645, 540), "weekly": (1290, 540)}  # Squad Assembly with 2 cards (before the game added The Infinite Trial)
SQUAD_CARDS_3 = {"blood": (310, 520), "infinite": (968, 520), "weekly": (1625, 520)}   # Squad Assembly with 3 cards (2026-11 update)
SQUAD_CARDS = SQUAD_CARDS_3            # every Squad Assembly place the bot can open (World Boss "go back to" names)
SQUAD_FRAMES_2 = (348, 933, 1009, 1595)   # x of the cream card-frame strips: 2 cards (Blood Clash left, Weekly Assault right)
SQUAD_FRAMES_3 = (20, 601, 1337)          # 3 cards: both edges of Blood Clash, left edge of Weekly Assault (it reaches the screen edge)
SQUAD_FRAMES_MID = (640, 1298)            # the frame of The Infinite Trial: cream when it is open, greyed while it is locked
SQUAD_NAMES = {"blood": "Blood Clash", "infinite": "The Infinite Trial", "weekly": "Weekly Assault"}
# The Cultivation Trip has 6 trials. TOWER_TRIAL is the one the bot re-enters after the World Boss:
#   "cultivation" | "hellish" | "fire" | "lightning" | "wind" | "water"   (a trial that is closed today cannot be entered)
TOWER_TRIAL = "cultivation"
TRIAL_CARDS = {
    "cultivation": (791, 494),      # centre-left card  (Cultivation Trip)
    "hellish": (1135, 494),         # centre-right card (Hellish Trial)
    "fire": (286, 337),             # left, top
    "lightning": (286, 752),        # left, bottom
    "wind": (1629, 337),            # right, top
    "water": (1629, 752),           # right, bottom
}
FLOOR_CHALLENGE = (1759, 928)       # Challenge button on the floor list
PREBATTLE_CHALLENGE = (1746, 949)   # Challenge button on Pre-Battle Preparation

# Auto Clicker app: floating toolbar and menus (only used when USE_AUTOCLICKER_APP is True)
APP_PLAY_STOP = (38, 378)           # blue play / stop button
APP_GEAR = (38, 635)                # gear -> opens the config dialog
APP_CONFIG_BUTTON = (625, 303)      # pink config-name button inside the dialog -> opens the list
APP_LIST_X = 620                    # x to tap inside the "Select a configuration" list
APP_LIST_FIRST_Y = 163              # y of the first entry in the list
APP_LIST_STEP = 84                  # distance between entries (list order = order in the config file)


# -------------------------------------------------------------------- HELPERS
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot_log.txt")


LOG_MAX_BYTES = 5_000_000            # bot_log.txt is moved to bot_log.txt.1 when it gets this big (one older file is kept)


def log(msg):
    line = f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    try:
        if os.path.getsize(LOG_FILE) > LOG_MAX_BYTES:
            os.replace(LOG_FILE, LOG_FILE + ".1")
    except OSError:                  # no log file yet, or it is in use: nothing to rotate
        pass
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:   # every line is also saved in bot_log.txt, so a long run can be reviewed afterwards
            f.write(line + "\n")
    except OSError:
        pass


def debug(msg):
    """A detail for the developers only: saved in bot_debug.txt next to bot_log.txt (Copy diagnostics adds the lines of the last
    run), NOT shown in the window."""
    try:
        path = os.path.join(os.path.dirname(LOG_FILE), "bot_debug.txt")
        if os.path.isfile(path) and os.path.getsize(path) > LOG_MAX_BYTES:
            os.replace(path, path + ".1")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except OSError:
        pass


def hiccup(detail):
    """A small passing problem (one screen could not be read, ...): the details go to bot_debug.txt, the window only gets a calm
    line (at most every 20 s), not an orange warning - the user: it is not a problem for them."""
    debug(detail)
    now = time.time()
    if now - getattr(hiccup, "last", 0.0) >= 20:
        hiccup.last = now
        log("Huh? Still looking >.>")


ADB_SEARCH_ROOTS = (r"C:\Program Files", r"C:\Program Files (x86)")       # MuMu Player must be installed in one of these folders


def find_adb():
    """Return the path of MuMu's adb.exe: the ADB setting if that file exists, otherwise a search in Program Files and
    Program Files (x86), limited to their MuMu / Netease folders so that it stays fast."""
    if ADB and os.path.isfile(ADB):
        return ADB
    if ADB:
        log("ADB path in settings not found - looking for MuMu Player's adb.exe in Program Files...")
    for root in ADB_SEARCH_ROOTS:
        if not os.path.isdir(root):
            continue
        try:
            tops = sorted(os.listdir(root))
        except OSError:
            continue
        for top in tops:
            if not any(key in top.lower() for key in ("mumu", "netease", "nemu")):
                continue
            base = os.path.join(root, top)
            base_depth = base.count(os.sep)
            for dirpath, dirnames, filenames in os.walk(base):
                if "adb.exe" in [f.lower() for f in filenames]:
                    found = os.path.join(dirpath, "adb.exe")
                    log(f"Found ADB: {found}")
                    return found
                if dirpath.count(os.sep) - base_depth >= 5:
                    dirnames[:] = []                          # adb.exe is never this deep
    sys.exit("Could not find MuMu's adb.exe. Install MuMu Player in C:\\Program Files or C:\\Program Files (x86), "
             "or paste the full path of adb.exe into the ADB = r\"...\" line at the top of bot.py.")


ADB_TIMEOUT = 20          # seconds after which one adb call is given up (a frozen adb server must not freeze the bot)
SCREEN_LOST_WARN = 30     # seconds without a screenshot before the log says so
SCREEN_LOST_EXIT = 300    # seconds without a screenshot before the bot stops (the GUI then shows "stopped with an error")


ADB_SPAWN_RETRY = (0.3, 0.7, 1.5, 3.0)    # seconds to wait before each new try when adb.exe cannot be started
ADB_BLOCKED_HELP = ("An antivirus or Windows Defender may be blocking MuMu Player's adb.exe: add the MuMu Player folder to its "
                    "exclusions, restart MuMu Player and press START again.")
_adb_error = None                          # why adb.exe could not be started (None = it starts fine)
_adb_error_logged = 0.0                    # when the log last said so


def _adb_cwd():
    """The folder of adb.exe (the MuMu Player folder). adb.exe must always start there, never in the bot's folder (app\\): the ADB server
    stays in the background after the bot ends and would keep its working folder locked, which blocks the launcher's updates (WinError 32)."""
    folder = os.path.dirname(ADB)
    return folder if folder and os.path.isdir(folder) else None


def _run_adb(args, **kwargs):
    """Runs adb.exe. Starting the program can fail for a moment on some PCs (PermissionError: [WinError 5] Access is denied: an
    antivirus or Windows Defender scanning adb.exe, or MuMu Player replacing it). That used to end the whole bot with a traceback.
    It is tried again a few times; None means adb.exe could not be started at all (the caller counts that as 'no answer', and the
    screen-lost watchdog decides when to give up). A timeout is still raised, as before."""
    global _adb_error, _adb_error_logged
    kwargs.setdefault("cwd", _adb_cwd())
    kwargs.setdefault("creationflags", getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for wait in (0.0,) + ADB_SPAWN_RETRY:
        if wait:
            time.sleep(wait)
        try:
            r = subprocess.run([ADB, *args], **kwargs)
        except OSError as e:                                    # PermissionError, FileNotFoundError, a file in use ...
            _adb_error = getattr(e, "strerror", None) or str(e)
            now = time.time()
            if now - _adb_error_logged >= 30:
                _adb_error_logged = now
                log(f"Could not start adb.exe ({_adb_error}) - trying again")
            continue
        if _adb_error is not None:
            _adb_error = None
            log("adb.exe starts again")
        return r
    return None


def adb(*args):
    try:
        r = _run_adb(["-s", DEVICE, *args], capture_output=True, text=True, errors="replace", timeout=ADB_TIMEOUT)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, "", f"adb timed out after {ADB_TIMEOUT} s")
    if r is None:
        return subprocess.CompletedProcess(args, 1, "", f"adb.exe could not be started ({_adb_error})")
    return r


class TapShell:
    """ONE 'adb shell' kept open for all taps. Starting adb.exe for every tap cost a new process each time (6-7 per second with Spam
    Ninja Ultimate ON, each one scanned by the antivirus): the heaviest load on slow PCs. Each command waits for its own end marker,
    so taps never pile up in the shell. If the shell breaks it is started again; after 3 failures in a row the bot goes back to one
    adb call per tap for 60 s."""
    WAIT = 5.0

    def __init__(self):
        self.lock = threading.Lock()
        self.proc = None
        self.lines = None
        self.n = 0
        self.failures = 0
        self.off_until = 0.0

    def _start(self):
        import queue
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen([ADB, "-s", DEVICE, "shell"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1, cwd=_adb_cwd(), creationflags=flags)
        self.lines = queue.Queue()
        proc, lines = self.proc, self.lines

        def read():
            for line in proc.stdout:
                lines.put(line.strip())
            lines.put(None)                                     # the shell ended
        threading.Thread(target=read, daemon=True).start()

    def close(self):
        proc, self.proc = self.proc, None
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass

    def send(self, cmd):
        """Run cmd in the shell and wait until it is done. Returns its output ('' = none) or None if the shell cannot be used."""
        import queue
        if time.time() < self.off_until:
            return None
        with self.lock:
            try:
                if self.proc is None or self.proc.poll() is not None:
                    self._start()
                self.n += 1
                marker = f"__anbu{self.n}__"
                self.proc.stdin.write(f"{cmd}; echo {marker}\n")
                self.proc.stdin.flush()
                out, end = [], time.monotonic() + self.WAIT
                while True:
                    line = self.lines.get(timeout=max(0.05, end - time.monotonic()))
                    if line is None:
                        raise BrokenPipeError("adb shell ended")
                    if line.endswith(marker) and "echo" not in line:     # (a prompt may stand in front of it)
                        break
                    if line:
                        out.append(line)
                self.failures = 0
                return "\n".join(out)
            except (OSError, ValueError, queue.Empty):
                self.close()
                self.failures += 1
                if self.failures >= 3:
                    self.failures = 0
                    self.off_until = time.time() + 60
                return None


_taps = TapShell()


_RESULTS = {"Victory": 0, "Stage Failed": 0}


def log_result(kind, action):
    """'Victory (#3) -> arrow' / 'Stage Failed (#1) -> Challenge Again': the same result line in every mode (the window counts them)."""
    _RESULTS[kind] += 1
    log(f"{kind} (#{_RESULTS[kind]}) -> {action}")


def tap(point, wait=1.5):
    x, y = point
    xx, yy = x + random.randint(-3, 3), y + random.randint(-3, 3)
    _press(xx, yy, random.randint(60, 100))
    time.sleep(wait)


def load_configs():
    here = os.path.dirname(os.path.abspath(__file__))
    path = CONFIG_FILE if os.path.isabs(CONFIG_FILE) else os.path.join(here, CONFIG_FILE)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        sys.exit(f"naruto_config.txt was not found next to bot.py: {path}")
    except json.JSONDecodeError as e:
        sys.exit(f"naruto_config.txt is not valid JSON ({e}). Export it again from the Auto Clicker app.")
    by_name = {c["name"].strip(): c for c in data}
    for need in ((TOWER_CONFIG, BOSS_CONFIG) if USE_AUTOCLICKER_APP else (TOWER_CONFIG,)):     # the World Boss no longer replays 'WB'
        if need not in by_name:
            sys.exit(f"Config '{need}' not found in {path}. Found: {list(by_name)}")
    return by_name


_warned = set()


def _press(x, y, hold):
    """Send one tap through the open adb shell (TapShell); one adb call per tap if the shell cannot be used.
    Each distinct adb error is reported only once."""
    out = _taps.send(f"input swipe {x} {y} {x} {y} {hold}")
    if out is None:
        r = adb("shell", "input", "swipe", str(x), str(y), str(x), str(y), str(hold))
        out = (r.stdout + r.stderr).strip()
    if out and out not in _warned:
        _warned.add(out)
        log("adb said: " + out)


def run_cycle(config, speed=1.0):
    """Replay one pass of a config like the Auto Clicker app does: tap, wait its delay, next tap.
    Each tap is fired at its exact time from its own thread, so adb's start-up time does not
    stretch the delays. Configs with antiDetection get a little random jitter."""
    anti = config.get("antiDetection")
    spread = 6 if anti else 3
    at, timers = 0.0, []
    for t in config["targets"]:
        x = t["xPos"] + random.randint(-spread, spread)
        y = t["yPos"] + random.randint(-spread, spread)
        delay = t["delayValue"] / 1000.0 * speed                # delayUnit 0 = milliseconds
        hold = int(min(80, max(20, delay * 500)))               # press length in ms
        timer = threading.Timer(at, _press, (x, y, hold))
        timer.start()
        timers.append(timer)
        at += delay * (random.uniform(0.85, 1.25) if anti else 1.0)
    time.sleep(at)
    for timer in timers:
        timer.join()


def run_config_for(config, seconds):
    end = time.time() + seconds
    while time.time() < end:
        run_cycle(config)


# --------------------------------------------------------------------- ROUTES
def leave_tower_to_home():
    log("Leaving the tower")
    open_pause_menu()
    tap(EXIT, 3)          # -> floor list
    close_offer_popup()
    tap(BACK, 2)          # -> Cultivation Trip card screen
    close_offer_popup()
    tap(BACK, 3)          # -> village
    close_offer_popup()


def home_to_leaf_defense():
    log("Going to Leaf Village Defense")
    close_offer_popup()
    tap(HOME_REALM_ADVENTURE, 3)   # Realm Adventure (first page: Lost Tower, Ninja Training ...)
    realm_to_leaf_defense()


def realm_to_leaf_defense():
    """Realm Adventure is on screen (from the village, or straight from Call of the Wind / Lost Tower / Tsukuyomi World with one
    Back): open Leaf Village Defense, by its label when OCR reads it, else on the second page."""
    spot = _realm_label_tap("Leaf Village Defense")       # the map can open scrolled (it remembers where you were): read it first
    if spot is not None:
        tap(spot, 3)
        return
    tap(REALM_NEXT_PAGE, 2.5)      # second page with Leaf Village Defense
    spot = _realm_label_tap("Leaf Village Defense")
    tap(spot or REALM_LEAF_DEFENSE, 3)     # opens Leaf Village Defense


def leaf_defense_to_home():
    log("Leaving Leaf Village Defense")
    tap(BACK, 2)    # -> Realm Adventure map
    tap(BACK, 3)    # -> village


def home_to_tower_battle():
    log("Re-entering the Cultivation Tower")
    tap(HOME_CULTIVATION_TRIP, 3)
    tap(TRIAL_CARDS[TOWER_TRIAL], 3)   # -> floor list of the chosen trial
    tap(FLOOR_CHALLENGE, 3)      # -> Pre-Battle Preparation
    tap(PREBATTLE_CHALLENGE, 6)  # -> VS screen -> battle


# ----------------------------------------------------------- SCREEN DETECTION

_raw_failures = 0                    # consecutive times the raw screenshot failed while the PNG one worked; at 3 raw is given up


def _raw_to_image(data):
    """Turn the output of 'screencap' (no -p): a 12 or 16 byte header (width, height, format) and the RGBA pixels."""
    if len(data) < 16:
        return None
    w, h, fmt = (int.from_bytes(data[i:i + 4], "little") for i in (0, 4, 8))
    if not (100 <= w <= 8000 and 100 <= h <= 8000) or fmt != 1:         # format 1 = RGBA_8888
        return None
    header = len(data) - w * h * 4
    if header not in (12, 16):
        return None
    try:
        return Image.frombuffer("RGBA", (w, h), data[header:], "raw", "RGBA", 0, 1).convert("RGB")
    except Exception:
        return None


_last_look = 0.0                      # when the last screenshot was taken (Potato PC mode spaces them out)
_screen_lost_since = None               # when the screen stopped being readable (None while it can be read)
_screen_warned = 0.0                    # when the log last said that it cannot be read
RECONNECT_AFTER = 3                     # seconds without a screenshot before the bot connects to the emulator again
RECONNECT_EVERY = 10                    # seconds between two such tries while the screen still cannot be read
_last_reconnect = 0.0
_reconnect_noted = None                 # the outage (its start time) the log already said "connecting again" about


def _reconnect():
    """'adb connect' again. The ADB server forgets the emulator whenever it is restarted (killed by an antivirus or by hand, restarted by
    MuMu Player, 'adb kill-server'): the bot used to wait for 5 minutes and stop although MuMu Player was fine, because 'adb connect' ran
    only once, at START. At most one try every RECONNECT_EVERY seconds. True if adb says it is connected."""
    global _last_reconnect
    now = time.time()
    if now - _last_reconnect < RECONNECT_EVERY:
        return False
    _last_reconnect = now
    try:
        r = _run_adb(["connect", DEVICE], capture_output=True, text=True, errors="replace", timeout=ADB_TIMEOUT)
    except subprocess.TimeoutExpired:
        return False
    out = ((r.stdout or "") + (r.stderr or "")).lower() if r is not None else ""
    return "connected to" in out and "cannot" not in out and "failed" not in out


def _screenshot_once():
    """One look at the screen: raw pixels first, PNG as the fallback. None if adb gave nothing usable (or did not answer in time).
    If raw does not work on this PC (3 failures in a row) the PNG way is used for good."""
    global _raw_failures
    try:
        if _raw_failures < 3:
            r = _run_adb(["-s", DEVICE, "exec-out", "screencap"], capture_output=True, timeout=ADB_TIMEOUT)
            if r is None:                                       # adb.exe could not be started (already logged)
                return None
            img = _raw_to_image(r.stdout)
            if img is not None:
                _raw_failures = 0
                return img
        r = _run_adb(["-s", DEVICE, "exec-out", "screencap", "-p"], capture_output=True, timeout=ADB_TIMEOUT)
        if r is None:
            return None
    except subprocess.TimeoutExpired:
        return None
    try:
        img = Image.open(io.BytesIO(r.stdout)).convert("RGB")
    except Exception:
        return None
    if _raw_failures < 3:
        _raw_failures += 1
        if _raw_failures == 3:
            log("Raw screenshots do not work here - using PNG screenshots (a little slower)")
    return img


LOW_POWER_TAP = (960, 800)             # the middle-bottom of the screen: 'Tap anywhere' (below the clock, away from buttons)


def _low_power_visible(img):
    """The game's own 'Low Power Mode' (after 5-10 minutes without a touch): the whole screen dimmed to a dark blue, a big pale
    emblem and a clock in the middle, 'Tap anywhere to turn off low power mode.' The game keeps running behind it, but the bot could
    not see Victory / Stage Failed through it (the user's Call of the Wind stood on it). The cheap test (the clock's pale cyan digits)
    comes first, so an ordinary screen costs a few ms."""
    if _count(img, (860, 580, 1060, 650), lambda r, g, b: g > 195 and b > 215 and r > 150 and b >= r) < 1500:
        return False
    w, h = img.size
    thumb = img.convert("RGB").crop((0, h * 40 // 1080, w, h)).resize((480, 260))   # (not the top 40 px: Android's red pointer bar)
    warm = sum(1 for r, g, b in _pixels(thumb) if r > 180 and r > b + 60)          # any red / orange / yellow left = a real screen
    if warm > 40:
        return False
    if _count(img, (800, 140, 1120, 470), lambda r, g, b: 120 < g < 235 and 120 < b < 235 and r < g - 10 and abs(g - b) < 40) <= 8000:
        return False
    return not _is_pause_menu(img)          # a pause menu over a blue skill flash looks alike (its middle tap would hit nothing good)


def _wake_up(img):
    """Low Power Mode on: tap the middle (as the game asks) and look again, at most twice. Returns the new picture."""
    for _ in range(2):
        if img is None or not _low_power_visible(img):
            return img
        log("The game went into Low Power Mode - tapping the middle to wake it up")
        tap(LOW_POWER_TAP, 1.5)
        img = _screenshot_once()
    return img


def screenshot():
    """The screen as a PIL image, or None. When it cannot be read for a while the log says so, and after SCREEN_LOST_EXIT seconds
    the bot stops, so a closed emulator is not mistaken for a bot that is working. The time is counted from the first failed look,
    so a long pause between two looks (the PC slept) does not stop the bot by itself."""
    global _screen_lost_since, _screen_warned, _reconnect_noted, _last_look
    if POTATO:                                                   # a slow PC: no more than one look per POTATO_GAP (taps are not slowed)
        wait = POTATO_GAP - (time.monotonic() - _last_look)
        if wait > 0:
            time.sleep(wait)
        _last_look = time.monotonic()
    img = _screenshot_once()
    now = time.time()
    if img is not None:
        _screen_lost_since, _screen_warned = None, 0.0
        return _wake_up(img) or img
    if _screen_lost_since is None:
        _screen_lost_since = now
    lost = now - _screen_lost_since
    if lost >= RECONNECT_AFTER and not _adb_error:                  # adb answers but does not know the emulator any more: connect again
        if _reconnect_noted != _screen_lost_since:
            _reconnect_noted = _screen_lost_since
            log(f"Lost the connection to MuMu Player - connecting again ({DEVICE})")
        if _reconnect():
            img = _screenshot_once()
            if img is not None:
                log(f"Connected to MuMu Player again ({DEVICE})")
                _screen_lost_since, _screen_warned = None, 0.0
                return img
    if lost >= SCREEN_LOST_EXIT:
        if _adb_error:
            sys.exit(f"adb.exe could not be started for 5 minutes ({_adb_error}). {ADB_BLOCKED_HELP}")
        sys.exit("Cannot read the screen for 5 minutes. Is MuMu Player still running? Start it, open the game and press START again.")
    if lost >= SCREEN_LOST_WARN and now - _screen_warned >= SCREEN_LOST_WARN:
        _screen_warned = now
        if _adb_error:
            log(f"Cannot read the screen for {int(lost)} s - adb.exe cannot be started ({_adb_error})")
        else:
            log(f"Cannot read the screen for {int(lost)} s - is MuMu Player still running?")
    return None


def _is_pause_menu(img):
    """The pause menu: a dark screen with three white icons (Exit / Start Over / Continue) in a row. A bright skill flash behind
    it (Call of the Wind, 2026-11-19) can lift the screen above the usual 'dark': up to 80 is allowed when the three cream labels
    under the icons are there too."""
    from PIL import ImageStat
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    mean = ImageStat.Stat(img.convert("L")).mean[0]
    if mean > 80:
        return False
    for cx in (672, 960, 1245):
        box = (int((cx - 45) * sx), int((513 - 45) * sy), int((cx + 45) * sx), int((513 + 45) * sy))
        white = sum(1 for r, g, b in _pixels(img.crop(box)) if min(r, g, b) > 200)
        if white < 700 * sx * sy:
            return False
    if mean <= 50:
        return True
    cream = lambda r, g, b: r > 235 and g > 220 and 170 < b < 215 and r > b + 30
    return all(_count(img, (cx - 100, 592, cx + 100, 645), cream) >= 100 for cx in (672, 960, 1245))


def pause_menu_open():
    """True/False, or None if it can't be checked (pillow missing)."""
    if Image is None:
        return None
    img = screenshot()
    if img is None:
        return None
    cands = _cands(img)
    return any(_is_pause_menu(c) for c in cands)


def _offer_x_visible(img):
    """True only if the pop-up's bright yellow X is on screen: an X-shaped blob of warm pixels
    in all four quadrants around the button, with nothing else bright around it."""
    cx, cy = OFFER_X                                         # cheap gate first (it is checked on every look): the X's centre
    if _count(img, (cx - 12, cy - 12, cx + 13, cy + 13), lambda r, g, b: r > 215 and g > 120 and b < 235) < 100:
        return False                                         # (the full test below needs 150 of these)
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    px = img.load()
    cx, cy = OFFER_X
    quad = [0, 0, 0, 0]
    centre = ring = 0
    for dy in range(-90, 91):
        yy = int((cy + dy) * sy)
        if not 0 <= yy < h:
            continue
        for dx in range(-90, 91):
            xx = int((cx + dx) * sx)
            if not 0 <= xx < w:
                continue
            r, g, b = px[xx, yy]
            if not (r > 215 and g > 120 and b < 235):
                continue
            if abs(dx) <= 45 and abs(dy) <= 45:
                if abs(dx) <= 12 and abs(dy) <= 12:
                    centre += 1
                if dx != 0 and dy != 0:
                    quad[(dy > 0) * 2 + (dx > 0)] += 1
            else:
                ring += 1
    k = sx * sy
    return min(quad) >= 80 * k and centre >= 150 * k and ring <= 600 * k


# Reference thumbnails of the two Weekly Assault screens that have a button to press:
#   the Weekly screen (its left reward panel, 20x30 grey) and Set Lineup (the whole screen, 32x18 grey)
_WEEKLY_SCREEN_REF = base64.b64decode("KkQ8Ojg4NjhAODU0PjJFP0c8PDkqRjsyLTk7PDk2NDVFNEtDXlhPQCZGODw2PT4/LzFEPkg3UTxWWFNHJUM5RTAyOjk3MVM6SjJKL0M7STUmPkpcSEU7OTBui3x8VHJibWJENyhGSEJbOkRGQ2qBfmJSd5NvaEA3KEY6LTQwRjs9YG1dVlRzcYByQDcmRzRpLzA8PC5ulYaWVIRyfntIOCpJbUI6Nj8+NTw/NEQwQkhNR0ZAMG1URkJGQj80b4aAelRhZF1eS0gsWlBDRFpQR0RrgoRuVnZma2BFSCxhXEJQYlJIRGdyYVJaeHtzVFFzKUt8SlROQ0RCZJCKjlZ3ZmZ4TmQtSnCJVk5EREBVXlpiQU5BZFVMRSxIUGlrTkNCNVh1aHRRXFhXXEpFLUxYXFxMT0RLc5CUglh2jpByUkgtT1hHaVFUT09wenhbWYGhlG9VTCs5LmRANjY0OmaDeHVObmxkcD1EKyZUajQoKCgoQlhNSzg9QU5IKkEqQEUmKCgoKChEUVNPPDw5NjkqRTBANCkoMDApKFBubWBKQk9PRipHKko8ICZJQDYoTFVRLklYemhKKT4mIjEUJycnJyhOYllUSFRVREQ4eCspZUgmJycnKD9UV1Y8RUZHbIR6KiYnUzomJicoSFdfXUlMTluJfj4qJSk/KCQnJyZeeXx3YFBOYIdNLiolKB43Izo3J11qaThebnNaPSdLJyIXMyAfJiYmWmRWUV9eUT5QTIInIi1UJCUmJiZYeHx2WGZqam0zQyYhIiYmJiUmJiYlJSUmJiYnJyYt")
_LINEUP_SCREEN_REF = base64.b64decode("Qz8vJykjFwoJCAkJCiZDPV86DgoJDy8KIRoUODILCghHOjAlKyYaBQYbHiQqHjRHTDEhJyQspSJURiNJFg4LCgwMCggICAUFBg4TZVEwEColETJsihQSEAwPFBoUGRALJTcvLjMkOjUmMzRfXkMLCgkKQFVeMzAmOzYxQUJIPyteZGlzkWZ3aGh3d2dQYgcNCQeYkWqYjW+ZinSUc5CSWFR5amiVZmZ1eHGZZ32DFi03CqafdqacfaWbfqJ9naBbWnh9daJqiXVxgnpvgII0hKYojJV+srCBha15pomEm2FgcGuFmXpubndmgmhtgBJWQBWMbn6gkH5dsmdcg2p6XmaIh4OMcI1+fpCIepSAGRsxGad2hJhpfmamcmN/kXxmYmJ6Zopuho6Glp+DqKwVFxcXsKGPpKSOn6iDlYuemHdmoaOHm4SkpoufqIOgsRgaGxy4vpO4wJG5wY28nq69djxyYVKBUWZ7UHJ2TnxsGxweH2JqU2NoUGVpTWVWW2ZEF1VMS0tSSEM5MygoIzk6NCgpJTY9OzMpJjJDODgvJReWkI2ZnKKrhX14bm1ygXt3bGxtfnx3c2tqf4J2X0E7TqtLckV7dGyCcoBOWHdxf0RUaDyBbHJfNXw8ZM6OS1tfwVF+X4RmZYRdg15WeFl8X19uX4JjcFhHdlZezlZrZWC8T4BifmBrfVl6ZGGEYoJbe35jhmByVWN3RWvMfWmCirNvjGiNcHKMaJJzfZFymXiDkm+WcYGNdJ53isfEyuLg")


def _battle_ui_visible(img):
    """True while a fight is on: the yellow X of the 'Hide damage floating text' panel (top-right) is visible
    and sits on that panel's dark backing."""
    from PIL import ImageStat
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    px = img.load()
    n = 0
    for y in range(int(47 * sy), int(91 * sy)):
        for x in range(int(1729 * sx), int(1773 * sx)):
            r, g, b = px[x, y]
            if r > 220 and g > 170 and b < 90:
                n += 1
    if n < 100 * sx * sy:
        return False
    backing = img.crop((int(1525 * sx), int(40 * sy), int(1700 * sx), int(100 * sy))).convert("L")
    return ImageStat.Stat(backing).mean[0] < 100


def _challenge_again_visible(img):
    """True if the gold 'Challenge Again' button (bottom centre) is showing."""
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    px = img.load()
    n = 0
    for y in range(int(866 * sy), int(914 * sy)):
        for x in range(int(845 * sx), int(1065 * sx)):
            r, g, b = px[x, y]
            if r > 225 and g > 160 and b < 90:
                n += 1
    return n >= 3000 * sx * sy


def _sig_diff(img, box, size, ref):
    """Average grey-level difference between a coarse thumbnail of img[box] and a stored reference (0 = same)."""
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    crop = img.crop((int(box[0] * sx), int(box[1] * sy), int(box[2] * sx), int(box[3] * sy)))
    px = list(_pixels(crop.resize(size, Image.BOX).convert("L")))
    return sum(abs(a - b) for a, b in zip(px, ref)) / len(ref)


def _victory_visible(img):
    """True if the big orange 'Victory' title is on screen, on the dim layer every Victory screen has. Measured on 9 real Victory screens
    (Cultivation, Ranked, World Boss, a user's screenshots): 17,000-25,000 orange pixels in the title zone, 57-59% of them in its middle,
    90-95% of the lower screen dark and at most 3.8% of it bright. Fight effects that look like a Victory (fire, skill names, cut-ins)
    failed at least one of these and were counted as victories: orange alone, then orange + 60% dark were not enough."""
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    px = img.load()
    n = inner = 0
    x0, x1, y0, y1 = int(780 * sx), int(1150 * sx), int(90 * sy), int(250 * sy)
    for y in range(int(80 * sy), int(330 * sy), 2):
        for x in range(int(620 * sx), int(1300 * sx), 2):
            r, g, b = px[x, y]
            if r > 235 and 70 < g < 215 and b < 70:
                n += 1
                if x0 <= x < x1 and y0 <= y < y1:
                    inner += 1
    if n * 4 < 12000 * sx * sy or inner < 0.45 * n:          # too little orange, or not gathered where the title is
        return False
    dark, bright = _lower_stats(img)
    return dark >= 0.85 and bright <= 0.07


def _lower_stats(img):
    """(dark, bright): the share (0..1) of the lower part of the screen (y 400-1000) that is dark (luminance < 70) and that is bright
    (> 140). A Victory / Stage Failed screen dims the whole game (90-95% dark, at most 4% bright); a fight does not."""
    w, h = img.size
    sy = h / 1080
    px = img.load()
    dark = bright = total = 0
    for y in range(int(400 * sy), int(1000 * sy), 6):
        for x in range(0, w, 6):
            r, g, b = px[x, y]
            lum = 0.3 * r + 0.59 * g + 0.11 * b
            total += 1
            if lum < 70:
                dark += 1
            elif lum > 140:
                bright += 1
    return dark / max(1, total), bright / max(1, total)


def _dark_fraction(img):
    """The dark share of the lower screen (Ranked: no Skip tap on a result screen that is fading in)."""
    return _lower_stats(img)[0]


def _title_mask(img):
    """The orange shape of the Victory title as a set of cells (the title zone cut into 25 x 68 cells; a cell counts when 30% of it is
    orange). A real Victory title stands still; skill names and effects that look like it move from one look to the next."""
    from PIL import ImageChops
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    r, g, b = img.crop((int(620 * sx), int(80 * sy), int(1300 * sx), int(330 * sy))).split()
    orange = ImageChops.darker(ImageChops.darker(r.point(lambda v: 255 if v > 235 else 0), g.point(lambda v: 255 if 70 < v < 215 else 0)),
                               b.point(lambda v: 255 if v < 70 else 0))
    cells = orange.resize((68, 25), Image.BOX).convert("RGB")
    return {i for i, p in enumerate(_pixels(cells)) if p[0] > 76}


_victory_saves = 0


def _save_victory_frame(img):
    """Keeps the last three frames the bot took for a Victory screen (_tmp\\victory_1..3.jpg next to bot.py). If someone sees victories
    that did not happen, these are the frames to look at. Best effort."""
    global _victory_saves
    try:
        folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp")
        os.makedirs(folder, exist_ok=True)
        img.save(os.path.join(folder, f"victory_{_victory_saves % 3 + 1}.jpg"), "JPEG", quality=70)
        _victory_saves += 1
    except OSError:
        pass


class VictoryWatch:
    """A Victory screen counts only when the title has the same shape in two looks in a row (overlap >= 75%; real titles: 91-99%, an
    orange effect 14%). Once confirmed it stays confirmed while the screen is there, so one Victory is never counted twice. Cost: one
    more look (about half a second) before the arrow is pressed."""
    OVERLAP = 0.75
    MAX_GAP = 2.5                           # seconds between the two looks

    def __init__(self):
        self.prev = None                    # (time, size, mask) of the last Victory candidate
        self.on = False

    def reset(self):
        self.prev, self.on = None, False

    def confirmed(self, cands, now):
        for c in cands:
            if _victory_visible(c):
                mask = _title_mask(c)
                prev, self.prev = self.prev, (now, c.size, mask)
                if self.on:
                    return True
                ok = (prev is not None and prev[1] == c.size and now - prev[0] <= self.MAX_GAP
                      and len(prev[2] & mask) / max(1, len(prev[2] | mask)) >= self.OVERLAP)
                if ok:
                    self.on = True
                    _save_victory_frame(c)
                return ok
        self.reset()
        return False


def _limit_reached_visible(img):
    """Weekly Assault when the event limit is reached: the top banner says only "Limit reached!" (one short line) instead of
    "Your next challenge will start from floor N." (two long lines), and the round button is Team Hall."""
    white = lambda r, g, b: min(r, g, b) > 190
    return (_round_button_visible(img) and _count(img, (880, 15, 1050, 70), white) >= 300
            and _count(img, (700, 15, 830, 70), white) < 60 and _count(img, (1100, 15, 1230, 70), white) < 60
            and _count(img, (700, 70, 1230, 110), white) < 60)


def _squad_state(cands, prev):
    """Which screen of Blood Clash / The Infinite Trial / Weekly Assault is this?  Returns (state, thumbnail), state one of:
    popup | dialog | fight | wait | victory | lose | limit | squad (Squad Assembly) | village | button (Challenge / Confirm)"""
    from PIL import ImageChops, ImageStat
    thumb = cands[0].convert("L").resize((96, 54))
    moving = prev is not None and ImageStat.Stat(ImageChops.difference(thumb, prev)).mean[0] >= WEEKLY_MOTION
    if any(_offer_x_visible(c) for c in cands):
        return "popup", thumb
    if any(_application_list_visible(c) or _statistics_visible(c) for c in cands):
        return "dialog", thumb                                 # a stray tap opened Application List / Statistics -> close it
    if any(_battle_ui_visible(c) for c in cands):
        return ("fight" if moving else "wait"), thumb          # a fight is running (still: a freeze inside the fight, touch nothing)
    if any(_beast_window_visible(c) for c in cands):
        return "beasts", thumb                                 # before 'lose': its gold Save passes the Challenge Again test
    if any(_reminder_visible(c) for c in cands):
        return "reminder", thumb                               # after Stage Failed: 'You can still deploy spiritual beasts'
    if any(_victory_visible(c) for c in cands):
        return "victory", thumb
    if any(_challenge_again_visible(c) for c in cands):
        return "lose", thumb
    if any(_limit_reached_visible(c) for c in cands):
        return "limit", thumb
    if any(_squad_layout(c) for c in cands):
        return "squad", thumb
    if any(_village_visible(c) for c in cands):
        return "village", thumb
    if any(_round_button_visible(c) or _challenge_button_visible(c) or _sig_diff(c, (0, 0, 1920, 1080), (32, 18), _LINEUP_SCREEN_REF) <= 28
           or _sig_diff(c, (0, 250, 520, 1000), (20, 30), _WEEKLY_SCREEN_REF) <= 22 for c in cands):
        return "button", thumb                                 # first screen -> Challenge, Set Lineup -> Confirm
    return "wait", thumb                                       # VS screen, fight intro, anything else: touch nothing


def _wind_state(cands, prev):
    """Which Call of the Wind screen is this?  (state, thumbnail), state one of:
    popup | dialog | fight | wait | victory | lose | prebattle | main | village"""
    from PIL import ImageChops, ImageStat
    thumb = cands[0].convert("L").resize((96, 54))
    moving = prev is not None and ImageStat.Stat(ImageChops.difference(thumb, prev)).mean[0] >= WEEKLY_MOTION
    if any(_offer_x_visible(c) for c in cands):
        return "popup", thumb
    if any(_application_list_visible(c) or _statistics_visible(c) for c in cands):
        return "dialog", thumb
    if any(_battle_ui_visible(c) for c in cands):
        return ("fight" if moving else "wait"), thumb
    if any(_victory_visible(c) for c in cands):
        return "victory", thumb
    if any(_challenge_again_visible(c) for c in cands):
        return "lose", thumb
    if any(_prebattle_visible(c) for c in cands):
        return "prebattle", thumb
    if any(_wind_main_visible(c) for c in cands):
        return "main", thumb
    if any(_village_visible(c) for c in cands):
        return "village", thumb
    return "wait", thumb


# -------------------------------------------------------------- EXPLORATION (Sensory Exploration)
# Read with OCR at every step: the bot taps a button only where it READS its name (Go, Scout, Marker, Assault, Attack, March, Explore,
# Sensitivity improved). The missions on the map have no text: they are found by the row of stars under each one, the red "!"
# (ready to claim) and the green flag (already on its way) next to it.
EXP_TASKS_X = (1704, 127)           # the X of the "Tasks" window
EXP_QUICK = (1824, 590)             # the round Quick Deploy button (when its name is not read)
EXP_MARCH = (120, 940)              # the big "March" at the bottom left of Set Lineup (its fancy letters are rarely read by OCR)
EXP_OVERLAY_Y = 24                  # Android "Pointer location" draws a bar of small texts (P: dX: dY: Xv: Yv: Prs: Size:) above y 24
EXP_CONGRATS_TAP = (960, 1010)      # an empty spot under the rewards of "Congratulations!"
EXP_MIN_STAMINA = 50                # Exploration stops below this much stamina (the counter at the top right, a rice ball icon)
EXP_HUNT_COST = 25                  # stamina of "Attack 5 time(s)"
EXP_LOOK_AGAIN = 6                  # s between two looks while waiting (claims show up quickly; was 20-30 s: too slow)
EXP_BUTTONS = ("Scout", "Marker", "Assault", "Attack")   # the button of a task's window on the world map (compared after _norm)
EXP_BUTTON_BOX = (60, 840, 1300, 1020)   # where the button of a task's window on the world map is (Marker at 468,935 when settled)
EXP_GO_TRIES = 3                    # Go on the same task this many times in a row (it never starts) -> skipped for 10 minutes
EXP_BUSY_SKIP = 300                 # s before a task found already on its way (no Go) is opened again (no countdown read)
EXP_HUNT_WAIT = 600                 # s: no second hunt this soon after one (Attack 5 times sends every hunt on the map)
EXP_STAMINA_BOX = (1692, 30, 1840, 96)     # the stamina number (right of the rice ball), read alone when the full screen misses it
EXP_RESTORE_X = (1250, 337)                # the X of the game's "Restore Stamina" window (it opens when there is no stamina left)
EXP_TASK_NAMES = ("Frontline Scout", "Flying Thunder God Marker", "Operation Assault", "Frontal Combat", "Renegade Hunt",
                  "Operation Hunt", "Heavenly Resonance")     # the task names seen so far (the title of the Tasks window)
EXP_NO_MARCH = ("Frontline Scout", "Flying Thunder God Marker")      # missions that need no march (compared after _norm)


EXP_DIGITS = {                      # the stamina digits (8x12, '1' = white), cut from the user's own maps (no 6, 8, 9 seen yet)
    "0": ('186642c3c3c3c3c3c342663c',),
    "1": ('1eff1f1f0707070707070707', '7cff3f0f0f0f0f0f0f0f0f0f'),
    "2": ('107e460202060c181830f0ff', '7c66460606040c081030f0ff', '7c6e460202060c081030f0ff', '3c6ec60206040c08103070ff', '187ec60606060c183870ffff', '18fec68206060c183030f0ff'),
    "3": ('38e68202063c0e020303c6fc', '38e6c202063e0e030303c67c', '7cc68202063e1e030303c7fe', '18fec203063e3f030383fe3c'),
    "4": ('040c1c14242444eeff060404',),
    "5": ('7f606060600603010183e77c', '7e7e60607c7e030303c7fe78', '067e4040607c02030382fe30'),
    "7": ('c3ff0306060c080808181838', 'c3ff0706060c0c0c08181010'),
}


def _exp_stamina_pixels(img):
    """The stamina read from the pixels of its digits (no OCR: Windows OCR misses short numbers like '4' or '34'): the white
    digits in EXP_STAMINA_BOX are cut apart and compared with EXP_DIGITS. Returns (value, exact): exact False when a digit is not
    known (6, 8, 9 not seen yet) - an unknown FIRST digit of two counts as 8 (so 'under 50' is never guessed), others as 0.
    (None, False) when no digit is found."""
    c = img.convert("RGB").resize((1920, 1080)).crop(EXP_STAMINA_BOX).convert("L")
    w, h = c.size
    px = c.load()
    cols = [any(px[x, y] > 200 for y in range(h)) for x in range(w)]
    found, x = [], 0
    while x < w:
        if not cols[x]:
            x += 1
            continue
        start = x
        while x < w and cols[x]:
            x += 1
        rows = [y for y in range(h) if any(px[i, y] > 200 for i in range(start, x))]
        if not 14 <= rows[-1] + 1 - rows[0] <= 24 or x - start > 20:   # not a digit (a speck, the edge of the icon)
            continue
        g = c.crop((start, rows[0], x, rows[-1] + 1)).point(lambda v: 255 if v > 200 else 0).resize((8, 12))
        gp = g.load()
        bits = int("".join("1" if gp[i, j] > 127 else "0" for j in range(12) for i in range(8)), 2)
        best, digit = 0.0, None
        for d, shapes in EXP_DIGITS.items():
            for shape in shapes:
                same = 96 - bin(bits ^ int(shape, 16)).count("1")
                if same / 96 > best:
                    best, digit = same / 96, d
        found.append(digit if best >= 0.8 else None)
    if not found or len(found) > 4:
        return None, False
    if len(found) == 2 and found[0] is None:
        found[0] = "8"
        exact = False
    else:
        exact = None not in found
    return int("".join(d or "0" for d in found)), exact


def _exp_find(lines, word, exact=True, box=None):
    """The OCR line whose text is word (normalised; exact or starting with it), optionally inside box (x0, y0, x1, y1)."""
    want = _norm(word)
    for l in lines:
        t = _norm(l["text"])
        if (t == want if exact else t.startswith(want)) and (box is None or (box[0] <= l["x"] + l["w"] // 2 <= box[2]
                                                                            and box[1] <= l["y"] + l["h"] // 2 <= box[3])):
            return l
    return None


def _exp_center(line, dy=0):
    return (line["x"] + line["w"] // 2, line["y"] + line["h"] // 2 + dy)


EXP_MAP_MARKS = ("Stored Clues", "Clues restore", "Sensitivity improved", "Reward Preview")


def _exp_clean(lines):
    """Drop the texts of Android's "Pointer location" bar (a thin row of small texts at the very top: P: 0/1, dX: 0.0, Prs: 1.0,
    Size: 1.0). With it on, 'Prs: 0.0' was taken for a mission name and 'Size: 1.0' could look like the stamina."""
    return [l for l in lines if not (l["y"] + l["h"] <= EXP_OVERLAY_Y + 4 and l["h"] <= 18)]


def _exp_countdown(lines):
    """Seconds left on 'Excavation Countdown: 00:09:56' (or any '... Countdown' line) in the Tasks window, None when not read."""
    for l in lines:
        if "countdown" in _norm(l["text"]):
            near = [l] + [o for o in lines if o is not l and abs(o["y"] - l["y"]) < 20 and o["x"] > l["x"]]
            for o in near:
                m = re.search(r"(\d{1,2})\s*[:.]\s*(\d{2})\s*[:.]\s*(\d{2})", o["text"])
                if m:
                    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    return None


def _exp_map_visible(lines):
    """The Sensory Exploration map: its title top left (the fancy font is often read only in part: 'Sensory', 'Exploratlon !'), or
    any of the texts only that map has (Stored Clues, Clues restore in, Sensitivity improved!, Reward Preview)."""
    for l in lines:
        t = _norm(l["text"])
        if l["x"] + l["w"] // 2 < 1000 and l["y"] + l["h"] // 2 < 130 and ("sensory" in t or "expioration" in t):
            return True
        if any(_norm(m) in t for m in EXP_MAP_MARKS):
            return True
    return False


def _exp_screen(lines):
    """Which Exploration screen is this, from its texts: nostamina | tasks | lineup | congrats | map | popup | world | unknown."""
    text = " ".join(_norm(l["text"]) for l in lines)
    if "restorestamina" in text:                              # the game's own "no stamina left" window (Use = stamina items: never)
        return "nostamina"
    if _exp_find(lines, "Tasks", box=(0, 0, 900, 200)):        # (with Go, Digging or a countdown on its button)
        return "tasks"
    if "setiineup" in text and ("quickdepioy" in text or "ninjasaiiowed" in text or "march" in text):
        return "lineup"
    if any(_norm(l["text"]).startswith("congratuiations") and "," not in l["text"] and 560 <= l["x"] + l["w"] // 2 <= 1360
           and l["y"] < 260 for l in lines):
        return "congrats"                                    # the reward window's title (NOT the server banner 'Congratulations, X ...':
                                                             # it made the bot tap the bottom of the map for nothing)
    if _exp_map_visible(lines):
        return "map"
    if any(_exp_find(lines, w) for w in ("Scout", "Marker", "Assault", "Attack")) or _exp_find(lines, "Attack 5", exact=False):
        return "popup"
    if _exp_find(lines, "Explore", box=(1500, 900, 1920, 1080)):
        return "world"
    return "unknown"


def _exp_stamina(lines):
    """The stamina counter at the top right (a number next to a rice ball), or None."""
    for l in lines:
        m = re.fullmatch(r"\D{0,2}?(\d{1,5})\D{0,2}", l["text"].strip())      # '253', '253.', '| 253' (a bit of the icon)
        if l["x"] > 1600 and EXP_OVERLAY_Y <= l["y"] < 120 and m:
            return int(m.group(1))
    return None


def _exp_missions(img):
    """The missions on the Sensory Exploration map: [{'x', 'y', 'stars', 'claim', 'busy', 'hunt'}]. Each one has a row of 1-5
    yellow stars under it; claim = the red '!' at its top right, busy = the green flag (on its way), hunt = the purple fan of
    Operation Hunt. Checked on real captures; a place where the 'icon' has no ring around it is not taken."""
    import math
    px = img.load()
    step, pts = 2, set()
    for y in range(140, 1066, step):
        for x in range(60, 1440, step):
            r, g, b = px[x, y]
            if r > 225 and g > 175 and b < 110:
                pts.add((x // step, y // step))
    seen, blobs = set(), []
    for c0 in sorted(pts):
        if c0 in seen:
            continue
        stack, comp = [c0], []
        seen.add(c0)
        while stack:
            a, b = stack.pop()
            comp.append((a, b))
            for da in (-1, 0, 1):
                for db in (-1, 0, 1):
                    c = (a + da, b + db)
                    if c in pts and c not in seen:
                        seen.add(c)
                        stack.append(c)
        xs, ys = [c[0] * step for c in comp], [c[1] * step for c in comp]
        if 6 <= len(comp) <= 30 and max(xs) - min(xs) <= 14 and max(ys) - min(ys) <= 12:      # one small star
            blobs.append(((min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2))
    blobs.sort()
    rows = []
    for x, y in blobs:
        for row in rows:
            if abs(row[-1][1] - y) <= 5 and 16 <= x - row[-1][0] <= 42:
                row.append((x, y))
                break
        else:
            rows.append([(x, y)])
    out = []
    for row in rows:
        cx, cy = (row[0][0] + row[-1][0]) // 2, row[0][1] - 90
        ring = 0
        for k in range(24):
            a = 2 * math.pi * k / 24
            for rad in (46, 50, 54):
                r, g, b = px[min(1919, max(0, int(cx + rad * math.cos(a)))), min(1079, max(0, int(cy + rad * math.sin(a))))]
                if (b > r + 8 and g < 120 and b > 70) or (r < 120 and g < 110 and b < 140 and b >= g):
                    ring += 1
                    break
        if ring < 20:
            continue
        red = _count(img, (cx + 20, cy - 78, cx + 72, cy - 20), lambda r, g, b: r > 200 and g < 80 and b < 80)
        flag = _count(img, (cx + 25, cy - 90, cx + 85, cy - 30), lambda r, g, b: g > 190 and r < 200 and b < 100 and g > r + 20)
        purple = _count(img, (cx - 22, cy - 22, cx + 22, cy + 22), lambda r, g, b: b > 140 and g < 100 and r > 90 and b > r)
        out.append({"x": cx, "y": cy, "stars": len(row), "claim": red >= 100, "busy": flag >= 100, "hunt": purple >= 240})
    return out


class ExplorationLoop:
    """Sensory Exploration, one look (screenshot + OCR) per step():
       map: claim every mission with a red '!' -> 'Sensitivity improved!' only when it says Free -> open a free mission (not one on
       its way; Operation Hunt last) -> Tasks: Go -> world map: the mission's button (Scout / Marker / Assault / Attack) ->
       Set Lineup: Quick Deploy, March -> world map: Explore (the ONLY thing the bot taps on the world map) -> map again.
       It stops below EXP_MIN_STAMINA stamina. Operation Hunt (a fan): when nothing else is left to start, ONE hunt, the one with
       the most stars: 'Attack 5 time(s)' sends every hunt on the map; they are claimed when they come back, then it goes on.
       No marches left ('No marches available'): back to Explore and only missions without a march for a while.
       step() returns False when it is finished."""

    def __init__(self):
        self.stamina = None
        self.started = False
        self.expect_popup = 0.0                 # Go was pressed: the mission's button may be pressed until then
        self.mission = ""                       # the normalised name of the mission being started
        self.plan = None                        # "hunt" while the hunt is being started
        self.hunt_until = 0.0                   # no new hunt before this (the last one is on its way)
        self.no_march_until = 0.0
        self.skip = {}                          # (x, y) of a mission -> time until it is not opened again
        self.popup_at = None                    # where the mission's button was seen last (it must stand still before the tap)
        self.go_count = {}                      # (x, y) of a task -> how many times Go was pressed on it in a row
        self.ocr_errors = 0                     # failed OCR reads in a row (3 -> stop)
        self.stamina_misses = 0                 # map looks in a row without the stamina read
        self.hunt_wait = None                   # when the hunt's window was first looked for (it may still be opening)
        self.not_hunt = []                      # spots whose purple icon is NOT an Operation Hunt (the Tasks window said so)
        self.empty_looks = 0                    # map looks in a row with no task at all
        self.out_of_stamina = False             # the game opened "Restore Stamina": nothing left to spend
        self.finale = None                      # under 50 stamina: the time the last claims started (then it stops)
        self.lineup_steps = 0                   # looks at Set Lineup in a row (Quick Deploy, March, Quick Deploy, March, back)
        self.unknown_since = None
        self.claims = self.started_missions = 0
        self.idle_since = None
        self.opened = None                      # (x, y) of the mission opened last
        self.mission_name = "the mission"
        self.last_beat = time.time()

    def summary(self):
        return (f"EXPLORATION finished: {self.started_missions} missions started, {self.claims} claimed"
                + (f", {self.stamina} stamina left" if self.stamina is not None else ""))

    def step(self):
        img = screenshot()
        if img is None:
            time.sleep(1)
            return True
        img = _cands(img)[0]
        try:
            raw = ocr_lines(img)
            lines = _exp_clean(raw)
            self.ocr_errors = 0
        except Exception as e:                                   # noqa: BLE001 - one failed read is not the end
            self.ocr_errors += 1
            if self.ocr_errors >= 3:
                sys.exit(f"Exploration could not read the screen with OCR 3 times in a row ({type(e).__name__}: {e}). "
                         "Check that Windows has the English language pack with Optical Character Recognition, then START again.")
            hiccup(f"Exploration: OCR read failed ({type(e).__name__}: {e}) - trying again")
            time.sleep(0.5)
            return True
        screen = _exp_screen(lines)
        now = time.time()
        if screen == "unknown":
            self.unknown_since = self.unknown_since or now
            if now - self.unknown_since > 30:
                log("Exploration: a screen the bot does not know for 30 s (touching nothing) - saved bot_unknown.png"
                    + " and bot_unknown.txt (what the OCR read)")
                try:                                             # what the OCR read: shows why the screen was not recognised
                    with open(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.txt"), "w", encoding="utf-8") as f:
                        f.write("\n".join(f"{l['x']},{l['y']} {l['w']}x{l['h']}  {l['text']}" for l in raw) or "(no text read)")
                except Exception:                                # noqa: BLE001
                    pass
                try:
                    img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
                except Exception:
                    pass
                self.unknown_since = None
            time.sleep(1.5)
            return True
        self.unknown_since = None
        if screen != "lineup":
            self.lineup_steps = 0
        return getattr(self, "_on_" + screen)(img, lines, now)

    # ---- the screens
    def _on_nostamina(self, img, lines, now):
        """The game opened 'Restore Stamina': nothing left to spend (the user's run: the bot stood there). The bot never uses stamina
        items: it closes the window and goes to the finale (claims only, then it stops)."""
        if not self.out_of_stamina:
            log("Out of stamina (the game opened 'Restore Stamina') - closing it; the bot never uses stamina items")
        self.out_of_stamina, self.stamina = True, 0
        self.expect_popup = 0.0
        tap(EXP_RESTORE_X, 1.5)
        return True

    def _on_congrats(self, img, lines, now):
        tap(EXP_CONGRATS_TAP, 1.2)                                 # rewards: tap an empty spot to close them
        return True

    def _on_world(self, img, lines, now):
        explore = _exp_find(lines, "Explore", box=(1500, 900, 1920, 1080))
        if _exp_find(lines, "No marches available", exact=False) or any("nomarch" in _norm(l["text"]) for l in lines):
            self.no_march_until = now + 600
            log("No marches available - back to Exploration, only missions without a march for 10 minutes")
        log("World map -> Explore")
        tap(_exp_center(explore, -45), 2.5)                        # the icon above its name
        return True

    def _on_popup(self, img, lines, now):
        if now > self.expect_popup:                              # not ours: on the world map only Explore is allowed
            return self._on_world(img, lines, now) if _exp_find(lines, "Explore", box=(1500, 900, 1920, 1080)) else True
        if any("nomarch" in _norm(l["text"]) for l in lines):
            self.expect_popup = 0.0
            self.no_march_until = now + 600
            log("No marches available - back to Exploration, only missions without a march for 10 minutes")
            return True
        button = _exp_find(lines, "Attack 5", exact=False, box=EXP_BUTTON_BOX) if self.plan == "hunt" else None
        if self.plan == "hunt" and button is None and not any(_norm(l["text"]) in [_norm(w) for w in EXP_BUTTONS] for l in lines):
            self.hunt_wait = self.hunt_wait or now
            if now - self.hunt_wait < 6:                         # the window may still be opening
                time.sleep(0.5)
                return True
            log("Operation Hunt: 'Attack 5 time(s)' not found - touching nothing")
            self.expect_popup, self.hunt_wait = 0.0, None
            return True
        self.hunt_wait = None
        if button is None:                                       # (a 'hunt' that was another task: its own button, e.g. Assault)
            self.plan = None if self.plan == "hunt" else self.plan
            # ONLY in the button strip at the bottom of the window: the world map writes the names of the places too, and the
            # place 'Flying Thunder God / Marker' (two lines) put a 'Marker' in the middle of the screen - the user saw the bot tap
            # there again and again. The lowest match in the strip is the button.
            found = [l for l in lines if _norm(l["text"]) in [_norm(w) for w in EXP_BUTTONS]
                     and EXP_BUTTON_BOX[0] <= l["x"] + l["w"] // 2 <= EXP_BUTTON_BOX[2]
                     and EXP_BUTTON_BOX[1] <= l["y"] + l["h"] // 2 <= EXP_BUTTON_BOX[3]]
            button = max(found, key=lambda l: l["y"]) if found else None
            if button is None:
                time.sleep(0.5)                                  # the window is still opening
                return True
        # The window slides in from the middle to the left (user's video): a tap on where the button WAS hits the empty world map.
        # Tap only when the button stands still: the same place in two looks in a row.
        here = _exp_center(button)
        if self.popup_at is None or abs(here[0] - self.popup_at[0]) > 12 or abs(here[1] - self.popup_at[1]) > 12:
            self.popup_at = here
            time.sleep(0.5)
            return True
        self.popup_at = None
        log(f"{self.mission_name} -> {button['text'].strip()}")
        tap(here, 2)
        self.expect_popup = 0.0
        self.started_missions += 1
        if self.plan == "hunt":
            self.hunt_until = now + EXP_HUNT_WAIT
            log("Operation Hunt sent (Attack 5 times: every hunt on the map goes) - they are claimed when they come back")
        return True

    def _on_lineup(self, img, lines, now):
        """ALWAYS Quick Deploy first, then March (the user saw March pressed on an empty team: '0/3' is often misread, so the bot no
        longer trusts it). Still here after two rounds of Quick Deploy + March: nobody can go -> back, no march for a while."""
        self.lineup_steps += 1
        if self.lineup_steps > 4:
            log("Set Lineup: the team did not leave after Quick Deploy + March twice - back (no march for 10 minutes)")
            self.no_march_until = now + 600
            self.lineup_steps = 0
            tap(BACK, 2)
            return True
        if self.lineup_steps % 2 == 1:                           # 1st and 3rd look: Quick Deploy
            quick = _exp_find(lines, "Quick Deploy", exact=False)
            log("Set Lineup -> Quick Deploy")
            tap(_exp_center(quick, -85) if quick else EXP_QUICK, 1.5)      # the round button above its name
            return True
        march = _exp_find(lines, "March", exact=False)          # 2nd and 4th look: March
        log("Set Lineup -> March")
        tap(_exp_center(march) if march else EXP_MARCH, 2.5)
        return True

    def _on_tasks(self, img, lines, now):
        name_line = next((l for l in lines if any(_norm(n) in _norm(l["text"]) for n in EXP_TASK_NAMES)), None)
        for l in lines if name_line is None else ():
            t = _norm(l["text"])
            if (t not in ("tasks", "go", "rewardpreview") and l["x"] > 1000 and 150 < l["y"] < 320 and len(t) > 4
                    and "," not in l["text"] and "[" not in l["text"]):             # (not a server banner: 'Congratulations, [X] ...')
                name_line = l
                break
        name = _norm(name_line["text"]) if name_line else ""
        self.mission_name = name_line["text"].strip() if name_line else "a mission"
        hunt = "operationhunt" in name
        if self.plan == "hunt" and not hunt and any(_norm(n) in name for n in EXP_TASK_NAMES):
            # the purple icon looked like a hunt but the window says what it is (the user: Operation Assault was taken for a hunt
            # and the bot looked for 'Attack 5 time(s)' instead of Assault): a normal task, and that spot is not a hunt any more
            log(f"Tasks: {self.mission_name} is not an Operation Hunt - started as a normal task")
            self.plan = None
            self.not_hunt.append(self.opened)
        needs_march = not any(_norm(n) in name for n in EXP_NO_MARCH)
        if hunt and self.plan != "hunt":
            log("Tasks: Operation Hunt - not now (only when nothing else is left) -> closing")
            self.skip[self.opened] = now + 900
            tap(EXP_TASKS_X, 2)
            return True
        if needs_march and now < self.no_march_until and not hunt:
            log(f"Tasks: {self.mission_name} needs a march and none is free -> closing")
            self.skip[self.opened] = now + 600
            tap(EXP_TASKS_X, 2)
            return True
        claim = _exp_find(lines, "Claim", box=(1100, 800, 1700, 1000))
        if claim is not None:                                    # finished: the window itself offers Claim
            self.claims += 1
            log(f"Tasks: {self.mission_name} -> Claim ({self.claims})")
            tap(_exp_center(claim), 1.5)
            return True
        go = _exp_find(lines, "Go", box=(1100, 800, 1700, 1000))
        if go is None:                                           # Digging / a countdown: started already -> close, another one
            wait = _exp_countdown(lines)
            label = next((l["text"].strip() for l in lines if 1100 <= l["x"] + l["w"] // 2 <= 1700
                          and 800 <= l["y"] + l["h"] // 2 <= 1000), "") or "no Go"
            self.skip[self.opened] = now + (min(wait + 5, 1800) if wait else EXP_BUSY_SKIP)
            self.go_count.pop(self.opened, None)                 # it did start
            log(f"Tasks: {self.mission_name} is already on its way ({label}"
                + (f", {wait // 60}:{wait % 60:02d} left" if wait else "") + ") -> closing, the next one")
            tap(EXP_TASKS_X, 1.5)
            return True
        key = self.opened
        self.go_count[key] = self.go_count.get(key, 0) + 1
        if self.go_count[key] > EXP_GO_TRIES:                    # Go again and again on the same task: it does not start
            log(f"Tasks: {self.mission_name} - Go pressed {EXP_GO_TRIES} times and it did not start - skipped for 10 minutes")
            self.skip[key] = now + 600
            self.go_count[key] = 0
            tap(EXP_TASKS_X, 1.5)
            return True
        log(f"Tasks: {self.mission_name} -> Go")
        tap(_exp_center(go), 2)
        self.expect_popup = now + 20
        return True

    def _on_map(self, img, lines, now):
        stamina = _exp_stamina(lines)
        guess = None
        if stamina is None:                                      # not read by OCR: the digits' own pixels (OCR misses '4', '34')
            guess, exact = _exp_stamina_pixels(img)
            if exact:
                stamina = guess
        if stamina is None:                                      # still not sure: that corner alone, cleaned and enlarged
            try:
                stamina = _exp_stamina(ocr_box(img, EXP_STAMINA_BOX, white_text=True))
            except Exception as e:                               # noqa: BLE001
                debug(f"Exploration: stamina OCR failed ({type(e).__name__}: {e})")
        if stamina is None and guess is not None:                # a digit unknown: the safe guess (an unknown first digit = 8)
            debug(f"Exploration: stamina guessed from the digits: {guess}")
            stamina = guess
        if self.out_of_stamina:                                  # the game said so ("Restore Stamina"): what the number says no longer matters
            stamina = 0
        if stamina is not None:
            self.stamina = stamina
            self.stamina_misses = 0
        else:
            self.stamina_misses += 1
            debug(f"Exploration: stamina not read ({self.stamina_misses} map looks in a row; last known {self.stamina})")
            if self.stamina_misses == 5:
                log("Could not read the stamina for a while - the 50 stamina limit cannot be checked")
        if not self.started:
            self.started = True
            if self.stamina is not None and self.stamina <= EXP_MIN_STAMINA:
                log(f"Only {self.stamina} stamina: Exploration needs more than {EXP_MIN_STAMINA} to start")
                return False
            log(f"Exploration: {self.stamina} stamina" if self.stamina is not None else
                "Could not read the stamina (top right) - going on, the stamina limits are checked when it can be read")
        missions = _exp_missions(img)
        for m in missions:                                       # a spot the Tasks window showed is not a hunt
            if m["hunt"] and any(abs(x - m["x"]) <= 35 and abs(y - m["y"]) <= 35 for x, y in self.not_hunt):
                m["hunt"] = False
        ready = [m for m in missions if m["claim"]]
        if ready:                                                # 1. claim everything that is done
            m = ready[0]
            self.claims += 1
            log(f"Claim ({self.claims}) - a finished mission")
            self.not_hunt = [(x, y) for x, y in self.not_hunt if abs(x - m["x"]) > 35 or abs(y - m["y"]) > 35]
            self.go_count.clear()                                # things move on: the Go counters start again
            tap((m["x"], m["y"]), 1.5)
            return True
        free = None
        for l in lines:
            if 1450 <= l["x"] + l["w"] // 2 <= 1760 and 850 <= l["y"] + l["h"] // 2 <= 935:
                free = _norm(l["text"]) == "free"
                break
        sens = _exp_find(lines, "Sensitivity improved", exact=False, box=(1400, 900, 1800, 1010))
        if free and sens is not None:                           # 2. new missions, only when it is free
            log("Sensitivity improved! (Free)")
            tap(_exp_center(sens), 2)
            return True
        if not missions:                                         # no task left on the map at all: Exploration is finished
            self.empty_looks += 1
            if self.empty_looks >= 2:
                log("Exploration is finished - no tasks left on the map")
                return False
            time.sleep(EXP_LOOK_AGAIN / 2)
            return True
        self.empty_looks = 0
        # The green flag does NOT say a task is on its way (a task with a flag can still show Go): every task is opened in turn,
        # top to bottom, left to right, and the Tasks window decides (Go = start it; Digging / a countdown = close it, the next one).
        open_ = sorted((m for m in missions if not self._skipped(m, now)), key=lambda m: (m["y"] // 100, m["x"]))
        normal = [m for m in open_ if not m["hunt"]]
        hunts = [m for m in open_ if m["hunt"]]
        stamina = self.stamina
        low = stamina is not None and stamina < EXP_MIN_STAMINA
        if low or self.finale is not None:                       # under 50 stamina: the finale
            return self._finale(hunts, stamina, now)
        if normal:                                               # 4. the next task in reading order
            m = normal[0]
            self.plan, self.opened = None, (m["x"], m["y"])
            log(f"Task at {m['x']},{m['y']} ({m['stars']} star{'s' if m['stars'] != 1 else ''}) -> opening it")
            tap((m["x"], m["y"]), 1.5)
            self.idle_since = None
            return True
        # 5. Nothing else to start (the bags are digging): ONE Operation Hunt (a fan), the one with the MOST STARS. 'Attack 5 time(s)'
        #    on one sends EVERY hunt on the map at once (cheaper than one by one); they come back with a red ! and are claimed like
        #    the rest, then new tasks go on. Only with 50 stamina or more, and not again while the last one is on its way.
        if hunts and stamina is not None and stamina >= EXP_MIN_STAMINA and now >= self.hunt_until:
            m = max(hunts, key=lambda c: (c["stars"], -(c["y"] // 100), -c["x"]))
            self.plan, self.opened = "hunt", (m["x"], m["y"])
            log(f"Nothing else to start - Operation Hunt with the most stars ({m['stars']}) -> opening it")
            tap((m["x"], m["y"]), 1.5)
            return True
        waiting = any(until > now for until in self.skip.values()) or now < self.hunt_until   # 6. look again in a few seconds
        self.idle_since = self.idle_since or now
        if not waiting and now - self.idle_since > 900:
            log("Nothing to claim or start for 15 minutes - Exploration finished")
            return False
        if now - self.last_beat > 300:
            log("Exploration: every task is on its way - waiting for the claims")
            self.last_beat = now
        time.sleep(EXP_LOOK_AGAIN)
        return True

    def _finale(self, hunts, stamina, now):
        """Under 50 stamina (the user): no new tasks. First the last Operation Hunt if one can still be paid (25) - the one with the
        most stars, it sends every hunt - then only the claims of what is on its way, for up to 10 minutes, then it stops."""
        if self.finale is None:
            if hunts and stamina is not None and stamina >= EXP_HUNT_COST and now >= self.hunt_until:
                m = max(hunts, key=lambda c: (c["stars"], -(c["y"] // 100), -c["x"]))
                self.plan, self.opened = "hunt", (m["x"], m["y"])
                log(f"{stamina} stamina left (under {EXP_MIN_STAMINA}) - the last Operation Hunt, the one with the most stars "
                    f"({m['stars']}) -> opening it")
                tap((m["x"], m["y"]), 1.5)
                return True
            self.finale = now
            log(f"{stamina} stamina left (under {EXP_MIN_STAMINA}) - no new tasks; claiming what is on its way "
                f"(up to {EXP_HUNT_WAIT // 60} minutes), then Exploration ends")
        on_way = now < self.hunt_until or any(until > now for until in self.skip.values())
        if now - self.finale >= EXP_HUNT_WAIT or not on_way:
            log("Exploration finished (under 50 stamina, the last claims are done)")
            return False
        time.sleep(EXP_LOOK_AGAIN)
        return True

    def _skipped(self, m, now):
        """A task found on its way (or put off) a short while ago: positions move a few pixels between two looks."""
        return any(until > now and abs(x - m["x"]) <= 35 and abs(y - m["y"]) <= 35 for (x, y), until in self.skip.items())


def run_exploration(configs, order):
    log("Exploration started (claim -> Sensitivity improved when Free -> missions -> Explore). Ctrl+C to stop.")
    loop = ExplorationLoop()
    wb_schedule = WorldBossSchedule()
    while True:
        if wb_check(wb_schedule, configs, order):
            continue
        if not loop.step():
            break
    log(loop.summary())


def _wind_read(img, pattern):
    """A number from the Call of the Wind screen with OCR (pattern has one group), or None (no OCR, or not read)."""
    try:
        text = " ".join(l["text"] for l in ocr_lines(img))
    except Exception:
        return None
    m = re.search(pattern, text, re.I)
    return int(m.group(1)) if m else None


def run_wind(configs, order, vwatch):
    """Call of the Wind: main screen (Auto-select bonuses ticked, else the bot ticks it) -> Challenge -> Pre-Battle Challenge ->
    one run that climbs floor after floor without stopping -> Victory 'Tap anywhere blank to exit' / Stage Failed Challenge Again ->
    main screen -> repeat. The log counts runs (not fights) and, when OCR can read it, the floor each run starts from."""
    name = "Call of the Wind"
    log(f"{name} started (Challenge -> Pre-Battle Challenge -> climb until Victory / Stage Failed). Ninjas ascend! Ctrl+C to stop.")
    runs = 0
    run_floor = None                                           # the floor the current run started from (None: not read)
    floor_warned = False
    prev = last_state = unknown_since = tapper = None
    unknown_tapped = False
    seen = {"main": 0, "prebattle": 0}                         # looks in a row: a button is pressed only on a screen seen twice
    tick_taps = nav_tries = 0
    last_fight_at = 0.0
    last_beat = time.time()
    wb_schedule = WorldBossSchedule()
    while True:
        if wb_check(wb_schedule, configs, order, lambda: tapper.stop() if tapper is not None else None):
            prev = last_state = unknown_since = tapper = None
            seen = {"main": 0, "prebattle": 0}
            continue
        img = screenshot()
        if img is None:
            time.sleep(1)
            continue
        cands = _cands(img)
        state, prev = _wind_state(cands, prev)
        if state == "victory" and not vwatch.confirmed(cands, time.time()):
            state = "wait"
        elif state != "victory":
            vwatch.reset()
        if state != "fight" and tapper is not None:
            tapper.stop()
            tapper = None
        for k in seen:
            seen[k] = seen[k] + 1 if state == k else 0
        if state == "popup":
            log("Special offer pop-up found - closing it")
            tap(OFFER_X, 2)
        elif state == "dialog":
            log("A dialog (Application List / Statistics) is open -> closing it with its X")
            tap(_dialog_x(cands), 2)
        elif state == "fight":
            last_fight_at = time.time()
            if HERO_TAPS:
                if tapper is None:
                    tapper = HeroTapper(BLOOD_HEROES, BLOOD_HERO_SPEED, watched=True)
                    tapper.start()
                tapper.feed()
            time.sleep(0.1)
        elif state == "victory":
            if last_state != "victory":
                cleared = _wind_read(cands[0], r"cleared\D{0,3}(\d+)\s*floor")
                log(f"Run #{runs} over: Victory" + (f", {cleared} floors cleared" if cleared is not None else "")
                    + (f" (floor {run_floor} -> {run_floor + cleared})" if cleared is not None and run_floor is not None else ""))
            tap(WIND_BLANK, RESULT_SETTLE)
        elif state == "lose":
            if last_state != "lose":
                log(f"Run #{runs} over: Stage Failed, Challenge Again")
            tap(WIND_AGAIN, RESULT_SETTLE)
        elif state == "prebattle":
            need = 3 if time.time() - last_fight_at < 10 else 2     # bright fight frames can look like Pre-Battle for a moment
            if seen["prebattle"] >= need:
                _press(PREBATTLE_CHALLENGE[0] + random.randint(-8, 8), PREBATTLE_CHALLENGE[1] + random.randint(-8, 8), random.randint(50, 90))
                seen["prebattle"] = 0
                time.sleep(2)
            else:
                time.sleep(0.4)
        elif state == "main":
            if seen["main"] < 2:
                time.sleep(0.4)
            elif not any(_wind_auto_ticked(c) for c in cands):
                if tick_taps >= 2:
                    sys.exit("Call of the Wind: 'Auto-select bonuses' could not be ticked. Tick it by hand (bottom of the screen) "
                             "and press START again.")
                tick_taps += 1
                log("Auto-select bonuses is OFF -> ticking it")
                tap(WIND_AUTO_TICK, 1.5)
                seen["main"] = 0
            else:
                tick_taps = 0
                floor = _wind_read(cands[0], r"start\D{0,6}floor\D{0,3}(\d+)")
                if floor is None and not floor_warned:
                    floor_warned = True
                    log("The floor number could not be read (OCR) - the runs are counted without it")
                runs += 1
                log(f"Run #{runs}" + (f" from floor {floor}" if floor is not None else "") + " - ninjas ascend!")
                run_floor = floor
                _press(WIND_CHALLENGE[0] + random.randint(-8, 8), WIND_CHALLENGE[1] + random.randint(-8, 8), random.randint(50, 90))
                seen["main"] = 0
                time.sleep(2)
        elif state == "village" and nav_tries < 3:
            nav_tries += 1
            log(f"The village is on screen -> back to {name}")
            return_to_destination("callwind")
        else:
            time.sleep(0.5)
        if state == "wait" and last_state != "fight":
            unknown_since = unknown_since or time.time()
            if not unknown_tapped and time.time() - unknown_since > SQUAD_UNKNOWN_AFTER:
                unknown_tapped = True
                log(f"Unknown screen for {SQUAD_UNKNOWN_AFTER} s - saved bot_unknown.png and tapping an empty spot once")
                try:
                    img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
                except Exception:
                    pass
                tap(SQUAD_UNKNOWN_TAP, 2)
        elif state != "wait":
            unknown_since, unknown_tapped = None, False
        if state not in ("village", "wait"):
            nav_tries = 0
        last_state = state
        if time.time() - last_beat > 1800:
            log(f"{name} still running ({runs} runs)")
            last_beat = time.time()


def run_squad(squad, configs, order, vwatch):
    """Blood Clash, The Infinite Trial and Weekly Assault: one loop for the three Squad Assembly cards (squad = 'blood', 'infinite'
    or 'weekly'; only the name in the log differs). Challenge -> Confirm -> fight -> Victory arrow / Stage Failed Challenge Again."""
    name = SQUAD_NAMES[squad]
    log(f"{name} started (Challenge -> Confirm -> fight -> next round). Ctrl+C to stop.")
    started_on_squad = _squad_start(squad)
    prev = last_state = unknown_since = tapper = None
    unknown_tapped = False                                     # the one tap on an unknown screen was done (until a known screen)
    limit_looks, limit_said = 0, False
    nav_tries = 1 if started_on_squad else 0                  # Squad Assembly / village -> card in a row (3 at most: do not insist)
    fights = wins = fails = 0
    tally = FightTally()
    last_beat = time.time()
    wb_schedule = WorldBossSchedule()
    after_fail, beast_tries, beast_saves, beast_said = False, 0, 0, False     # a game bug sometimes takes the beasts off after a Stage Failed
    while True:
        if wb_check(wb_schedule, configs, order, lambda: tapper.stop() if tapper is not None else None):
            prev = last_state = unknown_since = tapper = None                # the World Boss trip changed the screen
            limit_looks, limit_said = 0, False
            continue
        img = screenshot()
        if img is None:
            time.sleep(1)
            continue
        cands = _cands(img)
        state, prev = _squad_state(cands, prev)
        if state == "victory" and not vwatch.confirmed(cands, time.time()):
            state = "wait"                                     # the Victory title must stand still for two looks
        elif state != "victory":
            vwatch.reset()
        if state != "fight" and tapper is not None:
            tapper.stop()                                      # the fight is over (or unclear): hero taps stop right now
            tapper = None
        limit_looks = limit_looks + 1 if state == "limit" else 0
        if state == "popup":
            log("Special offer pop-up found - closing it")
            tap(OFFER_X, 2)
        elif state == "dialog":
            log("A dialog (Application List / Statistics) is open -> closing it with its X")
            tap(_dialog_x(cands), 2)
        elif state == "reminder" and after_fail and beast_tries < BEAST_FIX_TRIES:
            beast_tries += 1
            log(f"Spiritual beasts were taken off after the Stage Failed -> putting them back (X, Beasts, 1, Save) "
                f"({beast_tries}/{BEAST_FIX_TRIES})")
            tap(BEAST_REMINDER_X, 2)
            tap(BEASTS_BUTTON, 2.5)
        elif state == "beasts" and after_fail and beast_saves < beast_tries:
            beast_saves += 1
            log("Spiritual Beast Deployment -> 1 -> Save")
            tap(BEAST_PRESET_1, 1.5)
            tap(BEAST_SAVE, 2.5)                               # then Set Lineup: the loop presses Confirm again
        elif state in ("reminder", "beasts"):                  # not after a Stage Failed, or the fix did not help: touch nothing
            if not beast_said:
                beast_said = True
                log("A Friendly Reminder / the Spiritual Beasts window is open - touching nothing (close it yourself)")
            state = "wait"
            time.sleep(0.5)
        elif state == "fight":
            after_fail, beast_said = False, False
            if tally.look(time.time()):                        # one count per fight, even when the state flickers inside it
                fights += 1
                log(f"Fight #{fights}" + fight_tag())
            if HERO_TAPS:
                if tapper is None:
                    tapper = HeroTapper(BLOOD_HEROES, BLOOD_HERO_SPEED, watched=True)
                    tapper.start()
                tapper.feed()
            time.sleep(0.1)                                    # keep watching the screen while the hero taps run
        elif state == "victory":
            if last_state != "victory":
                wins += 1
                log(f"Victory (#{wins}) -> arrow")
            tap(BLOOD_NEXT, RESULT_SETTLE)
        elif state == "lose":
            if last_state != "lose":
                fails += 1
                log(f"Stage Failed (#{fails}) -> Challenge Again")
                after_fail, beast_tries, beast_saves, beast_said = True, 0, 0, False
            tap(BLOOD_AGAIN, RESULT_SETTLE)
        elif state == "limit":
            if limit_looks >= 2 and not limit_said:            # two looks in a row: not a frame in between two screens
                limit_said = True
                log(f"{name}: limit reached for this event - nothing left to do "
                    f"({fights} fights, {wins} victories, {fails} fails)")
                if not BOSS_TIMES:
                    return
                log("World Boss is ON: waiting here for the boss (touching nothing)")
            time.sleep(1)
        elif state in ("squad", "village") and nav_tries >= 3:
            if nav_tries == 3:
                nav_tries += 1
                log(f"{name} did not open after 3 tries - touching nothing (open it by hand)")
            time.sleep(1)
        elif state == "squad":
            nav_tries += 1
            open_squad_card(squad)
        elif state == "village":
            nav_tries += 1
            log(f"The village is on screen -> back to {name}")
            return_to_destination(squad)
        elif state == "button":
            _press(BLOOD_BUTTON[0] + random.randint(-8, 8), BLOOD_BUTTON[1] + random.randint(-8, 8), random.randint(50, 90))
            time.sleep(WEEKLY_DELAY * random.uniform(0.8, 1.2))
        else:
            time.sleep(0.5)                                    # a screen it does not know: touch nothing (at first)
        if state == "wait" and last_state != "fight":
            unknown_since = unknown_since or time.time()
            if not unknown_tapped and time.time() - unknown_since > SQUAD_UNKNOWN_AFTER:
                unknown_tapped = True
                log(f"Unknown screen for {SQUAD_UNKNOWN_AFTER} s - saved bot_unknown.png and tapping an empty spot once")
                try:
                    img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
                except Exception:
                    pass
                tap(SQUAD_UNKNOWN_TAP, 2)
        elif state != "wait":
            unknown_since, unknown_tapped = None, False
        if state not in ("squad", "village", "wait"):
            nav_tries = 0
        if state in ("victory", "lose", "button"):
            tally.end()
        last_state = state
        if time.time() - last_beat > 1800:
            log(f"{name} still running ({fights} fights, {wins} victories, {fails} fails)")
            last_beat = time.time()


def _pixels(img):
    """All pixels of an image as a flat sequence. The old getdata() call is deprecated since Pillow 12 (removed in 14); its
    replacement is get_flattened_data()."""
    return img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata()


def _sampled(img, x0, x1, rows, cond, step=30):
    """Share (0..1) of a sparse grid of points (every `step` px from x0 to x1 on the given rows, 1920x1080 coordinates) where
    cond(r, g, b) is true: a few dozen pixels, so a check that is almost never true costs nothing on the other screens."""
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    px = img.load()
    pts = [(int(x * sx), int(y * sy)) for y in rows for x in range(x0, x1, step)]
    return sum(1 for x, y in pts if cond(*px[x, y][:3])) / len(pts)


def _count(img, box, cond):
    """Count pixels of img inside box (1920x1080 coordinates) where cond(r, g, b) is true.
    cond is asked once per COLOUR, not once per pixel (getcolors counts the colours in C): the same number, 3-10x less work -
    this function is most of the bot's CPU time on every look."""
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    x0, y0, x1, y1 = int(box[0] * sx), int(box[1] * sy), int(box[2] * sx), int(box[3] * sy)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    part = img.crop((x0, y0, x1, y1))
    if part.mode != "RGB":
        part = part.convert("RGB")
    colors = part.getcolors((x1 - x0) * (y1 - y0))
    return sum(n for n, rgb in colors if cond(*rgb)) / (sx * sy)


def _challenge_button_visible(img):
    """The round blue 'Challenge' button at the bottom right of the Weekly Assault screen. Its look never changes,
    unlike the left panel (which shows different text, e.g. 'All event trial stages have been cleared!')."""
    return _count(img, (1700, 900, 1840, 1020),
                  lambda r, g, b: 60 <= r <= 135 and 80 <= g <= 145 and 130 <= b <= 205 and b > r + 40 and b > g + 25) >= 3000


def _beast_window_visible(img):
    """The 'Spiritual Beast Deployment' window (Set Lineup -> paw): navy title band across the top, gold Save at the bottom
    centre, a big cream body."""
    return (_count(img, (300, 95, 1650, 150), lambda r, g, b: r < 80 and g < 90 and 60 < b < 120 and b > r + 20) >= 55000
            and _count(img, (860, 905, 1060, 960), lambda r, g, b: r > 215 and 145 < g < 205 and b < 100) >= 7000
            and _count(img, (180, 320, 1740, 840), lambda r, g, b: r > 210 and g > 200 and b > 170) >= 450000)


def _reminder_visible(img):
    """The 'Friendly Reminder' dialog: beige body, navy title bar, red Cancel + gold Confirm."""
    return (_count(img, (640, 380, 1280, 640), lambda r, g, b: 200 < r < 250 and 185 < g < 240 and 150 < b < 215 and r > g > b) >= 60000
            and _count(img, (640, 290, 1180, 340), lambda r, g, b: r < 70 and g < 80 and 70 < b < 150) >= 8000
            and _count(img, (758, 700, 898, 750), lambda r, g, b: r > 225 and 55 < g < 135 and b < 95) >= 1500
            and _count(img, (1023, 700, 1163, 750), lambda r, g, b: r > 230 and g > 170 and b < 90) >= 2500)


def _prebattle_visible(img):
    """Pre-Battle Preparation screen: its two-line title (the second line 'Preparation' is what other menus lack)."""
    return _count(img, (110, 55, 380, 100),
                  lambda r, g, b: (r > 235 and g > 180 and b < 150) or (r > 225 and g > 225 and b > 200)) >= 1200


def _statistics_visible(img):
    """The 'Statistics' window (damage / healing / defense of both teams, a gold 'Play' button at the bottom). A tap on the little
    statistics icon at the bottom right of every Victory screen opens it. Navy title bar + big beige body + gold Play button
    + the gold X in the corner, all four together."""
    if _sampled(img, 300, 1560, (100, 120, 140), lambda r, g, b: r < 90 and g < 100 and 70 < b < 170 and b > r + 15) < 0.4:
        return False                                         # cheap gate: the navy title bar (the full test needs 66% of it)
    return (_count(img, (300, 90, 1560, 150), lambda r, g, b: r < 90 and g < 100 and 70 < b < 170 and b > r + 15) >= 50000
            and _count(img, (300, 170, 1620, 900), lambda r, g, b: 200 <= r <= 255 and 180 <= g <= 245 and 140 <= b <= 225 and r > g > b) >= 500000
            and _count(img, (800, 900, 1120, 1010), lambda r, g, b: r > 225 and g > 160 and b < 110 and r > g + 20) >= 5000
            and _count(img, (1560, 95, 1640, 150), lambda r, g, b: r > 215 and g > 150 and b < 120 and r > g + 15) >= 40)


def _dialog_x(cands):
    """The X that closes the window that is on screen: the Statistics window or the Application List."""
    return STATISTICS_X if any(_statistics_visible(c) for c in cands) else APPLICATION_X


def _application_list_visible(img):
    """The 'Application List' dialog (opened by a stray tap on its button). Two looks, both have the navy title bar:
    with requests = red Refuse + gold Agree buttons; empty list = the blue 'Application Requirements' button at the bottom."""
    if _sampled(img, 280, 1500, (105, 122, 140), lambda r, g, b: r < 70 and g < 80 and 70 < b < 150) < 0.35:
        return False                                         # cheap gate: the navy title bar (the full test needs 60% of it)
    if _count(img, (280, 95, 1500, 150), lambda r, g, b: r < 70 and g < 80 and 70 < b < 150) < 40000:
        return False
    with_requests = (_count(img, (1129, 250, 1346, 330), lambda r, g, b: r > 170 and g < 110 and b < 120 and r > g + 70) >= 4000
                     and _count(img, (1440, 250, 1660, 330), lambda r, g, b: r > 235 and g > 170 and b < 90) >= 3000)
    empty_list = _count(img, (800, 890, 1120, 970), lambda r, g, b: b > 195 and b > r + 70 and g > 120 and r < 160) >= 4000
    return with_requests or empty_list


class HeroTapper(threading.Thread):
    """Taps the hero cards in order, one at a time, until stop() is called (a tap that is already on its way may still
    land). It runs in the background while the main loop keeps watching the screen, so the taps end as soon as the fight
    does instead of running on into the Victory / Stage Failed screen."""

    def __init__(self, points, speed=1.0, watched=False):
        super().__init__(daemon=True)
        self.points, self.speed, self._halt = points, speed, threading.Event()
        self.watched = watched              # True: tap only while feed() was called less than HERO_FEED_MAX s ago
        self.fed = time.time()
        self.paused = 0                     # taps held back because the fight was not seen recently

    def feed(self):
        """The main loop saw the fight just now."""
        self.fed = time.time()

    def run(self):
        i = 0
        while not self._halt.is_set():
            if self.watched and time.time() - self.fed > HERO_FEED_MAX:
                self.paused += 1                # a slow or failed screenshot: the bot cannot see the screen, so it does not tap blind
                self._halt.wait(0.1)
                continue
            x, y = self.points[i % len(self.points)]
            _press(x + random.randint(-6, 6), y + random.randint(-6, 6), random.randint(50, 90))
            i += 1
            self._halt.wait(0.15 * self.speed * random.uniform(0.85, 1.25))

    def stop(self):
        self._halt.set()
        self.join(timeout=1.5)


def _losttower_visible(img):
    """The Lost Tower screen: a teal tab and a gold tab side by side at the top right (Solo Mode on the left, Team Mode on the
    right). The tab that is selected is the gold one, so it is gold + teal in Solo Mode and teal + gold in Team Mode."""
    teal = lambda r, g, b: r < 110 and 100 < g < 190 and 90 < b < 170 and g > r + 30
    gold = lambda r, g, b: r > 215 and 140 < g < 205 and b < 100
    left, right = (1307, 117, 1570, 201), (1597, 117, 1860, 201)
    if _count(img, left, teal) >= 6000:                         # Team Mode selected
        return _count(img, right, gold) >= 6000
    return _count(img, left, gold) >= 6000 and _count(img, right, teal) >= 6000      # Solo Mode selected


def _congrats_visible(img):
    """The 'Congratulations!' reward screen: a wide brown-gold banner across the screen plus the cream title above it."""
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    px = img.load()
    n = hit = 0
    for y in range(int(320 * sy), int(760 * sy), 4):
        for x in range(int(150 * sx), int(1770 * sx), 4):
            r, g, b = px[x, y]
            n += 1
            if 90 < r < 205 and 40 < g < 160 and 20 < b < 100 and r > g + 25 and g > b + 5:
                hit += 1
    if not n or hit / n < 0.38:
        return False
    return _count(img, (720, 120, 1200, 230), lambda r, g, b: r > 235 and g > 215 and b > 140) >= 1200


def _skip_visible(img):
    """The 4th round button 'Skip' beside Pause / Speed Up / Auto: its short cream label, nothing beside it
    (the longer 'Background Battle' label of other modes is not mistaken for it), and the light >> icon on a dark ring.
    The icon is light grey rather than pure white and the label's size varies, so the thresholds are loose: measured on a Lost Tower
    recording, the first version (label >= 70, icon > 210 >= 120) saw the button in 1 of 79 fight frames, this one in all 63 where
    nothing covered it, with no false alarm on 396 other frames."""
    cream = lambda r, g, b: r > 230 and g > 212 and 140 < b < 235
    if not (_count(img, (438, 938, 484, 974), cream) >= 40
            and _count(img, (390, 938, 436, 974), cream) <= 25
            and _count(img, (486, 938, 532, 974), cream) <= 25
            and _count(img, (432, 866, 490, 926), lambda r, g, b: min(r, g, b) > 150) >= 40):
        return False
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    ring = img.crop((int(432 * sx), int(862 * sy), int(492 * sx), int(932 * sy))).convert("L")
    return sum(1 for v in _pixels(ring) if v < 70) / (ring.width * ring.height) >= 0.4


def _tw_main_visible(img):
    """Tsukuyomi World main screen: three big blue Challenge buttons in a row."""
    navy = lambda r, g, b: b > r + 40 and b > 90 and r < 95 and g < 130
    return all(_count(img, (x - 85, 758, x + 85, 928), navy) >= 5000 for x in (598, 990, 1382))


def _tw_cleared_visible(img):
    """Tsukuyomi World with everything cleared: a light banner across the top centre (it says "Cleared") and no Challenge buttons.
    Pixel check only; the loop confirms it by reading the banner with OCR. Measured: 52,766 light pixels in this box on the real
    screen, at most 8,330 on 117 other frames."""
    return _count(img, (680, 30, 1310, 120), lambda r, g, b: r > 205 and g > 185 and b > 140 and r > b + 25 and r < 250) >= 30000


def _tw_select_visible(img):
    """Select Bonus screen: three gold 'Select' buttons in a row."""
    gold = lambda r, g, b: r > 235 and g > 170 and b < 90
    return all(_count(img, (x - 110, TW_SELECT_Y - 38, x + 110, TW_SELECT_Y + 38), gold) >= 5000 for x in TW_SELECT_X)


def _round_button_visible(img):
    """The big dark-blue round Challenge / Confirm button at the bottom right."""
    return _count(img, (1660, 850, 1860, 1040), lambda r, g, b: b > r + 40 and b > 90 and r < 95 and g < 130) >= 2500


def _cult_main_visible(img):
    """Cultivation Trip floor list: the dark-blue round Challenge button (bottom right) AND the big beige floor panel on the
    left. The panel tells it apart from Weekly Assault / Blood Clash, which have the same round button but no panel."""
    return (_round_button_visible(img)
            and _count(img, (60, 150, 640, 1000), lambda r, g, b: 215 <= r <= 250 and 195 <= g <= 240 and 165 <= b <= 215 and r > g > b) >= 60000
            and not _wind_main_visible(img))                    # Call of the Wind has a light panel there too (its Rankings)


_OCR_PS1 = r"""
param([string]$Path)
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics, ContentType = WindowsRuntime]
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
Function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
Function Read-Picture($P) {
    if ($null -eq $engine) { [Console]::Out.WriteLine("ERR`tno OCR language installed in Windows"); return }
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($P)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try {
        $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        $bitmap.Dispose()
    } finally { $stream.Dispose() }                         # the picture is free again for the next write
    foreach ($line in $result.Lines) {
        $minX = [double]::MaxValue; $minY = [double]::MaxValue; $maxX = 0; $maxY = 0
        foreach ($w in $line.Words) {
            $r = $w.BoundingRect
            if ($r.X -lt $minX) { $minX = $r.X }
            if ($r.Y -lt $minY) { $minY = $r.Y }
            if (($r.X + $r.Width) -gt $maxX) { $maxX = $r.X + $r.Width }
            if (($r.Y + $r.Height) -gt $maxY) { $maxY = $r.Y + $r.Height }
        }
        [Console]::Out.WriteLine(("{0}`t{1}`t{2}`t{3}`t{4}" -f [int]$minX, [int]$minY, [int]($maxX - $minX), [int]($maxY - $minY), $line.Text))
    }
}
if ($Path) { Read-Picture $Path; exit }
# server: one picture path per line on stdin, its lines then the end marker (Windows starts PowerShell and loads OCR only once)
while ($null -ne ($p = [Console]::In.ReadLine())) {
    try { Read-Picture $p } catch { [Console]::Out.WriteLine("ERR`t" + $_.Exception.Message) }
    [Console]::Out.WriteLine("__ANBU_OCR_END__")
    [Console]::Out.Flush()
    [System.GC]::Collect()                                  # let go of the picture (WinRT keeps it until it is collected)
}
"""


OCR_END = "__ANBU_OCR_END__"
OCR_KEEP = 4                           # OCR pictures kept before the older ones are deleted
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)         # no console window flashing up for adb / PowerShell (Windows)


def _ocr_folder():
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp")     # next to bot.py: the system temp folder can be a path that does not exist
    os.makedirs(folder, exist_ok=True)
    return folder


def _ocr_script():
    """The OCR script in _tmp, written once per run (it was written again before every read)."""
    path = os.path.join(_ocr_folder(), "bot_ocr.ps1")
    if getattr(_ocr_script, "done", None) != path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(_OCR_PS1)
        _ocr_script.done = path
    return path


def _ocr_cmd(script):
    return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script]


def _parse_ocr(text):
    out, errors = [], []
    for line in text.splitlines():
        parts = line.split("\t", 4)
        if len(parts) == 5:
            try:
                out.append({"x": int(parts[0]), "y": int(parts[1]), "w": int(parts[2]), "h": int(parts[3]), "text": parts[4]})
            except ValueError:
                pass
        elif line.startswith("ERR\t"):
            errors.append(line[4:])
    return out, errors


class OcrShell:
    """ONE PowerShell kept open for every OCR read. Starting PowerShell and loading the Windows OCR took about a second at EVERY
    read (Exploration reads every screen): now it is done once per run. A picture path goes in, its lines and an end marker come
    out. If it breaks it is started again; after 3 failures in a row the old way (one PowerShell per read) is used for 10 minutes,
    and for the whole run when it never answered at all (2 failures)."""
    WAIT_FIRST, WAIT = 20.0, 10.0                             # s for the first answer (PowerShell + OCR start) / the next ones

    def __init__(self):
        self.lock = threading.Lock()
        self.proc = self.lines = None
        self.failures = 0
        self.off_until = 0.0
        self.fresh = True
        self.ever_ok = False                                     # has it answered even once in this run?

    def _start(self):
        import queue
        self.proc = subprocess.Popen(_ocr_cmd(_ocr_script()), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", bufsize=1,
                                     creationflags=NO_WINDOW)
        self.lines, self.fresh = queue.Queue(), True
        proc, lines = self.proc, self.lines

        def read():
            for line in proc.stdout:
                lines.put(line.rstrip("\r\n"))
            lines.put(None)                                     # PowerShell ended
        threading.Thread(target=read, daemon=True).start()

    def close(self):
        proc, self.proc = self.proc, None
        if proc is not None:
            try:
                proc.kill()
            except Exception:                                    # noqa: BLE001
                pass

    def read(self, path):
        """The OCR text of the picture at path (lines 'x<TAB>y<TAB>w<TAB>h<TAB>text'), or None when the shell cannot be used."""
        import queue
        if time.time() < self.off_until:
            return None
        with self.lock:
            try:
                if self.proc is None or self.proc.poll() is not None:
                    self._start()
                self.proc.stdin.write(path + "\n")
                self.proc.stdin.flush()
                out, end = [], time.monotonic() + (self.WAIT_FIRST if self.fresh else self.WAIT)
                while True:
                    line = self.lines.get(timeout=max(0.05, end - time.monotonic()))
                    if line is None:
                        raise BrokenPipeError("PowerShell ended")
                    if line == OCR_END:
                        break
                    out.append(line)
                self.fresh = False
                self.failures = 0
                self.ever_ok = True
                return "\n".join(out)
            except (OSError, ValueError, queue.Empty):
                self.close()
                self.failures += 1
                if not self.ever_ok and self.failures >= 2:     # it never worked on this PC: the old way for the whole run
                    self.off_until = float("inf")
                elif self.failures >= 3:
                    self.failures = 0
                    self.off_until = time.time() + 600
                return None


_ocr = OcrShell()


def _ocr_cleanup():
    """At the end of a run: close PowerShell and delete the OCR pictures (6 MB each). Whatever Windows still holds is deleted at the
    first read of the next run."""
    _ocr.close()
    for path in list(getattr(_ocr_picture, "old", [])):
        try:
            os.remove(path)
        except OSError:
            pass


atexit.register(_ocr_cleanup)


def _rapid_ocr():
    """rapidocr when it is installed (pip install rapidocr-onnxruntime), else None. Looked up once (a failed import was tried again
    at every read)."""
    if not hasattr(_rapid_ocr, "engine"):
        try:
            from rapidocr_onnxruntime import RapidOCR
            _rapid_ocr.engine = RapidOCR()
        except ImportError:
            _rapid_ocr.engine = None
    return _rapid_ocr.engine


def _ocr_picture(img):
    """Save the picture for the Windows OCR and return its path. BMP: saved in a few ms (a PNG took 100-300 ms to compress).
    EVERY read gets a NEW name (bot_ocr_1.bmp, bot_ocr_2.bmp, ...): on Windows the OCR keeps a picture it has read open for a while,
    and writing over it failed again and again (OSError [Errno 22], the user's runs). Old pictures are deleted once Windows lets
    them go (a delete that fails is simply tried again later); the leftovers of an earlier run are deleted at the first read."""
    folder = _ocr_folder()
    old = getattr(_ocr_picture, "old", None)
    if old is None:                                              # first read of this run: ALL that an earlier run left behind
        old = _ocr_picture.old = [os.path.join(folder, f) for f in os.listdir(folder)
                                  if f.startswith("bot_ocr") and f.endswith((".bmp", ".png"))]       # (.png: the pictures of 1.2.2)
        keep = 0                                                 # (none of them is in use now)
    else:
        keep = OCR_KEEP                                          # this run's: the last few may still be held by Windows
    for path in list(old[:len(old) - keep] if len(old) > keep else []):
        try:
            os.remove(path)
            old.remove(path)
        except FileNotFoundError:
            old.remove(path)
        except OSError:
            pass                                                 # still held: next time
    error = None
    for _ in range(3):
        _ocr_picture.n = getattr(_ocr_picture, "n", 0) + 1
        path = os.path.join(folder, f"bot_ocr_{_ocr_picture.n}.bmp")
        try:
            img.save(path, "BMP")
            old.append(path)
            return path
        except OSError as e:
            error = e
    raise error


def ocr_box(img, box, scale=4, white_text=False, pad=40):
    """OCR of one small part of the screen, enlarged (Windows OCR misses small numbers on a busy picture, e.g. the stamina).
    white_text: white letters on a dark bar are turned into black on clean white first (what OCR reads best), with a white margin.
    box in 1920x1080 coordinates; the lines come back in 1920x1080 coordinates too."""
    from PIL import ImageOps
    part = img.convert("RGB").resize((1920, 1080)).crop(box)
    if white_text:
        part = part.convert("L").point(lambda v: 0 if v > 200 else 255).convert("RGB")
    part = part.resize((part.width * scale, part.height * scale), getattr(Image, "Resampling", Image).LANCZOS)
    part = ImageOps.expand(part, pad, fill=(255, 255, 255) if white_text else (0, 0, 0))
    out = ocr_lines(part, size=None)
    for l in out:
        l["x"], l["y"] = box[0] + (l["x"] - pad) // scale, box[1] + (l["y"] - pad) // scale
        l["w"], l["h"] = l["w"] // scale, l["h"] // scale
    return out


def ocr_lines(img, size=(1920, 1080)):
    """Read the text on a screenshot. Returns [{'text', 'x', 'y', 'w', 'h'}] in 1920x1080 coordinates.
    Uses rapidocr if it is installed, otherwise the OCR built into Windows (one PowerShell kept open, see OcrShell)."""
    img = img.convert("RGB")
    if size:
        img = img.resize(size)
    engine = _rapid_ocr()
    if engine is not None:
        import numpy as np
        res, _ = engine(np.asarray(img)[:, :, ::-1])
        out = []
        for box, text, _conf in (res or []):
            xs, ys = [p[0] for p in box], [p[1] for p in box]
            out.append({"text": text, "x": int(min(xs)), "y": int(min(ys)), "w": int(max(xs) - min(xs)), "h": int(max(ys) - min(ys))})
        return out
    pic = _ocr_picture(img)
    text = _ocr.read(pic)
    stderr = ""
    if text is None:                                             # the shell is not usable: one PowerShell for this read
        r = subprocess.run(_ocr_cmd(_ocr_script()) + [pic], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
        text, stderr = r.stdout or "", (r.stderr or "").strip()
    out, errors = _parse_ocr(text)                               # (errors="replace": one odd character read on a decoration must
    if not out and (errors or stderr):                           #  not stop the mode - it did once: UnicodeDecodeError, byte 0x86)
        log("Windows OCR said: " + (errors[0] if errors else stderr)[:300])
    return out


def _norm(text):
    """Lower-case, no spaces/punctuation, and 'l' / '|' read as 'i' (OCR often swaps them: lzanagi = Izanagi).
    Digits are left alone so '+12%' stays 12."""
    return re.sub(r"[^a-z0-9+%]", "", text.lower().replace("|", "i").replace("l", "i"))


def bonus_read(img):
    """Read the Select Bonus screen. Returns the normalised-ready text of the 3 cards (left, middle, right)."""
    lines = ocr_lines(img)
    cols = [(430, 800), (810, 1170), (1180, 1550)]
    options = []
    for x0, x1 in cols:
        texts = sorted((l for l in lines if x0 <= l["x"] + l["w"] / 2 <= x1 and 480 <= l["y"] + l["h"] / 2 <= 840), key=lambda l: (l["y"], l["x"]))
        options.append(" ".join(l["text"] for l in texts))
    return options


def bonus_decide(options):
    """Pick the card on a Select Bonus screen. Returns (index, why). The bot never presses Refresh: the game answers it with a
    'Reset the bonus list?' Friendly Reminder, and the bot touches nothing on those, so it used to stand still there.
    Scroll rewards: Sage Mode, then Izanagi, then any Genjutsu, then the first scroll.
    Otherwise: Rage, then the highest ATK, then the first card."""
    norm = [_norm(o) for o in options]
    special = any(k in n for n in norm for k in ("ninjutsu", "genjutsu", "taijutsu", "bonusninja"))
    if special:
        for key, name in (("sagemode", "Ninjutsu [Sage Mode]"), ("izanagi", "Genjutsu [Izanagi]")):
            for i, n in enumerate(norm):
                if key in n:
                    return i, f"special reward: {name}"
        for i, n in enumerate(norm):
            if "genjutsu" in n:
                return i, "special reward: no Sage Mode / Izanagi, picking a Genjutsu"
        scrolls = [i for i, n in enumerate(norm) if "bonusninja" not in n] or [0]
        return scrolls[0], "special reward: no Sage Mode / Izanagi / Genjutsu, picking the first scroll"
    for i, n in enumerate(norm):
        if "rage" in n:
            return i, "has a Rage bonus"
    best, best_atk = 0, -1
    for i, n in enumerate(norm):
        m = re.search(r"atk\+?(\d+)", n)
        atk = int(m.group(1)) if m else 0
        if atk > best_atk:
            best, best_atk = i, atk
    if best_atk > 0:
        return best, f"no Rage, picking the highest ATK (+{best_atk}%)"
    return 0, "no Rage and no ATK bonus - picking the first card"


def offer_visible():
    """True/False if the pop-up is showing, None if no screenshot could be taken."""
    if Image is None:
        return None
    img = screenshot()
    if img is None:
        return None
    cands = _cands(img)
    return any(_offer_x_visible(c) for c in cands)


def close_offer_popup():
    """Close the special-offer pop-up with its X - but only if it is really showing. Returns True if closed."""
    if Image is None:
        return False
    img = screenshot()
    if img is None:
        return False
    cands = _cands(img)
    if not any(_offer_x_visible(c) for c in cands):
        return False
    log("Special offer pop-up found - closing it")
    tap(OFFER_X, 2)
    return True


def open_pause_menu():
    """Tap pause and make sure the menu really opened; if not, try again."""
    for attempt in range(1, 5):
        tap(PAUSE, 1.5)
        opened = pause_menu_open()
        if opened is None:
            return                      # cannot check (pillow is not installed): carry on without checking
        if opened:
            return
        log(f"Pause menu did not open (try {attempt}) - trying again")
        if close_offer_popup():          # a pop-up on top is why Pause did nothing
            continue
        tap(CLEAR_SCREEN_TAP, 6)        # Stage Failed -> 'Challenge Again'; Victory -> dismiss; battle -> nothing
    log("Pause menu still not open - continuing anyway")


def app_stop():
    log("Auto Clicker: stop")
    tap(APP_PLAY_STOP, 1.5)


def app_start():
    log("Auto Clicker: start")
    tap(APP_PLAY_STOP, 1.5)


def app_select_config(name, order):
    """gear -> config button -> pick the config in the list (list order = order in the config file)."""
    log(f"Auto Clicker: selecting '{name}'")
    idx = order.index(name)
    tap(APP_GEAR, 1.5)
    tap(APP_CONFIG_BUTTON, 1.5)
    tap((APP_LIST_X, APP_LIST_FIRST_Y + idx * APP_LIST_STEP), 1.5)


def _world_boss_routine_app(configs, seconds, order):
    """The old blind World Boss routine, kept for the Auto Clicker app mode (USE_AUTOCLICKER_APP = True)."""
    if USE_AUTOCLICKER_APP:
        app_stop()
    leave_tower_to_home()
    home_to_leaf_defense()
    log(f"Running '{BOSS_CONFIG}' for {seconds} s")
    if USE_AUTOCLICKER_APP:
        app_select_config(BOSS_CONFIG, order)
        app_start()
        time.sleep(seconds)
        app_stop()
    else:
        run_config_for(configs[BOSS_CONFIG], seconds)
    leaf_defense_to_home()
    home_to_tower_battle()
    if USE_AUTOCLICKER_APP:
        app_select_config(TOWER_CONFIG, order)
        app_start()
    log("Back on the tower")


# ---------------------------------------------------------------- WORLD BOSS
# 32x18 grey thumbnail of the village (home screen), used to know when the bot has backed out that far
_VILLAGE_SCREEN_REF = base64.b64decode("qn6QtpWXw7q2rMCyxc/DtbKyrqCanqGDd3SBmqCYn6d8SU5ZVj5IVn+NjJaaop63lYmGaGOJl5uEhZWTh4OHnIKBYn5rc5SQuouVpI2ijZ15knGBXlyFq6CbonakqJi2rYyqmpKntJ+zl6GgjJKCbm+TXWZfXWFmbnOHfZqgpdexgYm2ppB0n6eXoo9+kHdsY45WdWhhk2lfdGOLYn2gx7qIjrGDcmdznIaQjI2Ph4xxaVxoamN/a25wZ3ppe3ORsaqjpH9nX21wa3OFhpCNbldrYV1laFxiaWplcmRjWXCCgIB/gXhub3FweXR8jHhoVlFeYXBcVE1ZU15pWnZvVYSGaGxsdZdSYEpPX3iGlX90ZmBqh2Rbam1iiFBGUExQip6hm5Jxg4tybk1gZGxvc1tySmd8aldtYXlgU0hJb41SqpyReVZKcGtnRktMY4WIaGFRVHRnjVBNW1JRTlJnb0mCmpR4Y1A/V3lRRlGFppNufnpaZ4F7Vz5IU0xAhZOMRlBstrqCVVFUdHFld1VcV0p+fm5lbWFQS0NhYlWHjHtHXXqBimZGP1NnaGRjYnl5X2RsbGuMels/QV5xgXNpWU1lgoqhb1A+pltlXmRsh5Zuamdpd5R6XVdJVl2Qlzw0aHdke4l+eHCKamttXG+Sk3huYpR4f3tlk05zZcnBSjAuZFNPWllscFtja2tuRXaRdoVukIaLjY5nlG9shmxHOCQ4MUZURTw6QUdbZ1tJWUJKhoB5foFgZmFgX15LQDgv")


def _village_visible(img):
    """The village (home screen): its coarse grey thumbnail matches the stored reference."""
    return _sig_diff(img, (0, 0, 1920, 1080), (32, 18), _VILLAGE_SCREEN_REF) <= 18


def _wb_lobby_state(img):
    """Leaf Village Defense: 'ready' when its gold Challenge button is lit, 'closed' when the button is grey (the boss is not
    there yet, or has been defeated), None on any other screen. The 'Daily Boss' tab at the top left tells it from other menus."""
    cream = lambda r, g, b: r > 215 and g > 190 and b > 100 and r > b + 35
    if _count(img, (40, 100, 270, 180), cream) < 2500:
        return None
    box = (1448, 940, 1697, 1005)
    if _count(img, box, lambda r, g, b: r > 200 and g > 140 and b < 110 and r > g + 25) >= 6000:
        return "ready"
    if _count(img, box, lambda r, g, b: 90 < r < 205 and abs(r - g) < 32 and abs(g - b) < 32) >= 9000:
        return "closed"
    return None


def _wb_continue_visible(img):
    """The World Boss Victory screen while the boss is still alive: the 'Victory' title plus a gold 'Continue' button."""
    return (_victory_visible(img)
            and _count(img, (860, 880, 1060, 935), lambda r, g, b: r > 200 and g > 140 and b < 110 and r > g + 25) >= 5000)


def _auction_popup_visible(img):
    """The 'Friendly Reminder' that announces the auction once the boss falls (Cancel / Go). Same dialog as
    _reminder_visible, with a little more tolerance for colour."""
    return (_count(img, (640, 380, 1280, 640), lambda r, g, b: 170 < r < 250 and 150 < g < 240 and 110 < b < 215 and r > g > b) >= 60000
            and _count(img, (640, 290, 1180, 340), lambda r, g, b: r < 100 and g < 110 and 60 < b < 160 and b > r + 15) >= 8000
            and _count(img, (758, 700, 898, 750), lambda r, g, b: r > 190 and 40 < g < 150 and b < 120 and r > g + 50) >= 2500
            and _count(img, (1023, 700, 1163, 750), lambda r, g, b: r > 200 and g > 140 and b < 110 and r > g + 20) >= 2500)


_orient = {"angle": None, "votes": {90: 0, -90: 0}, "looks": 0, "last_ok": 0.0}


def _orient_ok(img):
    """A cheap test that only the right way up passes: a fight, the round button or the village. (Pre-Battle and Victory are
    looser tests: an upside-down fight frame can pass them.)"""
    return _battle_ui_visible(img) or _round_button_visible(img) or _village_visible(img)


def _cands(img):
    """The screenshot the right way up. A landscape picture is used as it is. A portrait one (some emulators send the screen
    sideways) used to be turned BOTH ways and every detector ran twice; now the way that shows a known screen is remembered after
    two looks agree, and only that one is used. It is forgotten when nothing is recognised for 60 s (checked every 10th look)."""
    if img.width >= img.height:
        return [img]
    o = _orient
    if o["angle"] is not None:
        turned = img.rotate(o["angle"], expand=True)
        o["looks"] += 1
        if o["looks"] % 10 == 0:
            if _orient_ok(turned):
                o["last_ok"] = time.time()
            elif time.time() - o["last_ok"] > 60:
                o["angle"], o["votes"] = None, {90: 0, -90: 0}       # maybe the wrong way: look both ways again
                return [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
        return [turned]
    both = {a: img.rotate(a, expand=True) for a in (90, -90)}
    hits = [a for a, c in both.items() if _orient_ok(c)]
    if len(hits) == 1:
        o["votes"][hits[0]] += 1
        if o["votes"][hits[0]] >= 2:
            o["angle"], o["last_ok"] = hits[0], time.time()
    return [both[90], both[-90]]


def _realm_map_visible(img):
    """The Realm Adventure map: mostly green land and the gold 'Realm Adventure' title top left. (Call of the Wind's main screen
    has the gold title too, but a sandy street instead of green.)"""
    return (_count(img, (110, 25, 600, 80), lambda r, g, b: r > 220 and g > 150 and b < 120 and r > g + 20) >= 1500
            and _count(img, (0, 120, 1920, 1000), lambda r, g, b: g > 140 and g > r + 15 and g > b + 25) >= 250000)


def go_to_village(max_back=4, realm_ok=False):
    """Back out of whatever is on screen until the village is recognised: fight -> Pause -> Exit, result screen -> tap out,
    pop-ups closed, everything else -> the Back arrow (at most max_back times). True if the village was reached.
    realm_ok: stop on the Realm Adventure map too and return 'realm' (Call of the Wind / Lost Tower / Tsukuyomi World are one Back
    from it, and so is Leaf Village Defense: the World Boss trip does not need the village then).
    Pause menu, Friendly Reminder, result screen and an unknown screen are tapped only when the SAME screen was seen in two looks in
    a row (an unknown one also standing still): never on a frame of an animation or of a screen that is still opening. Low Power
    Mode is woken up by screenshot() itself before any of this."""
    from PIL import ImageChops, ImageStat
    backs = results = 0
    img = prev_thumb = last_kind = None
    after_exit = 0                                              # looks since Exit was pressed in a pause menu (0 = not just pressed)
    confirms = 0
    for _ in range(40):
        img = screenshot()
        if img is None:
            time.sleep(1)
            continue
        cands = _cands(img)
        thumb = cands[0].convert("L").resize((96, 54))
        still = prev_thumb is not None and ImageStat.Stat(ImageChops.difference(thumb, prev_thumb)).mean[0] < WEEKLY_MOTION
        prev_thumb = thumb
        just_exited, after_exit = after_exit > 0, max(0, after_exit - 1)
        if any(_village_visible(c) for c in cands):
            return True
        if realm_ok and any(_realm_map_visible(c) for c in cands):
            return "realm"
        if any(_offer_x_visible(c) for c in cands):
            kind = "offer"
        elif any(_statistics_visible(c) for c in cands):
            kind = "statistics"
        elif any(_application_list_visible(c) for c in cands):
            kind = "applist"
        elif any(_reminder_visible(c) or _auction_popup_visible(c) for c in cands):
            kind = "leave" if just_exited and confirms < 2 else "reminder"
        elif any(_is_pause_menu(c) for c in cands):
            kind = "pause"
        elif any(_battle_ui_visible(c) for c in cands):
            kind = "fight"
        elif results < 3 and any(_victory_visible(c) or _challenge_again_visible(c) for c in cands):
            kind = "result"
        elif backs < max_back:
            kind = "unknown"
        else:
            break
        if kind in ("leave", "reminder", "pause", "result", "unknown") and (kind != last_kind or (kind == "unknown" and not still)):
            last_kind = kind                                    # first look (or still moving): look again before touching it
            if kind == "leave":
                after_exit = max(after_exit, 1)                 # the second look still counts as 'right after Exit'
            time.sleep(0.8)
            continue
        last_kind = None                                        # after a tap the next screen needs its own two looks
        if kind == "offer":
            log("Special offer pop-up found - closing it")
            tap(OFFER_X, 2)
        elif kind == "statistics":
            log("Statistics window -> closing it with its X")
            tap(STATISTICS_X, 2)
        elif kind == "applist":
            tap(APPLICATION_X, 2)
        elif kind == "leave":
            confirms += 1                                       # the game asks 'leave?' after Exit (Call of the Wind): Cancel only
            log("Friendly Reminder after Exit -> Confirm")      # brought the pause menu back, so the World Boss was missed
            tap(LT_REMINDER_CONFIRM, 3)
        elif kind == "reminder":
            log("Friendly Reminder -> Cancel")
            tap(WB_POPUP_CANCEL, 2)
        elif kind == "pause":
            log("Pause menu -> Exit")
            tap(EXIT, 3)
            after_exit = 4
        elif kind == "fight":
            log("Fight -> Pause")
            tap(PAUSE, 1.5)
        elif kind == "result":
            results += 1
            tap(WB_BLANK, 2.5)                                  # "Tap anywhere blank to exit"
        else:
            backs += 1
            log(f"Back arrow ({backs}/{max_back})")
            tap(BACK, 2.5)
    log("Could not reach the village - saved bot_unknown.png (send it to the developers so this screen can be added)")
    try:
        if img is not None:
            img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
    except Exception:
        pass
    return False


def _floor_list_up():
    img = screenshot()
    return img is not None and any(_cult_main_visible(c) for c in _cands(img))


def _wind_main_visible(img):
    """The Call of the Wind main screen: the round Challenge button, the navy 'Rankings' header and the light Rankings panel on the
    left. (A Cultivation floor list has a beige panel too, but no navy header above it.)"""
    navy = lambda r, g, b: r < 80 and g < 90 and 60 < b < 160 and b > r + 15
    light = lambda r, g, b: r > 215 and g > 195 and b > 180
    return (_round_button_visible(img) and _count(img, (140, 320, 690, 370), navy) >= 15000
            and _count(img, (150, 380, 660, 630), light) >= 70000)


def _wind_auto_ticked(img):
    """The 'Auto-select bonuses' box is ticked: its red tick mark is there."""
    return _count(img, (955, 980, 1020, 1035), lambda r, g, b: r > 170 and g < 90 and b < 90) >= 90


def _realm_label_tap(label):
    """Realm Adventure is on screen: where to tap to open the place called label (OCR), or None if the label is not visible."""
    img = screenshot()
    if img is None:
        return None
    try:
        lines = ocr_lines(_cands(img)[0])
    except Exception as e:                                       # no OCR on this PC: the fixed taps are used
        if not getattr(_realm_label_tap, "warned", False):
            _realm_label_tap.warned = True
            log(f"Could not read the Realm Adventure map ({type(e).__name__}) - using the usual spots")
        return None
    want = _norm(label)
    for l in lines:
        if want in _norm(l["text"]):
            return (l["x"] + l["w"] // 2, max(150, l["y"] + l["h"] // 2 - REALM_LABEL_TO_BUILDING))
    return None


def open_realm_place(dest):
    """Village -> Realm Adventure -> Lost Tower / Call of the Wind / Tsukuyomi World. True if its screen was recognised."""
    label, page1, page2 = REALM_PLACES[dest]
    close_offer_popup()
    tap(HOME_REALM_ADVENTURE, 3)
    spot = _realm_label_tap(label)
    if spot is None and page2 is not None:                       # not on this page: the second page
        tap(REALM_NEXT_PAGE, 2.5)
        spot = _realm_label_tap(label) or page2
    elif spot is None:
        spot = page1
    tap(spot, 3)
    seen = _realm_place_up(dest)
    if not seen:
        time.sleep(2)                                            # still loading
        seen = _realm_place_up(dest)
    return seen


def _realm_place_up(dest):
    img = screenshot()
    test = {"lost": _losttower_visible, "callwind": _wind_main_visible,
            "tworld": lambda c: _tw_main_visible(c) or _tw_cleared_visible(c)}[dest]
    return img is not None and any(test(c) for c in _cands(img))


def _squad_strip(img, x):
    """How much of the vertical strip at x (+-8 px, y 250-950) is the cream colour of a Squad Assembly card frame (0..1)."""
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    px = img.load()
    best = 0.0
    for xx in range(x - 8, x + 9, 2):
        col = int(xx * sx)
        if not 0 <= col < w:
            continue
        n = sum(1 for y in range(250, 950, 5) if (lambda r, g, b: r > 215 and 170 < g < 235 and 150 < b < 225 and r - b > 15)(
            *px[col, int(y * sy)]))
        best = max(best, n / 140)
    return best


def _squad_layout(img):
    """The Squad Assembly screen: 3 (Blood Clash, The Infinite Trial, Weekly Assault), 2 (Blood Clash, Weekly Assault: a game
    without The Infinite Trial) or None (not this screen). Recognised by where the cream card frames stand."""
    if min(_squad_strip(img, x) for x in SQUAD_FRAMES_3) >= 0.6:
        return 3
    if min(_squad_strip(img, x) for x in SQUAD_FRAMES_2) >= 0.6:
        return 2
    return None


def _infinite_open(img):
    """On the 3-card Squad Assembly: True if The Infinite Trial card is open (its frame is cream, not greyed out)."""
    return min(_squad_strip(img, x) for x in SQUAD_FRAMES_MID) >= 0.6


def _squad_look():
    """(layout, image) of the screen now; a second look after 2 s if Squad Assembly is not recognised yet (still loading)."""
    for attempt in range(2):
        img = screenshot()
        cands = _cands(img) if img is not None else []
        for c in cands:
            layout = _squad_layout(c)
            if layout:
                return layout, c
        if attempt == 0:
            time.sleep(2)
    return None, None


def open_squad_card(dest):
    """On the Squad Assembly screen: open the card of dest ('blood', 'infinite' or 'weekly'). It works with both versions of the
    screen: 2 cards (no The Infinite Trial) or 3 cards. The Infinite Trial is never tapped while it is locked or missing: Blood Clash
    is opened instead. Returns the place that was opened ('blood', 'infinite', 'weekly') or None (touches nothing)."""
    layout, img = _squad_look()
    if layout is None:
        log("Squad Assembly was not recognised - touching nothing")
        return None
    if dest == "infinite" and layout == 2:
        log("The Infinite Trial is not in this game version (Squad Assembly has 2 cards) - Blood Clash instead")
        dest = "blood"
    elif dest == "infinite" and not _infinite_open(img):
        log("The Infinite Trial is still locked on this account (it opens at Blood Clash floor 6000) - Blood Clash instead")
        dest = "blood"
    cards = SQUAD_CARDS_3 if layout == 3 else SQUAD_CARDS_2
    log(f"Squad Assembly ({layout} cards) -> {SQUAD_NAMES[dest]}")
    tap(cards[dest], 3)
    if dest == "infinite":
        again, _img = _squad_look()
        if again is not None:                                    # the card did not open: do not insist
            log("The Infinite Trial did not open - Blood Clash instead")
            dest = "blood"
            tap(cards["blood"], 3)
    return dest


def place_name(dest):
    """'callwind' -> 'Call of the Wind': the names the player knows, for the log."""
    names = {"cultivation": "Cultivation Trip", "hellish": "Hellish Trial", "wind": "Wind Trial", "fire": "Fire Trial",
             "water": "Water Trial", "lightning": "Lightning Trial", **SQUAD_NAMES, **{k: v[0] for k, v in REALM_PLACES.items()}}
    return names.get(dest, dest)


def return_to_destination(dest):
    """Village -> where the mode runs: the floor list of a trial (Cultivation Trip, Hellish, Wind, Fire, Water, Lightning) or the
    first screen of Blood Clash / Weekly Assault (through Squad Assembly). The mode loop carries on from there. A trial that
    is closed today answers 'Not available': then the bot goes to the Cultivation Trip instead."""
    log(f"Going back to {place_name(dest)}")
    if dest in REALM_PLACES:
        ok = open_realm_place(dest)
        log("Back on its first screen" if ok else "Its first screen was not recognised - the mode loop carries on from here")
        return ok
    if dest in SQUAD_CARDS:
        tap(HOME_SQUAD_ASSEMBLY, 3)
        if open_squad_card(dest) is None:
            return False
        img = screenshot()
        ok = img is not None and any(_round_button_visible(c) for c in _cands(img))
        log("Back on its first screen" if ok else "Its first screen was not recognised - the mode loop carries on from here")
        return ok
    if dest not in TRIAL_CARDS:
        log(f"Cannot return to '{dest}' - stopping on the village")
        return False
    tap(HOME_CULTIVATION_TRIP, 3)
    tap(TRIAL_CARDS[dest], 3)
    ok = _floor_list_up()
    if not ok:
        time.sleep(2)                                           # the floor list may still be loading
        ok = _floor_list_up()
    if not ok and dest != "cultivation":
        log(f"The {dest} trial did not open (closed today?) -> Cultivation Trip instead")
        tap(TRIAL_CARDS["cultivation"], 3)
        ok = _floor_list_up()
    log("Back on the floor list" if ok else "The floor list was not recognised - the mode loop carries on from here")
    return ok


def _squad_start(dest):
    """A Squad Assembly mode started on the Squad Assembly screen itself: open the chosen card first. On any other screen nothing
    happens (the mode loop takes it from there, as before)."""
    img = screenshot()
    if img is not None and any(_squad_layout(c) for c in _cands(img)):
        open_squad_card(dest)
        return True
    return False


def world_boss_fight(deadline):
    """Leaf Village Defense, one screen at a time: Challenge in the lobby, Challenge on Pre-Battle, the fight (hero taps with
    Spam Ninja Ultimate), 'Continue' on the Victory screen while the boss is alive, a tap out when it is defeated. Closes the
    auction pop-up with Cancel. Returns 'defeated', 'time', 'not_started' or 'lost'."""
    from PIL import ImageChops, ImageStat
    prev = last_state = tapper = unknown_since = lobby_since = None
    attacks, last_challenge, pre_seen, last_fight_at = 0, 0.0, 0, 0.0
    tally = FightTally()
    try:
        while time.time() < deadline:
            img = screenshot()
            if img is None:
                time.sleep(1)
                continue
            now = time.time()
            cands = _cands(img)
            thumb = cands[0].convert("L").resize((96, 54))
            moving = prev is not None and ImageStat.Stat(ImageChops.difference(thumb, prev)).mean[0] >= WEEKLY_MOTION
            prev = thumb
            fighting = moving and any(_battle_ui_visible(c) for c in cands)
            if not fighting and tapper is not None:
                tapper.stop()                                   # hero taps stop the moment the fight does
                tapper = None
            if fighting:
                last_fight_at = now
            pre_hit = (not fighting) and any(_prebattle_visible(c) for c in cands)
            pre_seen = pre_seen + 1 if pre_hit else 0
            state = "wait"
            if any(_statistics_visible(c) for c in cands):
                state = "popup"
                if last_state != "popup":
                    log("Statistics window -> closing it with its X")
                tap(STATISTICS_X, 2)
            elif any(_reminder_visible(c) or _auction_popup_visible(c) for c in cands):
                state = "popup"
                if last_state != "popup":
                    log("Friendly Reminder (the boss fell / auction) -> Cancel")
                tap(WB_POPUP_CANCEL, 2)
            elif any(_offer_x_visible(c) for c in cands):
                state = "popup"
                log("Special offer pop-up found - closing it")
                tap(OFFER_X, 2)
            elif fighting:
                state = "fight"
                if tally.look(time.time()):                # one count per attack, even when the state flickers inside it
                    attacks += 1
                    log(f"World Boss attack #{attacks}" + fight_tag())
                if HERO_TAPS and tapper is None:
                    tapper = HeroTapper(BLOOD_HEROES, BLOOD_HERO_SPEED)
                    tapper.start()
                time.sleep(0.1)
            elif any(_wb_continue_visible(c) for c in cands):
                state = "continue"
                if last_state != "continue":
                    log("Victory - the boss is still alive -> Continue")
                tap(WB_CONTINUE, 2.5)
            elif any(_victory_visible(c) for c in cands):
                state = "victory"
                if last_state != "victory":
                    log("Victory - the boss is defeated -> leaving")
                tap(WB_BLANK, 2.5)
            elif any(_challenge_again_visible(c) for c in cands):
                state = "lose"
                if last_state != "lose":
                    log("World Boss fight lost (Stage Failed) -> Challenge Again")      # not a result of the mode (W / L)
                tap(BLOOD_AGAIN, RESULT_SETTLE)
            elif pre_hit and pre_seen < (3 if now - last_fight_at < 3 else 2):
                state = "wait"                                  # one bright frame can look like Pre-Battle: look again first
                time.sleep(0.05)
            elif pre_hit:
                state = "prebattle"
                if now - last_challenge < 5:                    # Challenge was just pressed: the screen is still fading out
                    time.sleep(0.3)
                else:
                    if last_state != "prebattle":
                        log("Pre-Battle -> Challenge")
                    _press(PREBATTLE_CHALLENGE[0] + random.randint(-8, 8), PREBATTLE_CHALLENGE[1] + random.randint(-8, 8), random.randint(50, 90))
                    last_challenge = now
                    time.sleep(CHALLENGE_SETTLE)
            else:
                lobby = next((st for st in (_wb_lobby_state(c) for c in cands) if st), None)
                if lobby == "ready":
                    state = "lobby"
                    if last_state != "lobby":
                        log("Leaf Village Defense -> Challenge")
                    _press(WB_LOBBY_CHALLENGE[0] + random.randint(-8, 8), WB_LOBBY_CHALLENGE[1] + random.randint(-8, 8), random.randint(50, 90))
                    time.sleep(CHALLENGE_SETTLE)
                elif lobby == "closed":
                    state = "closed"
                    if attacks > 0:
                        return "defeated"                       # the Challenge button is grey again: the boss is gone
                    lobby_since = lobby_since or now
                    if last_state != "closed":
                        log("Leaf Village Defense: Challenge is grey - waiting for the boss to start")
                    if now - lobby_since > WB_START_WAIT_MIN * 60:
                        return "not_started"
                    time.sleep(3)
                else:
                    time.sleep(0.5)                             # VS screen, loading, anything else: touch nothing
            if state == "wait":
                unknown_since = unknown_since or now
                if now - unknown_since > 45:
                    log("World Boss: unknown screen for 45 s - giving up")
                    return "lost"
            else:
                unknown_since = None
            if state not in ("fight", "wait", "popup", "dialog", "reminder"):
                tally.end()                                     # a result / lobby / Pre-Battle screen: the attack is over
            last_state = state
        return "time"
    finally:
        if tapper is not None:
            tapper.stop()


def world_boss_routine(configs, seconds, order):
    """The World Boss trip: out of the current mode to the village, into Leaf Village Defense, attack until the boss is defeated
    (or the time is over), back to the village, then to the destination WB_RETURN. In Auto Clicker app mode the old routine runs."""
    if USE_AUTOCLICKER_APP:
        _world_boss_routine_app(configs, seconds, order)
        return
    log(f"World Boss: leaving the mode (afterwards back to {place_name(WB_RETURN)})")
    where = go_to_village(realm_ok=True)
    if not where:
        log("World Boss skipped: could not get back to the village from this screen")
        return
    spot = _realm_label_tap("Leaf Village Defense") if where == "realm" else None
    if spot is not None:                                         # Call of the Wind & co: one Back from the map, no village trip
        log("Realm Adventure map -> Leaf Village Defense")
        tap(spot, 3)
    else:
        if where == "realm":                                     # label not read: which page is this? the usual way, from the village
            tap(BACK, 3)
        home_to_leaf_defense()
    result = world_boss_fight(time.time() + seconds)
    log(f"World Boss over: {result}")
    where = go_to_village(realm_ok=WB_RETURN in REALM_PLACES)
    spot = _realm_label_tap(REALM_PLACES[WB_RETURN][0]) if where == "realm" else None
    if spot is not None:
        log(f"Going back to {place_name(WB_RETURN)} (from the Realm Adventure map)")
        tap(spot, 3)
        ok = _realm_place_up(WB_RETURN)
        if not ok:
            time.sleep(2)                                        # still loading
            ok = _realm_place_up(WB_RETURN)
        log("Back on its first screen" if ok else "Its first screen was not recognised - the mode loop carries on from here")
        return
    if where == "realm":
        tap(BACK, 3)                                             # label not read: the usual way, from the village
    return_to_destination(WB_RETURN)


class WorldBossSchedule:
    """Which World Boss slots (BOSS_TIMES) are due now and have not been handled yet today."""

    def __init__(self):
        self.done = set()                 # (date, hour, minute) slots already handled
        self.noted = set()                # slots the log already said "too late" about

    def due(self):
        """BOSS_TIMES holds the early start of each slot (the boss time minus BOSS_LEAD_MIN). A slot is due from that start until
        BOSS_LATE_MIN minutes after the boss time itself; after that it is skipped, so starting a mode 20 minutes after the boss
        time does not send the bot to a boss that is already over."""
        now = datetime.datetime.now()
        for h, m in BOSS_TIMES:
            start = now.replace(hour=h, minute=m, second=0, microsecond=0)
            boss = start + datetime.timedelta(minutes=BOSS_LEAD_MIN)
            key = (start.date(), h, m)
            if start <= now < boss + datetime.timedelta(minutes=BOSS_LATE_MIN) and key not in self.done:
                self.done.add(key)
                return (h, m)
            late = (now - boss).total_seconds() / 60
            if BOSS_LATE_MIN <= late < 45 and key not in self.noted and key not in self.done:
                self.noted.add(key)                                # say it once, so a missing World Boss trip is not a mystery
                log(f"World Boss {boss:%H:%M} started {int(late)} min ago - too late, skipping it")
        return None


def wb_check(schedule, configs, order, stop_taps=None):
    """Called by every mode loop: if a World Boss slot is due, run the trip (after stop_taps() has ended the mode's hero taps).
    True if it ran: the loop must then forget what it saw on screen."""
    slot = schedule.due()
    if slot is None:
        return False
    boss = (slot[0] * 60 + slot[1] + BOSS_LEAD_MIN) % 1440
    log(f"World Boss at {boss // 60:02d}:{boss % 60:02d} - leaving the mode now")
    if stop_taps is not None:
        stop_taps()
    world_boss_routine(configs, BOSS_SECONDS, order)
    return True


# -------------------------------------------------------------- RANKED BATTLE

def _ranked_match_visible(img):
    """Ranked Battle screen: the big yellow 'Match' button (a disabled grey button, or any other screen, does not count)."""
    return _count(img, (1440, 785, 1700, 830), lambda r, g, b: r > 235 and g > 170 and b < 90) >= 5000


def _stage_failed_visible(img):
    """The result screen after a lost fight: the whole screen is dimmed and the big silver 'Stage Failed' title is on it."""
    from PIL import ImageStat
    if ImageStat.Stat(img.convert("L").resize((96, 54))).mean[0] > 45:
        return False
    return _count(img, (540, 100, 1380, 270), lambda r, g, b: min(r, g, b) > 120 and max(r, g, b) - min(r, g, b) < 45) >= 8000


def _parse_attempts(lines):
    """'Daily Attempts: 30' -> 30 (also when the number is a separate text box beside the label). None if not found."""
    for l in lines:
        m = re.search(r"attempts?\D{0,3}(\d{1,3})", l["text"].lower())
        if m:
            return int(m.group(1))
    for l in lines:
        if "attempt" in l["text"].lower():
            for o in lines:
                if o is not l and abs(o["y"] - l["y"]) < 25 and o["x"] > l["x"] and re.fullmatch(r"\d{1,3}", o["text"].strip()):
                    return int(o["text"].strip())
    return None


def read_daily_attempts(img):
    """The 'Daily Attempts: N' number above the Match button, read with the same OCR as Tsukuyomi World. None = could not read it."""
    try:
        return _parse_attempts(ocr_lines(img))
    except Exception as e:                                       # OCR missing or failed: the caller falls back to RANKED_MAX_MATCHES
        log(f"Could not read Daily Attempts ({type(e).__name__})")
        return None


class RankedLoop:
    """Ranked Battle, one look at the screen per step():
       Ranked screen -> Match | matchmaking / VS -> touch nothing (Cancel is down there) | fight -> Skip |
       Victory / Stage Failed -> counted, then a short spam of taps on an empty spot, back to the Ranked screen.
       Stops when the Daily Attempts number reaches 0 (or after RANKED_MAX_MATCHES matches if it cannot be read).
       step() returns False when it is finished."""

    def __init__(self):
        self.last_state = self.unknown_since = None
        self.victories = self.fails = self.matches = self.fights = 0
        self.remaining, self.attempts_read = None, False
        self.last_match = self.fight_start = self.last_skip = 0
        self.skips = 0
        self.in_match = False                                   # Match was pressed and its result has not been seen yet
        self.retries = 0                                        # Match presses in a row that did not start a fight
        self.fight_seen = False                                 # a fight was seen since the last Match press
        self.fight_dark = 0.0                                   # how dark the screen was when the current fight started
        self.unseen = 0                                         # matches whose result screen was never seen
        self.synced_at = 0                                      # the match count at which Daily Attempts was last read again
        self.last_beat = time.time()

    def summary(self):
        unseen = f", {self.unseen} results not seen" if self.unseen else ""
        return f"RANKED BATTLE finished: {self.matches} matches - {self.victories} victories, {self.fails} fails{unseen}"

    @staticmethod
    def _press_at(point):
        _press(point[0] + random.randint(-8, 8), point[1] + random.randint(-8, 8), random.randint(50, 90))

    def _spam_blank(self):
        for _ in range(RANKED_SPAM):
            self._press_at(RANKED_BLANK)
            time.sleep(0.3)

    def step(self):
        img = screenshot()
        if img is None:
            time.sleep(1)
            return True
        cands = _cands(img)
        now = time.time()
        state = "wait"
        if any(_statistics_visible(c) for c in cands):
            state = "dialog"
            if self.last_state != "dialog":
                log("Statistics window is open (a tap hit the statistics icon) -> closing it with its X")
            tap(STATISTICS_X, 2)
        elif any(_offer_x_visible(c) for c in cands):
            state = "popup"
            log("Special offer pop-up found - closing it")
            tap(OFFER_X, 2)
        elif any(_victory_visible(c) for c in cands):
            state = "victory"
            self.in_match = False
            if self.last_state != "victory":
                self.victories += 1
                log(f"Victory (#{self.victories}) -> tap out")
            self._spam_blank()
        elif any(_stage_failed_visible(c) for c in cands):
            state = "lose"
            self.in_match = False
            if self.last_state != "lose":
                self.fails += 1
                log(f"Stage Failed (#{self.fails}) -> tap out")
            self._spam_blank()
        elif any(_battle_ui_visible(c) for c in cands):
            # A result screen that is still fading in keeps the fight buttons under its dim layer. A Skip tap on it would close it
            # ("tap anywhere blank to exit") before the bot has seen it: on a slow PC that hid the result of almost every match.
            # So: no Skip tap while the screen has just become much darker than it was when the fight started (a dark arena is fine).
            dark_now = max(_dark_fraction(c) for c in cands)
            if self.last_state != "fight":
                self.fight_dark = dark_now
            dim = self.last_state == "fight" and dark_now >= 0.5 and dark_now >= self.fight_dark + 0.2
            state = "fight"
            if self.last_state != "fight":
                self.fights += 1
                self.fight_seen = True
                self.fight_start, self.skips, self.retries = now, 0, 0
                log(f"Fight #{self.fights} started")
            if (not dim and now - self.fight_start >= RANKED_SKIP_DELAY and self.skips < 10
                    and (self.skips == 0 or now - self.last_skip >= RANKED_SKIP_RETRY)):
                if self.skips == 0:
                    log("Skip")
                self._press_at(RANKED_SKIP)
                self.skips += 1
                self.last_skip = now
        elif any(_ranked_match_visible(c) for c in cands):
            state = "menu"
            if not self.attempts_read:                          # read the Daily Attempts number once, on the first Ranked screen
                self.attempts_read = True
                self.remaining = read_daily_attempts(img)
                log(f"Daily Attempts on screen: {self.remaining}" if self.remaining is not None
                    else f"Daily Attempts could not be read - stopping after {RANKED_MAX_MATCHES} matches")
            if self.in_match and self.fight_seen:               # the fight took place and the Ranked screen is back, but its result screen
                self.in_match = False                           # was never seen (closed too fast on a slow PC): the match counts as played
                self.unseen += 1
                log("Result not seen (the result screen closed before the bot saw it) - counted as played")
            if self.in_match and now - self.last_match < 15:    # Match was just pressed and the screen is still changing: wait
                time.sleep(0.5)
            else:
                if self.in_match:                               # still on the Ranked screen 15 s after Match: the match did not start
                    self.in_match = False
                    self.matches -= 1
                    if self.remaining is not None:
                        self.remaining += 1
                    self.retries += 1
                    if self.retries >= 3:
                        log("Match does not start (3 tries in a row) - stopping. Check the Ranked screen / Daily Attempts.")
                        return False
                    log("Match did not start - trying again")
                if self.remaining is not None and self.matches and self.matches % 5 == 0 and self.synced_at != self.matches:
                    self.synced_at = self.matches               # every 5 matches: the number on the screen is the truth (it can only be lower)
                    seen = read_daily_attempts(img)
                    if seen is not None and seen < self.remaining:
                        log(f"Daily Attempts on screen: {seen} (the bot counted {self.remaining}) - using the screen")
                        self.remaining = seen
                if self.remaining is not None and self.remaining <= 0:   # the count says 0: read the screen once more before stopping
                    seen = read_daily_attempts(img)
                    if seen is not None:
                        self.remaining = seen
                    if self.remaining <= 0:
                        log("No Daily Attempts left - done")
                        return False
                if self.remaining is None and self.matches >= RANKED_MAX_MATCHES:
                    log(f"{RANKED_MAX_MATCHES} matches done - done")
                    return False
                self.matches += 1
                if self.remaining is not None:
                    self.remaining -= 1
                left = f", {self.remaining} attempts left" if self.remaining is not None else ""
                log(f"Match #{self.matches}{left}")
                self._press_at(RANKED_MATCH)
                self.fight_seen = False
                self.in_match = True
                self.last_match = now
                time.sleep(1)
        else:
            time.sleep(0.05 if self.in_match else 1)            # matchmaking / VS screens: touch nothing, and look again at once so Skip is not late
        if state == "wait":
            self.unknown_since = self.unknown_since or now
            if now - self.unknown_since > 45:
                log("Unknown screen for 45 s (touching nothing) - saved bot_unknown.png")
                try:
                    img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
                except Exception:
                    pass
                self.unknown_since = None
        else:
            self.unknown_since = None
        self.last_state = state
        if now - self.last_beat > 1800:
            log(f"Ranked still running ({self.victories} victories, {self.fails} fails)")
            self.last_beat = now
        return True


# ------------------------------------------------------ CULTIVATION AND STORY

class CultivationLoop:
    """Plays the Cultivation Trip, one look at the screen per step():
       floor list -> Challenge | Pre-Battle -> Challenge | fight -> the in-game Auto fights (Spam Ninja Ultimate also taps the
       heroes) | Victory -> arrow | Stage Failed -> Challenge Again (-> Pre-Battle -> Challenge).
       A screen it does not recognise is left alone."""

    NAME = "Cultivation"
    HAS_FLOORS = True                                           # True when the mode has the Cultivation Trip floor list (Story has none)

    def __init__(self):
        self.prev = self.last_state = self.hint = self.tapper = self.unknown_since = None
        self.fights = self.rounds = self.victories = self.fails = 0
        self.victory_since = self.last_next = self.last_challenge = 0
        self.pre_seen = 0                                       # how many looks in a row showed the Pre-Battle screen
        self.last_fight_at = 0
        self.tally = FightTally()
        self.vwatch = VictoryWatch()
        self.last_beat = time.time()

    def on_victory(self, now):
        """The Victory screen: press the arrow (Cultivation)."""
        tap(BLOOD_NEXT, RESULT_SETTLE)

    def reset(self):
        """Forget what was on screen (used after the World Boss trip, when the game was somewhere else)."""
        self.stop_taps()
        self.prev = self.last_state = self.hint = self.unknown_since = None
        self.last_challenge = 0
        self.pre_seen = 0
        self.last_fight_at = 0
        self.tally.end()
        self.vwatch.reset()

    def stop_taps(self):
        if self.tapper is not None:
            self.tapper.stop()
            self.tapper = None

    @staticmethod
    def _press_at(point):
        _press(point[0] + random.randint(-8, 8), point[1] + random.randint(-8, 8), random.randint(50, 90))

    def step(self):
        from PIL import ImageChops, ImageStat
        img = screenshot()
        if img is None:
            time.sleep(1)
            return
        cands = _cands(img)
        thumb = cands[0].convert("L").resize((96, 54))
        moving = self.prev is not None and ImageStat.Stat(ImageChops.difference(thumb, self.prev)).mean[0] >= WEEKLY_MOTION
        self.prev = thumb
        now = time.time()
        fighting = moving and any(_battle_ui_visible(c) for c in cands)
        if not fighting:
            self.stop_taps()                                    # hero taps stop the moment the fight does
        else:
            self.last_fight_at = now
        pre_hit = (not fighting) and any(_prebattle_visible(c) for c in cands)
        self.pre_seen = self.pre_seen + 1 if pre_hit else 0
        state = "wait"
        if any(_offer_x_visible(c) for c in cands):
            state = "popup"
            log("Special offer pop-up found - closing it")
            tap(OFFER_X, 2)
        elif any(_statistics_visible(c) for c in cands):
            state = "dialog"
            log("Statistics window is open (a tap hit the statistics icon) -> closing it with its X")
            tap(STATISTICS_X, 2)
        elif any(_application_list_visible(c) for c in cands):
            state = "dialog"
            log("Application List dialog is open -> closing it with its X")
            tap(APPLICATION_X, 2)
        elif any(_reminder_visible(c) for c in cands):          # a "Friendly Reminder" dialog
            state = "reminder"
            if self.last_state != "reminder":
                log("A Friendly Reminder is open - touching nothing (press Confirm or Cancel yourself)")
            time.sleep(1)
        elif fighting:
            state = "fight"
            if self.tally.look(now):                            # one count per fight, even when the state flickers inside it
                self.fights += 1
                log(f"Fight #{self.fights}" + fight_tag())
            if HERO_TAPS and self.tapper is None:
                self.tapper = HeroTapper(BLOOD_HEROES, BLOOD_HERO_SPEED)
                self.tapper.start()
            time.sleep(0.1)                                     # keep watching the screen while the hero taps run
        elif pre_hit and self.pre_seen < (3 if now - self.last_fight_at < 3 else 2):
            state = "wait"                                      # one bright frame can look like Pre-Battle (a flash at the end of a
            time.sleep(0.05)                                    # fight): look again before pressing anything
        elif pre_hit:
            state = "prebattle"
            if now - self.last_challenge < 5:                   # Challenge was just pressed: the Pre-Battle screen is still fading out
                time.sleep(0.3)
            else:
                if self.last_state != "prebattle":
                    log("Pre-Battle -> Challenge")
                self._press_at(PREBATTLE_CHALLENGE)
                self.last_challenge = now
                self.hint = "prebattle"
                time.sleep(CHALLENGE_SETTLE)
        elif self.HAS_FLOORS and any(_cult_main_visible(c) for c in cands):
            state = "floors"
            if self.last_state != "floors":
                self.rounds += 1
                log(f"Cultivation Trip floor list (#{self.rounds}) -> Challenge")
            self._press_at(FLOOR_CHALLENGE)
            self.hint = "floors"
            time.sleep(CHALLENGE_SETTLE)
        elif self.vwatch.confirmed(cands, now):                 # the Victory title must stand still for two looks
            state = "victory"
            if self.last_state != "victory":
                self.victories += 1
                self.victory_since = now
                log(f"Victory (#{self.victories}) -> arrow")
            self.on_victory(now)
        elif any(_challenge_again_visible(c) for c in cands):
            state = "lose"
            if self.last_state != "lose":
                self.fails += 1
                log(f"Stage Failed (#{self.fails}) -> Challenge Again")
            tap(BLOOD_AGAIN, RESULT_SETTLE)
        else:
            time.sleep(0.5)                                     # VS intro or a screen it does not know: touch nothing
        if state == "wait":
            self.unknown_since = self.unknown_since or time.time()
            if time.time() - self.unknown_since > 30:
                log("Unknown screen for 30 s (touching nothing) - saved bot_unknown.png")
                try:
                    img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
                except Exception:
                    pass
                self.unknown_since = None
        else:
            self.unknown_since = None
        if state in ("prebattle", "floors", "victory", "lose"):
            self.tally.end()                                    # the fight is over: the next fight look is a new fight
        self.last_state = state
        if time.time() - self.last_beat > 1800:
            log(f"{self.NAME} still running ({self.fights} fights, {self.victories} victories, {self.fails} fails)")
            self.last_beat = time.time()


class StoryLoop(CultivationLoop):
    """Story is the Cultivation loop with two differences: there is no floor list, and after a Victory the game starts
       the next stage by itself ("Enter the next stage in 4 seconds"). Tapping blank space there would EXIT Story, so the
       bot only waits (and presses the arrow if the countdown never ends)."""
    NAME = "Story"
    HAS_FLOORS = False

    def on_victory(self, now):
        waited = now - self.victory_since
        if (STORY_TAP_NEXT or waited >= STORY_NEXT_WAIT) and now - self.last_next >= 4:
            if waited >= STORY_NEXT_WAIT:
                log("The next stage did not start by itself - pressing the arrow")
            tap(BLOOD_NEXT, 1)
            self.last_next = now
        else:
            time.sleep(0.5)


# ----------------------------------------------------------------------- MAIN
def speed_test():
    """Tool 'speed': how long does one screenshot and one adb call take on this PC? (clicks nothing)
    Every adb call has the ADB_TIMEOUT limit: a frozen adb ends the tool with a message instead of hanging the console."""
    class _NoAnswer(Exception):
        pass

    def screencap(*extra):
        try:
            r = _run_adb(["-s", DEVICE, "exec-out", "screencap", *extra], capture_output=True, timeout=ADB_TIMEOUT)
        except subprocess.TimeoutExpired:
            raise _NoAnswer(f"adb timed out after {ADB_TIMEOUT} s")
        if r is None:
            raise _NoAnswer(f"adb.exe could not be started ({_adb_error})")
        return r

    def empty_call():
        r = adb("shell", "true")
        if r.returncode != 0 and ("timed out" in r.stderr or "could not be started" in r.stderr):
            raise _NoAnswer(r.stderr)

    def timed(label, fn, runs=5):
        t = []
        for _ in range(runs):
            t0 = time.time()
            fn()
            t.append(time.time() - t0)
        log(f"{label}: {sum(t) / len(t):.2f} s on average (best {min(t):.2f} s, worst {max(t):.2f} s)")
    try:
        timed("Screenshot as PNG (the old way)", lambda: screencap("-p"))
        if _raw_to_image(screencap().stdout) is None:
            log("Raw screenshot: not usable on this PC (the bot falls back to PNG)")
        else:
            timed("Screenshot as raw pixels (what the bot uses)", lambda: _raw_to_image(screencap().stdout))
        timed("One empty adb command (the cost of every tap)", empty_call)
    except _NoAnswer as e:
        log(f"Speed test stopped: {e}. Restart MuMu Player and try again.")


def see_screen():
    """Tool 'see': say which screen the bot recognises right now and which mode starts from it. Touches nothing.
    The list goes from the most specific screen to the least specific: the first match wins."""
    img = screenshot()
    if img is None:
        sys.exit("Could not take a screenshot (is pillow installed?)")
    cands = _cands(img)
    known = [   # (what the player calls it, the modes that start from it, detector)
        ("the pause menu of a fight", "", _is_pause_menu),
        ("a Friendly Reminder window", "", lambda c: _reminder_visible(c) or _auction_popup_visible(c)),
        ("a special-offer pop-up", "", _offer_x_visible),
        ("the Statistics window", "", _statistics_visible),
        ("the Application List window", "", _application_list_visible),
        ("a fight", "Cultivation, Story", _battle_ui_visible),
        ("a Victory screen", "", _victory_visible),
        ("a Stage Failed screen", "", lambda c: _stage_failed_visible(c) or _challenge_again_visible(c)),
        ("the Pre-Battle Preparation screen", "Cultivation, Story", _prebattle_visible),
        ("the Call of the Wind main screen" , "Call of the Wind", _wind_main_visible),
        ("a trial floor list (Cultivation Trip, Hellish, Wind...)", "Cultivation", _cult_main_visible),
        ("the Tsukuyomi World main screen", "Tsukuyomi World", _tw_main_visible),
        ("the Tsukuyomi World screen with everything cleared (nothing left to do)", "", _tw_cleared_visible),
        ("the Select Bonus screen", "Tsukuyomi World", _tw_select_visible),
        ("the Lost Tower screen", "Lost Tower", _losttower_visible),
        ("the Congratulations reward screen", "Lost Tower", _congrats_visible),
        ("the Ranked Battle screen", "Ranked Battle", _ranked_match_visible),
        ("the village (home screen)", "", _village_visible),
        ("Leaf Village Defense", "", lambda c: _wb_lobby_state(c) is not None),
        ("the Squad Assembly screen with 3 cards (The Infinite Trial is open)", "Squad Assembly",
         lambda c: _squad_layout(c) == 3 and _infinite_open(c)),
        ("the Squad Assembly screen with 3 cards (The Infinite Trial is locked)", "Squad Assembly", lambda c: _squad_layout(c) == 3),
        ("the Squad Assembly screen with 2 cards (no The Infinite Trial)", "Squad Assembly", lambda c: _squad_layout(c) == 2),
        ("a screen with the round Challenge button (first screen of Blood Clash / The Infinite Trial / Weekly Assault)",
         "Squad Assembly", lambda c: _challenge_button_visible(c) or _round_button_visible(c)),
    ]
    for label, modes, detector in known:
        if any(detector(c) for c in cands):
            log(f"The bot sees: {label}" + (f"  ->  you can start: {modes}" if modes else "  ->  no mode starts from this screen"))
            return
    log("The bot does not recognise this screen. Open the start screen of the mode you want "
        "(it is written under the mode) and try again.")


def main():
    global ADB
    ADB = find_adb()
    configs = load_configs()
    if TOWER_TRIAL not in TRIAL_CARDS:
        sys.exit(f"TOWER_TRIAL '{TOWER_TRIAL}' is not valid. Use one of: {list(TRIAL_CARDS)}")
    order = list(configs.keys())          # same order as the config list inside the Auto Clicker app
    mode = sys.argv[1] if len(sys.argv) > 1 else "cultivation"
    no_taps = mode in ("check", "see", "speed", "touches", "touches-off")      # these tools do not tap and print the raw answers
    vwatch = VictoryWatch()                      # Blood Clash, Weekly Assault and Lost Tower: a Victory title must stand still for two looks
    if ":" in DEVICE:                         # a network-style address needs 'adb connect'
        try:
            r = _run_adb(["connect", DEVICE], capture_output=True, text=True, errors="replace", timeout=ADB_TIMEOUT)
        except subprocess.TimeoutExpired:
            sys.exit(f"adb did not answer within {ADB_TIMEOUT} s. Close MuMu and the adb process, start MuMu again and press START again.")
        if r is None:
            sys.exit(f"adb.exe could not be started ({_adb_error}). {ADB_BLOCKED_HELP}")
        if "connected" in r.stdout.lower() and not no_taps:
            log(f"Connected to MuMu Player ({DEVICE})")
        else:
            log((r.stdout + r.stderr).strip() or "adb connect sent")
        if "connected" not in r.stdout.lower():
            sys.exit("Could not connect to MuMu. Make sure MuMu is open, then check the port "
                     "(try 127.0.0.1:7555, or look in MuMu's multi-instance manager) and set DEVICE.")
    else:
        log(f"Using device {DEVICE}")
    size_out = adb("shell", "wm", "size").stdout
    sizes = re.findall(r"(?:Physical|Override) size:\s*(\d+)x(\d+)", size_out)
    if no_taps or not sizes:
        log("Screen size: " + size_out.strip() + "  (taps assume 1920x1080)")
    elif sorted(int(v) for v in sizes[-1]) != [1080, 1920]:                           # 1080x1920 is the same screen turned sideways
        sys.exit(f"MuMu Player resolution is {sizes[-1][0]}x{sizes[-1][1]}. Set it to 1920x1080 (Settings > Display > Resolution > "
                 "Custom 1920 x 1080), restart MuMu Player and press START again.")
    else:
        log("Screen 1920x1080 OK")
    places = list(TRIAL_CARDS) + list(SQUAD_CARDS) + list(REALM_PLACES)
    if (BOSS_TIMES or (len(sys.argv) > 1 and sys.argv[1] == "test")) and WB_RETURN not in places:
        sys.exit(f"World Boss: cannot return to '{WB_RETURN}'. Use one of: {places}")
    if BOSS_TIMES and mode in ("cultivation", "tworld", "lost", "callwind", "explore", "blood", "infinite", "weekly", "ranked", "story"):
        shown = [(h * 60 + m + BOSS_LEAD_MIN) % 1440 for h, m in BOSS_TIMES]          # BOSS_TIMES holds the early start: show the boss time
        log("World Boss ON: " + ", ".join(f"{t // 60:02d}:{t % 60:02d}" for t in shown)
            + f" (PC clock; the bot leaves {BOSS_LEAD_MIN} min early), then back to {place_name(WB_RETURN)}")
    if HERO_TAPS and mode in ("cultivation", "story", "tworld", "lost", "callwind", "blood", "infinite", "weekly"):
        log("WARNING: Spam Ninja Ultimate is ON - the bot taps the hero cards. Watch it: a late tap can open a menu and block it.")

    if len(sys.argv) > 1 and sys.argv[1] == "ocr":
        img = screenshot() if Image else None
        if img is None:
            sys.exit("Could not take a screenshot (is pillow installed?)")
        t0 = time.time()
        lines = ocr_lines(img)
        log(f"OCR read {len(lines)} lines in {time.time() - t0:.1f} s:")
        for l in sorted(lines, key=lambda l: (l["y"], l["x"])):
            print(f"   x{l['x']:5d} y{l['y']:5d}  {l['text']}")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "bonus":
        img = screenshot() if Image else None
        if img is None:
            sys.exit("Could not take a screenshot (is pillow installed?)")
        opts = bonus_read(img)
        for i, o in enumerate(opts):
            log(f"  card {i + 1}: {o}")
        idx, why = bonus_decide(opts)
        log(f"I WOULD: select card {idx + 1}  ({why})   [nothing was pressed]")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "tworld":
        if Image is None:
            sys.exit("Tsukuyomi World mode needs pillow to see which screen it is on:  pip install pillow")
        log("Tsukuyomi World started (Challenge -> fight, Skip when offered -> bonus). It stops when everything is cleared. Ctrl+C to stop.")
        from PIL import ImageChops, ImageStat
        prev, last_state, hint, tapper = None, None, None, None
        last_skip, unknown_since, rounds, blank_reads, cleared_looks = 0, None, 0, 0, 0
        last_beat = time.time()
        wb_schedule = WorldBossSchedule()
        pre_seen, last_fight_at = 0, 0.0
        while True:
            if wb_check(wb_schedule, configs, order, lambda: tapper.stop() if tapper is not None else None):
                prev = last_state = hint = tapper = unknown_since = None       # the World Boss trip changed the screen
                pre_seen = 0
                continue
            img = screenshot()
            if img is None:
                time.sleep(1)
                continue
            cands = _cands(img)
            thumb = cands[0].convert("L").resize((96, 54))
            moving = prev is not None and ImageStat.Stat(ImageChops.difference(thumb, prev)).mean[0] >= WEEKLY_MOTION
            prev = thumb
            fighting = moving and any(_battle_ui_visible(c) for c in cands)
            if not fighting and tapper is not None:
                tapper.stop()
                tapper = None
            if fighting:
                last_fight_at = time.time()
            pre_hit = (not fighting) and any(_prebattle_visible(c) for c in cands)
            pre_seen = pre_seen + 1 if pre_hit else 0
            state = "wait"
            if any(_statistics_visible(c) for c in cands):
                state = "dialog"
                if last_state != "dialog":
                    log("Statistics window is open (a tap hit the statistics icon) -> closing it with its X")
                tap(STATISTICS_X, 2)
            elif any(_reminder_visible(c) for c in cands):
                state = "reminder"
                if last_state != "reminder":
                    log("A Friendly Reminder is open - touching nothing (press Confirm or Cancel yourself)")
                time.sleep(1)
            elif any(_tw_select_visible(c) for c in cands):
                state = "bonus"
                src = next(c for c in cands if _tw_select_visible(c))
                opts = bonus_read(src)
                if not any(o.strip() for o in opts):
                    blank_reads += 1
                    log("Select Bonus: could not read the cards (OCR returned nothing)")
                    if blank_reads == 3:
                        try:
                            img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
                        except Exception:
                            pass
                    time.sleep(2)
                else:
                    blank_reads = 0
                    idx, why = bonus_decide(opts)
                    log(f"Select Bonus: card {idx + 1} - {why}  [{opts[idx][:60]}]")
                    tap((TW_SELECT_X[idx], TW_SELECT_Y), 2.5)
            elif fighting:
                state = "fight"
                if any(_skip_visible(c) for c in cands):
                    if tapper is not None:
                        tapper.stop()
                        tapper = None
                    if time.time() - last_skip > LT_SKIP_EVERY:
                        log("Skip is still there -> pressing it again" if time.time() - last_skip < 6 else "Skip is available -> pressing Skip")
                        tap(LT_SKIP, 0.8)
                        last_skip = time.time()
                elif HERO_TAPS and tapper is None:
                    log("No Skip button -> tapping the 5 heroes")
                    tapper = HeroTapper(BLOOD_HEROES, BLOOD_HERO_SPEED)
                    tapper.start()
                time.sleep(0.1)
            elif any(_victory_visible(c) for c in cands):
                state = "victory"
                if last_state != "victory":
                    log_result("Victory", "tap anywhere blank to exit")
                tap(TW_BLANK, 2)
            elif any(_challenge_again_visible(c) for c in cands):
                state = "lose"
                if last_state != "lose":
                    log_result("Stage Failed", "Challenge Again")
                tap(BLOOD_AGAIN, RESULT_SETTLE)
            elif pre_hit and pre_seen < (3 if time.time() - last_fight_at < 3 else 2):
                state = "wait"                                  # one bright frame can look like Pre-Battle: look again first
                time.sleep(0.05)
            elif pre_hit:
                state = "prebattle"
                if last_state != "prebattle":
                    log("Pre-Battle -> Challenge")
                _press(LT_PREBATTLE_CHALLENGE[0] + random.randint(-8, 8), LT_PREBATTLE_CHALLENGE[1] + random.randint(-8, 8), random.randint(50, 90))
                hint = "prebattle"
                time.sleep(CHALLENGE_SETTLE)
            elif any(_tw_main_visible(c) for c in cands):
                state = "main"
                if last_state != "main":
                    rounds += 1
                    log(f"Tsukuyomi World screen (round {rounds}) -> Challenge")
                _press(TW_CHALLENGE[0] + random.randint(-8, 8), TW_CHALLENGE[1] + random.randint(-8, 8), random.randint(50, 90))
                hint = "main"
                time.sleep(CHALLENGE_SETTLE)
            elif any(_tw_cleared_visible(c) for c in cands):
                state = "cleared"                               # everything is done: the banner says "Cleared" and there is nothing to press
                cleared_looks = cleared_looks + 1 if last_state == "cleared" else 1
                src = next(c for c in cands if _tw_cleared_visible(c))
                if any("cleared" in l["text"].lower() for l in ocr_lines(src) if l["y"] < 200):
                    log(f"Tsukuyomi World is cleared - nothing left to do. Stopping after {rounds} rounds.")
                    break
                if cleared_looks >= 8:                          # the banner could not be read, but nothing else has happened for a while
                    log(f"Tsukuyomi World shows the light banner and has nothing to press - assuming it is cleared. Stopping after {rounds} rounds.")
                    break
                time.sleep(2)
            else:
                time.sleep(1)
            if state == "wait":
                unknown_since = unknown_since or time.time()
                if time.time() - unknown_since > 30:
                    log("Unknown screen for 30 s (touching nothing) - saved bot_unknown.png")
                    try:
                        img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
                    except Exception:
                        pass
                    unknown_since = None
            else:
                unknown_since = None
            last_state = state
            if time.time() - last_beat > 1800:
                log(f"Tsukuyomi World still running ({rounds} rounds)")
                last_beat = time.time()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "lost":
        if Image is None:
            sys.exit("Lost Tower mode needs pillow to see which screen it is on:  pip install pillow")
        log("Lost Tower started (Challenge -> fight, Skip when offered -> next round). Ctrl+C to stop.")
        from PIL import ImageChops, ImageStat
        prev, last_state, hint, tapper = None, None, None, None
        box_ticked, last_skip, unknown_since, rounds = False, 0, None, 0
        last_beat = time.time()
        wb_schedule = WorldBossSchedule()
        pre_seen, last_fight_at = 0, 0.0
        while True:
            if wb_check(wb_schedule, configs, order, lambda: tapper.stop() if tapper is not None else None):
                prev = last_state = hint = tapper = unknown_since = None       # the World Boss trip changed the screen
                box_ticked = False
                pre_seen = 0
                continue
            img = screenshot()
            if img is None:
                time.sleep(1)
                continue
            cands = _cands(img)
            thumb = cands[0].convert("L").resize((96, 54))
            moving = prev is not None and ImageStat.Stat(ImageChops.difference(thumb, prev)).mean[0] >= WEEKLY_MOTION
            prev = thumb
            fighting = moving and any(_battle_ui_visible(c) for c in cands)
            if not fighting and tapper is not None:
                tapper.stop()                                   # hero taps stop the moment the fight does
                tapper = None
            if fighting:
                last_fight_at = time.time()
            pre_hit = (not fighting) and any(_prebattle_visible(c) for c in cands)
            pre_seen = pre_seen + 1 if pre_hit else 0
            state = "wait"
            if any(_statistics_visible(c) for c in cands):
                state = "dialog"
                if last_state != "dialog":
                    log("Statistics window is open (a tap hit the statistics icon) -> closing it with its X")
                tap(STATISTICS_X, 2)
            elif any(_reminder_visible(c) for c in cands):     # a "Friendly Reminder" dialog
                state = "reminder"
                if hint == "tower":                             # the first-time Lost Tower reminder
                    if not box_ticked:
                        log("Lost Tower reminder -> ticking 'Don't show this again today', then Confirm")
                        tap(LT_REMINDER_CHECKBOX, 0.8)
                        box_ticked = True
                    tap(LT_REMINDER_CONFIRM, 2)
                else:
                    if last_state != "reminder":
                        log("A Friendly Reminder is open and I don't know where it came from - touching nothing")
                    time.sleep(1)
            elif any(_congrats_visible(c) for c in cands):      # the reward screen after pressing Claim
                state = "congrats"
                if last_state != "congrats":
                    log("Reward claimed (Congratulations screen) -> tapping past it")
                tap(LT_CLAIM_DISMISS, 2)
            elif fighting:
                state = "fight"
                box_ticked = False
                if any(_skip_visible(c) for c in cands):
                    if tapper is not None:
                        tapper.stop()
                        tapper = None
                    if time.time() - last_skip > LT_SKIP_EVERY:
                        log("Skip is still there -> pressing it again" if time.time() - last_skip < 6 else "Skip is available -> pressing Skip")
                        tap(LT_SKIP, 0.8)
                        last_skip = time.time()
                    hint = "skip"
                elif HERO_TAPS and tapper is None:
                    log("No Skip button -> tapping the 5 heroes")
                    tapper = HeroTapper(BLOOD_HEROES, BLOOD_HERO_SPEED)
                    tapper.start()
                time.sleep(0.1)
            elif pre_hit and pre_seen < (3 if time.time() - last_fight_at < 3 else 2):
                state = "wait"                                  # one bright frame can look like Pre-Battle: look again first
                time.sleep(0.05)
            elif pre_hit:
                state = "prebattle"
                box_ticked = False
                if last_state != "prebattle":
                    log("Pre-Battle -> Challenge")
                _press(LT_PREBATTLE_CHALLENGE[0] + random.randint(-8, 8), LT_PREBATTLE_CHALLENGE[1] + random.randint(-8, 8), random.randint(50, 90))
                hint = "prebattle"
                time.sleep(CHALLENGE_SETTLE)
            elif any(_losttower_visible(c) for c in cands):
                state = "lost"
                if last_state != "lost":
                    rounds += 1
                    log(f"Lost Tower screen (round {rounds}) -> Challenge")
                _press(LT_CHALLENGE[0] + random.randint(-8, 8), LT_CHALLENGE[1] + random.randint(-8, 8), random.randint(50, 90))
                hint = "tower"
                time.sleep(CHALLENGE_SETTLE)
            elif vwatch.confirmed(cands, time.time()):
                state = "victory"
                if last_state != "victory":
                    log_result("Victory", "arrow")
                tap(BLOOD_NEXT, RESULT_SETTLE)
            elif any(_challenge_again_visible(c) for c in cands):
                state = "lose"
                if last_state != "lose":
                    log_result("Stage Failed", "Challenge Again")
                tap(BLOOD_AGAIN, RESULT_SETTLE)
            else:
                time.sleep(0.5)                                 # a screen it does not know: touch nothing
            if state == "wait":
                unknown_since = unknown_since or time.time()
                if time.time() - unknown_since > 30:
                    log("Unknown screen for 30 s (touching nothing) - saved bot_unknown.png")
                    try:
                        img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
                    except Exception:
                        pass
                    unknown_since = None
            else:
                unknown_since = None
            last_state = state
            if time.time() - last_beat > 1800:
                log(f"Lost Tower still running ({rounds} rounds)")
                last_beat = time.time()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "explore":
        if Image is None:
            sys.exit("Exploration needs pillow to see which screen it is on:  pip install pillow")
        run_exploration(configs, order)
        return
    if len(sys.argv) > 1 and sys.argv[1] == "callwind":
        if Image is None:
            sys.exit("Call of the Wind mode needs pillow to see which screen it is on:  pip install pillow")
        run_wind(configs, order, vwatch)
        return
    if len(sys.argv) > 1 and sys.argv[1] in ("blood", "infinite", "weekly"):
        if Image is None:
            sys.exit("Squad Assembly modes need pillow to see which screen they are on:  pip install pillow")
        run_squad(sys.argv[1], configs, order, vwatch)
        return
    if len(sys.argv) > 1 and sys.argv[1] == "ranked":
        if Image is None:
            sys.exit("Ranked mode needs pillow to see which screen it is on:  pip install pillow")
        log("Ranked Battle started (Match -> Skip -> tap out, repeat). It stops at 0 Daily Attempts. Ctrl+C to stop.")
        ranked = RankedLoop()
        wb_schedule = WorldBossSchedule()
        try:
            while True:
                if wb_check(wb_schedule, configs, order):
                    ranked.prev = ranked.last_state = None                   # the World Boss trip changed the screen
                    ranked.in_match = False
                    continue
                if not ranked.step():
                    break
        finally:
            log(ranked.summary())
        return
    if len(sys.argv) > 1 and sys.argv[1] == "story":
        if Image is None:
            sys.exit("Story mode needs pillow to see which screen it is on:  pip install pillow")
        log("Story started (Challenge -> fight; the game starts the next stage by itself). Ctrl+C to stop.")
        story = StoryLoop()
        wb_schedule = WorldBossSchedule()
        try:
            while True:
                if wb_check(wb_schedule, configs, order, story.reset):
                    story.reset()                                             # the World Boss trip changed the screen
                    continue
                story.step()
        finally:
            story.stop_taps()
            log(f"STORY finished: {story.victories} victories, {story.fails} fails")
        return
    if len(sys.argv) > 2 and sys.argv[1] == "click":
        name = sys.argv[2]
        if name not in configs:
            sys.exit(f"No config called '{name}'. Available: {list(configs)}")
        secs = int(sys.argv[3]) if len(sys.argv) > 3 else None
        log(f"Clicking '{name}'" + (f" for {secs} s" if secs else " until Ctrl+C"))
        end = time.time() + secs if secs else None
        cycles = 0
        while end is None or time.time() < end:
            run_cycle(configs[name])
            cycles += 1
            if cycles in (1, 10) or cycles % 100 == 0:
                log(f"{cycles} cycles done")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "popup-test":
        log("POP-UP TEST: make the special-offer pop-up appear now. Waiting up to 90 s for it...")
        end = time.time() + 90
        while time.time() < end:
            seen = offer_visible()
            if seen is None:
                sys.exit("Could not take a screenshot (is pillow installed?)")
            if seen:
                log("Pop-up SEEN -> pressing its X")
                tap(OFFER_X, 2.5)
                still = offer_visible()
                log("RESULT: pop-up closed OK" if still is False else "RESULT: pop-up is STILL showing - the X tap missed")
                return
            time.sleep(1.5)
        log("RESULT: never saw the pop-up in 90 s (if it was showing, send me a screenshot)")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "popup":
        img = screenshot() if Image else None
        if img is None:
            sys.exit("Could not take a screenshot (is pillow installed?)")
        cands = _cands(img)
        log("Special offer pop-up visible: " + str(any(_offer_x_visible(c) for c in cands)) + "  (nothing was clicked)")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "diag":
        log("Devices: " + adb("devices", "-l").stdout.replace("\n", " | "))
        log("Make sure 'python bot.py touches' is ON, then watch MuMu: a crosshair should appear at each spot for ~1.5 s")
        for label, (x, y) in [("top-left", (300, 300)), ("bottom-left", (300, 900)), ("centre", (960, 540)),
                              ("top-right", (1700, 300)), ("bottom-right", (1700, 900))]:
            log(f"Long press at {x},{y} ({label})")
            r = adb("shell", "input", "swipe", str(x), str(y), str(x), str(y), "1500")
            if (r.stdout + r.stderr).strip():
                log("adb said: " + (r.stdout + r.stderr).strip())
            time.sleep(2.5)
        log("Done - tell me which spots showed a crosshair (or send a screenshot of one).")
        return
    if len(sys.argv) > 1 and sys.argv[1] in ("touches", "touches-off"):
        v = "1" if sys.argv[1] == "touches" else "0"      # 1 = show a dot and coordinates in MuMu wherever a tap lands, 0 = hide them
        adb("shell", "settings", "put", "system", "show_touches", v)
        adb("shell", "settings", "put", "system", "pointer_location", v)
        log("Touch dots " + ("ON" if v == "1" else "OFF"))
        return
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        for cmd in (["wm", "size"], ["settings", "get", "system", "user_rotation"],
                    ["settings", "get", "system", "accelerometer_rotation"],
                    ["dumpsys window displays | grep -i -E 'mRotation|cur=|init='"]):      # passed as ONE argument: adb joins its arguments, which broke 'sh -c "..."'
            r = adb("shell", *cmd)
            log(" ".join(cmd) + " -> " + (r.stdout + r.stderr).strip().replace("\n", " | "))
        return
    if len(sys.argv) > 1 and sys.argv[1] == "see":
        see_screen()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "speed":
        speed_test()
        return
    if len(sys.argv) > 3 and sys.argv[1] == "tap":
        x, y = int(sys.argv[2]), int(sys.argv[3])
        log(f"Single tap at {x},{y}")
        tap((x, y), 0)
        return
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        secs = int(sys.argv[2]) if len(sys.argv) > 2 else 20
        log(f"TEST MODE: the World Boss trip runs once, now, from whatever screen the game is on (limit {secs} s), then back to {place_name(WB_RETURN)}")
        world_boss_routine(configs, secs, order)
        return

    cult = None
    if not USE_AUTOCLICKER_APP:
        if Image is None:
            sys.exit("Cultivation needs pillow to see which screen it is on:  pip install pillow")
        cult = CultivationLoop()
        log("Cultivation started (Challenge -> fight -> Victory arrow, repeat). Ctrl+C to stop.")
    wb_schedule = WorldBossSchedule()
    last_beat = 0
    last_offer_check = time.time()
    while True:
        now = datetime.datetime.now()
        if cult is None and time.time() - last_beat > 1800:
            log(f"Waiting... PC time is {now:%H:%M}")      # the Cultivation loop has its own 'still running' line
            last_beat = time.time()
        if wb_check(wb_schedule, configs, order, cult.reset if cult is not None else None):
            if cult is not None:
                cult.reset()                                    # the World Boss trip changed the screen
            continue
        if cult is None and CHECK_OFFER_EVERY and time.time() - last_offer_check > CHECK_OFFER_EVERY:
            last_offer_check = time.time()
            close_offer_popup()
        if USE_AUTOCLICKER_APP:
            time.sleep(5)                 # the Auto Clicker app keeps clicking the tower: just wait for the next slot
        else:
            cult.step()                   # one look at the screen, one action


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("Stopped.")
