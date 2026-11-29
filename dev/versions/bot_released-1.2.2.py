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
  BOT_BOSS_TIMES=14:00,22:00  World Boss start times on this PC's clock (empty = no World Boss)
  BOT_WB_RETURN=cultivation   where to go after the World Boss: cultivation, hellish, wind, fire, water, lightning, blood or weekly

naruto_config.txt (an Auto Clicker export) must sit next to this file: the "infinity" taps are used by Weekly Assault.
Set USE_AUTOCLICKER_APP = True to let the Auto Clicker app do the tower clicking instead.

Usage  (python bot.py <mode>)
  (no mode)      Cultivation (start on its floor list)
  ranked         Ranked Battle: Match -> Skip -> tap out. Counts victories and fails and stops when Daily Attempts
                 reaches 0 (the number above Match is read with OCR; at most 30 matches if it cannot be read)
  blood          Blood Clash (start on its first screen): Challenge -> Confirm -> fight -> Victory arrow /
                 Stage Failed: Challenge Again -> repeat
  weekly         Weekly Assault (start on its first screen): Challenge -> Confirm -> fight -> Victory: next arrow /
                 Stage Failed: click out -> repeat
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
WEEKLY_TAP = (1766, 962)            # Weekly Assault: the round Challenge button (first screen) / Confirm button (Set Lineup), bottom right
WEEKLY_HERO_SPEED = 1.0             # hero-tap speed in Weekly fights: 1.0 = recorded speed, 0.5 = twice as fast, 0.3 = very fast
WEEKLY_HERO_CYCLES = 3              # hero-tap passes done between two screen checks (higher = fewer slow screenshots)
WEEKLY_HERO_CONFIG = "infinity"     # recorded hero taps replayed during Weekly fights (the same taps as the tower)
WEEKLY_NEXT = (1454, 586)           # the "next" arrow on the Weekly Victory screen (a tap on an empty spot also works)
WEEKLY_CLICK_OUT = (250, 650)       # empty spot used to leave the Weekly Stage Failed screen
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
BLOOD_BUTTON = (1760, 940)          # Blood Clash: round Challenge button (first screen) / Confirm button (Set Lineup)
BLOOD_HEROES = [(1327, 962), (1435, 973), (1566, 943), (1682, 939), (1849, 929)]   # the 5 hero cards, in order (measured on the fight screen)
BLOOD_AGAIN = (939, 873)            # "Challenge Again" on the Stage Failed screen (shared by most modes)
BLOOD_NEXT = (1538, 591)            # the arrow on the Victory screen (shared by most modes)
# Hero taps during fights (every mode except Ranked Battle). OFF by default: the in-game Auto fights instead.
# ON = the bot taps the hero cards itself. A late tap can open a menu or block the bot,
# so with this ON the bot must be SUPERVISED. The GUI sets it per run through the BOT_HERO_TAPS environment variable ("1" = ON).
HERO_TAPS = os.environ.get("BOT_HERO_TAPS", "0") == "1"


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
WB_LOBBY_CHALLENGE = (1573, 972)    # Leaf Village Defense: the gold Challenge button (grey when the boss is not there)
WB_CONTINUE = (961, 905)            # "Continue" on the World Boss Victory screen while the boss is still alive
WB_POPUP_CANCEL = (830, 722)        # Cancel on a "Friendly Reminder" dialog (e.g. the auction pop-up; Go is never pressed)
WB_BLANK = (300, 760)               # empty spot used to leave a result screen ("Tap anywhere blank to exit")
HOME_CULTIVATION_TRIP = (1385, 738) # village -> Cultivation Trip
HOME_SQUAD_ASSEMBLY = (1075, 620)   # village -> Squad Assembly (the screen with the Blood Clash and Weekly Assault cards)
SQUAD_CARDS = {"blood": (645, 540), "weekly": (1290, 540)}   # Squad Assembly: Blood Clash (left card), Weekly Assault (right card)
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
        r = _run_adb(["-s", DEVICE, *args], capture_output=True, text=True, timeout=ADB_TIMEOUT)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, "", f"adb timed out after {ADB_TIMEOUT} s")
    if r is None:
        return subprocess.CompletedProcess(args, 1, "", f"adb.exe could not be started ({_adb_error})")
    return r


def tap(point, wait=1.5):
    x, y = point
    xx, yy = x + random.randint(-3, 3), y + random.randint(-3, 3)
    adb("shell", "input", "swipe", str(xx), str(yy), str(xx), str(yy), str(random.randint(60, 100)))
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
    """Send one tap with a single adb call (the same method as the navigation taps).
    Each distinct adb error is reported only once."""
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
    tap(REALM_NEXT_PAGE, 2.5)      # second page with Leaf Village Defense
    tap(REALM_LEAF_DEFENSE, 3)     # opens Leaf Village Defense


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
        r = _run_adb(["connect", DEVICE], capture_output=True, text=True, timeout=ADB_TIMEOUT)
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


def screenshot():
    """The screen as a PIL image, or None. When it cannot be read for a while the log says so, and after SCREEN_LOST_EXIT seconds
    the bot stops, so a closed emulator is not mistaken for a bot that is working. The time is counted from the first failed look,
    so a long pause between two looks (the PC slept) does not stop the bot by itself."""
    global _screen_lost_since, _screen_warned, _reconnect_noted
    img = _screenshot_once()
    now = time.time()
    if img is not None:
        _screen_lost_since, _screen_warned = None, 0.0
        return img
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
    """The pause menu: a dark screen with three white icons (Exit / Start Over / Continue) in a row."""
    from PIL import ImageStat
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    if ImageStat.Stat(img.convert("L")).mean[0] > 50:
        return False
    for cx in (672, 960, 1245):
        box = (int((cx - 45) * sx), int((513 - 45) * sy), int((cx + 45) * sx), int((513 + 45) * sy))
        white = sum(1 for r, g, b in _pixels(img.crop(box)) if min(r, g, b) > 200)
        if white < 700 * sx * sy:
            return False
    return True


def pause_menu_open():
    """True/False, or None if it can't be checked (pillow missing)."""
    if Image is None:
        return None
    img = screenshot()
    if img is None:
        return None
    cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
    return any(_is_pause_menu(c) for c in cands)


def _offer_x_visible(img):
    """True only if the pop-up's bright yellow X is on screen: an X-shaped blob of warm pixels
    in all four quadrants around the button, with nothing else bright around it."""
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


def _weekly_state(cands, prev):
    """Which Weekly Assault screen is this?  Returns (state, thumbnail) with state one of:
    popup | fight | victory | lose | tap (first screen / Set Lineup: press the round button) | wait (not sure: touch nothing)"""
    from PIL import ImageChops, ImageStat
    thumb = cands[0].convert("L").resize((96, 54))
    moving = prev is not None and ImageStat.Stat(ImageChops.difference(thumb, prev)).mean[0] >= WEEKLY_MOTION
    if any(_offer_x_visible(c) for c in cands):
        return "popup", thumb
    if any(_application_list_visible(c) or _statistics_visible(c) for c in cands):
        return "dialog", thumb                                 # a stray tap opened Application List / Statistics -> close it
    if any(_battle_ui_visible(c) for c in cands):
        return ("fight" if moving else "wait"), thumb          # a fight is running -> let the heroes fight (or tap them)
    if any(_victory_visible(c) for c in cands):
        return "victory", thumb                                # round cleared -> next arrow
    if any(_challenge_again_visible(c) for c in cands):
        return "lose", thumb                                   # Stage Failed -> click out
    if any(_sig_diff(c, (0, 0, 1920, 1080), (32, 18), _LINEUP_SCREEN_REF) <= 28 for c in cands):
        return "tap", thumb                                    # Set Lineup -> Confirm
    if any(_challenge_button_visible(c) or _sig_diff(c, (0, 250, 520, 1000), (20, 30), _WEEKLY_SCREEN_REF) <= 22 for c in cands):
        return "tap", thumb                                    # Weekly Assault screen -> Challenge
    return "wait", thumb                                       # VS screen, fight intro, anything else: touch nothing


def _pixels(img):
    """All pixels of an image as a flat sequence. The old getdata() call is deprecated since Pillow 12 (removed in 14); its
    replacement is get_flattened_data()."""
    return img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata()


def _count(img, box, cond):
    """Count pixels of img inside box (1920x1080 coordinates) where cond(r, g, b) is true."""
    w, h = img.size
    sx, sy = w / 1920, h / 1080
    px = img.load()
    n = 0
    for y in range(int(box[1] * sy), int(box[3] * sy)):
        for x in range(int(box[0] * sx), int(box[2] * sx)):
            if cond(*px[x, y]):
                n += 1
    return n / (sx * sy)


def _challenge_button_visible(img):
    """The round blue 'Challenge' button at the bottom right of the Weekly Assault screen. Its look never changes,
    unlike the left panel (which shows different text, e.g. 'All event trial stages have been cleared!')."""
    return _count(img, (1700, 900, 1840, 1020),
                  lambda r, g, b: 60 <= r <= 135 and 80 <= g <= 145 and 130 <= b <= 205 and b > r + 40 and b > g + 25) >= 3000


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

    def __init__(self, points, speed=1.0):
        super().__init__(daemon=True)
        self.points, self.speed, self._halt = points, speed, threading.Event()

    def run(self):
        i = 0
        while not self._halt.is_set():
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
            and _count(img, (60, 150, 640, 1000), lambda r, g, b: 215 <= r <= 250 and 195 <= g <= 240 and 165 <= b <= 215 and r > g > b) >= 60000)


def _blood_state(cands, prev):
    """Which Blood Clash screen is this?  Returns (state, thumbnail), state one of:
    dialog | fight | victory | lose | button (Challenge / Confirm) | wait (not sure: touch nothing)"""
    from PIL import ImageChops, ImageStat
    thumb = cands[0].convert("L").resize((96, 54))
    moving = prev is not None and ImageStat.Stat(ImageChops.difference(thumb, prev)).mean[0] >= WEEKLY_MOTION
    if any(_application_list_visible(c) or _statistics_visible(c) for c in cands):
        return "dialog", thumb                          # opened by a stray tap -> close with its X
    if any(_battle_ui_visible(c) for c in cands):
        return ("fight" if moving else "wait"), thumb
    if any(_victory_visible(c) for c in cands):
        return "victory", thumb
    if any(_challenge_again_visible(c) for c in cands):
        return "lose", thumb
    if any(_round_button_visible(c) for c in cands):
        return "button", thumb
    return "wait", thumb


_OCR_PS1 = r"""
param([string]$Path)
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
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
foreach ($line in $result.Lines) {
    $minX = [double]::MaxValue; $minY = [double]::MaxValue; $maxX = 0; $maxY = 0
    foreach ($w in $line.Words) {
        $r = $w.BoundingRect
        if ($r.X -lt $minX) { $minX = $r.X }
        if ($r.Y -lt $minY) { $minY = $r.Y }
        if (($r.X + $r.Width) -gt $maxX) { $maxX = $r.X + $r.Width }
        if (($r.Y + $r.Height) -gt $maxY) { $maxY = $r.Y + $r.Height }
    }
    Write-Output ("{0}`t{1}`t{2}`t{3}`t{4}" -f [int]$minX, [int]$minY, [int]($maxX - $minX), [int]($maxY - $minY), $line.Text)
}
"""


def ocr_lines(img):
    """Read the text on a screenshot. Returns [{'text', 'x', 'y', 'w', 'h'}] in 1920x1080 coordinates.
    Uses rapidocr if it is installed (pip install rapidocr-onnxruntime), otherwise the OCR built into Windows."""
    img = img.convert("RGB").resize((1920, 1080))
    try:
        from rapidocr_onnxruntime import RapidOCR
        if not hasattr(ocr_lines, "engine"):
            ocr_lines.engine = RapidOCR()
        import numpy as np
        res, _ = ocr_lines.engine(np.asarray(img)[:, :, ::-1])
        out = []
        for box, text, _conf in (res or []):
            xs, ys = [p[0] for p in box], [p[1] for p in box]
            out.append({"text": text, "x": int(min(xs)), "y": int(min(ys)), "w": int(max(xs) - min(xs)), "h": int(max(ys) - min(ys))})
        return out
    except ImportError:
        pass
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp")     # next to bot.py: the system temp folder can be a path that does not exist
    os.makedirs(folder, exist_ok=True)
    ps1, png = os.path.join(folder, "bot_ocr.ps1"), os.path.join(folder, "bot_ocr.png")
    with open(ps1, "w", encoding="utf-8") as f:
        f.write(_OCR_PS1)
    img.save(png)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1, png],
                       capture_output=True, text=True, timeout=60)
    out = []
    for line in r.stdout.splitlines():
        parts = line.split("\t", 4)
        if len(parts) == 5:
            try:
                out.append({"x": int(parts[0]), "y": int(parts[1]), "w": int(parts[2]), "h": int(parts[3]), "text": parts[4]})
            except ValueError:
                pass
    if not out and r.stderr.strip():
        log("Windows OCR said: " + r.stderr.strip()[:300])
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
    cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
    return any(_offer_x_visible(c) for c in cands)


def close_offer_popup():
    """Close the special-offer pop-up with its X - but only if it is really showing. Returns True if closed."""
    if Image is None:
        return False
    img = screenshot()
    if img is None:
        return False
    cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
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


def _cands(img):
    return [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]


def go_to_village(max_back=4):
    """Back out of whatever is on screen until the village is recognised: fight -> Pause -> Exit, result screen -> tap out,
    pop-ups closed, everything else -> the Back arrow (at most max_back times). True if the village was reached."""
    backs = results = 0
    for _ in range(20):
        img = screenshot()
        if img is None:
            time.sleep(1)
            continue
        cands = _cands(img)
        if any(_village_visible(c) for c in cands):
            return True
        if any(_offer_x_visible(c) for c in cands):
            log("Special offer pop-up found - closing it")
            tap(OFFER_X, 2)
        elif any(_statistics_visible(c) for c in cands):
            log("Statistics window -> closing it with its X")
            tap(STATISTICS_X, 2)
        elif any(_statistics_visible(c) for c in cands):
            log("Statistics window -> closing it with its X")
            tap(STATISTICS_X, 2)
        elif any(_application_list_visible(c) for c in cands):
            tap(APPLICATION_X, 2)
        elif any(_reminder_visible(c) or _auction_popup_visible(c) for c in cands):
            log("Friendly Reminder -> Cancel")
            tap(WB_POPUP_CANCEL, 2)
        elif any(_is_pause_menu(c) for c in cands):
            log("Pause menu -> Exit")
            tap(EXIT, 3)
        elif any(_battle_ui_visible(c) for c in cands):
            log("Fight -> Pause")
            tap(PAUSE, 1.5)
        elif results < 3 and any(_victory_visible(c) or _challenge_again_visible(c) for c in cands):
            results += 1
            tap(WB_BLANK, 2.5)                                  # "Tap anywhere blank to exit"
        elif backs < max_back:
            backs += 1
            log(f"Back arrow ({backs}/{max_back})")
            tap(BACK, 2.5)
        else:
            break
    return False


def _floor_list_up():
    img = screenshot()
    return img is not None and any(_cult_main_visible(c) for c in _cands(img))


def return_to_destination(dest):
    """Village -> where the mode runs: the floor list of a trial (Cultivation Trip, Hellish, Wind, Fire, Water, Lightning) or the
    first screen of Blood Clash / Weekly Assault (through Squad Assembly). The mode loop carries on from there. A trial that
    is closed today answers 'Not available': then the bot goes to the Cultivation Trip instead."""
    log(f"Returning to {dest}")
    if dest in SQUAD_CARDS:
        tap(HOME_SQUAD_ASSEMBLY, 3)
        tap(SQUAD_CARDS[dest], 3)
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
                    log("Stage Failed -> Challenge Again")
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
    log(f"World Boss: leaving to the village (afterwards back to '{WB_RETURN}')")
    if not go_to_village():
        log("World Boss skipped: could not get back to the village from this screen")
        return
    home_to_leaf_defense()
    result = world_boss_fight(time.time() + seconds)
    log(f"World Boss over: {result}")
    go_to_village()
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
    log(f"Boss slot {slot[0]:02d}:{slot[1]:02d} reached - starting routine")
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
        self.prev = self.last_state = self.unknown_since = None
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
        from PIL import ImageChops, ImageStat
        img = screenshot()
        if img is None:
            time.sleep(1)
            return True
        cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
        thumb = cands[0].convert("L").resize((96, 54))
        moving = self.prev is not None and ImageStat.Stat(ImageChops.difference(thumb, self.prev)).mean[0] >= WEEKLY_MOTION
        self.prev = thumb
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
                log(f"Victory (#{self.victories})  [{self.victories} victories, {self.fails} fails]")
            self._spam_blank()
        elif any(_stage_failed_visible(c) for c in cands):
            state = "lose"
            self.in_match = False
            if self.last_state != "lose":
                self.fails += 1
                log(f"Stage Failed (#{self.fails})  [{self.victories} victories, {self.fails} fails]")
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
        cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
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
                log(f"Victory (#{self.victories})  [{self.victories} victories, {self.fails} fails]")
            self.on_victory(now)
        elif any(_challenge_again_visible(c) for c in cands):
            state = "lose"
            if self.last_state != "lose":
                self.fails += 1
                log(f"Stage Failed (#{self.fails}) -> Challenge Again  [{self.victories} victories, {self.fails} fails]")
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
        ("a trial floor list (Cultivation Trip, Hellish, Wind...)", "Cultivation", _cult_main_visible),
        ("the Tsukuyomi World main screen", "Tsukuyomi World", _tw_main_visible),
        ("the Tsukuyomi World screen with everything cleared (nothing left to do)", "", _tw_cleared_visible),
        ("the Select Bonus screen", "Tsukuyomi World", _tw_select_visible),
        ("the Lost Tower screen", "Lost Tower", _losttower_visible),
        ("the Congratulations reward screen", "Lost Tower", _congrats_visible),
        ("the Ranked Battle screen", "Ranked Battle", _ranked_match_visible),
        ("the village (home screen)", "", _village_visible),
        ("Leaf Village Defense", "", lambda c: _wb_lobby_state(c) is not None),
        ("a screen with the round Challenge button (first screen of Blood Clash / Weekly Assault)",
         "Blood Clash, Weekly Assault", lambda c: _challenge_button_visible(c) or _round_button_visible(c)),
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
            r = _run_adb(["connect", DEVICE], capture_output=True, text=True, timeout=ADB_TIMEOUT)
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
    if (BOSS_TIMES or (len(sys.argv) > 1 and sys.argv[1] == "test")) and WB_RETURN not in list(TRIAL_CARDS) + list(SQUAD_CARDS):
        sys.exit(f"World Boss: cannot return to '{WB_RETURN}'. Use one of: {list(TRIAL_CARDS) + list(SQUAD_CARDS)}")
    if BOSS_TIMES and mode in ("cultivation", "tworld", "lost", "blood", "weekly", "ranked", "story"):
        shown = [(h * 60 + m + BOSS_LEAD_MIN) % 1440 for h, m in BOSS_TIMES]          # BOSS_TIMES holds the early start: show the boss time
        log("World Boss ON: " + ", ".join(f"{t // 60:02d}:{t % 60:02d}" for t in shown)
            + f" (PC clock; the bot leaves {BOSS_LEAD_MIN} min early), then back to '{WB_RETURN}'")
    if HERO_TAPS and mode in ("cultivation", "story", "tworld", "lost", "blood", "weekly"):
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
            cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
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
                    log("Victory -> tap anywhere blank to exit")
                tap(TW_BLANK, 2)
            elif any(_challenge_again_visible(c) for c in cands):
                state = "lose"
                if last_state != "lose":
                    log("Stage Failed -> Challenge Again")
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
            cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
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
                    log("Victory -> arrow")
                tap(BLOOD_NEXT, RESULT_SETTLE)
            elif any(_challenge_again_visible(c) for c in cands):
                state = "lose"
                if last_state != "lose":
                    log("Stage Failed -> Challenge Again")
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
    if len(sys.argv) > 1 and sys.argv[1] == "blood":
        if Image is None:
            sys.exit("Blood Clash mode needs pillow to see which screen it is on:  pip install pillow")
        log("Blood Clash started (Challenge -> Confirm -> fight -> next round). Ctrl+C to stop.")
        prev, last_state, unknown_since, tapper = None, None, None, None
        fights = wins = fails = 0
        tally = FightTally()
        last_beat = time.time()
        wb_schedule = WorldBossSchedule()
        while True:
            if wb_check(wb_schedule, configs, order, lambda: tapper.stop() if tapper is not None else None):
                prev = last_state = unknown_since = tapper = None            # the World Boss trip changed the screen
                continue
            img = screenshot()
            if img is None:
                time.sleep(1)
                continue
            cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
            state, prev = _blood_state(cands, prev)
            if state == "victory" and not vwatch.confirmed(cands, time.time()):
                state = "wait"                             # the Victory title must stand still for two looks
            elif state != "victory":
                vwatch.reset()
            if state != "fight" and tapper is not None:
                tapper.stop()                              # the fight is over (or unclear): hero taps stop right now
                tapper = None
            if state == "dialog":
                log("A dialog (Application List / Statistics) is open -> closing it with its X")
                tap(_dialog_x(cands), 2)
            elif state == "fight":
                if tally.look(time.time()):                # one count per fight, even when the state flickers inside it
                    fights += 1
                    log(f"Fight #{fights}" + fight_tag())
                if HERO_TAPS and tapper is None:
                    tapper = HeroTapper(BLOOD_HEROES, BLOOD_HERO_SPEED)
                    tapper.start()
                time.sleep(0.1)                            # keep watching the screen while the hero taps run
            elif state == "victory":
                if last_state != "victory":
                    wins += 1
                    log(f"Victory (#{wins}) -> arrow")
                tap(BLOOD_NEXT, RESULT_SETTLE)
            elif state == "lose":
                if last_state != "lose":
                    fails += 1
                    log(f"Stage Failed (#{fails}) -> Challenge Again")
                tap(BLOOD_AGAIN, RESULT_SETTLE)
            elif state == "button":
                _press(BLOOD_BUTTON[0] + random.randint(-8, 8), BLOOD_BUTTON[1] + random.randint(-8, 8), random.randint(50, 90))
                time.sleep(WEEKLY_DELAY * random.uniform(0.8, 1.2))
            else:
                time.sleep(0.5)                     # a screen it does not know: touch nothing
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
            if state in ("victory", "lose", "button"):
                tally.end()
            last_state = state
            if time.time() - last_beat > 1800:
                log(f"Blood Clash still running ({fights} fights, {wins} wins, {fails} fails)")
                last_beat = time.time()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "weekly":
        if WEEKLY_HERO_CONFIG not in configs:
            sys.exit(f"No config called '{WEEKLY_HERO_CONFIG}'. Available: {list(configs)}")
        if Image is None:
            sys.exit("Weekly mode needs pillow to see which screen it is on:  pip install pillow")
        log("Weekly Assault started (Challenge -> Confirm -> fight -> next round). Ctrl+C to stop.")
        last_beat = time.time()
        prev, last_state = None, None
        fights = rounds = taps = 0
        tally = FightTally()
        unknown_since = None
        wb_schedule = WorldBossSchedule()
        while True:
            if wb_check(wb_schedule, configs, order):
                prev = last_state = unknown_since = None                     # the World Boss trip changed the screen
                continue
            img = screenshot()
            if img is None:
                time.sleep(1)
                continue
            cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
            state, prev = _weekly_state(cands, prev)
            if state == "victory" and not vwatch.confirmed(cands, time.time()):
                state = "wait"
            elif state != "victory":
                vwatch.reset()
            if state == "popup":
                log("Special offer pop-up found - closing it")
                tap(OFFER_X, 2)
            elif state == "dialog":
                log("A dialog (Application List / Statistics) is open -> closing it with its X")
                tap(_dialog_x(cands), 2)
            elif state == "fight":
                if tally.look(time.time()):                # one count per fight, even when the state flickers inside it
                    fights += 1
                    log(f"Fight #{fights}" + fight_tag())
                if HERO_TAPS:
                    for _ in range(WEEKLY_HERO_CYCLES):         # several passes of the recorded hero taps per screen check
                        run_cycle(configs[WEEKLY_HERO_CONFIG], WEEKLY_HERO_SPEED)
                else:
                    time.sleep(0.5)
            elif state == "victory":
                if last_state != "victory":
                    rounds += 1
                    log(f"Victory (#{rounds}) -> next")
                tap(WEEKLY_NEXT, 2)
            elif state == "lose":
                if last_state != "lose":
                    log("Stage Failed -> clicking out")
                tap(WEEKLY_CLICK_OUT, 2)
            elif state == "tap":
                _press(WEEKLY_TAP[0] + random.randint(-8, 8), WEEKLY_TAP[1] + random.randint(-8, 8), random.randint(50, 90))
                taps += 1
                time.sleep(WEEKLY_DELAY * random.uniform(0.8, 1.2))
            else:                                               # wait: not a screen the bot knows - touch nothing
                time.sleep(1)
            # stuck on an unknown screen for too long: click out once and save a picture so the screen can be added
            if state == "wait" and last_state != "fight":
                unknown_since = unknown_since or time.time()
                if time.time() - unknown_since > 20:
                    log("Unknown screen for 20 s - saved bot_unknown.png and clicking out")
                    try:
                        img.save(os.path.join(os.path.dirname(LOG_FILE), "bot_unknown.png"))
                    except Exception:
                        pass
                    tap(WEEKLY_CLICK_OUT, 2)
                    unknown_since = None
            else:
                unknown_since = None
            if state in ("victory", "lose", "tap"):
                tally.end()
            last_state = state
            if time.time() - last_beat > 1800:
                log(f"Weekly mode still running ({fights} fights, {rounds} victories, {taps} button taps)")
                last_beat = time.time()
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
        cands = [img] if img.width >= img.height else [img.rotate(90, expand=True), img.rotate(-90, expand=True)]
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
        log(f"TEST MODE: the World Boss trip runs once, now, from whatever screen the game is on (limit {secs} s), then back to '{WB_RETURN}'")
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
