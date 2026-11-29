"""Anbu Terminal - control panel (gui.py)

Put this file, anbu_bg.jpg and start_gui.bat next to bot.py and double-click start_gui.bat (or run: python gui.py).
Set the options, click a mode (its row lights up), press START (Ctrl+Enter); press STOP (Esc) to end it.
gui.py does not change bot.py: it starts it with the right mode and settings (environment variables) and shows its log.
"""
import ctypes
import datetime
import os
import platform
import queue
import random
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox

try:
    import tkinter.font as tkfont
except Exception:                      # noqa: BLE001
    tkfont = None

try:                                   # pillow draws the Anbu mask behind the log; without it the log is just black
    from PIL import Image, ImageEnhance, ImageTk
    RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS
except Exception:                      # noqa: BLE001
    Image = None

HERE = os.path.dirname(os.path.abspath(__file__))
BOT = os.path.join(HERE, "bot.py")
BG_IMAGES = ("anbu_bg.jpg", "anbu_bg.png")
ICON_NAMES = ("anbu-mask.ico", "anbu_mask.ico")      # the Anbu mask: window, title bar and taskbar icon (next to gui.py, or in assets/)
APP_ID = "d3l3t3r.AnbuTerminal"                      # Windows groups taskbar buttons by this id: our own, not python's
IS_WINDOWS = os.name == "nt"
NO_WINDOW = 0x08000000 if IS_WINDOWS else 0          # CREATE_NO_WINDOW: no black console pops up

WINDOW_TITLE = "Anbu Terminal"
HEADER = "_ANBU-TERMINAL"
WATERMARK = "root@anbu-terminal:~# whoami --devs d3l3t3r & jman"
SPAM_LABEL = "Spam Ninja Ultimate"
URL_MUMU = "https://lmgtfy.com/?q=mumu+player"                                   # MuMu Player is not detected
URL_RESOLUTION = "https://lmgtfy.com/?q=change+resolution+mumuplayer"            # the resolution is not 1920x1080
URL_DONATE = "https://ko-fi.com/d3l3t3r"
URL_DISCORD = "https://discord.gg/JVZPZ5DWQZ"
RAGE_IDLE = "RAGE AUTO CLICKER  \u00b7  F6 to activate"
RAGE_TIP = ("Press F6 anywhere, even when another window has the focus, to switch it on or off. While it is on it left-clicks at the "
            "mouse position about 3 times a second, with a random gap of up to 150 ms either way. It does not click while the mouse "
            "is over this window. It is independent of the modes.")

# ---- theme: pure black, white text; accent colours taken from anbu_bg.jpg (mask red, turquoise of "_ANBU-TERMINAL:")
BLACK = "#000000"
CARD = "#0a0a0a"
EDGE = "#262626"
WHITE = "#ffffff"
WATERMARK_FG = "#404040"
CYAN = "#38e8f0"                       # header title, "> log" and the keyboard focus ring
CYAN_DIM = "#1a7f85"                   # thin borders of buttons and boxes
HOVER = "#10282a"
SELECTED = "#0f2a2c"                   # the highlighted mode row
SWITCH_OFF = "#141414"                 # ON / OFF buttons: grey while OFF ...
SWITCH_OFF_FG = "#8c8c8c"
SWITCH_ON = "#1a7f85"                  # ... blue with white text while ON
SWITCH_ON_HOVER = "#22979e"
GREEN = "#6fdc8c"                      # RUNNING
GOLD = "#f5c542"                       # the dollar sign of the Donate button
GOLD_DIM = "#8a6d1b"                   # its border
GOLD_BG = "#16110a"                    # its background
GOLD_HOVER = "#2b2110"
DISCORD = "#5865F2"                    # Discord's blurple: the logo and the Discord button
DISCORD_DIM = "#4752c4"                # its border
DISCORD_BG = "#0d1030"                 # its background
DISCORD_HOVER = "#1c2260"
MASK_RED = "#d84152"                   # the red of the Anbu mask (STOP)
MASK_RED_HOVER = "#ef5a6b"
MASK_RED_DIM = "#4c171d"               # STOP while nothing is running
ERROR_FG = "#ff6b6b"                   # errors in the log and in the status box
ORANGE = "#ffb347"                     # warnings
LOG_FG = "#f2f2f2"
MUTED = "#7a7a7a"                      # disabled text
BG_DIM = 0.38                          # how bright the mask behind the log is (0 = black, 1 = original); lower = easier to read
FONT = "Consolas"
LEFT_W = 420                           # width of the left column
WRAP = 340                             # wrap width of the texts inside the left column

# Symbols (all exist in Consolas, so state never depends on colour alone)
SYM_RUN = "\u25ba"                     # ►
SYM_STOP = "\u25a0"                    # ■
SYM_OK = "\u2713"                      # ✓
SYM_BAD = "\u2717"                     # ✗
SYM_OPEN = "\u25bc"                    # ▼
SYM_CLOSED = "\u25ba"                  # ►
SYM_DOWN = "\u2193"                    # ↓
SYM_ARROW = "\u2192"                   # →
SYM_DOT = "\u00b7"                     # ·

# name | bot.py arguments | open = what to do in the game before START | tip = what the bot does (both shown only when the mode is
# selected) | spam = False when the Spam Ninja Ultimate tick does not apply
MODES = [
    {"name": "Cultivation", "args": [],
     "open": "Go inside the Cultivation trial you want and stop on its floor list. It works for every Cultivation trial: "
             "Cultivation Trip, Hellish, Wind, Fire, Water and Lightning. Press START there, BEFORE you press the first Challenge: "
             "the bot presses it for you. (A Pre-Battle screen or a fight also works, if you already pressed it.)",
     "tip": "Challenge, Pre-Battle Challenge, fight, Victory arrow, next floor, repeat."},
    {"name": "Blood Clash", "args": ["blood"],
     "open": "Open the Blood Clash first screen (the round Challenge button at the bottom right). Start the bot only after the team is ready: the party leader must choose the lineup every time before the battle starts, and the right Tailed Beasts and pets must be set. Press START before the first Challenge.",
     "tip": "Challenge, Confirm, fight, next round."},
    {"name": "Weekly Assault", "args": ["weekly"],
     "open": "Open the Weekly Assault first screen (the round Challenge button at the bottom right). Start the bot only after the team is ready: the party leader must choose the lineup every time before the battle starts, and the right Tailed Beasts and pets must be set. Press START before the first Challenge.",
     "tip": "Challenge, Confirm, fight, next round."},
    {"name": "Lost Tower", "args": ["lost"],
     "open": "Open the Lost Tower screen (the Solo Mode / Team Mode tabs at the top right). Press START before the first Challenge.",
     "tip": "Challenge, Skip when the game offers it, next round."},
    {"name": "Ranked Battle", "args": ["ranked"], "spam": False,
     "open": "Open the Ranked Battle screen (the yellow Match button). Press START before the first Match.",
     "tip": "Match, Skip, tap out, repeat. Stops at 0 Daily Attempts."},
    {"name": "Story", "args": ["story"],
     "open": "Open a Story stage's Pre-Battle screen (or be inside a fight), then press START.",
     "tip": "Challenge, fight; the game starts the next stage by itself. If the game's \"Limited-Time Special Offer\" window (a shop "
            "promotion) pops up over the screen and hides the buttons, the bot closes it with its X. It never buys anything."},
    {"name": "Tsukuyomi World", "args": ["tworld"],
     "open": "Open the Tsukuyomi World main screen (three big Challenge buttons). Press START before the first Challenge.",
     "tip": "Challenge, fight, picks bonuses (Rage > highest ATK > first)."},
]

TOOLS = [                              # bot.py tools; "Copy diagnostics" is built into the window
    ("What does the bot see?", ["see"]),
    ("Check connection", ["check"]),
    ("Show tap dots", ["touches"]),
    ("Hide tap dots", ["touches-off"]),
]

SPAM_HINT = "Bot taps your heroes in fights."
SPAM_TIP = ("Taps the five hero cards during fights, in every mode (not Ranked Battle) and in the World Boss. "
            "A late tap can open a menu and block the bot.")
TAPS_WARNING = ("With Spam Ninja Ultimate ON the bot must be supervised. A late tap can open a menu and block it. "
                "Keep it OFF and use the in-game Auto if you leave the bot unattended.")
WB_TITLE = "World Boss (Leaf Village Defense)"
WB_ATTENTION = ("BETA: the bot leaves your mode to fight the boss and may not come back correctly. "
                "Stay near it the first time.")
WB_TIMES = "Boss start times (your PC clock, 24 h)"
WB_BACK = "After the boss, go back to:"

# Where the bot goes after the World Boss: value (a bot.py TRIAL_CARDS / SQUAD_CARDS name) | label
WB_RETURNS = [
    ("cultivation", "Cultivation Trip"),
    ("hellish", "Hellish Trial"),
    ("wind", "Wind Trial"),
    ("fire", "Fire Trial"),
    ("water", "Water Trial"),
    ("lightning", "Lightning Trial"),
    ("blood", "Blood Clash"),
    ("weekly", "Weekly Assault"),
]
WB_RETURN_LABEL = dict(WB_RETURNS)

# (kind, text): h = heading, p = paragraph, w = warning (orange paragraph).
# Inside a line: [b]..[/b] = a name (button, mode, screen, key) in cyan bold, [r]..[/r] red (error, never), [o]..[/o] orange (careful),
# [g]..[/g] green (OK, running).
HELP = [
    ("h", "QUICK START"),
    ("p", "1. Install [b]MuMu Player[/b], set it to [b]1920x1080[/b] and set the game language to [b]English[/b]."),
    ("p", "2. Look at the line under the status box: [b]MuMu[/b], [b]ADB[/b] and [b]1920x1080[/b] must show [g]" + SYM_OK + "[/g]. "
          "A [r]" + SYM_BAD + "[/r] adds a line with a link that fixes it."),
    ("p", "3. Switch on the options you want: a button is grey when [b]OFF[/b] and blue when [b]ON[/b]."),
    ("p", "4. Click a mode: it opens and tells you what to open in the game first. Open that screen, then press [b]START[/b] (Ctrl+Enter)."),
    ("p", "5. Press [b]STOP[/b] (Esc) to stop. The bot also stops by itself when a mode is finished or cannot go on; the status box "
          "and the log say why."),

    ("h", "REQUIREMENTS"),
    ("p", "- Windows PC with Python 3. Install the packages once: [b]pip install -r requirements.txt[/b] (Pillow lets the bot see "
          "the screen)."),
    ("p", "- [b]MuMu Player[/b] in C:\\Program Files or C:\\Program Files (x86): the bot looks for adb.exe only there. "
          "Not installed? " + URL_MUMU),
    ("w", "- The emulator resolution MUST be 1920x1080 (landscape). The bot taps fixed positions, so it refuses to start on any "
          "other size. In MuMu Player: Settings > Display > Resolution > Custom 1920 x 1080, then restart it. How to change it: "
          + URL_RESOLUTION),
    ("p", "- The game language must be [b]English[/b]: the bot reads English texts such as Rage, ATK and Sage Mode."),
    ("p", "- [b]naruto_config.txt[/b] must stay next to bot.py (Weekly Assault replays its \"infinity\" taps). If it is missing or "
          "broken, the log says so."),
    ("p", "- [b]Tsukuyomi World[/b] and [b]Ranked Battle[/b] read text with the OCR built into Windows: it needs the English "
          "language pack with Optical Character Recognition."),

    ("h", "THIS WINDOW"),
    ("p", "- [b]START[/b] runs the selected mode, [b]STOP[/b] ends it. One mode at a time: the options and the modes lock while it runs."),
    ("p", "- Status box: [g]" + SYM_RUN + " RUNNING[/g] with the mode, the run time and your victories / fails (W / L), in orange when "
          "Spam Ninja Ultimate is ON; with World Boss ON it also shows when the next boss comes. [b]" + SYM_STOP + " IDLE[/b] = "
          "nothing runs. [r]" + SYM_STOP + " STOPPED WITH AN ERROR[/r] = the bot ended by itself: read the red lines in the log."),
    ("p", "- The line under START shows what the next run uses: the mode, Spam Ninja Ultimate and World Boss."),
    ("p", "- [b]MuMu / ADB / 1920x1080[/b] line: is the emulator connected, was adb.exe found, is the screen the right size. "
          "[b]Recheck[/b] asks again. A problem adds a line with a link ([b]Get MuMu Player[/b] or [b]How to change it[/b]). "
          "A [b]?[/b] means the check itself could not run; the log says why."),
    ("p", "- Options come first: [b]World Boss[/b], then [b]Spam Ninja Ultimate[/b]. A grey button is OFF, a blue one is ON. Then the "
          "list of modes (only the name until you click one) and [b]Tools[/b] (opens with its arrow). The list scrolls with the wheel."),
    ("p", "- The log shows everything the bot does; bot_log.txt keeps it with the date. [r]Red[/r] lines are errors, [o]orange[/o] "
          "lines are warnings, white lines are information. The same line repeated is folded into one (x12). The wheel scrolls "
          "back; [b]Latest[/b] jumps to the newest line; [b]Show[/b] switches between all lines and only warnings and errors; "
          "[b]Folder[/b] opens the folder with bot_log.txt; [b]Clear[/b] empties the window."),
    ("p", "- [b]PC[/b]: this computer's local time (the World Boss times use it). [b]Up[/b]: how long this window has been open."),
    ("p", "- [b]RAGE AUTO CLICKER[/b] (the thin bar under START / STOP, Windows only): press [b]F6[/b] anywhere, even when another window "
          "has the focus, to switch it on or off. While it is on (red bar) it left-clicks where the mouse is, about 3 times a second, "
          "with a random gap of up to 150 ms either way. It never clicks while the mouse is over this window (the bar turns "
          "orange). It does not depend on the modes. [o]If MuMu Player runs as administrator, Windows ignores these clicks. Do not "
          "use it in the same MuMu window while a mode runs. Random gaps do not guarantee that clicks go unnoticed: the disclaimer "
          "below applies.[/o]"),
    ("p", "- [b]Discord[/b] (between Help and Donate) opens the Discord server, for questions and news: " + URL_DISCORD),
    ("p", "- [b]Donate[/b] opens the developer's Ko-fi page, if you want to buy a coffee: " + URL_DONATE),

    ("h", "KEYBOARD"),
    ("p", "- [b]Ctrl+Enter[/b] START.  [b]Esc[/b] STOP.  [b]F1[/b] this Help.  [b]Ctrl+L[/b] clear the log.  [b]F6[/b] Rage auto clicker on / off "
          "(works from any window)."),
    ("p", "- [b]Tab[/b] moves to the next control; the one that has the keyboard has a bright outline. In the list of modes, "
          "[b]Up / Down[/b] change the mode and [b]Enter[/b] or [b]Space[/b] selects it."),

    ("h", "WORLD BOSS (LEAF VILLAGE DEFENSE)"),
    ("p", "The first option. It works with whichever mode you start: switch it [b]ON[/b] before you press START (the button turns "
          "blue and its settings open). It is OFF every time you open the window."),
    ("w", "[r]BETA[/r]: the bot leaves your mode to fight the boss and may not come back correctly. Stay near it the first time."),
    ("p", "In game the bosses start at [b]12:00 UTC[/b] (Boss 1) and [b]20:00 UTC[/b] (Boss 2). The bot uses THIS PC's clock, so the "
          "times must be converted: local time = UTC time + your UTC offset (at UTC+2: 14:00 and 22:00). The boxes are pre-filled "
          "for this PC; check them, or press [b]Time zones[/b] for the table. Leave a boss empty to skip it."),
    ("p", "What the bot does at the set time (it leaves one minute early). If you start a mode [b]more than 15 minutes after[/b] a boss "
          "time, the bot skips that boss (it would find it already dead) and the log says so:"),
    ("p", "1. Backs out of the running mode to the village (in a fight: Pause > Exit, then the Back arrow)."),
    ("p", "2. Goes to Realm Adventure > Leaf Village Defense and waits there until the boss starts (up to 5 minutes)."),
    ("p", "3. Attacks: [b]Challenge[/b], [b]Challenge[/b] on Pre-Battle, the fight, then [b]Continue[/b] on the Victory screen, over and "
          "over. It closes the auction pop-up with [b]Cancel[/b] and [r]never presses Go[/r]."),
    ("p", "4. Stops when the boss is defeated (its Challenge button turns grey) or after 15 minutes, goes back to the village and then "
          "to the place chosen in [b]After the boss, go back to[/b]."),
    ("p", "[b]After the boss, go back to[/b] is not chosen automatically: pick the place of the mode you run. Cultivation Trip, Hellish, "
          "Wind, Fire, Water and Lightning Trial open through the Cultivation Trip cards; Blood Clash and Weekly Assault open through "
          "Squad Assembly. A trial that is closed that day answers \"Not available\": then the bot goes to Cultivation Trip instead."),
    ("p", "[b]Spam Ninja Ultimate[/b] also decides who fights in the World Boss. Daylight saving time changes your UTC offset twice a "
          "year: check the times after the change."),

    ("h", "SPAM NINJA ULTIMATE"),
    ("p", "The second option, with the same grey / blue button. It works in every mode except [b]Ranked Battle[/b] (its fights end with "
          "the game's Skip button) and in the World Boss fights."),
    ("p", "[b]ON[/b]: the bot taps the five hero cards itself during fights. [b]OFF[/b] (the usual way): the in-game Auto fights, so "
          "keep Auto switched on in the game. Either way the bot presses Challenge, Confirm, the Victory arrow and Challenge Again."),
    ("w", "[r]WARNING![/r] With it ON a late tap can open a menu and block the bot, so watch it. The window shows this warning "
          "as soon as you switch it ON. It is OFF every time you open the window."),

    ("h", "CULTIVATION"),
    ("p", "[b]Start on[/b]: the floor list of any Cultivation trial (Cultivation Trip, Hellish, Wind, Fire, Water, Lightning): the "
          "floors on the left and the round Challenge button at the bottom right. Press START there, [b]before[/b] you press the first "
          "Challenge: the bot presses it for you. A Pre-Battle screen or a fight also works if you already pressed it."),
    ("p", "[b]What it does[/b]: floor list [b]Challenge[/b] > Pre-Battle [b]Challenge[/b] > fight (Auto, or hero taps with Spam ON) > "
          "Victory [b]arrow[/b], or Stage Failed [b]Challenge Again[/b] > repeat until STOP."),
    ("p", "If the game's \"Limited-Time Special Offer\" window (a shop promotion) pops up and hides the buttons, the bot closes it with "
          "its X; it never buys anything. The Application List and Statistics windows, which a late tap can open, are closed the same way."),

    ("h", "BLOOD CLASH"),
    ("p", "[b]Start on[/b]: the Blood Clash first screen (round Challenge button at the bottom right)."),
    ("w", "Start the bot only after the team is ready: the party leader must choose the lineup every time before the battle starts, "
          "and the right Tailed Beasts and pets must be set."),
    ("p", "[b]What it does[/b]: [b]Challenge[/b] > [b]Confirm[/b] on Set Lineup > fight > Victory [b]arrow[/b] or Stage Failed "
          "[b]Challenge Again[/b] > repeat. It closes the Application List and Statistics windows and touches nothing on screens it "
          "does not know."),

    ("h", "WEEKLY ASSAULT"),
    ("p", "[b]Start on[/b]: the Weekly Assault first screen (round Challenge button at the bottom right)."),
    ("w", "Start the bot only after the team is ready: the party leader must choose the lineup every time before the battle starts, "
          "and the right Tailed Beasts and pets must be set."),
    ("p", "[b]What it does[/b]: [b]Challenge[/b] > [b]Confirm[/b] on Set Lineup > fight > Victory next [b]arrow[/b]; on Stage Failed "
          "it taps an empty spot to leave, then Challenge again. It closes the special-offer, Application List and Statistics "
          "windows and touches nothing on screens it does not know."),

    ("h", "LOST TOWER"),
    ("p", "[b]Start on[/b]: the Lost Tower screen (the Solo Mode and Team Mode tabs). It works in both: the bot plays the selected tab."),
    ("p", "[b]What it does[/b]: [b]Challenge[/b] (the first time of the day a Friendly Reminder appears: it ticks \"Don't show this again "
          "today\" and presses [b]Confirm[/b]) > Pre-Battle [b]Challenge[/b] > in the fight [b]Skip[/b] when the game offers it, otherwise "
          "it waits (hero taps with Spam ON) > it taps past the \"Congratulations!\" reward screen > Victory [b]arrow[/b] or "
          "[b]Challenge Again[/b] > repeat."),

    ("h", "RANKED BATTLE"),
    ("p", "[b]Start on[/b]: the Ranked Battle screen (the yellow Match button, with Daily Attempts above it)."),
    ("p", "Spam Ninja Ultimate does not apply here: the bot presses the game's Skip button, which ends the fight."),
    ("p", "[b]What it does[/b]: reads the Daily Attempts number, presses [b]Match[/b], waits through matchmaking without touching anything "
          "(the Cancel button is there), presses [b]Skip[/b] when the fight starts, counts Victory or Stage Failed, taps an empty spot "
          "three times to leave and starts the next match."),
    ("p", "It stops when Daily Attempts reaches [b]0[/b] (it looks once more before stopping). If the number cannot be read it stops "
          "after 30 matches. The log shows your victories and fails and a summary at the end."),
    ("p", "On a slow PC the result screen may close before the bot sees it: the log then says [b]Result not seen[/b] and the match "
          "still counts as played (it is only missing from the victories and fails). Every 5 matches the bot reads Daily Attempts "
          "again and corrects its own count."),

    ("h", "STORY"),
    ("p", "[b]Start on[/b]: the Pre-Battle Preparation screen of a Story stage (Challenge at the bottom right), or inside a fight."),
    ("p", "[b]What it does[/b]: Pre-Battle [b]Challenge[/b] > fight (Auto, or hero taps with Spam ON). After Victory the game starts the "
          "next stage by itself (\"Enter the next stage in 4 seconds\"), so the bot waits and [r]touches nothing[/r]: tapping blank space "
          "there would exit Story. If the next stage does not start after 8 seconds it presses the arrow. Stage Failed: [b]Challenge "
          "Again[/b], then Challenge on Pre-Battle."),
    ("p", "If the game's \"Limited-Time Special Offer\" window (a shop promotion that pops up over the screen and hides the buttons) "
          "appears, the bot closes it with its X so the stages can go on. It never buys anything."),

    ("h", "TSUKUYOMI WORLD"),
    ("p", "[b]Start on[/b]: the Tsukuyomi World main screen (three big blue Challenge buttons)."),
    ("p", "[b]What it does[/b]: [b]Challenge[/b] > Pre-Battle [b]Challenge[/b] > fight ([b]Skip[/b] when offered, otherwise it waits, or "
          "hero taps with Spam ON) > Victory: taps an empty spot; Stage Failed: [b]Challenge Again[/b]."),
    ("p", "On [b]Select Bonus[/b] it reads the three cards with OCR: [b]Rage[/b] first, then the highest [b]ATK[/b], then the first "
          "card. Scroll rewards: [b]Sage Mode[/b], then [b]Izanagi[/b], then any [b]Genjutsu[/b] (none: the first scroll). It never "
          "presses Refresh: the game answers that with a \"Reset the bonus list?\" window the bot does not answer."),
    ("p", "When the main screen shows the \"Cleared\" banner (everything is done, no Challenge button left) the bot says so in the log "
          "and [g]stops by itself[/g]; the window then shows IDLE."),

    ("h", "TOOLS"),
    ("p", "- [b]What does the bot see?[/b] looks at the game screen once and says which screen the bot recognises and which mode can "
          "start from it. It clicks nothing. Use it before START: if the answer is not the screen your mode needs, open that screen."),
    ("p", "- [b]Copy diagnostics[/b] copies versions, files, the emulator check, your options and the last 50 log lines (your user "
          "folder is hidden). Paste them into your message to the developers. It also works while a mode runs."),
    ("p", "- [b]Check connection[/b] shows the emulator's screen size. [b]Show tap dots[/b] / [b]Hide tap dots[/b] draw a dot in "
          "MuMu Player wherever a tap lands, to check that taps hit the buttons."),

    ("h", "READING THE LOG"),
    ("p", "[r]Red[/r] = an error: the bot stopped or cannot go on. [o]Orange[/o] = a warning: it keeps running. White = what the bot "
          "is doing. A line with a number like \"x12\" is the same line repeated 12 times."),
    ("p", "[o]Unknown screen for 30 s (touching nothing)[/o]: the bot sees a screen it does not know and presses nothing. Open the "
          "start screen of the mode, or close the window that is in the way. The screen is saved as bot_unknown.png next to bot.py."),
    ("p", "[o]Lost the connection to MuMu Player - connecting again[/o]: the ADB program was restarted (an antivirus, MuMu Player or a "
          "taskkill) and forgot the emulator. The bot connects again by itself, every 10 seconds; [g]Connected to MuMu Player again[/g] "
          "means it worked."),
    ("p", "[o]Cannot read the screen for N s[/o]: MuMu Player stopped answering and connecting again did not help. After 5 minutes the bot "
          "stops with a [r]red[/r] message."),
    ("p", "[o]Could not start adb.exe (Access is denied) - trying again[/o]: Windows refused to start MuMu Player's adb.exe for a moment, "
          "usually an antivirus or Windows Defender scanning it. The bot tries again by itself; [g]adb.exe starts again[/g] means it "
          "worked. If it keeps failing the bot stops after 5 minutes with a [r]red[/r] message."),
    ("p", "[r]MuMu Player resolution is ...[/r]: the bot refuses to start. Set 1920x1080 and press START again."),
    ("p", "\"Statistics window is open ... closing it\" and \"Special offer pop-up found\": a stray tap or the game opened a window; "
          "the bot closes it. Harmless."),
    ("p", "\"Victory (#5)  [5 victories, 1 fails]\": the counters since START (the window shows them as W / L)."),

    ("h", "TROUBLESHOOTING"),
    ("p", "- [r]Could not find MuMu's adb.exe[/r] / [b]MuMu Player not detected[/b]: install MuMu Player in C:\\Program Files or "
          "C:\\Program Files (x86): " + URL_MUMU),
    ("p", "- A [r]" + SYM_BAD + "[/r] in the MuMu / ADB / 1920x1080 line: start MuMu Player and the game, check the resolution, "
          "then press [b]Recheck[/b]. Wrong resolution: " + URL_RESOLUTION),
    ("p", "- [r]STOPPED WITH AN ERROR[/r]: the bot ended by itself. The red lines say why; use [b]Tools > Copy diagnostics[/b] and paste "
          "the result into your message to the developers."),
    ("p", "- Taps land in the wrong place: check that the resolution is exactly 1920x1080, then use [b]Show tap dots[/b]."),
    ("p", "- Nothing happens: the bot only taps screens it recognises. Use [b]Tools > What does the bot see?[/b] to check which screen "
          "it recognises, and make sure the game is on the start screen of the mode."),
    ("p", "- A \"Friendly Reminder\" window stays open: the bot never presses Confirm or Cancel on windows it does not know. Press the "
          "button yourself and it carries on."),
    ("p", "- A window such as Application List opened by itself: a late hero tap did it. The bot closes it, but keep Spam Ninja "
          "Ultimate OFF if you can."),
    ("p", "- Ranked Battle stops at once: Daily Attempts is 0, or the screen is not the Ranked Battle screen with the yellow Match button."),
    ("p", "- [o]Access is denied[/o] when adb.exe starts (a long red error, or the bot stops after 5 minutes): an antivirus or Windows "
          "Defender is blocking MuMu Player's adb.exe. Add the MuMu Player folder (inside C:\\Program Files\\Netease) and the "
          "Anbu Terminal folder (C:\\AnbuTerminal) to its exclusions, restart MuMu Player and press START again."),
    ("p", "- Victories counted that did not happen: stop the bot and send the files [b]victory_1.jpg[/b], [b]victory_2.jpg[/b] and "
          "[b]victory_3.jpg[/b] from the [b]_tmp[/b] folder next to bot.py (C:\\AnbuTerminal\\app\\_tmp) to the developers: they are the last "
          "frames the bot took for a Victory screen."),
    ("p", "- Numbers or bonuses are not read: check that Windows has the English OCR language pack."),

    ("h", "DISCLAIMER"),
    ("p", "Automation may be against the game's rules. You use this bot at your own risk."),
]


def help_segments(text):
    """Split a Help line into (text, mark) pieces: mark is b / r / o / g for [b]..[/b], [r]..[/r], [o]..[/o], [g]..[/g], else None."""
    out, pos = [], 0
    for m in re.finditer(r"\[(b|r|o|g)\](.*?)\[/\1\]", text):
        if m.start() > pos:
            out.append((text[pos:m.start()], None))
        out.append((m.group(2), m.group(1)))
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], None))
    return out


# ---- UTC helpers: the in-game bosses start at fixed UTC times, the bot works on THIS PC's clock
BOSS_UTC = (12, 20)                    # Boss 1 and Boss 2, in UTC hours

# (UTC offset, cities and regions in that zone) - standard (winter) time
UTC_TABLE = [
    ("-12:00", "Baker Island, Howland Island, Midway Atoll, Wake Island, Jarvis Island"),
    ("-11:00", "Pago Pago (American Samoa), Niue, Midway, Alofi, Jarvis (Standard)"),
    ("-10:00", "Honolulu (Hawaii, US), Papeete (Tahiti), Hilo, Kahului, Cook Islands"),
    ("-09:00", "Anchorage (Alaska, US), Fairbanks, Juneau, Sitka, Nome"),
    ("-08:00", "Los Angeles (US Pacific), San Francisco, Seattle, Las Vegas, Vancouver (Canada)"),
    ("-07:00", "Denver (US Mountain), Phoenix (Arizona), Calgary, Salt Lake City, Edmonton"),
    ("-06:00", "Chicago (US Central), Mexico City (Mexico), Dallas, Houston, Guatemala City"),
    ("-05:00", "New York (US Eastern), Miami, Toronto (Canada), Lima (Peru), Nassau (Bahamas)"),
    ("-04:00", "Santiago (Chile), Caracas (Venezuela), La Paz (Bolivia), Santo Domingo, Manaus (Brazil)"),
    ("-03:00", "Buenos Aires (Argentina), São Paulo (Brazil), Rio de Janeiro, Montevideo (Uruguay), Salvador"),
    ("-02:00", "Fernando de Noronha (Brazil), South Georgia, Nuuk (Greenland), King Edward Point"),
    ("-01:00", "Praia (Cape Verde), Ponta Delgada (Azores), Ittoqqortoormiit (Greenland), Scoresbysund"),
    ("±00:00", "London (UK - GMT), Lisbon (Portugal), Reykjavik (Iceland), Accra (Ghana), Dakar (Senegal)"),
    ("+01:00", "Paris (France), Berlin (Germany), Rome (Italy), Madrid (Spain), Western Europe"),
    ("+02:00", "Bucharest (Romania), Athens (Greece), Cairo (Egypt), Jerusalem (Israel), Eastern Europe"),
    ("+03:00", "Riyadh (Saudi Arabia), Istanbul (Turkey), Moscow (Russia), Nairobi (Kenya), Doha (Qatar)"),
    ("+04:00", "Dubai (UAE), Baku (Azerbaijan), Tbilisi (Georgia), Yerevan (Armenia), Port Louis (Mauritius)"),
    ("+05:00", "Islamabad / Karachi (Pakistan), Tashkent (Uzbekistan), Maldives, Yekaterinburg"),
    ("+05:30", "New Delhi / Mumbai / Bangalore / Kolkata (India), Colombo (Sri Lanka)"),
    ("+05:45", "Kathmandu (Nepal), Pokhara, Patan, Biratnagar, Bharatpur"),
    ("+06:00", "Dhaka (Bangladesh), Almaty (Kazakhstan), Astana, Bishkek (Kyrgyzstan), Thimphu (Bhutan)"),
    ("+06:30", "Yangon (Myanmar), Naypyidaw, Mandalay, Cocos Islands"),
    ("+07:00", "Jakarta (Indonesia), Bangkok (Thailand), Hanoi (Vietnam), Ho Chi Minh, Phnom Penh"),
    ("+08:00", "Manila (Philippines), Kuala Lumpur (Malaysia), Singapore, Beijing (China), Perth (Australia)"),
    ("+09:00", "Tokyo (Japan), Seoul (South Korea), Osaka, Pyongyang (North Korea), Yakutsk"),
    ("+09:30", "Adelaide (Australia), Darwin, Alice Springs, Broken Hill, Ceduna"),
    ("+10:00", "Sydney (Australia), Melbourne, Brisbane, Vladivostok (Russia), Port Moresby"),
    ("+10:30", "Lord Howe Island (Australia)"),
    ("+11:00", "Honiara (Solomon Islands), Noumea (New Caledonia), Port Vila (Vanuatu), Magadan"),
    ("+12:00", "Auckland (New Zealand), Suva (Fiji), Wellington, Funafuti (Tuvalu), Marshall Islands"),
    ("+13:00", "Nuku'alofa (Tonga), Apia (Samoa), Phoenix Islands (Kiribati), Fakaofo (Tokelau)"),
    ("+14:00", "Kiritimati / Line Islands (Kiribati)"),
]


def pc_utc_offset_minutes():
    """This PC's current UTC offset in minutes (daylight saving time included)."""
    off = datetime.datetime.now().astimezone().utcoffset()
    return int(off.total_seconds() // 60) if off is not None else 0


def parse_offset(text):
    """'+05:30' -> 330, '-03:00' -> -180, '±00:00' -> 0"""
    if text.startswith("±"):
        return 0
    sign = -1 if text[0] == "-" else 1
    hours, minutes = text[1:].split(":")
    return sign * (int(hours) * 60 + int(minutes))


def format_offset(minutes):
    if minutes == 0:
        return "±00:00"
    a = abs(minutes)
    return f"{'+' if minutes > 0 else '-'}{a // 60:02d}:{a % 60:02d}"


def local_boss_time(utc_hour, offset_minutes):
    """Boss start (UTC hour) -> 'HH:MM' on a clock that is offset_minutes ahead of UTC."""
    total = (utc_hour * 60 + offset_minutes) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"



def python_exe():
    """python.exe (not pythonw.exe), so the bot's printed log can be read."""
    exe = sys.executable
    if exe.lower().endswith("pythonw.exe"):
        cand = exe[:-len("pythonw.exe")] + "python.exe"
        if os.path.isfile(cand):
            return cand
    return exe


def read_version():
    """The version written in the VERSION file next to gui.py (one line, like 1.1.0). 'dev' when there is no such file."""
    try:
        with open(os.path.join(HERE, "VERSION"), "r", encoding="utf-8") as f:
            text = f.readline().strip()
        return text if re.match(r"^\d+\.\d+\.\d+", text) else "dev"
    except OSError:
        return "dev"


VERSION = read_version()               # shown in "Copy diagnostics"


def pythonw_exe():
    """pythonw.exe of the Python that runs this window (no console)."""
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        cand = exe[:-len("python.exe")] + "pythonw.exe"
        if os.path.isfile(cand):
            return cand
    return exe


def relaunch_command():
    """What Windows runs when the taskbar button of this window was pinned and is clicked: launcher.py (it updates first) when it
    sits next to the app folder, otherwise gui.py."""
    launcher = os.path.abspath(os.path.join(HERE, os.pardir, "launcher.py"))
    target = launcher if os.path.isfile(launcher) else os.path.abspath(__file__)
    return f'"{pythonw_exe()}" "{target}"'


def set_taskbar_identity(hwnd, icon):
    """Windows only. Tells the taskbar who this window is: its own id, the command that starts it again, the mask as its icon
    and its name. Without these, pinning the button creates a pin that starts a bare pythonw.exe and shows Python's icon.
    Returns True when every property was stored."""
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16), ("Data3", ctypes.c_uint16), ("Data4", ctypes.c_ubyte * 8)]

    class PROPERTYKEY(ctypes.Structure):
        _fields_ = [("fmtid", GUID), ("pid", ctypes.c_uint32)]

    class PROPVARIANT(ctypes.Structure):                       # 24 bytes on 64-bit Windows: type, 3 reserved words, 16-byte union
        _fields_ = [("vt", ctypes.c_uint16), ("r1", ctypes.c_uint16), ("r2", ctypes.c_uint16), ("r3", ctypes.c_uint16),
                    ("ptr", ctypes.c_void_p), ("pad", ctypes.c_void_p)]

    shell32, shlwapi, ole32 = ctypes.windll.shell32, ctypes.windll.shlwapi, ctypes.windll.ole32
    ole32.CLSIDFromString.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p]
    shell32.SHGetPropertyStoreForWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p]
    shell32.SHGetPropertyStoreForWindow.restype = ctypes.c_long
    shlwapi.SHStrDupW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p]
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    iid, fmtid = GUID(), GUID()
    ole32.CLSIDFromString("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}", ctypes.byref(iid))      # IPropertyStore
    ole32.CLSIDFromString("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}", ctypes.byref(fmtid))    # System.AppUserModel.*
    store = ctypes.c_void_p()
    if shell32.SHGetPropertyStoreForWindow(hwnd, ctypes.byref(iid), ctypes.byref(store)) != 0 or not store.value:
        return False
    vtable = ctypes.cast(ctypes.cast(store.value, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    set_value = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))(vtable[6])
    commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtable[7])
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
    ok = True
    try:
        for pid, text in ((5, APP_ID), (2, relaunch_command()), (3, f"{icon},0"), (4, WINDOW_TITLE)):   # id, command, icon, name
            text_ptr = ctypes.c_void_p()
            shlwapi.SHStrDupW(text, ctypes.byref(text_ptr))
            value = PROPVARIANT()
            value.vt = 31                                      # VT_LPWSTR
            value.ptr = text_ptr.value
            ok = set_value(store, ctypes.byref(PROPERTYKEY(fmtid, pid)), ctypes.byref(value)) == 0 and ok
            ole32.CoTaskMemFree(text_ptr)
        ok = commit(store) == 0 and ok
    finally:
        release(store)
    return ok


def find_icon():
    for name in ICON_NAMES:
        for folder in (HERE, os.path.join(HERE, "assets")):
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                return path
    return None


def find_background():
    for name in BG_IMAGES:
        path = os.path.join(HERE, name)
        if os.path.isfile(path):
            return path
    return None


def fmt_duration(seconds):
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


SHORT_STAMP = re.compile(r"^\[\d{4}-\d{2}-\d{2} (\d{2}:\d{2}:\d{2})\]")      # [2026-11-04 10:00:02] -> [10:00:02] (bot_log.txt keeps the date)
STAMP_RE = re.compile(r"^(\[[^\]]*\]\s*)?(.*)$", re.S)


# ---- log colours: errors red, warnings orange, everything else white
_ERROR_RE = re.compile(r"Could not find MuMu|Could not connect|Could not take a screenshot|No config called|Config '.*' not found|"
                       r"is not valid|Bad World Boss|needs pillow|cannot return to|exit code [1-9]|"
                       r"Cannot read the screen for 5 minutes|adb.exe could not be started|MuMu Player resolution is|adb did not answer|"
                       r"was not found next to bot.py", re.I)
_WARN_RE = re.compile(r"WARNING|unknown screen|did not open|did not start|not recognised|Pause menu (did not open|still not open)|"
                      r"skipped|adb said:|Could not read|could not be read|Friendly Reminder|giving up|does not start|"
                      r"Windows OCR said|could not read the cards|does not recognise|Cannot read the screen for \d+ s|Could not start adb.exe|"
                      r"Lost the connection to MuMu Player", re.I)


def classify_line(text, in_traceback=False):
    """'error' | 'warn' | 'info' for one line of the bot's output. in_traceback: the previous line was part of a Python traceback."""
    s = text.strip()
    if in_traceback and (text.startswith(" ") or re.match(r"^\w*(Error|Exception)\b", s)):
        return "error"
    if s.startswith("Traceback") or re.match(r"^\w*(Error|Exception)\b", s) or _ERROR_RE.search(s):
        return "error"
    if _WARN_RE.search(s):
        return "warn"
    return "info"


def parse_ready(out):
    """Read the output of 'bot.py check' -> {'adb': bool, 'mumu': bool, 'res': bool} (is each part ready?). All None when the
    check could not run at all (no output, a Python error, a config file problem)."""
    low = out.lower()
    if not low.strip() or low.lstrip().startswith("error") or "naruto_config" in low or "config '" in low:
        return {"adb": None, "mumu": None, "res": None}            # the check itself could not run: say so, do not blame MuMu
    ran = "traceback" not in low
    adb_ok = ran and "could not find mumu's adb.exe" not in low
    mumu_ok = adb_ok and "connected to" in low and "could not connect" not in low
    sizes = re.findall(r"(?:Physical|Override) size:\s*(\d+)x(\d+)", out)
    res_ok = bool(sizes) and sorted(int(v) for v in sizes[-1]) == [1080, 1920]
    return {"adb": adb_ok, "mumu": mumu_ok, "res": res_ok}


class Tooltip:
    """A small hint box that appears when the mouse rests on a widget."""

    def __init__(self, widget, text, delay=450):
        self.widget, self.text, self.delay = widget, text, delay
        self.tip = None
        self._job = None
        widget.bind("<Enter>", self._enter, add="+")
        widget.bind("<Leave>", self._leave, add="+")
        widget.bind("<ButtonPress>", self._leave, add="+")

    def _enter(self, _event=None):
        self._cancel()
        self._job = self.widget.after(self.delay, self._show)

    def _leave(self, _event=None):
        self._cancel()
        self._hide()

    def _cancel(self):
        if self._job is not None:
            self.widget.after_cancel(self._job)
            self._job = None

    def _show(self):
        self._job = None
        if self.tip is not None or not self.text:
            return
        x = self.widget.winfo_rootx() + 14
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self.tip, text=self.text, bg="#1a1a1a", fg=WHITE, relief="solid", bd=1, font=(FONT, 9), justify="left",
                 wraplength=330, padx=8, pady=5).pack()

    def _hide(self):
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None


class RageClicker:
    """Windows only: the RAGE AUTO CLICKER. F6, read from anywhere (even when another window has the focus), switches it on and off.
    While it is on it left-clicks at the current mouse position about 3 times a second: every gap is 1/3 s plus or minus a random
    0.15 s and every click is held for a random 20-60 ms. It never clicks while the mouse is over one of this program's windows
    (it would press its own buttons). poll() does one pass, so it can be driven step by step; run() calls it 100 times a second in a thread."""
    VK_F6 = 0x75
    GAP, JITTER = 1 / 3, 0.15

    class Point(ctypes.Structure):
        _fields_ = [("x", ctypes.c_int32), ("y", ctypes.c_int32)]

    def __init__(self, user32):
        self.user32 = user32
        self.active = False
        self.blocked = False                   # on, but the mouse is over this window: nothing is clicked
        self.clicks = 0                        # clicks since F6 was pressed
        self.version = 0                       # raised on every change the window has to show
        self._was_down = False                 # F6 was down on the previous pass (a held key counts once)
        self._next_click = 0.0
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=0.5)

    def _run(self):
        while not self._stop.is_set():
            try:
                self.poll(time.time())
            except Exception:                                   # noqa: BLE001  a failing Win32 call must not end F6 for the session
                time.sleep(1)
            time.sleep(0.01)

    def poll(self, now):
        down = bool(self.user32.GetAsyncKeyState(self.VK_F6) & 0x8000)
        if down and not self._was_down:                         # F6 was just pressed
            self.active = not self.active
            self.clicks, self.blocked, self._next_click = 0, False, now
            self.version += 1
        self._was_down = down
        if not self.active or now < self._next_click:
            return
        over = self._over_window()
        if over != self.blocked:
            self.blocked = over
            self.version += 1
        if not over:
            self._click()
            self.clicks += 1
        due = self._next_click                                  # count from the moment it was due, not from the late poll: 3 a second on average
        self._next_click = (due if now - due < 0.1 else now) + self.GAP + random.uniform(-self.JITTER, self.JITTER)

    def _over_window(self):
        """True when the topmost window under the mouse belongs to this program (the main window, Help, Time zones...): a click there
        would press our own buttons. A window of another program covering ours does not count."""
        point = self.Point()
        self.user32.GetCursorPos(ctypes.byref(point))
        under = self.user32.WindowFromPoint(point)              # the window shown at that spot (a child control or a top-level window)
        if not under:
            return False
        root = self.user32.GetAncestor(under, 2) or under       # 2 = GA_ROOT: the top-level window that contains it
        pid = ctypes.c_uint32()
        self.user32.GetWindowThreadProcessId(root, ctypes.byref(pid))
        return pid.value == os.getpid()

    def _click(self):
        self.user32.mouse_event(0x0002, 0, 0, 0, 0)             # left button down
        try:
            time.sleep(random.uniform(0.02, 0.06))
        finally:
            self.user32.mouse_event(0x0004, 0, 0, 0, 0)         # left button up (always, even if the sleep is interrupted)


class DonateButton(tk.Frame):
    """"$ Donate": a gold dollar sign and white text on a dark button with a gold border. Click, Enter or Space opens the Ko-fi page."""

    def __init__(self, master, command):
        super().__init__(master, bg=GOLD_BG, highlightthickness=2, highlightbackground=GOLD_DIM, highlightcolor=CYAN,
                         takefocus=True, cursor="hand2")
        self.dollar = tk.Label(self, text="$", bg=GOLD_BG, fg=GOLD, font=(FONT, 12, "bold"))
        self.dollar.pack(side="left", padx=(8, 2))
        self.text = tk.Label(self, text="Donate", bg=GOLD_BG, fg=WHITE, font=(FONT, 9, "bold"))
        self.text.pack(side="left", padx=(0, 8), pady=2)
        for widget in (self, self.dollar, self.text):
            widget.bind("<Button-1>", lambda e: command(), add="+")
            widget.bind("<Enter>", lambda e: self._paint(GOLD_HOVER), add="+")
            widget.bind("<Leave>", lambda e: self._paint(GOLD_BG), add="+")
        self.bind("<Return>", lambda e: command())
        self.bind("<space>", lambda e: command())

    def _paint(self, color):
        for widget in (self, self.dollar, self.text):
            widget.configure(bg=color)


class DiscordButton(tk.Frame):
    """'Discord': the same shape as Donate in Discord's blurple, with a small drawing of the Discord logo (a rounded body with two eyes)
    instead of the $. Click, Enter or Space opens the invite."""

    def __init__(self, master, command):
        super().__init__(master, bg=DISCORD_BG, highlightthickness=2, highlightbackground=DISCORD_DIM, highlightcolor=CYAN,
                         takefocus=True, cursor="hand2")
        self.icon = tk.Canvas(self, width=20, height=14, bg=DISCORD_BG, highlightthickness=0, bd=0)
        self.icon.create_polygon(2, 3, 6, 1, 8.5, 2.2, 11.5, 2.2, 14, 1, 18, 3, 19.5, 10, 15.5, 12.5, 14.2, 10.8, 5.8, 10.8,
                                 4.5, 12.5, 0.5, 10, fill=DISCORD, outline=DISCORD, smooth=True, tags="logo")
        self.icon.create_oval(5, 5, 8, 8, fill=DISCORD_BG, outline=DISCORD_BG, tags="eye")
        self.icon.create_oval(12, 5, 15, 8, fill=DISCORD_BG, outline=DISCORD_BG, tags="eye")
        self.icon.pack(side="left", padx=(8, 3), pady=2)
        self.text = tk.Label(self, text="Discord", bg=DISCORD_BG, fg=WHITE, font=(FONT, 9, "bold"))
        self.text.pack(side="left", padx=(0, 8), pady=2)
        for widget in (self, self.icon, self.text):
            widget.bind("<Button-1>", lambda e: command(), add="+")
            widget.bind("<Enter>", lambda e: self._paint(DISCORD_HOVER), add="+")
            widget.bind("<Leave>", lambda e: self._paint(DISCORD_BG), add="+")
        self.bind("<Return>", lambda e: command())
        self.bind("<space>", lambda e: command())

    def _paint(self, color):
        for widget in (self, self.icon, self.text):
            widget.configure(bg=color)
        self.icon.itemconfigure("eye", fill=color, outline=color)         # the eyes are holes: they follow the background


class LogView(tk.Canvas):
    """Log drawn straight on a canvas, over the dimmed Anbu mask, one line at a time so that errors can be red and warnings
    orange. The mouse wheel scrolls back through the history."""
    PAD = 10
    MAX_LINES = 1500                   # lines kept in memory (an all-night run prints a lot)
    SHOWN_LINES = 400                  # newest lines taken into account when drawing
    COLORS = {"info": LOG_FG, "warn": ORANGE, "error": ERROR_FG}

    def __init__(self, master, image_path, on_scroll=None):
        super().__init__(master, bg=BLACK, highlightthickness=1, highlightbackground=EDGE, bd=0)
        self.entries = []              # (id, text, kind)
        self._next_id = 0
        self.offset = 0                # 0 = following the newest line; > 0 = scrolled back (pixels)
        self.on_scroll = on_scroll     # called with True when the view is scrolled back, False when it follows the newest line
        self.w = self.h = 0
        self.src = None
        self._photo = None
        self._after = None
        self._heights = {}             # (id, width) -> height of that line in pixels
        self.problems_only = False     # True: only warnings and errors are drawn
        self._last_base = None         # the last line without its time, to fold identical lines into one
        self._repeat = 0
        self.font = (FONT, 10)
        self._line = None
        if Image is not None and image_path:
            try:
                img = Image.open(image_path).convert("RGB")
                self.src = ImageEnhance.Brightness(img).enhance(BG_DIM)
            except Exception:          # noqa: BLE001
                self.src = None
        self.bind("<Configure>", self._on_resize)
        self.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self._wheel))
        self.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))

    # ---- measuring and drawing
    def _line_height(self):
        if self._line is None:
            try:
                self._line = tkfont.Font(font=self.font).metrics("linespace")
            except Exception:          # noqa: BLE001
                self._line = 17
        return self._line

    def _measure(self, entry, width):
        key = (entry[0], width)
        h = self._heights.get(key)
        if h is None:
            if not entry[1]:
                h = self._line_height()
            else:
                item = self.create_text(0, 0, anchor="nw", text=entry[1], font=self.font, width=width)
                box = self.bbox(item)
                self.delete(item)
                h = (box[3] - box[1]) if box else self._line_height()
            self._heights[key] = h
        return h

    def _on_resize(self, event):
        self.w, self.h = event.width, event.height
        self._heights.clear()
        self._render()
        if self._after:
            self.after_cancel(self._after)
        self._after = self.after(60, self._draw_background)     # re-scaling the picture while dragging the window edge is slow

    def _draw_background(self):
        self._after = None
        self.delete("bg")
        if self.src is None or self.w < 50 or self.h < 50:
            return
        iw, ih = self.src.size
        scale = min(self.w / iw, self.h / ih)
        size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
        self._photo = ImageTk.PhotoImage(self.src.resize(size, RESAMPLE))
        self.create_image(self.w // 2, self.h // 2, image=self._photo, tags="bg")
        self.tag_lower("bg")

    def _render(self):
        self.delete("txt")
        if self.w < 60 or self.h < 40:
            return
        width = self.w - 2 * self.PAD
        shown = self._visible()[-self.SHOWN_LINES:]
        if not shown and self.problems_only:
            self.create_text(self.w // 2, self.h // 2, text="No warnings or errors.", fill=LOG_FG, font=self.font, tags="txt")
        heights = [self._measure(e, width) for e in shown]
        room = max(0, sum(heights) - (self.h - 2 * self.PAD))
        self.offset = min(max(self.offset, 0), room)
        y = self.h - self.PAD + self.offset                     # bottom edge of the newest line
        for entry, height in zip(reversed(shown), reversed(heights)):
            top = y - height
            if y > -4 and top < self.h + 4:                     # only the lines that are on screen are drawn
                self.create_text(self.PAD + 1, y + 1, anchor="sw", text=entry[1], fill=BLACK, font=self.font, width=width, tags="txt")
                self.create_text(self.PAD, y, anchor="sw", text=entry[1], fill=self.COLORS[entry[2]], font=self.font,
                                 width=width, tags="txt")
            y = top
        if self.on_scroll is not None:
            self.on_scroll(self.offset > 0)

    def _wheel(self, event):
        self.offset += int(event.delta / 120 * 60)
        self._render()

    def _visible(self):
        return [e for e in self.entries if e[2] != "info"] if self.problems_only else self.entries

    # ---- API
    def add(self, text, kind="info"):
        self.add_many([(text, kind)])

    def add_many(self, chunks):
        """chunks: strings (shown as information) or (text, kind) pairs; a chunk may hold several lines.
        A line identical to the one before it (apart from its time) is folded into it: "... x12"."""
        added = []
        for chunk in chunks:
            text, kind = chunk if isinstance(chunk, tuple) else (chunk, "info")
            for line in text.rstrip("\n").split("\n"):
                stamp, base = STAMP_RE.match(line).groups()
                stamp = stamp or ""
                if line.strip() and self.entries and base == self._last_base and kind == self.entries[-1][2]:
                    self._repeat += 1
                    self._next_id += 1
                    self.entries[-1] = (self._next_id, f"{stamp}{base} \u00d7{self._repeat}", kind)      # the same line again: x2, x3 ...
                    continue
                self._next_id += 1
                entry = (self._next_id, line, kind)
                self.entries.append(entry)
                added.append(entry)
                self._last_base, self._repeat = base, 1
        if len(self.entries) > self.MAX_LINES:
            del self.entries[:len(self.entries) - self.MAX_LINES]
            oldest = self.entries[0][0]                          # forget the heights of the lines that were dropped
            self._heights = {k: v for k, v in self._heights.items() if k[0] >= oldest}
        if self.offset > 0 and self.w >= 60:                    # reading old lines: keep them where they are
            width = self.w - 2 * self.PAD
            self.offset += sum(self._measure(e, width) for e in added if not self.problems_only or e[2] != "info")
        self._render()

    def set_problems_only(self, flag):
        self.problems_only = bool(flag)
        self.offset = 0
        self._render()

    def clear(self):
        self.entries = []
        self._heights.clear()
        self._last_base, self._repeat = None, 0
        self.offset = 0
        self._render()

    def jump_to_latest(self):
        self.offset = 0
        self._render()

    def recent_text(self, count=50):
        return "\n".join(e[1] for e in self.entries[-count:])


class App(tk.Tk):
    def __init__(self):
        if IS_WINDOWS:
            try:                                                # own taskbar identity, so the button shows our icon and not python's
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
            except Exception:                                   # noqa: BLE001
                pass
        super().__init__()
        self.title(WINDOW_TITLE)
        icon = find_icon()
        if icon:
            try:
                self.iconbitmap(default=icon)                   # title bar, taskbar and the Help / Time zones windows
            except tk.TclError:                                 # not Windows, or not a valid .ico: keep the default icon
                pass
        w = min(1100, self.winfo_screenwidth() - 60)        # never bigger than the screen
        h = min(740, self.winfo_screenheight() - 100)
        self.geometry(f"{w}x{h}+30+30")
        self.minsize(990, 560)
        self.configure(bg=BLACK)
        self.proc = None
        self.reader = None
        self.help_win = None
        self.utc_win = None
        self.started = time.time()                          # for the "Up" box
        self.lines = queue.Queue()
        self.lockables = []                                 # everything that is disabled while the bot runs
        self.selected = None                                # the mode that START will run
        self.mode_rows = []
        # what the status box shows
        self.state = "idle"                                 # idle | running | error
        self.running_name = ""
        self.run_started = 0.0
        self.wins = self.fails = 0
        self.in_wb = False
        self.run_boss_times = []
        self.run_warn = False
        self.run_summary = ""
        self.last_run = ""
        self.error_text = ""
        self.error_lines = []
        self.in_traceback = False
        self.stopping = False
        self._sub_count = -1                                    # how many extra status lines are packed (-1 = none yet)
        self.rage = None                                        # the RageClicker (Windows only)
        self._rage_seen = -1
        # "is the emulator ready?" line
        self.ready = {"mumu": None, "adb": None, "res": None}
        self.ready_out = ""                                     # the last 'bot.py check' output, for the diagnostics
        self.ready_q = queue.Queue()
        self.ready_busy = False
        self._build()
        self._refresh_summary()
        self._refresh_status()
        self._refresh_ready()
        self._update_controls()
        if IS_WINDOWS and icon:
            try:
                self.update_idletasks()
                set_taskbar_identity(int(self.wm_frame(), 16), icon)       # a pinned taskbar button keeps the mask and the right command
            except Exception:                                   # noqa: BLE001
                pass
        if IS_WINDOWS:
            try:
                self.update_idletasks()
                self.rage = RageClicker(ctypes.windll.user32)
                self.rage.start()
            except Exception:                                   # noqa: BLE001
                self.rage = None
        self._refresh_rage()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind("<Escape>", lambda e: self.stop())
        self.bind("<Control-Return>", lambda e: self.start_selected())
        self.bind("<F1>", lambda e: self.show_help())
        self.bind("<Control-l>", lambda e: self.log_view.clear())
        self.after(100, self.pump_log)
        self._tick()
        self.after(800, self._check_ready)
        if not os.path.isfile(BOT):
            messagebox.showerror("bot.py not found", f"Put gui.py in the same folder as bot.py.\n\nLooked for:\n{BOT}")

    # ------------------------------------------------------- small widget helpers
    @staticmethod
    def _hover(widget, normal, over):
        widget.bind("<Enter>", lambda e: widget.configure(bg=over) if str(widget["state"]) == "normal" else None, add="+")
        widget.bind("<Leave>", lambda e: widget.configure(bg=normal), add="+")

    def _button(self, parent, text, command, size=11, pady=6):
        """Dark grey button, white text, thin cyan border; a bright outline shows which control has the keyboard."""
        b = tk.Button(parent, text=text, command=command, bg="#0d0d0d", fg=WHITE, activebackground=HOVER,
                      activeforeground=WHITE, disabledforeground=MUTED, relief="flat", bd=0,
                      font=(FONT, size, "bold"), cursor="hand2", pady=pady, takefocus=True,
                      highlightthickness=2, highlightbackground=CYAN_DIM, highlightcolor=CYAN)
        b.bind("<Return>", lambda e: b.invoke())
        self._hover(b, "#0d0d0d", HOVER)
        self.lockables.append(b)
        return b

    def _small_button(self, parent, text, command, width=None):
        look = dict(bg="#0d0d0d", fg=WHITE, activebackground=HOVER, activeforeground=WHITE, disabledforeground=MUTED,
                    relief="flat", bd=0, font=(FONT, 9), cursor="hand2", pady=2, takefocus=True,
                    highlightthickness=2, highlightbackground=CYAN_DIM, highlightcolor=CYAN)
        if width:
            look["width"] = width
        b = tk.Button(parent, text=text, command=command, **look)
        b.bind("<Return>", lambda e: b.invoke())
        self._hover(b, "#0d0d0d", HOVER)
        return b

    def _check(self, parent, text, var):
        c = tk.Checkbutton(parent, text=text, variable=var, bg=CARD, fg=WHITE, selectcolor=BLACK,
                           activebackground=CARD, activeforeground=WHITE, disabledforeground=MUTED,
                           font=(FONT, 10), cursor="hand2", anchor="w", bd=0, takefocus=True,
                           highlightthickness=2, highlightbackground=CARD, highlightcolor=CYAN)
        self.lockables.append(c)
        return c

    @staticmethod
    def _card(parent):
        return tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE)

    @staticmethod
    def _section(parent, text):
        tk.Label(parent, text=text, bg=BLACK, fg=CYAN, font=(FONT, 10, "bold")).pack(anchor="w", pady=(10, 2))

    # --------------------------------------------------------------------- layout
    def _build(self):
        left = tk.Frame(self, bg=BLACK, width=LEFT_W)
        left.pack(side="left", fill="y", padx=(14, 7), pady=14)
        left.pack_propagate(False)
        self._build_controls(left)

        # --- scrollable area: the options, then the modes, then the tools
        holder = tk.Frame(left, bg=BLACK)
        holder.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(holder, bg=BLACK, highlightthickness=0)
        bar = tk.Scrollbar(holder, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(self.canvas, bg=BLACK)
        win = self.canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(win, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

        self._section(inner, "> options")
        self._build_wb(inner)
        self._build_spam(inner)
        self._section(inner, "> mode")
        tk.Label(inner, text="Click a mode to see what to open in the game first.", bg=BLACK, fg=WHITE, font=(FONT, 9)).pack(
            anchor="w", pady=(0, 2))
        for mode in MODES:
            self._build_mode(inner, mode)
        self._build_tools(inner)

        right = tk.Frame(self, bg=BLACK)
        right.pack(side="right", fill="both", expand=True, padx=(7, 14), pady=14)
        self._build_log(right)

    def _build_controls(self, left):
        """Pinned at the top (never scrolls away): title, START / STOP, summary of the next run, status, readiness line."""
        tk.Label(left, text=HEADER, bg=BLACK, fg=CYAN, font=(FONT, 18, "bold")).pack(anchor="w")
        tk.Label(left, text=WATERMARK, bg=BLACK, fg=WATERMARK_FG, font=(FONT, 8)).pack(anchor="w", pady=(0, 8))

        row = tk.Frame(left, bg=BLACK, height=50)
        row.pack(fill="x", pady=(0, 6))
        row.pack_propagate(False)
        row.grid_propagate(False)
        row.grid_columnconfigure(0, weight=3)
        row.grid_columnconfigure(1, weight=2)
        row.grid_rowconfigure(0, weight=1)
        self.start_btn = tk.Button(row, text=f"{SYM_RUN} START", command=self.start_selected, state="disabled", bg="#0d0d0d",
                                   fg=WHITE, activebackground=HOVER, activeforeground=WHITE, disabledforeground=MUTED,
                                   relief="flat", bd=0, font=(FONT, 14, "bold"), cursor="hand2", takefocus=True,
                                   highlightthickness=2, highlightbackground=CYAN_DIM, highlightcolor=CYAN)
        self.start_btn.bind("<Return>", lambda e: self.start_btn.invoke())
        self.start_btn.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        Tooltip(self.start_btn, "Runs the selected mode with the options above (Ctrl+Enter).")
        self.stop_btn = tk.Button(row, text=f"{SYM_STOP} STOP (Esc)", command=self.stop, state="disabled", bg=MASK_RED_DIM,
                                  fg="#b08a8e", activebackground=MASK_RED_HOVER, activeforeground=WHITE,
                                  disabledforeground="#b08a8e", relief="flat", bd=0, font=(FONT, 12, "bold"), cursor="hand2",
                                  takefocus=True, highlightthickness=2, highlightbackground=MASK_RED_DIM, highlightcolor=CYAN)
        self.stop_btn.bind("<Return>", lambda e: self.stop_btn.invoke())
        self.stop_btn.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        # thin bar: the Rage auto clicker, switched only with F6 (Windows only; hidden elsewhere)
        self.rage_bar = tk.Label(left, text=RAGE_IDLE, bg="#0d0d0d", fg="#b0b0b0", font=(FONT, 8, "bold"), pady=2,
                                 highlightthickness=1, highlightbackground=CYAN_DIM)
        if IS_WINDOWS:
            self.rage_bar.pack(fill="x", pady=(0, 6))
        Tooltip(self.rage_bar, RAGE_TIP)

        self.summary = tk.Label(left, text=" ", bg=BLACK, fg=WHITE, font=(FONT, 9), anchor="w", justify="left",
                                wraplength=LEFT_W - 10, height=2)
        self.summary.pack(fill="x", pady=(0, 4))

        box = tk.Frame(left, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        box.pack(fill="x", pady=(0, 6))
        self.status_main = tk.Label(box, text=" ", bg=CARD, fg=WHITE, font=(FONT, 10, "bold"), anchor="w", justify="left",
                                    wraplength=LEFT_W - 30)
        self.status_main.pack(fill="x", padx=8, pady=(6, 0))
        self.status_sub1 = tk.Label(box, text=" ", bg=CARD, fg=WHITE, font=(FONT, 9), anchor="w", justify="left",
                                    wraplength=LEFT_W - 40)        # the extra lines are packed by _refresh_status
        self.status_sub2 = tk.Label(box, text=" ", bg=CARD, fg=WHITE, font=(FONT, 9), anchor="w", justify="left",
                                    wraplength=LEFT_W - 40)

        ready = tk.Frame(left, bg=BLACK)
        ready.pack(fill="x", pady=(0, 4))
        self.ready_frame = ready
        self.ready_labels = {}
        for key, name in (("mumu", "MuMu"), ("adb", "ADB"), ("res", "1920x1080")):
            lb = tk.Label(ready, text=name, bg=BLACK, fg=WHITE, font=(FONT, 9))
            lb.pack(side="left", padx=(0, 10))
            self.ready_labels[key] = (lb, name)
        self.recheck_btn = self._small_button(ready, "Recheck", self._check_ready)
        self.recheck_btn.pack(side="right")
        Tooltip(self.recheck_btn, "Asks the emulator again: is MuMu connected, was adb.exe found, is the screen 1920x1080?")
        # when a check fails: what is wrong and a link that helps (packed under the line above only then)
        self.help_row = tk.Frame(left, bg=BLACK)
        self.help_label = tk.Label(self.help_row, text=" ", bg=BLACK, fg=ERROR_FG, font=(FONT, 9), anchor="w", justify="left",
                                   wraplength=LEFT_W - 190)
        self.help_label.pack(side="left", fill="x", expand=True)
        self.help_url = URL_MUMU
        self.help_btn = self._small_button(self.help_row, "Get MuMu Player", lambda: webbrowser.open(self.help_url))
        self.help_btn.pack(side="right")
        self.help_tip = Tooltip(self.help_btn, URL_MUMU)
        self.help_shown = False

    def _switch(self, parent, title, var):
        """The ON / OFF button of every option: grey while OFF, blue with white text while ON (the same look everywhere)."""
        text = tk.StringVar()
        btn = tk.Checkbutton(parent, textvariable=text, variable=var, indicatoron=0, bg=SWITCH_OFF, fg=SWITCH_OFF_FG,
                             selectcolor=SWITCH_ON, activebackground="#1b1b1b", activeforeground=WHITE,
                             disabledforeground=MUTED, relief="flat", bd=0, font=(FONT, 10, "bold"), cursor="hand2", pady=6,
                             takefocus=True, highlightthickness=2, highlightbackground=EDGE, highlightcolor=CYAN)

        def refresh(*_args):
            on = bool(var.get())
            text.set(f"{title}:  {'ON' if on else 'OFF'}")
            btn.configure(fg=WHITE if on else SWITCH_OFF_FG, activebackground=SWITCH_ON_HOVER if on else "#1b1b1b")
        var.trace_add("write", refresh)
        refresh()
        self.lockables.append(btn)
        return btn

    def _build_wb(self, parent):
        """The World Boss option, valid for every mode: one ON / OFF button (ON opens the settings below it), the Boss 1 / Boss 2
        times (pre-filled for this PC's time zone, the bot works on the PC clock) and the place to go back to afterwards."""
        card = self._card(parent)
        card.pack(fill="x", pady=4, padx=(0, 4))
        self.wb_var = tk.BooleanVar(value=False)                 # always OFF when the window opens
        self.wb_open = False
        self._switch(card, WB_TITLE, self.wb_var).pack(fill="x", padx=8, pady=8)

        self.wb_frame = tk.Frame(card, bg=CARD)                  # the details; packed while the button is ON
        tk.Label(self.wb_frame, text=WB_ATTENTION, bg=CARD, fg=ORANGE, font=(FONT, 9, "bold"), justify="left",
                 wraplength=WRAP).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))
        tk.Label(self.wb_frame, text=WB_TIMES, bg=CARD, fg=WHITE, font=(FONT, 9, "bold"), justify="left",
                 wraplength=WRAP).grid(row=1, column=0, columnspan=4, sticky="w", pady=(0, 4))
        offset = pc_utc_offset_minutes()
        digits = (self.register(self._two_digits), "%P")           # only digits, at most two
        self.boss_h, self.boss_m = [], []
        for i, utc_hour in enumerate(BOSS_UTC):                     # pre-filled: the boss's UTC time on THIS PC's clock
            hh, mm = local_boss_time(utc_hour, offset).split(":")
            self.boss_h.append(tk.StringVar(value=hh))
            self.boss_m.append(tk.StringVar(value=mm))
            tk.Label(self.wb_frame, text=f"Boss {i + 1}", bg=CARD, fg=WHITE, font=(FONT, 10)).grid(
                row=i + 2, column=0, sticky="w", pady=2)
            for col, var in ((1, self.boss_h[i]), (3, self.boss_m[i])):
                entry = tk.Entry(self.wb_frame, textvariable=var, width=3, justify="center", font=(FONT, 12),
                                 bg="#111111", fg=WHITE, insertbackground=WHITE, disabledbackground=CARD,
                                 disabledforeground=MUTED, relief="flat", highlightthickness=2,
                                 highlightbackground=CYAN_DIM, highlightcolor=CYAN, validate="key", validatecommand=digits)
                entry.grid(row=i + 2, column=col, sticky="w", padx=(10, 0) if col == 1 else (0, 0), pady=2)
                self.lockables.append(entry)
                var.trace_add("write", lambda *_a: self._refresh_summary())
            tk.Label(self.wb_frame, text=":", bg=CARD, fg=WHITE, font=(FONT, 12, "bold")).grid(
                row=i + 2, column=2, padx=3)
        tk.Label(self.wb_frame, text="Hour box, minutes box. Leave a boss empty to skip it.", bg=CARD, fg=WHITE,
                 font=(FONT, 9), justify="left", wraplength=WRAP).grid(row=4, column=0, columnspan=4, sticky="w", pady=(4, 0))
        note = tk.Frame(self.wb_frame, bg=CARD)
        note.grid(row=5, column=0, columnspan=4, sticky="we", pady=(6, 0))
        tk.Label(note, justify="left", wraplength=WRAP - 120, bg=CARD, fg=WHITE, font=(FONT, 9), anchor="w",
                 text=("In-game boss times: 12:00 and 20:00 UTC. Convert them to your PC time. "
                       f"Pre-filled for this PC (UTC{format_offset(offset)}).")).pack(side="left", anchor="w")
        tz = self._small_button(note, "Time zones (i)", self.show_utc)
        tz.pack(side="right", anchor="n", padx=(6, 0))
        Tooltip(tz, "A table of UTC time zones and the two boss times on each clock.")

        tk.Label(self.wb_frame, text=WB_BACK, bg=CARD, fg=WHITE, font=(FONT, 9, "bold")).grid(
            row=6, column=0, columnspan=4, sticky="w", pady=(10, 2))
        self.wb_return = tk.StringVar(value="cultivation")
        self.wb_return.trace_add("write", lambda *_a: self._refresh_summary())
        radios = tk.Frame(self.wb_frame, bg=CARD)
        radios.grid(row=7, column=0, columnspan=4, sticky="w")
        for i, (value, label) in enumerate(WB_RETURNS):
            rb = tk.Radiobutton(radios, text=label, variable=self.wb_return, value=value, bg=CARD, fg=WHITE, selectcolor=BLACK,
                                activebackground=CARD, activeforeground=WHITE, disabledforeground=MUTED, font=(FONT, 9),
                                anchor="w", bd=0, cursor="hand2", takefocus=True,
                                highlightthickness=2, highlightbackground=CARD, highlightcolor=CYAN)
            rb.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 10))
            self.lockables.append(rb)

        self.wb_var.trace_add("write", lambda *_a: self._toggle_wb())
        self._toggle_wb()

    def _toggle_wb(self):
        """ON opens the settings under the button, OFF closes them."""
        self.wb_open = bool(self.wb_var.get())
        if self.wb_open:
            self.wb_frame.pack(fill="x", padx=10, pady=(0, 10))
        else:
            self.wb_frame.pack_forget()
        self._refresh_summary()

    def _build_spam(self, parent):
        """Spam Ninja Ultimate: the same ON / OFF button as World Boss. OFF = only the button; ON = what it does plus a red WARNING!
        and the supervise message."""
        card = self._card(parent)
        card.pack(fill="x", pady=4, padx=(0, 4))
        self.spam_var = tk.BooleanVar(value=False)               # always OFF when the window opens
        switch = self._switch(card, SPAM_LABEL, self.spam_var)
        switch.pack(fill="x", padx=8, pady=8)
        Tooltip(switch, SPAM_TIP)
        hint = tk.Label(card, text=SPAM_HINT, bg=CARD, fg=WHITE, font=(FONT, 9), justify="left", wraplength=WRAP)
        warn = tk.Frame(card, bg=CARD)                           # hint and warning show only while the button is ON, like World Boss
        tk.Label(warn, text="WARNING!", bg=CARD, fg=ERROR_FG, font=(FONT, 10, "bold")).pack(anchor="w")
        tk.Label(warn, text=TAPS_WARNING, bg=CARD, fg=ORANGE, font=(FONT, 9, "bold"), justify="left",
                 wraplength=WRAP).pack(anchor="w")

        def changed(*_args):
            if self.spam_var.get():
                hint.pack(anchor="w", padx=10, pady=(0, 4))
                warn.pack(anchor="w", padx=10, pady=(0, 8))
            else:
                hint.pack_forget()
                warn.pack_forget()
            self._refresh_summary()
        self.spam_var.trace_add("write", changed)

    @staticmethod
    def _two_digits(text):
        return text == "" or (text.isdigit() and len(text) <= 2)

    def _build_mode(self, parent, mode):
        """One compact row with only the name. Click (or Up / Down + Enter) selects it: the row opens and shows what to open in the
        game first and what the bot does."""
        row = tk.Frame(parent, bg=CARD, highlightthickness=2, highlightbackground=EDGE, highlightcolor=CYAN, takefocus=True,
                       cursor="hand2")
        row.pack(fill="x", pady=3, padx=(0, 4))
        mark = tk.Label(row, text="\u25cb", bg=CARD, fg=WHITE, font=(FONT, 12), width=2)                  # ○ / ● when selected
        mark.pack(side="left", padx=(6, 0), anchor="n", pady=(4, 0))
        body = tk.Frame(row, bg=CARD)
        body.pack(side="left", fill="x", expand=True, padx=(2, 6), pady=5)
        name = tk.Label(body, text=mode["name"], bg=CARD, fg=WHITE, font=(FONT, 11, "bold"), anchor="w")
        name.pack(fill="x")
        detail = tk.Frame(body, bg=CARD)                                   # packed only while the row is selected
        head1 = tk.Label(detail, text="OPEN FIRST", bg=CARD, fg=CYAN, font=(FONT, 9, "bold"), anchor="w")
        head1.pack(fill="x", pady=(4, 0))
        open_lbl = tk.Label(detail, text=mode["open"], bg=CARD, fg=WHITE, font=(FONT, 9), anchor="w", justify="left",
                            wraplength=WRAP - 40)
        open_lbl.pack(fill="x")
        head2 = tk.Label(detail, text="WHAT IT DOES", bg=CARD, fg=CYAN, font=(FONT, 9, "bold"), anchor="w")
        head2.pack(fill="x", pady=(6, 0))
        tip_lbl = tk.Label(detail, text=mode["tip"], bg=CARD, fg=WHITE, font=(FONT, 9), anchor="w", justify="left",
                           wraplength=WRAP - 40)
        tip_lbl.pack(fill="x")
        parts = [row, mark, body, name, detail, head1, open_lbl, head2, tip_lbl]
        entry = {"mode": mode, "row": row, "mark": mark, "parts": parts, "desc": detail}
        self.mode_rows.append(entry)
        index = len(self.mode_rows) - 1
        for widget in parts:
            widget.bind("<Button-1>", lambda e, m=mode, r=row: (r.focus_set(), self._select_mode(m)), add="+")
        row.bind("<Return>", lambda e, m=mode: self._select_mode(m))
        row.bind("<space>", lambda e, m=mode: self._select_mode(m))
        row.bind("<Up>", lambda e, i=index: self._move_mode(i - 1))
        row.bind("<Down>", lambda e, i=index: self._move_mode(i + 1))

    def _build_tools(self, inner):
        self.tools_open = False
        self.tools_head = self._small_button(inner, f"{SYM_CLOSED} Tools", self._toggle_tools)
        self.tools_head.configure(anchor="w", font=(FONT, 10, "bold"), padx=8, pady=4)
        self.tools_head.pack(fill="x", pady=(10, 2), padx=(0, 4))
        self.tools_body = tk.Frame(inner, bg=BLACK)
        for text, args in TOOLS[:1]:
            b = self._button(self.tools_body, text, lambda t=text, a=args: self._launch_tool(t, a), size=9, pady=4)
            b.pack(fill="x", pady=2, padx=(0, 4))
            Tooltip(b, "Says which screen the bot recognises right now and which mode starts from it. Clicks nothing.")
        diag = self._button(self.tools_body, "Copy diagnostics", self.copy_diagnostics, size=9, pady=4)
        self.lockables.remove(diag)                              # useful exactly when something runs wrong
        diag.pack(fill="x", pady=2, padx=(0, 4))
        Tooltip(diag, "Copies versions, files, the emulator check, your options and the last 50 log lines. Paste them into your message to the developers.")
        for text, args in TOOLS[1:]:
            b = self._button(self.tools_body, text, lambda t=text, a=args: self._launch_tool(t, a), size=9, pady=4)
            b.pack(fill="x", pady=2, padx=(0, 4))

    def _toggle_tools(self):
        self.tools_open = not self.tools_open
        self.tools_head.configure(text=f"{SYM_OPEN if self.tools_open else SYM_CLOSED} Tools")
        if self.tools_open:
            self.tools_body.pack(fill="x", after=self.tools_head)
        else:
            self.tools_body.pack_forget()

    def _build_log(self, right):
        """The log on the right, written over the Anbu mask, with its small tools."""
        head = tk.Frame(right, bg=BLACK)
        head.pack(fill="x")
        tk.Label(head, text="> log", bg=BLACK, fg=CYAN, font=(FONT, 10, "bold")).pack(side="left")
        look = dict(width=11, bg="#0d0d0d", fg=WHITE, relief="flat", font=(FONT, 9), pady=2,
                    highlightthickness=1, highlightbackground=CYAN_DIM)
        self.clock_lbl = tk.Label(head, text="PC --:--:--", **look)        # this PC's local time
        self.clock_lbl.pack(side="left", padx=(10, 0))
        self.uptime_lbl = tk.Label(head, text="Up 00:00:00", **look)       # how long this window has been open
        self.uptime_lbl.pack(side="left", padx=(6, 0))
        donate = DonateButton(head, lambda: webbrowser.open(URL_DONATE))
        donate.pack(side="right")
        Tooltip(donate, "Buy the developers a coffee: opens ko-fi.com/d3l3t3r in your browser.")
        discord = DiscordButton(head, lambda: webbrowser.open(URL_DISCORD))
        discord.pack(side="right", padx=(0, 6))
        Tooltip(discord, "Join the Discord server: opens discord.gg/JVZPZ5DWQZ in your browser.")
        help_btn = self._small_button(head, "Help (F1)", self.show_help, width=10)
        help_btn.pack(side="right", padx=(0, 6))

        tools = tk.Frame(right, bg=BLACK)
        tools.pack(fill="x", pady=(6, 0))
        self.latest_btn = self._small_button(tools, f"{SYM_DOWN} Latest", lambda: self.log_view.jump_to_latest(), width=10)
        self.latest_btn.configure(state="disabled")
        self.latest_btn.pack(side="left")
        Tooltip(self.latest_btn, "Jump to the newest line (the log stops following when you scroll up).")
        self.filter_btn = self._small_button(tools, "Show: all", self._toggle_filter, width=14)
        self.filter_btn.pack(side="left", padx=(6, 0))
        Tooltip(self.filter_btn, "Switches the log between all lines and only the warnings and errors.")
        folder_btn = self._small_button(tools, "Folder", self.open_log_folder, width=9)
        folder_btn.pack(side="left", padx=(6, 0))
        Tooltip(folder_btn, "Opens the folder that holds bot_log.txt.")
        clear_btn = self._small_button(tools, "Clear", lambda: self.log_view.clear(), width=9)
        clear_btn.pack(side="left", padx=(6, 0))
        Tooltip(clear_btn, "Empties the log window (bot_log.txt is not touched). Ctrl+L.")

        self.log_view = LogView(right, find_background(), on_scroll=self._on_log_scroll)
        self.log_view.pack(fill="both", expand=True, pady=(6, 0))
        self.log_view.add("Set the options, click a mode, open the game on the screen it asks for, then press START.\n"
                          "MuMu Player must run at 1920x1080 with the game in English.")

    def _wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _on_log_scroll(self, scrolled):
        self.latest_btn.configure(state="normal" if scrolled else "disabled")

    def _toggle_filter(self):
        problems = not self.log_view.problems_only
        self.log_view.set_problems_only(problems)
        self.filter_btn.configure(text="Show: problems" if problems else "Show: all")

    def copy_diagnostics(self):
        """Put everything the developers ask for into the clipboard: versions, files, emulator check, options, status, the log."""
        def size(name):
            path = os.path.join(HERE, name)
            return f"{os.path.getsize(path)} bytes" if os.path.isfile(path) else "MISSING"
        parts = []
        for key, (_label, name) in self.ready_labels.items():
            parts.append(f"{name} " + ("?" if self.ready[key] is None else ("OK" if self.ready[key] else "NOT READY")))
        mode = self.selected["name"] if self.selected else "none selected"
        wb = (f"ON {self._boss_times_preview()} -> {WB_RETURN_LABEL[self.wb_return.get()]}" if self.wb_var.get() else "OFF")
        status = {"running": f"RUNNING {self.running_name}", "error": f"ERROR ({self.error_text})", "idle": "IDLE"}[self.state]
        lines = [f"ANBU TERMINAL {VERSION} - diagnostics",
                 f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}",
                 f"System: {platform.platform()}",
                 f"Python: {sys.version.split()[0]} ({python_exe()})",
                 f"Folder: {HERE}",
                 f"Files: bot.py {size('bot.py')}, gui.py {size('gui.py')}, naruto_config.txt {size('naruto_config.txt')}, "
                 f"anbu_bg.jpg {size('anbu_bg.jpg')}",
                 "Emulator check: " + ", ".join(parts)]
        lines += ["  " + ln for ln in self.ready_out.strip().split("\n")[-8:] if ln.strip()]
        lines += [f"Mode: {mode} | Spam Ninja Ultimate: {'ON' if self.spam_var.get() else 'OFF'} | World Boss: {wb}",
                  f"Status: {status} | {self.wins} W / {self.fails} L", "",
                  "Last 50 lines of the log:", self.log_view.recent_text(50)]
        text = "\n".join(lines)
        home = os.path.expanduser("~")
        if len(home) > 3:                                        # C:\Users\<name> -> %USERPROFILE% (the same with forward slashes)
            for variant in {home, home.replace("\\", "/")}:
                text = re.sub(re.escape(variant), "%USERPROFILE%", text, flags=re.I)
        self.clipboard_clear()
        self.clipboard_append(text)
        self.log_line("Diagnostics copied to the clipboard (your user folder is hidden): paste them into your message to the developers.")

    def open_log_folder(self):
        try:
            if IS_WINDOWS:
                os.startfile(HERE)                              # noqa: S606 (Windows only)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", HERE])
            else:
                subprocess.Popen(["xdg-open", HERE])
        except Exception as e:                                  # noqa: BLE001
            messagebox.showerror("Open folder", str(e))

    # ------------------------------------------------------------ selecting a mode, summary, status
    def _select_mode(self, mode):
        if self.state == "running":
            return
        self.selected = mode
        for entry in self.mode_rows:
            on = entry["mode"] is mode
            bg = SELECTED if on else CARD
            for widget in entry["parts"]:
                widget.configure(bg=bg)                          # (the two cyan headings only change their background)
            entry["row"].configure(highlightbackground=CYAN_DIM if on else EDGE)
            entry["mark"].configure(text="\u25cf" if on else "\u25cb", fg=CYAN if on else WHITE)
            if on:
                entry["desc"].pack(fill="x")                             # what to open first and what the bot does
            else:
                entry["desc"].pack_forget()
        self._refresh_summary()
        self._update_controls()

    def _move_mode(self, index):
        if 0 <= index < len(self.mode_rows):
            entry = self.mode_rows[index]
            entry["row"].focus_set()
            self._select_mode(entry["mode"])

    def _boss_times_preview(self):
        times = []
        for i in range(2):
            hour, minute = self.boss_h[i].get().strip(), self.boss_m[i].get().strip()
            if hour:
                times.append(f"{int(hour):02d}:{int(minute or 0):02d}")
        return " / ".join(times) if times else "no times"

    def _summary_text(self):
        if self.selected is None:
            return "Pick a mode below, then press START."
        parts = [self.selected["name"]]
        if self.selected.get("spam", True):
            parts.append(f"Spam {'ON' if self.spam_var.get() else 'OFF'}")
        if self.wb_var.get():
            parts.append(f"World Boss {self._boss_times_preview()} {SYM_ARROW} {WB_RETURN_LABEL[self.wb_return.get()]}")
        else:
            parts.append("World Boss OFF")
        return f" {SYM_DOT} ".join(parts)

    def _refresh_summary(self):
        if self.state == "running":
            self.summary.configure(text=f"Running: {self.run_summary}")
        else:
            self.summary.configure(text=self._summary_text())

    def _next_boss_text(self):
        if not self.run_boss_times:
            return " "
        if self.in_wb:
            return "World Boss in progress..."
        now = datetime.datetime.now()
        best = None
        for text in self.run_boss_times:
            hour, minute = (int(v) for v in text.split(":"))
            cand = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if cand <= now:
                cand += datetime.timedelta(days=1)
            if best is None or cand < best[0]:
                best = (cand, text)
        minutes = int((best[0] - now).total_seconds() // 60)
        hours, mins = divmod(minutes, 60)
        left = f"{hours} h {mins:02d} min" if hours else f"{mins} min"
        return f"Next World Boss: {best[1]} (in {left})"

    def _refresh_status(self):
        subs = []                                                # extra lines: (text, colour)
        if self.state == "running":
            main = (f"{SYM_RUN} RUNNING {SYM_DOT} {self.running_name} {SYM_DOT} {fmt_duration(time.time() - self.run_started)}"
                    f" {SYM_DOT} {self.wins} W / {self.fails} L")
            color = ORANGE if self.run_warn else GREEN
            if self.run_warn:
                subs.append((f"{SPAM_LABEL} is ON: keep an eye on the bot.", ORANGE))
            if self.run_boss_times:
                subs.append((self._next_boss_text(), WHITE))
        elif self.state == "error":
            main, color = f"{SYM_STOP} STOPPED WITH AN ERROR", ERROR_FG
            subs = [(self.error_text or "See the red lines in the log.", ERROR_FG), ("Fix the problem, then press START again.", WHITE)]
        else:
            main, color = f"{SYM_STOP} IDLE {SYM_DOT} " + (f"last run: {self.last_run}" if self.last_run else "nothing is running"), WHITE
        self.status_main.configure(text=main, fg=color)
        labels = (self.status_sub1, self.status_sub2)
        if len(subs) != self._sub_count:                         # re-pack only when the number of lines changes (no flicker)
            self._sub_count = len(subs)
            for label in labels:
                label.pack_forget()
            self.status_main.pack(fill="x", padx=8, pady=(6, 0 if subs else 6))
            for i, label in enumerate(labels[:len(subs)]):
                label.pack(fill="x", padx=8, pady=(0, 6 if i == len(subs) - 1 else 0))
        for label, (text, fg) in zip(labels, subs):
            label.configure(text=text, fg=fg)

    def _update_controls(self):
        running = self.state == "running"
        self.start_btn.configure(state="normal" if (not running and self.selected is not None) else "disabled")
        if running:
            self.stop_btn.configure(state="normal", bg=MASK_RED, fg=WHITE, highlightbackground=MASK_RED)
        else:
            self.stop_btn.configure(state="disabled", bg=MASK_RED_DIM, fg="#b08a8e", highlightbackground=MASK_RED_DIM)

    # ------------------------------------------------------------ is the emulator ready?
    def _refresh_ready(self):
        for key, (label, name) in self.ready_labels.items():
            value = self.ready[key]
            if value is None:
                label.configure(text=f"{name} ..." if self.ready_busy else f"{name} ?", fg=WHITE)
            elif value:
                label.configure(text=f"{name} {SYM_OK}", fg=WHITE)
            else:
                label.configure(text=f"{name} {SYM_BAD}", fg=ERROR_FG)
        problem = None                                          # (what is wrong, button text, link)
        if self.ready["adb"] is False or self.ready["mumu"] is False:
            problem = ("MuMu Player not detected.", "Get MuMu Player", URL_MUMU)
        elif self.ready["res"] is False:
            problem = ("The resolution is not 1920x1080.", "How to change it", URL_RESOLUTION)
        if problem is None:
            if self.help_shown:
                self.help_row.pack_forget()
                self.help_shown = False
            return
        text, button, url = problem
        self.help_label.configure(text=text)
        self.help_btn.configure(text=button)
        self.help_url = url
        self.help_tip.text = url
        if not self.help_shown:
            self.help_row.pack(fill="x", pady=(0, 4), after=self.ready_frame)
            self.help_shown = True

    def _check_ready(self):
        if self.proc is not None or self.ready_busy or not os.path.isfile(BOT):
            return
        self.ready_busy = True
        for key in self.ready:
            self.ready[key] = None
        self._refresh_ready()
        threading.Thread(target=self._ready_worker, daemon=True).start()

    def _ready_worker(self):
        try:
            r = subprocess.run([python_exe(), "-u", BOT, "check"], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=90, cwd=HERE, creationflags=NO_WINDOW,
                               env=dict(os.environ, PYTHONIOENCODING="utf-8", BOT_BOSS_TIMES=""))
            out = (r.stdout or "") + (r.stderr or "")
        except Exception as e:                                  # noqa: BLE001
            out = f"error: {e}"
        self.ready_q.put(out)

    def show_utc(self):
        if self.utc_win is not None and self.utc_win.winfo_exists():
            self.utc_win.lift()
            self.utc_win.focus_force()
            return
        win = tk.Toplevel(self)
        self.utc_win = win
        win.title("UTC time zones - " + WINDOW_TITLE)
        win.configure(bg=BLACK)
        w = min(780, self.winfo_screenwidth() - 80)
        h = min(700, self.winfo_screenheight() - 120)
        win.geometry(f"{w}x{h}+{self.winfo_x() + 50}+{self.winfo_y() + 50}")
        win.minsize(480, 360)
        win.transient(self)
        win.bind("<Escape>", lambda e: win.destroy())
        tk.Label(win, text="> utc --help", bg=BLACK, fg=CYAN, font=(FONT, 14, "bold")).pack(anchor="w", padx=14, pady=(12, 6))
        body = tk.Frame(win, bg=BLACK)
        body.pack(fill="both", expand=True, padx=14)
        bar = tk.Scrollbar(body, orient="vertical")
        box = tk.Text(body, bg=CARD, fg=WHITE, font=(FONT, 10), wrap="word", relief="flat", padx=14, pady=10,
                      highlightthickness=1, highlightbackground=EDGE, yscrollcommand=bar.set, cursor="arrow")
        bar.configure(command=box.yview)
        bar.pack(side="right", fill="y")
        box.pack(side="left", fill="both", expand=True)
        box.tag_configure("h", foreground=CYAN, font=(FONT, 11, "bold"), spacing1=12, spacing3=4)
        box.tag_configure("p", spacing3=3, lmargin1=4, lmargin2=18)
        box.tag_configure("w", foreground=ORANGE, spacing3=3, lmargin1=4, lmargin2=18)
        box.tag_configure("row", foreground=CYAN, font=(FONT, 10, "bold"), spacing1=8)
        box.tag_configure("mine", foreground=ORANGE, font=(FONT, 10, "bold"), spacing1=8)
        box.tag_configure("cities", foreground=WHITE, lmargin1=18, lmargin2=18, spacing3=2)

        offset = pc_utc_offset_minutes()
        b1, b2 = (local_boss_time(hour, offset) for hour in BOSS_UTC)
        intro = [
            ("h", "WHAT IS UTC?"),
            ("p", "UTC (Coordinated Universal Time) is the one clock the whole world agrees on. Game servers use it for events. "
                  "Your PC shows LOCAL time = UTC + your UTC offset (UTC+2 means 2 hours ahead of UTC)."),
            ("h", "BOSS TIMES IN GAME (UTC)"),
            ("p", f"Boss 1 ..... {BOSS_UTC[0]:02d}:00 UTC"),
            ("p", f"Boss 2 ..... {BOSS_UTC[1]:02d}:00 UTC"),
            ("h", "HOW TO CONVERT"),
            ("p", "local time = UTC time + your UTC offset.   Example at UTC+2: 12:00 UTC = 14:00 and 20:00 UTC = 22:00."),
            ("p", "1. Find your region in the table below (the PC box at the top of the main window shows your local time)."),
            ("p", "2. Type the Boss 1 and Boss 2 times of your row into the hour and minutes boxes (24 h)."),
            ("h", "YOUR PC RIGHT NOW"),
            ("w", f"UTC{format_offset(offset)}   ->   Boss 1 = {b1}     Boss 2 = {b2}"),
            ("p", "The table lists standard (winter) offsets. If your country is on daylight saving time (summer), its "
                  "offset is one hour higher than listed. The line above already includes it, and its row is highlighted below."),
            ("h", "TABLE: UTC OFFSET -> BOSS TIMES ON THAT CLOCK"),
        ]
        for kind, text in intro:
            box.insert("end", text + "\n", kind)
        for offset_text, cities in UTC_TABLE:
            minutes = parse_offset(offset_text)
            line = (f"UTC {offset_text:<7} Boss 1 {local_boss_time(BOSS_UTC[0], minutes)}    "
                    f"Boss 2 {local_boss_time(BOSS_UTC[1], minutes)}")
            if minutes == offset:
                line += "    <-- your PC now"
            box.insert("end", line + "\n", "mine" if minutes == offset else "row")
            box.insert("end", cities + "\n", "cities")
        box.configure(state="disabled")

        buttons = tk.Frame(win, bg=BLACK)
        buttons.pack(fill="x", padx=14, pady=10)
        look = dict(bg="#0d0d0d", fg=WHITE, activebackground=HOVER, activeforeground=WHITE, relief="flat",
                    font=(FONT, 9), cursor="hand2", pady=2, highlightthickness=1, highlightbackground=CYAN_DIM)
        tk.Button(buttons, text="Close", command=win.destroy, width=9, **look).pack(side="right")
        tk.Button(buttons, text=f"Use {b1} and {b2} for this PC", command=lambda: self._use_pc_times(win),
                  **look).pack(side="right", padx=(0, 8))

    def _use_pc_times(self, win):
        """Fill the World Boss boxes with Boss 1 / Boss 2 converted to this PC's clock."""
        offset = pc_utc_offset_minutes()
        for i, utc_hour in enumerate(BOSS_UTC):
            hh, mm = local_boss_time(utc_hour, offset).split(":")
            self.boss_h[i].set(hh)
            self.boss_m[i].set(mm)
        win.destroy()

    # ------------------------------------------------------------------ help pop-up
    def show_help(self, section=None):
        if self.help_win is not None and self.help_win.winfo_exists():
            self.help_win.lift()
            self.help_win.focus_force()
            if section:
                self._help_jump(section)
            return
        win = tk.Toplevel(self)
        self.help_win = win
        win.title("Help - " + WINDOW_TITLE)
        win.configure(bg=BLACK)
        w = min(920, self.winfo_screenwidth() - 80)
        h = min(680, self.winfo_screenheight() - 120)
        win.geometry(f"{w}x{h}+{self.winfo_x() + 40}+{self.winfo_y() + 40}")
        win.minsize(600, 360)
        win.transient(self)
        win.bind("<Escape>", lambda e: win.destroy())
        tk.Label(win, text="> help", bg=BLACK, fg=CYAN, font=(FONT, 14, "bold")).pack(anchor="w", padx=14, pady=(12, 6))
        body = tk.Frame(win, bg=BLACK)
        body.pack(fill="both", expand=True, padx=14)
        self._help_titles = [text for kind, text in HELP if kind == "h"]
        toc = tk.Listbox(body, bg=CARD, fg=WHITE, selectbackground=SELECTED, selectforeground=CYAN, activestyle="none",
                         highlightthickness=1, highlightbackground=EDGE, highlightcolor=CYAN, relief="flat", font=(FONT, 9),
                         exportselection=False, width=30, takefocus=True)
        for title in self._help_titles:
            toc.insert("end", title)
        toc.pack(side="left", fill="y", padx=(0, 10))
        bar = tk.Scrollbar(body, orient="vertical")
        box = tk.Text(body, bg=CARD, fg=WHITE, font=(FONT, 10), wrap="word", relief="flat", padx=14, pady=10,
                      highlightthickness=1, highlightbackground=EDGE, yscrollcommand=bar.set, cursor="arrow")
        bar.configure(command=box.yview)
        bar.pack(side="right", fill="y")
        box.pack(side="left", fill="both", expand=True)
        box.tag_configure("h", foreground=CYAN, font=(FONT, 11, "bold"), spacing1=12, spacing3=4)
        box.tag_configure("p", spacing3=3, lmargin1=4, lmargin2=18)
        box.tag_configure("w", foreground=ORANGE, spacing3=3, lmargin1=4, lmargin2=18)
        box.tag_configure("link", foreground=CYAN, underline=True)
        box.tag_configure("b", foreground=CYAN, font=(FONT, 10, "bold"))
        box.tag_configure("r", foreground=ERROR_FG)
        box.tag_configure("o", foreground=ORANGE)
        box.tag_configure("g", foreground=GREEN)
        self._help_box, self._help_toc, self._help_marks, self._help_links = box, toc, {}, []
        for kind, text in HELP:
            if kind == "h":
                mark = f"sec{len(self._help_marks)}"
                box.mark_set(mark, "end-1c")
                box.mark_gravity(mark, "left")
                self._help_marks[text] = mark
            for chunk, mark in help_segments(text + "\n"):
                base = (kind,) + ((mark,) if mark else ())
                for piece in re.split(r"(https?://\S+)", chunk):               # web addresses are links: a click opens the browser
                    if piece.startswith("http"):
                        url = piece.rstrip()
                        tag = f"url{len(self._help_links)}"
                        self._help_links.append(url)
                        box.insert("end", url, base + ("link", tag))
                        box.tag_bind(tag, "<Button-1>", lambda e, u=url: webbrowser.open(u))
                        box.tag_bind(tag, "<Enter>", lambda e: box.configure(cursor="hand2"))
                        box.tag_bind(tag, "<Leave>", lambda e: box.configure(cursor="arrow"))
                        box.insert("end", piece[len(url):], base)
                    elif piece:
                        box.insert("end", piece, base)
        box.configure(state="disabled")
        toc.bind("<<ListboxSelect>>", lambda e: self._help_pick())
        close = self._small_button(win, "Close (Esc)", win.destroy, width=12)
        close.pack(anchor="e", padx=14, pady=10)
        if section:
            self._help_jump(section)

    def _help_pick(self):
        selection = self._help_toc.curselection()
        if selection:
            self._help_box.yview(self._help_marks[self._help_titles[selection[0]]])

    def _help_jump(self, title):
        if title in self._help_marks:
            self._help_box.yview(self._help_marks[title])
            index = self._help_titles.index(title)
            self._help_toc.selection_clear(0, "end")
            self._help_toc.selection_set(index)

    # ------------------------------------------------------ clock boxes (Up / PC)
    def _refresh_rage(self):
        """Idle: grey bar. On: red bar with the click counter. On but the mouse is over this window: orange, nothing is clicked."""
        if self.rage is None:
            return
        r = self.rage
        if not r.active:
            look = (RAGE_IDLE, "#b0b0b0", "#0d0d0d", CYAN_DIM)
        elif r.blocked:
            look = (f"RAGE CLICKS PAUSED {SYM_DOT} move the mouse off this window", ORANGE, "#3a2600", ORANGE)
        else:
            look = (f"{SYM_RUN} RAGE CLICKS ON {SYM_DOT} {r.clicks} clicks {SYM_DOT} F6 to stop", WHITE, MASK_RED, MASK_RED)
        text, fg, bg, edge = look
        self.rage_bar.configure(text=text, fg=fg, bg=bg, highlightbackground=edge)
        self._rage_seen = r.version

    def _tick(self):
        elapsed = int(time.time() - self.started)
        hours, rest = divmod(elapsed, 3600)
        minutes, seconds = divmod(rest, 60)
        self.uptime_lbl.configure(text=f"Up {hours:02d}:{minutes:02d}:{seconds:02d}")
        self.clock_lbl.configure(text="PC " + time.strftime("%H:%M:%S"))
        if self.state == "running":
            self._refresh_status()
        if self.rage is not None and self.rage.active:
            self._refresh_rage()                                # the click counter
        self.after(1000, self._tick)

    # ------------------------------------------------------------------------ log
    def log_line(self, text, kind="info"):
        self.log_view.add(text, kind)

    def _kind_of(self, line):
        kind = classify_line(line, self.in_traceback)
        if line.startswith("Traceback"):
            self.in_traceback = True
        elif line.startswith("[") or not line.strip():
            self.in_traceback = False
        if kind == "error":
            self.error_lines.append(line.strip())
            del self.error_lines[:-5]
        return kind

    def _scan_line(self, line):
        """Victories / fails and the World Boss state, read from the bot's own log lines."""
        low = line.lower()
        if "boss slot" in low and "reached" in low:
            self.in_wb = True
        elif "world boss over" in low or "world boss skipped" in low:
            self.in_wb = False
        if "boss" in low:
            return                                              # World Boss lines are not victories of the mode
        m = re.search(r"Victory \(#(\d+)\)", line)
        if m:
            self.wins = max(self.wins, int(m.group(1)))
            return
        m = re.search(r"Stage Failed \(#(\d+)\)", line)
        if m:
            self.fails = max(self.fails, int(m.group(1)))
            return
        if re.search(r"\bVictory ?(->|-)", line):
            self.wins += 1
        elif re.search(r"Stage Failed ?(->|-)", line):
            self.fails += 1

    def pump_log(self):
        if self.rage is not None and self.rage.version != self._rage_seen:
            self._refresh_rage()                                # F6 was pressed
        try:
            while True:
                self.ready_out = self.ready_q.get_nowait()
                result = parse_ready(self.ready_out)
                self.ready.update(result)
                self.ready_busy = False
                if all(value is None for value in result.values()):
                    detail = next((ln.strip() for ln in self.ready_out.splitlines() if ln.strip()), "no output")
                    self.log_line(f"The emulator check could not finish ({detail[:140]}). Fix that, then press Recheck.", "warn")
                self._refresh_ready()
        except queue.Empty:
            pass
        chunks = []
        try:
            while True:
                chunks.append(self.lines.get_nowait())
        except queue.Empty:
            pass
        if chunks:
            out = []
            for chunk in chunks:
                for line in chunk.rstrip("\n").split("\n"):
                    self._scan_line(line)
                    out.append((SHORT_STAMP.sub(r"[\1]", line), self._kind_of(line)))
            self.log_view.add_many(out)
        if self.proc is not None and self.proc.poll() is not None and not self.reader.is_alive():
            self._on_finished(self.proc.returncode)
        self.after(100, self.pump_log)

    # ----------------------------------------------------------------- start / stop
    def set_busy(self):
        for w in self.lockables:
            w.configure(state="disabled")
        self._refresh_summary()
        self._refresh_status()
        self._update_controls()

    def set_idle(self):
        self.proc = None
        for w in self.lockables:
            w.configure(state="normal")
        self._refresh_summary()
        self._refresh_status()
        self._update_controls()

    def _on_finished(self, code):
        name = self.running_name
        summary = f"{name} {SYM_DOT} {fmt_duration(time.time() - self.run_started)} {SYM_DOT} {self.wins} W / {self.fails} L"
        if code != 0 and not self.stopping:
            self.state = "error"
            self.error_text = (self.error_lines[-1] if self.error_lines else f"The bot ended with exit code {code}.")[:160]
            self.log_line(f"--- {name} stopped with an error (exit code {code}) ---", "error")
            self.after(1500, self._check_ready)                 # a missing emulator is the usual reason: show it
        else:
            self.state = "idle"
            self.last_run = summary
            self.log_line(f"--- {name} {'stopped' if self.stopping else 'finished'} ---")
        self.set_idle()

    def _read_boss_times(self):
        """The hour and minute boxes of both bosses -> ['14:00', '22:00'] (a boss with an empty hour is skipped).
        Returns None after showing a message: do not start."""
        times = []
        for i in range(2):
            hour, minute = self.boss_h[i].get().strip(), self.boss_m[i].get().strip()
            if not hour and not minute:
                continue
            if not hour or int(hour) > 23 or (minute and int(minute) > 59):
                messagebox.showerror("World Boss time", f"Boss {i + 1}: '{hour}:{minute}' is not a valid time.\n"
                                     "Use 24 h: hour 0-23 and minutes 0-59, for example 22 : 00.")
                return None
            times.append(f"{int(hour):02d}:{int(minute or 0):02d}")
        if not times:
            messagebox.showwarning("World Boss", "World Boss is ON: enter at least one boss time (hour and minutes), or switch it off.")
            return None
        return times

    def _wb_env(self, times):
        """The World Boss settings handed to bot.py (they work with every mode)."""
        return {"BOT_BOSS_TIMES": ",".join(times), "BOT_WB_RETURN": self.wb_return.get()}

    def start_selected(self):
        if self.selected is not None and self.state != "running":
            self.start_mode(self.selected)

    def start_mode(self, mode):
        if self.proc is not None:
            return
        name = mode["name"]
        taps_on = bool(self.spam_var.get()) and mode.get("spam", True)
        env = {"BOT_HERO_TAPS": "1" if taps_on else "0", "BOT_BOSS_TIMES": ""}      # "" = no World Boss
        extra = ""
        if self.wb_var.get():
            times = self._read_boss_times()
            if times is None:
                return
            env.update(self._wb_env(times))
            extra = " (WB at " + ", ".join(times) + ")"
        warn = taps_on or (self.wb_var.get() and bool(self.spam_var.get()))          # the World Boss fights tap too
        if warn:
            extra += f" ({SPAM_LABEL} ON)"
        self._launch(name, mode["args"], env, extra, warn, self._summary_text())

    def _launch_tool(self, name, args):
        """A tool from the Tools list: bot.py runs it once and prints the answer in the log."""
        self._launch(name, args, {}, "", False, name)

    def _launch(self, name, args, extra_env, label_extra, warn, summary):
        if self.proc is not None:
            return
        if not os.path.isfile(BOT):
            messagebox.showerror("bot.py not found", f"Put gui.py in the same folder as bot.py.\n\n{BOT}")
            return
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", **extra_env)
        try:
            self.proc = subprocess.Popen(
                [python_exe(), "-u", BOT, *args], cwd=HERE, env=env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                creationflags=NO_WINDOW)
        except OSError as e:
            self.proc = None
            messagebox.showerror("Could not start the bot", str(e))
            return
        self.running_name = name
        self.stopping = False
        self.run_started = time.time()
        self.wins = self.fails = 0
        self.in_wb = False
        self.run_boss_times = [t for t in extra_env.get("BOT_BOSS_TIMES", "").split(",") if t]
        self.run_warn = warn
        self.run_summary = summary
        self.state = "running"
        self.error_text = ""
        self.error_lines = []
        self.in_traceback = False
        self.log_line(f"=== Starting: {name}{label_extra} ===")
        self.set_busy()
        self.reader = threading.Thread(target=self._read_output, args=(self.proc,), daemon=True)
        self.reader.start()

    def _read_output(self, proc):
        for raw in iter(proc.stdout.readline, b""):
            self.lines.put(raw.decode("utf-8", errors="replace"))
        proc.stdout.close()

    def stop(self):
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        self.stopping = True
        self.log_line("Stopping...")
        self.stop_btn.configure(state="disabled", bg=MASK_RED_DIM, fg="#b08a8e", highlightbackground=MASK_RED_DIM)
        self._kill(proc)

    @staticmethod
    def _kill(proc):
        try:
            if IS_WINDOWS:   # also kills the adb processes the bot started
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=10,
                               creationflags=NO_WINDOW)
            else:
                proc.terminate()
        except Exception:    # noqa: BLE001
            pass

    def on_close(self):
        if self.proc is not None and self.proc.poll() is None:
            if not messagebox.askyesno("Bot is running", "The bot is still running. Stop it and close?"):
                return                                          # the window stays open: F6 must keep working
            self.stopping = True
            self._kill(self.proc)
        if self.rage is not None:
            self.rage.stop()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
