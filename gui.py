"""Anbu Terminal - control panel (gui.py)

Put this file, anbu_bg.jpg and start_gui.bat next to bot.py and double-click start_gui.bat (or run: python gui.py).
Set the options, click a mode (its row lights up), press START (Ctrl+Enter); press STOP (Esc) to end it.
gui.py does not change bot.py: it starts it with the right mode and settings (environment variables) and shows its log.
"""
import ctypes
import datetime
import json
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
APP_ID = "d3l3t3r.AnbuTerminal.2"                    # Windows groups taskbar buttons by this id: our own, not python's.
# ".2" since 2.0.1: Windows 11 had kept a blank taskbar icon for the old id "d3l3t3r.AnbuTerminal" (cache clears did not help)
IS_WINDOWS = os.name == "nt"
NO_WINDOW = 0x08000000 if IS_WINDOWS else 0          # CREATE_NO_WINDOW: no black console pops up

WINDOW_TITLE = "_ANBU-TERMINAL"
HEADER = "_ANBU-TERMINAL"
WATERMARK = "root@anbu-terminal:~# whoami --dev d3l3t3r"
SPAM_LABEL = "Spam Ninja Ultimate"
URL_MUMU = "https://www.mumuplayer.com/"                                         # MuMu Player is not detected: the official site
URL_RESOLUTION = "https://www.google.com/search?q=change+resolution+mumuplayer"      # (user: the MuMu guide link was not good)
URL_DONATE = "https://ko-fi.com/d3l3t3r"
URL_DISCORD = "https://discord.gg/JVZPZ5DWQZ"
RAGE_IDLE = "OFF"
RAGE_TIP = ("Rage auto clicker. Press F6 anywhere (even when another window has the focus) or click here to switch it on or off. "
            "While it is on it left-clicks at the "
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
SWITCH_ON = "#1a7f85"                  # ... blue with white text while ON
SWITCH_ON_HOVER = "#22979e"
GREEN = "#6fdc8c"                      # RUNNING
WL_FG = "#d8d8d8"                      # W / L next to the run time (cyan W / red L blink over it)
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
MASK_RED_DIM_FG = "#7a2c35"            # the STOP text while nothing is running
HELP_BG = "#160a0c"                    # the Help button: a dark red, a thin see-through red border, a red cross
HELP_DIM = "#6a2730"
HELP_HOVER = "#2a1215"
BTN_BG = "#161616"                     # START / STOP / RAGE: grey buttons, the colour is in their text
BTN_EDGE = "#2c2c2c"
ERROR_FG = "#ff6b6b"                   # errors in the log and in the status box
ORANGE = "#ffb347"                     # warnings
LOG_FG = "#f2f2f2"
MUTED = "#7a7a7a"                      # disabled text
BG_DIM = 0.34                          # how bright the mask behind the log is (0 = black, 1 = original); lower = easier to read
MASK_OPACITY = 175                     # the mask at most this solid (0-255): the rain shows through it a little
FONT = "Consolas"
LEFT_W = 450                           # width of the left column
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
     "tag": "floor after floor, every trial",
     "open": "The floor list of any Cultivation trial (Cultivation Trip, Hellish, Wind, Fire, Water or Lightning).",
     "tip": "Challenge, Pre-Battle Challenge, fight, Victory arrow, next floor, repeat."},
    {"name": "Squad Assembly", "args": ["blood"],
     "choices": [("blood", "Blood Clash"), ("infinite", "The Infinite Trial"), ("weekly", "Weekly Assault")],
     "tag": "Blood Clash \u00b7 The Infinite Trial \u00b7 Weekly Assault",
     "open": "Squad Assembly, or the first screen of what you picked. The team and its lineup must be ready.",
     "tip": "Same for all three: Challenge, Confirm, fight, Victory arrow or Challenge Again, repeat."},
    {"name": "Story", "args": ["story"],
     "tag": "stage after stage",
     "open": "A stage's Pre-Battle screen, or a fight.",
     "tip": "Challenge, fight; the game starts the next stage by itself."},
    {"name": "Ranked Battle", "args": ["ranked"], "spam": False,
     "tag": "until 0 Daily Attempts",
     "open": "The Ranked Battle screen (the yellow Match button).",
     "tip": "Match, Skip, tap out, repeat. Stops at 0 Daily Attempts."},
    {"name": "Lost Tower", "args": ["lost"],
     "tag": "Solo Mode or Team Mode",
     "open": "The Lost Tower screen (the Solo Mode / Team Mode tabs).",
     "tip": "Challenge, Skip when the game offers it, next round."},
    {"name": "Call of the Wind", "args": ["callwind"],
     "tag": "one endless climb per run",
     "open": "Realm Adventure > Call of the Wind: its main screen.",
     "tip": "Ticks Auto-select bonuses, Challenge twice, climbs until Victory or Stage Failed, repeat."},
    {"name": "Sensory Exploration", "args": ["explore"], "spam": False,
     "tag": "Great Ninja War: the Exploration map",
     "open": "The Sensory Exploration map (from the world map: Explore). Windows OCR must work.",
     "tip": "Claims every !, free Sensitivity, each task in turn, the best hunt when idle. Stops under 50."},
    {"name": "Tsukuyomi World", "args": ["tworld"],
     "tag": "fights and the best bonuses",
     "open": "The Tsukuyomi World main screen (three big Challenge buttons).",
     "tip": "Challenge, fight, picks bonuses (Rage > highest ATK > first)."},
]

TOOLS = [                              # bot.py tools; "Copy diagnostics" is built into the window
    ("Where am I?", ["see"]),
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
    ("infinite", "The Infinite Trial"),
    ("weekly", "Weekly Assault"),
    ("lost", "Lost Tower"),
    ("callwind", "Call of the Wind"),
    ("tworld", "Tsukuyomi World"),
]
WB_AUTO = "auto"                       # "where the mode runs": worked out from the selected mode when START is pressed
WB_RETURN_LABEL = {WB_AUTO: "Auto - where the mode runs", **dict(WB_RETURNS)}
WB_GROUPS = [(None, [(WB_AUTO, WB_RETURN_LABEL[WB_AUTO])]),
             ("CULTIVATION TRIP", WB_RETURNS[:6]),
             ("SQUAD ASSEMBLY", WB_RETURNS[6:9]),
             ("REALM ADVENTURE", WB_RETURNS[9:])]
WB_AUTO_PLACE = {"Cultivation": "cultivation", "Lost Tower": "lost", "Call of the Wind": "callwind", "Tsukuyomi World": "tworld",
                 "Story": "cultivation", "Ranked Battle": "cultivation",
                 "Sensory Exploration": "cultivation"}          # Squad Assembly: the card picked under PLAY
ANIM_MS = 60                           # one animation tick (the play symbol, W / L blink, the rain behind the log)
ANIM_IDLE_MS = 400                     # the same timer when nothing moves (idle, Potato PC mode): 2-3 wake-ups a second, not 16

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
    ("p", "- A Windows PC. The installer sets everything up; start the bot with the [b]ANBU Terminal[/b] shortcut. It updates "
          "itself when a new version is out. (From the source files: Python 3 and [b]pip install -r requirements.txt[/b].)"),
    ("p", "- [b]MuMu Player[/b] in C:\\Program Files or C:\\Program Files (x86): the bot looks for adb.exe only there. "
          "Not installed? " + URL_MUMU),
    ("w", "- The emulator resolution MUST be 1920x1080 (landscape). The bot taps fixed positions, so it refuses to start on any "
          "other size. In MuMu Player: Settings > Display > Resolution > Custom 1920 x 1080, then restart it. How to change it: "
          + URL_RESOLUTION),
    ("p", "- The game language must be [b]English[/b]: the bot reads English texts such as Rage, ATK and Sage Mode."),
    ("p", "- [b]naruto_config.txt[/b] must stay next to bot.py (the recorded taps of the console tools). If it is missing or "
          "broken, the log says so."),
    ("p", "- Some texts are read with the OCR built into Windows (English language pack with Optical Character Recognition): "
          "the bonuses of [b]Tsukuyomi World[/b], Daily Attempts in [b]Ranked Battle[/b], the floors of [b]Call of the Wind[/b], all of "
          "[b]Sensory Exploration[/b] and the "
          "names on the Realm Adventure map (World Boss). Without it those modes still run; the log says what it could not read."),

    ("h", "THIS WINDOW"),
    ("p", "- [b]START[/b] runs the selected mode, [b]STOP[/b] ends it. One mode at a time: the options and the modes lock while it runs."),
    ("p", "- Status box (above START / STOP): [g]" + SYM_RUN + " RUNNING[/g] with the mode, the run time and your victories / fails (W / L: W blinks cyan after a Victory, L red after a Stage Failed), in orange when "
          "Spam Ninja Ultimate is ON; with World Boss ON it also shows when the next boss comes. [b]" + SYM_STOP + " IDLE[/b] = "
          "nothing runs. [r]" + SYM_STOP + " STOPPED WITH AN ERROR[/r] = the bot ended by itself: read the red lines in the log."),
    ("p", "- The line under START shows what the next run uses: the mode, Spam Ninja Ultimate and World Boss."),
    ("p", "- [b]MuMu / ADB / 1920x1080[/b] line: is the emulator connected, was adb.exe found, is the screen the right size. "
          "[b]Recheck[/b] asks again. A problem adds a line with a link ([b]Get MuMu Player[/b] or [b]How to change it[/b]). It is on the log's button row, under Help. "
          "A [b]?[/b] means the check itself could not run; the log says why."),
    ("p", "- Hold the mouse over any button or row for a short explanation of what it does."),
    ("p", "- While a mode runs: red 0 / 1 rain falls behind the mask. The status box shows "
          "the mode on its first line and the run time with W / L on the second."),
    ("p", "- Options come first: [b]World Boss[/b], [b]Spam Ninja Ultimate[/b] and [b]Rage Click[/b]. A row says OFF in grey or ON in cyan (Rage Click: red while it clicks). Then the "
          "list of modes (only the name until you click one) and [b]Tools[/b] (opens with its arrow). The list scrolls with the wheel."),
    ("p", "- The log shows everything the bot does; bot_log.txt keeps it with the date. [r]Red[/r] lines are errors, [o]orange[/o] "
          "lines are warnings, white lines are information. The same line repeated is folded into one (x12). The wheel scrolls "
          "back; [b]Latest[/b] jumps to the newest line; [b]Show[/b] switches between all lines and only warnings and errors; "
          "[b]Folder[/b] opens the folder with bot_log.txt; [b]Clear[/b] empties the window."),
    ("p", "- [b]PC[/b]: this computer's local time (the World Boss times use it). [b]Up[/b]: how long this window has been open."),
    ("p", "- [b]RAGE[/b], the auto clicker (the third button next to START / STOP, Windows only): press [b]F6[/b] anywhere, even when "
          "another window has the focus, or click the button, to switch it on or off. While it is on (red button, with the number of "
          "clicks) it left-clicks where the mouse is, about 3 times a second, "
          "with a random gap of up to 150 ms either way. It never clicks while the mouse is over this window (the button "
          "turns orange: RAGE paused). It does not depend on the modes. [o]If MuMu Player runs as administrator, Windows ignores these clicks. Do not "
          "use it in the same MuMu window while a mode runs. Random gaps do not guarantee that clicks go unnoticed: the disclaimer "
          "below applies.[/o]"),
    ("p", "- [b]Discord[/b] (after Donate: Help, Donate, Discord = red, yellow, blue) opens the Discord server, for questions and news: " + URL_DISCORD),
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
    ("p", "[b]After the boss, go back to[/b] (a drop-down): [b]Auto[/b] (the usual choice) goes back to where the mode you start "
          "runs: the Squad Assembly card picked under PLAY, Lost Tower, Call of the Wind or Tsukuyomi World; Cultivation, Story and "
          "Ranked Battle go to Cultivation Trip. Or pick a place yourself, for example the Hellish Trial you farm."),
    ("p", "The trials open through the Cultivation Trip cards, the three cards through Squad Assembly, and Lost Tower, Call of the "
          "Wind and Tsukuyomi World through Realm Adventure (the bot reads their names on the map, so it finds them wherever the map "
          "is scrolled; without OCR it uses their usual places). A trial that is closed that day answers \"Not available\": then the "
          "bot goes to Cultivation Trip. The Infinite Trial while it is locked: Blood Clash."),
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

    ("h", "SQUAD ASSEMBLY"),
    ("p", "One mode for the three Squad Assembly cards: pick [b]Blood Clash[/b], [b]The Infinite Trial[/b] or [b]Weekly Assault[/b] "
          "under PLAY. It works with both versions of the game: Squad Assembly with three cards (The Infinite Trial in the middle) "
          "or with two cards (Blood Clash and Weekly Assault only)."),
    ("p", "[b]Start on[/b]: Squad Assembly itself (the bot opens the card you picked) or the first screen of what you picked "
          "(round Challenge button at the bottom right)."),
    ("w", "Start the bot only after the team is ready: the party leader must choose the lineup every time before the battle starts, "
          "and the right Tailed Beasts and pets must be set."),
    ("p", "[b]What it does[/b], the same for all three: [b]Challenge[/b] > [b]Confirm[/b] on Set Lineup > fight (Auto, or hero taps "
          "with Spam ON) > Victory [b]arrow[/b], or Stage Failed [b]Challenge Again[/b] (the lineup stays as it is) > repeat until STOP."),
    ("p", "It closes the special-offer, Application List and Statistics windows. On a screen it does not know it touches nothing; "
          "after 20 s there it saves bot_unknown.png and taps an empty spot [b]once[/b]. Thrown back to Squad Assembly or the village, "
          "it opens your card again (3 tries at most)."),
    ("p", "[b]The Infinite Trial[/b] (opens at Blood Clash floor 6000): while it is locked the bot [r]never taps its card[/r]: it "
          "plays Blood Clash and the log says so."),
    ("p", "[b]Weekly Assault[/b]: when the event says [b]Limit reached![/b] there is nothing left to do: the bot says so and stops "
          "(with World Boss ON it waits there for the boss)."),
    ("p", "With [b]Spam Ninja Ultimate[/b] ON the hero taps pause as soon as the bot has not seen the fight for 1.5 s (a slow "
          "screenshot), so it never taps blind."),

    ("h", "STORY"),
    ("p", "[b]Start on[/b]: the Pre-Battle Preparation screen of a Story stage (Challenge at the bottom right), or inside a fight."),
    ("p", "[b]What it does[/b]: Pre-Battle [b]Challenge[/b] > fight (Auto, or hero taps with Spam ON). After Victory the game starts the "
          "next stage by itself (\"Enter the next stage in 4 seconds\"), so the bot waits and [r]touches nothing[/r]: tapping blank space "
          "there would exit Story. If the next stage does not start after 8 seconds it presses the arrow. Stage Failed: [b]Challenge "
          "Again[/b], then Challenge on Pre-Battle."),
    ("p", "If the game's \"Limited-Time Special Offer\" window (a shop promotion that pops up over the screen and hides the buttons) "
          "appears, the bot closes it with its X so the stages can go on. It never buys anything."),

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

    ("h", "LOST TOWER"),
    ("p", "[b]Start on[/b]: the Lost Tower screen (the Solo Mode and Team Mode tabs). It works in both: the bot plays the selected tab."),
    ("p", "[b]What it does[/b]: [b]Challenge[/b] (the first time of the day a Friendly Reminder appears: it ticks \"Don't show this again "
          "today\" and presses [b]Confirm[/b]) > Pre-Battle [b]Challenge[/b] > in the fight [b]Skip[/b] when the game offers it, otherwise "
          "it waits (hero taps with Spam ON) > it taps past the \"Congratulations!\" reward screen > Victory [b]arrow[/b] or "
          "[b]Challenge Again[/b] > repeat."),
    ("p", "World Boss works here too: with [b]Auto[/b] the bot comes back to Lost Tower after the boss."),

    ("h", "CALL OF THE WIND"),
    ("p", "[b]Start on[/b]: Realm Adventure > [b]Call of the Wind[/b], the main screen (Rankings on the left, round Challenge button at "
          "the bottom right). Press START there, before the first Challenge."),
    ("p", "[b]What it does[/b]: checks that [b]Auto-select bonuses[/b] (bottom of the screen) is ticked and ticks it if it is not (it "
          "stops with a message if it cannot) > [b]Challenge[/b] > Pre-Battle [b]Challenge[/b] > one run that climbs floor after floor "
          "without stopping (Auto, or hero taps with Spam ON; the game picks the bonuses) > Victory: [b]Tap anywhere blank to "
          "exit[/b], or Stage Failed: [b]Challenge Again[/b] > back on the main screen > repeat until STOP."),
    ("p", "The log counts [b]runs[/b], not fights: \"Run #3 from floor 5489 - ninjas ascend!\" and \"Run #3 over: Victory, 6 floors "
          "cleared (floor 5489 -> 5495)\". The floor numbers are read with the Windows OCR (as in Tsukuyomi World); without it the "
          "runs are counted without them. This mode has no W / L counter."),
    ("p", "It closes the special-offer, Application List and Statistics windows; after 20 s on a screen it does not know it saves "
          "bot_unknown.png and taps an empty spot once. World Boss works here too: with [b]Auto[/b] the bot comes back to Call of the "
          "Wind after the boss."),

    ("h", "SENSORY EXPLORATION"),
    ("p", "The [b]Exploration[/b] of the [b]Great Ninja War[/b]. [b]Start on[/b]: the [b]Sensory Exploration[/b] map (on the world map "
          "press [b]Explore[/b]). This mode reads every screen with the Windows OCR and taps a button only where it reads its name; "
          "without OCR it stops with a message."),
    ("p", "The tasks on the map are rescues, treasure digs, visits, renegade hunts, bandit eliminations and Akatsuki hunts. Each one "
          "costs stamina (top right, the rice ball). Finishing them raises the Energy and the exploration level; more stars = better rewards."),
    ("p", "[b]What it does[/b], in this order, again and again:"),
    ("p", "1. [b]Claim[/b]: every task with a red [r]![/r] is opened and its rewards closed; a new task takes its place."),
    ("p", "2. [b]Sensitivity improved![/b] is pressed [b]only when it says Free[/b] above it, never when it costs something. "
          "Sensitivity raises the chance of high-star tasks (when it is full, the next refresh gives a 5-star task)."),
    ("p", "3. Every task is opened in turn, [b]top to bottom, left to right[/b] (a green flag does not say enough: a task with a "
          "flag can still need Go). The Tasks window decides: [b]Digging[/b] or a countdown = already on its way: [b]X[/b] and the "
          "next one (it is looked at again later); [b]Go[/b] = start it > on the world map its button: [b]Scout[/b] or [b]Marker[/b] (no march) or [b]Assault[/b] / [b]Attack[/b] > Set Lineup: "
          "[b]Quick Deploy[/b] (always) then [b]March[/b] > [b]Explore[/b] back to the map. On the world map the bot presses nothing else "
          "but Explore."),
    ("p", "4. [b]No marches available[/b]: back to Explore, and for 10 minutes only tasks without a march (Scout, Marker)."),
    ("p", "5. [b]Operation Hunt[/b] (the fans, 0/1 ... 0/5): when nothing else is left to start (the bags are digging) and there "
          "are 50 stamina or more, the bot opens ONE hunt, the one with the [b]most stars[/b], and presses [b]Attack 5 time(s)[/b]. "
          "That sends every hunt on the map at once (cheaper than one by one). They are claimed when they come back, like the "
          "other tasks, and the bot goes on with new tasks."),
    ("p", "- The bot never presses [b]Reset[/b] on a task (a reset uses up a clue). [b]Heavenly Resonance[/b] tasks (they come "
          "when all the normal ones are done and fill the Sensitivity) are sent like any other task."),
    ("w", "Under 50 stamina it starts no new tasks: if it can still pay one (25) it sends the last Operation Hunt (the one with "
          "the most stars), then it only claims what is on its way (up to 10 minutes) and stops. It does not start with 50 or less. "
          "If the game opens [b]Restore Stamina[/b], the bot closes it (it never uses stamina items) and ends the same way. "
          "'Huh? Still looking >.>' = one screen could not be read; the bot simply looks again (details in Copy diagnostics). "
          "World Boss: after the boss the bot cannot come back to Sensory Exploration by itself yet (it goes to Cultivation Trip)."),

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
    ("p", "Under the list of modes, in [b]> tools[/b]: [b]Explore[/b] opens the tools, a second click closes them. In the order you "
          "need them:"),
    ("p", "- \u2193 [b]Get MuMu Player[/b] opens the MuMu Player website, to download it."),
    ("p", "- \u25a1 [b]1920x1080 fix[/b] opens MuMu Player's guide to the resolution setting: the bot needs exactly 1920x1080."),
    ("p", "- \u2194 [b]Check connection[/b] checks the connection to MuMu Player and shows the screen size in the log."),
    ("p", "- \u2302 [b]Where am I?[/b] looks at the game screen once and says which screen the bot recognises and which mode can "
          "start from it. It clicks nothing. Use it before START: if the answer is not the screen your mode needs, open that screen."),
    ("p", "- \u2261 [b]Copy diagnostics[/b] copies versions, files, the emulator check, your options and the last 50 log lines (your "
          "user folder is hidden). Paste them into your message to the developers. It also works while a mode runs."),
    ("p", "- \u25cf [b]Show tap dots[/b] / \u25cb [b]Hide tap dots[/b] draw a dot in MuMu Player wherever a tap lands, to check that "
          "taps hit the buttons."),
    ("p", "- [ ] [b]Potato PC mode[/b] (last) is for slow PCs: no animations at all (no rain, no blinking), and from the next "
          "START the bot looks at the screen at most once a second (less CPU for the PC and MuMu Player; it reacts up to 1 s "
          "later). Click again to switch it off. The window remembers it. Without it, the animations still stop by themselves "
          "when the PC cannot keep up."),
    ("p", "The [b]MuMu / ADB / 1920x1080[/b] check with [b]Recheck[/b] is on the log's button row, under Help."),

    ("h", "READING THE LOG"),
    ("p", "[r]Red[/r] = an error: the bot stopped or cannot go on. [o]Orange[/o] = a warning: it keeps running. White = what the bot "
          "is doing. A line with a number like \"x12\" is the same line repeated 12 times."),
    ("p", "[b]The game went into Low Power Mode[/b]: after 5-10 minutes without a touch the game dims itself and shows a clock. "
          "In every mode the bot taps the middle once (twice if needed) to wake it up and goes on."),
    ("p", "[o]Unknown screen for 30 s (touching nothing)[/o]: the bot sees a screen it does not know and presses nothing. Open the "
          "start screen of the mode, or close the window that is in the way. The screen is saved as bot_unknown.png next to bot.py. "
          "Squad Assembly and Call of the Wind say [o]Unknown screen for 20 s ... tapping an empty spot once[/o]: one tap on an "
          "empty spot often closes what is in the way."),
    ("p", "\"World Boss at 22:00 - leaving the mode now\", then \"Going back to Weekly Assault\": the World Boss trip, with the "
          "boss time and the place it goes back to."),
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
    ("p", "\"Victory (#5) -> arrow\" and \"Stage Failed (#1) -> Challenge Again\": the result, its number since START (the window "
          "shows them as W / L) and what the bot presses next. Call of the Wind counts runs instead: \"Run #3 from floor 5489\"."),

    ("h", "TROUBLESHOOTING"),
    ("p", "- [r]Could not find MuMu's adb.exe[/r] / [b]MuMu Player not detected[/b]: install MuMu Player in C:\\Program Files or "
          "C:\\Program Files (x86): " + URL_MUMU),
    ("p", "- A [r]" + SYM_BAD + "[/r] in the MuMu / ADB / 1920x1080 line: start MuMu Player and the game, check the resolution, "
          "then press [b]Recheck[/b]. Wrong resolution: " + URL_RESOLUTION),
    ("p", "- [r]STOPPED WITH AN ERROR[/r]: the bot ended by itself. The red lines say why; use [b]Tools > Copy diagnostics[/b] and paste "
          "the result into your message to the developers."),
    ("p", "- Taps land in the wrong place: check that the resolution is exactly 1920x1080, then use [b]Show tap dots[/b]."),
    ("p", "- Nothing happens: the bot only taps screens it recognises. Use [b]Tools > Where am I?[/b] to check which screen "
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

    ("h", "CREDITS"),
    ("p", "ANBU Terminal \u00a9 2026 [b]d3l3t3r[/b] - Special thanks to [b]jman[/b]"),
]


def mask_alpha(v):
    """How solid the mask behind the log is at a pixel of brightness v (0-255): black = see-through, the bright neon lines up to
    MASK_OPACITY, with a smooth S-curve in between (a hard cut drew a jagged ring around the mask)."""
    lo, hi = 6, 70
    if v <= lo:
        return 0
    if v >= hi:
        return MASK_OPACITY
    t = (v - lo) / (hi - lo)
    return int(MASK_OPACITY * t * t * (3 - 2 * t))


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


def style_title_bar(hwnd):
    """Windows only: the title bar (and its _ [] X) in the window's colours instead of white. Windows 10 (1809+) and 11 get the
    dark title bar; Windows 11 also gets a black caption, cyan title text and a thin cyan border. Silently does nothing elsewhere."""
    try:
        dwm = ctypes.windll.dwmapi

        def put(attr, value):
            v = ctypes.c_int(value)
            return dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attr, ctypes.byref(v), ctypes.sizeof(v)) == 0
        if not put(20, 1):                                      # DWMWA_USE_IMMERSIVE_DARK_MODE
            put(19, 1)                                          # the same on early Windows 10 builds
        rgb = lambda h: int(h[5:7], 16) << 16 | int(h[3:5], 16) << 8 | int(h[1:3], 16)      # "#rrggbb" -> COLORREF 0x00bbggrr
        put(35, rgb(BLACK))                                     # caption colour (Windows 11)
        put(36, rgb(CYAN))                                      # title text colour
        put(34, rgb(CYAN_DIM))                                  # border colour
        return True
    except Exception:                                           # noqa: BLE001
        return False


# The mouse pointer: a black arrow with a cyan outline and a soft cyan glow (32x32 Windows .cur, made from this text at start-up).
CURSOR_CUR = ("AAACAAEAICAAAAEAAQCoEAAAFgAAACgAAAAgAAAAQAAAAAEAIAAAAAAAgBAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACqqlUD/78/BKqqVQMAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABKioABgAAAAMAAAADAAAABTg4AAltbSQHAAAAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFVVAAYAAAAIsaspXOjkN6KpoyZcAAAAIAAAAAgfHwAIAAAAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB/fwACMzMACj4+DCns5Tfn6+Q4/+7lOP/48jrMt7ApbxERAA8zMwAFAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAKqqAAO/vz8EAAAAAAAAAAAAAAAAAAAAAH9/KgYAAAALuLIrgvr1PP8kIAv5IyEJ/aeiKf/48zr/ko4hPQAAAAL//wACAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA4OAAJAAAAAgAAAAAAAAABLi4ACwcHACTw6DfTuLEs/gAAAv0AAAD9j4ki/PryOeJYUxcrMzMABf//AAEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC+ty1Pxr8sbAAAAA0/Pw8QAAAABJmZMwUXFwALoZwlbf/5PP9GQhL9AQEA/y0qDf3/+z3/urQrhgAAAAptbSQHAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAANPNMan//0D/y8UvhQAAABxDNQ0TOjoTDQAAABrl3zXAzscx/wIBA/wBAQL9o5wn/vbvOeUuLgoxLi4AC38AAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA3NQzqczGMP3Cuy7/19AykwAAACQSEgAcgH4eW//5O/tjXxn+AQEB/x0bCfz38Tr/v7gtjQAAAA9fXx8IAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADg2TOyurMs/w4NBfvUzDL/0swxmwAAADLY0TK14do1/woJBfwAAAH+gXsf/vv1OvNaVhdBGRkAClVVAAMAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAN7XM7PFvi//AAAA/BUUB/3NxjD/0covtffwOe+EfiD/AAAA/hgWCPzx6zn/0MkxpgAAABpPTw8QPz8ACFVVAAY/PwAEAAAAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA3tczs8K7Lv8BAQP9BQQE/xIRBv7VzjL/6eE3/xsYCf8AAAD+gn0f/vfxOvFJRhBeAAAALgAAACMAAAAbAAAADgAAAAUAAAAEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADe1zOzwrsu/wAAAv0QDgb/AQAC/yYkC/09OhD/AgED/xIRB/7i2jX///s89e/nN9fz6zjV9+850uviNczx6TjLx8IuWAAAAAG/vz8EAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAN7XM7PCuy7/AAAC/QwKBf8MCgb/BQQE/wEAA/8LCQX/DAoF/2VhGf+EfyD/h4Ih/42HIv96dh3/u7Qs//31O/60rilPPz8ABKqqVQMAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA3tczs8K7Lv8AAAL9DAoF/woIBf8LCQX/DAoF/woIBf8JBwX/AAAC/wAAAf8AAAL9AAAA+ykmDP3Y0DLzn5kjXQAAAAo/PwAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADe1zOzwrsu/wAAAv0MCgX/CggF/woIBf8KCAX/CggF/woIBf8NCwb/ExAH/wAAAv1APRH/7uY396umKGsAAAAXSEgSDgAAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAN7XM7PCuy7/AAAC/QwKBf8KCAX/CggF/woIBf8KCAX/CggF/w8MBv8AAAH9PDoQ/+vjNvaimyVsAAAAGUREEQ8AAAACAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA3tczs8K7Lv8AAAL9DAoF/woIBf8KCAX/CggF/woIBf8PDAb/AAAB/Tw6EP/q4zb2o54magAAABlbSBIOAAAAAgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADe1zOzwrsu/wAAAv0MCgX/CggF/woIBf8KCAX/DwwG/wAAAf08OhD/6uM29qOcJmoAAAAYW0gSDgAAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAN7XM7PCuy7/AAAC/QwKBf8KCAX/CggF/w8MBv8AAAH9PDoQ/+rjNvajnCZqAAAAGFtIEg4AAAACAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA3tczs8K7Lv8AAAL9DAoF/woIBf8PDAb/AAAB/Tw6EP/q4zb2o5wmagAAABhbSBIOAAAAAgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADe1zOzwrsu/wAAAv0MCgX/DwwG/wAAAf08OhD/6uM29qOcJmoAAAAYW0gSDgAAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAN7XM7PCuy7/AAAC/REPB/8AAAH9PDkQ/+rjNvajnCZqAAAAGFtIEg4AAAACAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA3tczs8K7Lv8CAgP9AAAC/Tw5EP/q4zb2o5wmagAAABhbSBIOAAAAAgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADe1zOzxr8v/wAAAPs9OxD/6+M29qKdJmsAAAAYW0gSDgAAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAOLaM7G0rSv+NDEO/+zkN/eimyVsAAAAGVtIEg4AAAACAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA2NAzquXgN//Z0jL2qqMmagAAABlbSBIOAAAAAgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADPyDCX+fY77KKcJVgAAAAVSEgSDgAAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAGdnGyV1axkyAAAADTo6Ew0AAAACAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
ARROW = "arrow"                        # the arrow cursor of the window (becomes the cyan one on Windows, see install_cursor)


def install_cursor(folder):
    """Write the cyan arrow cursor next to the program (_tmp) and use it everywhere the plain arrow was used. Windows only.
    Returns the cursor name in use."""
    global ARROW
    if not IS_WINDOWS:
        return ARROW
    try:
        import base64
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "anbu.cur")
        data = base64.b64decode(CURSOR_CUR)
        if not os.path.isfile(path) or os.path.getsize(path) != len(data):
            with open(path, "wb") as f:
                f.write(data)
        ARROW = "{@" + path.replace("\\", "/") + "}"          # braces: a folder with spaces (C:/DEV/Anbu Terminal) is one name
    except Exception:                                           # noqa: BLE001
        pass
    return ARROW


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
                      r"Lost the connection to MuMu Player|does not know|saved bot_unknown|not found - touching nothing|did not fill|did not leave after|did not start - skipped|"
                      r"do not work here|Speed test stopped|needs more than \d+ to start|Nothing to claim or start|Could not reach|too late", re.I)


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


class NeonScrollbar(tk.Canvas):
    """A thin scrollbar in the window's own colours (the Windows one is a wide white bar): a dark track and a cyan thumb that
    lights up under the mouse. Works like tk.Scrollbar: give it the view's yview as command and use its set() as yscrollcommand."""
    WIDTH = 8

    def __init__(self, master, command=None, bg=BLACK):
        super().__init__(master, width=self.WIDTH, bg=bg, highlightthickness=0, bd=0, cursor=ARROW)
        self.command = command
        self.first, self.last = 0.0, 1.0
        self._grab = None
        self.track = self.create_rectangle(0, 0, 0, 0, fill="#0d0d0d", outline="")
        self.thumb = self.create_rectangle(0, 0, 0, 0, fill=CYAN_DIM, outline="")
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self.itemconfigure(self.thumb, fill=CYAN))
        self.bind("<Leave>", lambda e: self._grab is None and self.itemconfigure(self.thumb, fill=CYAN_DIM))
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", lambda e: (setattr(self, "_grab", None), self.itemconfigure(self.thumb, fill=CYAN_DIM)))

    def configure(self, cnf=None, **kw):                       # also accepts command= like tk.Scrollbar
        if "command" in kw:
            self.command = kw.pop("command")
        if cnf or kw:
            return super().configure(cnf, **kw)
    config = configure

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self._draw()

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        self.coords(self.track, w // 2 - 1, 0, w // 2 + 1, h)
        if self.last - self.first >= 0.999:                     # everything fits: no thumb
            self.coords(self.thumb, 0, 0, 0, 0)
            return
        top = self.first * h
        self.coords(self.thumb, 1, top, w - 1, max(top + 24, self.last * h))

    def _press(self, event):
        h = max(1, self.winfo_height())
        frac = event.y / h
        if self.first <= frac <= self.last:                     # on the thumb: drag it
            self._grab = frac - self.first
        elif self.command:                                      # on the track: one page up / down
            self.command("scroll", -1 if frac < self.first else 1, "pages")

    def _drag(self, event):
        if self._grab is not None and self.command:
            self.command("moveto", max(0.0, event.y / max(1, self.winfo_height()) - self._grab))


class NeonSelect(tk.Frame):
    """A drop-down in the window's style: one field ("Cultivation Trip  v"); a click (or Enter / Space / Down) opens a list over the
    window, in groups with dim headings. Up / Down + Enter pick with the keyboard, Esc or a click elsewhere closes it."""

    def __init__(self, master, var, groups, bg=CARD):
        super().__init__(master, bg=bg)
        self.var, self.groups = var, groups                     # groups: [(heading or None, [(value, label), ...]), ...]
        self.labels = {v: l for _h, items in groups for v, l in items}
        self.field = tk.Label(self, text="", bg="#0d0d0d", fg=WHITE, font=(FONT, 10), anchor="w", padx=8, pady=4, cursor=ARROW,
                              takefocus=True, highlightthickness=1, highlightbackground=CYAN_DIM, highlightcolor=CYAN,
                              disabledforeground=MUTED)
        self.field.pack(fill="x")
        self.arrow = tk.Label(self.field, text="\u25bc", bg="#0d0d0d", fg=CYAN, font=(FONT, 8), cursor=ARROW)
        self.arrow.place(relx=1.0, x=-6, rely=0.5, anchor="e")
        self.arrow.bind("<Button-1>", lambda e: self.open())
        self.pop, self.rows, self.at = None, [], 0
        for seq in ("<Button-1>", "<Return>", "<space>", "<Down>"):
            self.field.bind(seq, lambda e: self.open())
        self.field.bind("<Enter>", lambda e: self.field["state"] != "disabled" and self._paint(HOVER))
        self.field.bind("<Leave>", lambda e: self._paint("#0d0d0d"))
        var.trace_add("write", lambda *_a: self._show())
        self._show()

    def _paint(self, bg):
        self.field.configure(bg=bg)
        self.arrow.configure(bg=bg)

    def _show(self):
        self.field.configure(text=f"{SYM_CLOSED} {self.labels.get(self.var.get(), self.var.get())}")

    def open(self):
        if self.pop is not None or self.field["state"] == "disabled":
            return
        top = self.winfo_toplevel()
        pop = tk.Frame(top, bg=BLACK, highlightthickness=1, highlightbackground=CYAN)
        self.pop, self.rows = pop, []
        for heading, items in self.groups:
            if heading:
                tk.Label(pop, text=heading, bg=BLACK, fg=CYAN_DIM, font=(FONT, 8, "bold"), anchor="w", padx=8).pack(fill="x", pady=(4, 0))
            for value, label in items:
                row = tk.Label(pop, text=f"  {label}", bg=BLACK, fg=WHITE, font=(FONT, 10), anchor="w", padx=8, pady=2, cursor=ARROW)
                row.pack(fill="x")
                row.bind("<Enter>", lambda e, i=len(self.rows): self._mark(i))
                row.bind("<Button-1>", lambda e, v=value: self.pick(v))
                self.rows.append((value, row))
        values = [v for v, _r in self.rows]
        self._mark(values.index(self.var.get()) if self.var.get() in values else 0)
        top.update_idletasks()
        x = self.field.winfo_rootx() - top.winfo_rootx()
        y = self.field.winfo_rooty() - top.winfo_rooty() + self.field.winfo_height()
        need = pop.winfo_reqheight()
        if y + need > top.winfo_height() - 8:                   # no room below: open upwards
            y = max(4, y - self.field.winfo_height() - need)
        pop.place(x=x, y=y, width=max(self.field.winfo_width(), 260))
        pop.lift()
        pop.focus_set()
        pop.bind("<Escape>", lambda e: self.close())
        pop.bind("<Up>", lambda e: self._mark(self.at - 1))
        pop.bind("<Down>", lambda e: self._mark(self.at + 1))
        pop.bind("<Return>", lambda e: self.pick(self.rows[self.at][0]))
        self._outside = top.bind("<Button-1>", self._click, add="+")

    def _mark(self, i):
        if not self.rows:
            return
        self.at = i % len(self.rows)
        for j, (value, row) in enumerate(self.rows):
            on = j == self.at
            chosen = value == self.var.get()
            row.configure(bg=SELECTED if on else BLACK, fg=CYAN if (on or chosen) else WHITE,
                          text=("\u25b8 " if chosen else "  ") + self.labels[value])

    def _click(self, event):
        w = event.widget
        while w is not None:
            if w is self.pop:
                return
            w = getattr(w, "master", None)
        self.close()

    def pick(self, value):
        self.var.set(value)
        self.close()
        self.field.focus_set()

    def close(self):
        if self.pop is None:
            return
        try:
            self.winfo_toplevel().unbind("<Button-1>", self._outside)
        except Exception:                                       # noqa: BLE001
            pass
        self.pop.destroy()
        self.pop, self.rows = None, []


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

    def toggle(self):
        """The RAGE button of the window does the same as F6 (the mouse is then over this window, so it waits until it leaves)."""
        self._toggle_asked = True

    def poll(self, now):
        down = bool(self.user32.GetAsyncKeyState(self.VK_F6) & 0x8000)
        if (down and not self._was_down) or getattr(self, "_toggle_asked", False):      # F6 was just pressed (or the button)
            self._toggle_asked = False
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
                         takefocus=True, cursor=ARROW)
        self.dollar = tk.Label(self, text="$", bg=GOLD_BG, fg=GOLD, font=(FONT, 12, "bold"))
        self.dollar.pack(side="left", expand=True, anchor="e", padx=(8, 2))           # (expand both halves: centred in an equal width)
        self.text = tk.Label(self, text="Donate", bg=GOLD_BG, fg=WHITE, font=(FONT, 9, "bold"))
        self.text.pack(side="left", expand=True, anchor="w", padx=(0, 8), pady=2)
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
                         takefocus=True, cursor=ARROW)
        self.icon = tk.Canvas(self, width=20, height=14, bg=DISCORD_BG, highlightthickness=0, bd=0)
        self.icon.create_polygon(2, 3, 6, 1, 8.5, 2.2, 11.5, 2.2, 14, 1, 18, 3, 19.5, 10, 15.5, 12.5, 14.2, 10.8, 5.8, 10.8,
                                 4.5, 12.5, 0.5, 10, fill=DISCORD, outline=DISCORD, smooth=True, tags="logo")
        self.icon.create_oval(5, 5, 8, 8, fill=DISCORD_BG, outline=DISCORD_BG, tags="eye")
        self.icon.create_oval(12, 5, 15, 8, fill=DISCORD_BG, outline=DISCORD_BG, tags="eye")
        self.icon.pack(side="left", expand=True, anchor="e", padx=(8, 3), pady=2)
        self.text = tk.Label(self, text="Discord", bg=DISCORD_BG, fg=WHITE, font=(FONT, 9, "bold"))
        self.text.pack(side="left", expand=True, anchor="w", padx=(0, 8), pady=2)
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


class HelpButton(tk.Frame):
    """'Help (F1)': the same shape as Discord and Donate, dark red with a thin dim red border and a red cross (first aid) as its sign.
    Click, Enter or Space opens Help."""

    def __init__(self, master, command):
        super().__init__(master, bg=HELP_BG, highlightthickness=2, highlightbackground=HELP_DIM, highlightcolor=CYAN,
                         takefocus=True, cursor=ARROW)
        self.icon = tk.Canvas(self, width=14, height=14, bg=HELP_BG, highlightthickness=0, bd=0)
        self.icon.create_rectangle(5, 1, 9, 13, fill=MASK_RED, outline="")
        self.icon.create_rectangle(1, 5, 13, 9, fill=MASK_RED, outline="")
        self.icon.pack(side="left", expand=True, anchor="e", padx=(8, 4), pady=2)
        self.text = tk.Label(self, text="Help (F1)", bg=HELP_BG, fg=WHITE, font=(FONT, 9, "bold"))
        self.text.pack(side="left", expand=True, anchor="w", padx=(0, 8), pady=2)
        for widget in (self, self.icon, self.text):
            widget.bind("<Button-1>", lambda e: command(), add="+")
            widget.bind("<Enter>", lambda e: self._paint(HELP_HOVER), add="+")
            widget.bind("<Leave>", lambda e: self._paint(HELP_BG), add="+")
        self.bind("<Return>", lambda e: command())
        self.bind("<space>", lambda e: command())

    def _paint(self, color):
        for widget in (self, self.icon, self.text):
            widget.configure(bg=color)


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
        self.raining = False           # the motion behind the log (while a mode runs)
        self._cols = []                # rain columns: [bottom y, (tail, middle, head) items]
        self._t0 = 0.0
        self.src_alpha = None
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
                r, g, b = img.split()                           # the mask's own light decides how solid it is: black around
                from PIL import ImageChops                      # it is see-through, so the rain falls behind the mask
                self.src_alpha = ImageChops.lighter(r, ImageChops.lighter(g, b)).point(mask_alpha)   # dark parts see-through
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
        scale = min(self.w / iw, self.h / ih) * 0.92
        size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
        smooth = getattr(Image, "Resampling", Image).BICUBIC      # (LANCZOS leaves a ring around the edge of the mask)
        base = self.src.resize(size, smooth)
        if self.src_alpha is not None:
            try:
                base = base.convert("RGBA")
                base.putalpha(self.src_alpha.resize(size, smooth))
            except Exception:                                   # noqa: BLE001
                pass
        self._photo = ImageTk.PhotoImage(base)
        self.create_image(self.w // 2, self.h // 2, image=self._photo, tags="bg")
        self.tag_lower("bg")
        if self.raining:
            self._make_rain()

    # ---- the rain behind the log while a mode runs (as on the website): red 0 / 1 columns fall behind the Anbu mask, which stays
    # still. Only about half of the columns fall at a time, at two speeds, each a short fading trail (dark tail, middle, bright head).
    # A step only moves canvas items (no image is made again), and only while a mode runs.
    RAIN = 26                          # px between two rain columns
    RAIN_COLORS = ("#2a0d11", "#4a1820", "#8c2a37")      # tail, middle, head (dim: the log stays readable on top)
    RAIN_SHARE = 0.55                  # share of the columns that fall at the same time

    def _make_rain(self):
        self.delete("rain")
        self._cols = []
        for i in range(max(1, self.w // self.RAIN)):
            if random.random() < self.RAIN_SHARE:
                self._new_drop(i, random.randint(-self.h, self.h))

    def _new_drop(self, i, bottom):
        """Column i: a new trail whose head ends at y = bottom (above the top when it starts again)."""
        step = self._line_height()
        self.delete(f"r{i}")
        x, y = i * self.RAIN + 4, bottom
        for n, color in zip((random.randint(3, 6), random.randint(2, 3), 1)[::-1], self.RAIN_COLORS[::-1]):
            text = "\n".join(random.choice("01") for _ in range(n))       # head first (bottom), then upwards: middle, tail
            self.create_text(x, y, anchor="sw", text=text, fill=color, font=(FONT, 10), tags=("rain", f"r{i}"))
            y -= n * step
        drop = {"i": i, "bottom": bottom, "top": y, "speed": random.choice((4, 5, 6, 7)), "tick": 0}   # px per tick: smooth
        self._cols = [c for c in self._cols if c["i"] != i] + [drop]
        self.tag_lower("rain")                                  # behind the mask and the log text

    def start_motion(self):
        if not self.raining:
            self.raining = True
            self._make_rain()

    def stop_motion(self):
        if self.raining:
            self.raining = False
            self.delete("rain")
            self._cols = []

    def motion_step(self):
        if not self.raining or self.h < 40:
            return
        step = self._line_height()
        for drop in list(self._cols):
            if drop["top"] > self.h:                            # gone past the bottom: a new trail above the top, a little later
                self._new_drop(drop["i"], -random.randint(0, self.h // 2))
                continue
            dy = drop["speed"]                                  # a few pixels every tick (not a whole line every other tick)
            drop["bottom"] += dy
            drop["top"] += dy
            drop["tick"] += dy
            self.move(f"r{drop['i']}", 0, dy)
            if drop["tick"] >= step:                            # one line further: sometimes the head shows the other digit
                drop["tick"] -= step
                if random.random() < 0.25:
                    head = self.find_withtag(f"r{drop['i']}")
                    if head:
                        self.itemconfigure(head[0], text=random.choice("01"))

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
        try:
            self.configure(cursor=install_cursor(os.path.join(HERE, "_tmp")))  # the cyan arrow (Windows)
        except tk.TclError:                                     # this Tk cannot load it: the plain arrow everywhere
            global ARROW
            ARROW = "arrow"
            self.configure(cursor=ARROW)
        self.title(WINDOW_TITLE)
        icon = find_icon()
        if icon:
            try:
                self.iconbitmap(default=icon)                   # title bar, taskbar and the Help / Time zones windows
            except tk.TclError:                                 # not Windows, or not a valid .ico: keep the default icon
                pass
        w = min(1300, self.winfo_screenwidth() - 60)        # never bigger than the screen (room for the log header)
        h = min(740, self.winfo_screenheight() - 100)
        self.geometry(f"{w}x{h}+30+30")
        self.minsize(1040, 560)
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
        ui = self._load_ui()
        self.potato = bool(ui.get("potato", ui.get("animations", True) is False))     # (1.x saved "animations": false)
        self.anim_on = not self.potato
        self._build()
        self.potato_btn.configure(text=self._potato_text(), fg=ORANGE if self.potato else WHITE)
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
        self._dark_title(self)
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
        self._anim_n, self._anim_last, self._anim_lag, self._anim_slow, self._play_on = 0, time.time(), 0.0, False, True
        self.after(ANIM_MS, self._anim)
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
                      font=(FONT, size, "bold"), cursor=ARROW, pady=pady, takefocus=True,
                      highlightthickness=2, highlightbackground=CYAN_DIM, highlightcolor=CYAN)
        b.bind("<Return>", lambda e: b.invoke())
        self._hover(b, "#0d0d0d", HOVER)
        self.lockables.append(b)
        return b

    def _small_button(self, parent, text, command, width=None):
        look = dict(bg="#0d0d0d", fg=WHITE, activebackground=HOVER, activeforeground=WHITE, disabledforeground=MUTED,
                    relief="flat", bd=0, font=(FONT, 9), cursor=ARROW, pady=2, takefocus=True,
                    highlightthickness=2, highlightbackground=CYAN_DIM, highlightcolor=CYAN)
        if width:
            look["width"] = width
        b = tk.Button(parent, text=text, command=command, **look)
        b.bind("<Return>", lambda e: b.invoke())
        self._hover(b, "#0d0d0d", HOVER)
        return b

    @staticmethod
    def _card(parent):
        return tk.Frame(parent, bg=CARD)

    @staticmethod
    def _section(parent, text):
        """A section title in the terminal style: '> options' a bit bigger than the rows, then a dim line to the right edge."""
        row = tk.Frame(parent, bg=BLACK)
        row.pack(fill="x", pady=(12, 4), padx=(0, 4))
        tk.Label(row, text=text, bg=BLACK, fg=CYAN, font=(FONT, 11, "bold")).pack(side="left")
        tk.Frame(row, bg=EDGE, height=1).pack(side="left", fill="x", expand=True, padx=(10, 0), pady=(3, 0))

    # --------------------------------------------------------------------- layout
    def _build(self):
        left = tk.Frame(self, bg=BLACK, width=LEFT_W)
        left.pack(side="left", fill="y", padx=(14, 7), pady=(4, 14))
        left.pack_propagate(False)
        self._build_controls(left)

        # --- scrollable area: the options, then the modes, then the tools
        holder = tk.Frame(left, bg=BLACK)
        holder.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(holder, bg=BLACK, highlightthickness=0)
        bar = NeonScrollbar(holder, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y", padx=(4, 0))
        self.canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(self.canvas, bg=BLACK)
        win = self.canvas.create_window((0, 0), window=inner, anchor="nw")
        self._scroll_inner = inner
        inner.bind("<Configure>", lambda e: self._fit_scroll())
        self.canvas.bind("<Configure>", lambda e: (self.canvas.itemconfigure(win, width=e.width), self._fit_scroll()))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

        self._section(inner, "> options")
        self._build_wb(inner)
        self._build_spam(inner)
        self._build_rage(inner)
        self._section(inner, "> mode")
        tk.Label(inner, text="Click a mode to see what to open in the game first.", bg=BLACK, fg=MUTED,
                 font=(FONT, 9, "italic")).pack(anchor="w", pady=(0, 2))
        for mode in MODES:
            self._build_mode(inner, mode)
        self._section(inner, "> tools")
        self._build_tools(inner)
        tk.Label(inner, text=WATERMARK, bg=BLACK, fg=WATERMARK_FG, font=(FONT, 8)).pack(anchor="w", pady=(10, 0))

        right = tk.Frame(self, bg=BLACK)
        right.pack(side="right", fill="both", expand=True, padx=(7, 14), pady=(4, 14))
        self._build_log(right)

    def _build_controls(self, left):
        """Pinned at the top (never scrolls away): title, START / STOP, summary of the next run, status, readiness line."""
        self.header = tk.Label(left, text=HEADER, bg=BLACK, fg=CYAN, font=(FONT, 18, "bold"))   # (the title bar shows the name)
        # the top block: the status (IDLE / RUNNING / STOPPED) over START | STOP
        row = tk.Frame(left, bg=BLACK)
        row.pack(fill="x", pady=(0, 3))
        self._top_row = row
        for col in (0, 1):
            row.grid_columnconfigure(col, weight=1, uniform="top")

        box = tk.Frame(row, bg=BLACK)                           # no frame around it: plain lines over START | STOP
        box.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(0, 6))
        self.status_box = box
        self.status_line = tk.Frame(box, bg=BLACK)              # line 1: RUNNING / IDLE and the mode
        self.status_line.pack(fill="x", padx=2, pady=(2, 2))
        self.status_main = tk.Label(self.status_line, text=" ", bg=BLACK, fg=WHITE, font=(FONT, 10, "bold"), anchor="w",
                                    justify="left", wraplength=LEFT_W - 20)
        self.status_main.pack(side="left", fill="x", expand=True)
        self.status_line2 = tk.Frame(box, bg=BLACK)             # line 2: the run time (cyan), then W / L right next to it
        self.status_time = tk.Label(self.status_line2, text="", bg=BLACK, fg=CYAN, font=(FONT, 10, "bold"), anchor="w")
        self.status_time.pack(side="left")
        self.wl_dot = tk.Label(self.status_line2, text=f"  {SYM_DOT}  ", bg=BLACK, fg=MUTED, font=(FONT, 10))
        self.wl_dot.pack(side="left")
        self.wl_w = tk.Label(self.status_line2, text="", bg=BLACK, fg=WL_FG, font=(FONT, 10, "bold"))
        self.wl_w.pack(side="left")
        self.wl_sep = tk.Label(self.status_line2, text="", bg=BLACK, fg=MUTED, font=(FONT, 10))
        self.wl_sep.pack(side="left")
        self.wl_l = tk.Label(self.status_line2, text="", bg=BLACK, fg=WL_FG, font=(FONT, 10, "bold"))
        self.wl_l.pack(side="left")
        self._status_layout = None
        self._flash_w = self._flash_l = 0
        self.status_sub1 = tk.Label(box, text=" ", bg=BLACK, fg=WHITE, font=(FONT, 8), anchor="w", justify="left",
                                    wraplength=LEFT_W - 20)        # the extra lines are packed by _refresh_status
        self.status_sub2 = tk.Label(box, text=" ", bg=BLACK, fg=WHITE, font=(FONT, 8), anchor="w", justify="left",
                                    wraplength=LEFT_W - 20)

        self.start_btn = tk.Button(row, text=f"{SYM_RUN} START", command=self.start_selected, state="disabled", bg=BTN_BG,
                                   fg=CYAN, activebackground=HOVER, activeforeground=CYAN, disabledforeground=CYAN_DIM,
                                   relief="flat", bd=0, font=(FONT, 11, "bold"), cursor=ARROW, takefocus=True, pady=3,
                                   highlightthickness=2, highlightbackground=BTN_EDGE, highlightcolor=CYAN)
        self.start_btn.bind("<Return>", lambda e: self.start_btn.invoke())
        self.start_btn.grid(row=1, column=0, sticky="nsew", padx=(0, 3))
        Tooltip(self.start_btn, "Runs the selected mode with the options below (Ctrl+Enter).")
        self.stop_btn = tk.Button(row, text=f"{SYM_STOP} STOP (Esc)", command=self.stop, state="disabled", bg=BTN_BG,
                                  fg=MASK_RED, activebackground="#2a1215", activeforeground=MASK_RED_HOVER,
                                  disabledforeground=MASK_RED_DIM_FG, relief="flat", bd=0, font=(FONT, 10, "bold"), cursor=ARROW,
                                  takefocus=True, pady=3, highlightthickness=2, highlightbackground=BTN_EDGE, highlightcolor=CYAN)
        self.stop_btn.bind("<Return>", lambda e: self.stop_btn.invoke())
        self.stop_btn.grid(row=1, column=1, sticky="nsew", padx=(3, 0))
        Tooltip(self.stop_btn, "Stops the running mode now (Esc). The game stays where it is.")

        self.summary = tk.Label(left, text=" ", bg=BLACK, fg=MUTED, font=(FONT, 9, "italic"), anchor="w", justify="left",
                                wraplength=LEFT_W - 10)
        self.summary.pack(fill="x", pady=(0, 2))


    def _build_ready(self, parent):
        """At the bottom of the list, under Tools: is MuMu Player there, was adb.exe found, is the screen 1920x1080 (+ Recheck),
        then the root@anbu-terminal line."""
        ready = tk.Frame(parent, bg=BLACK)                      # one row as wide as Help + Discord + Donate:
        ready.pack(fill="x")                                    # [MuMu v | ADB v | 1920x1080 v] [Recheck]
        self.ready_frame = ready
        self.ready_labels = {}
        # MuMu | ADB | 1920x1080 | Recheck spread over the whole width with EQUAL gaps (spacers that share the free room):
        # MuMu starts under Help's left edge, Recheck ends under Discord's right edge, no empty hole before Recheck
        for i, (key, name) in enumerate((("mumu", "MuMu"), ("adb", "ADB"), ("res", "1920x1080"))):
            lb = tk.Label(ready, text=name, bg=BLACK, fg=WHITE, font=(FONT, 9), padx=0, pady=4)
            lb.pack(side="left", padx=(3, 0) if i == 0 else 0)  # 3 = the padding left of Help
            self.ready_labels[key] = (lb, name)
            tk.Frame(ready, bg=BLACK, width=8).pack(side="left", fill="x", expand=True)        # a gap
        self.recheck_btn = self._small_button(ready, "\u21bb Recheck", self._check_ready)
        self.recheck_btn.pack(side="left", padx=(0, 3))
        Tooltip(self.recheck_btn, "Asks the emulator again: is MuMu connected, was adb.exe found, is the screen 1920x1080?")
        # when a check fails: what is wrong and a link that helps (packed under the line above only then)
        self.help_row = tk.Frame(self._log_head.master, bg=BLACK)
        self.help_label = tk.Label(self.help_row, text=" ", bg=BLACK, fg=ERROR_FG, font=(FONT, 9), anchor="w", justify="left",
                                   wraplength=LEFT_W - 190)
        self.help_label.pack(side="left", fill="x", expand=True)
        self.help_url = URL_MUMU
        self.help_btn = self._small_button(self.help_row, "Get MuMu Player", lambda: webbrowser.open(self.help_url))
        self.help_btn.pack(side="right")
        self.help_tip = Tooltip(self.help_btn, URL_MUMU)
        self.help_shown = False

    def _switch(self, parent, title, var, tip=None):
        """The ON / OFF row of every option, slim like the mode rows: a bar on the left (cyan while ON), the name, and ON / OFF on
        the right. A click anywhere on it (or Space / Enter) switches it."""
        head = tk.Frame(parent, bg=CARD)
        head.pack(fill="x")
        accent = tk.Frame(head, bg=EDGE, width=3)
        accent.pack(side="left", fill="y")
        btn = tk.Checkbutton(head, text=title, variable=var, indicatoron=0, bg=CARD, fg=WHITE, selectcolor=CARD,
                             activebackground=HOVER, activeforeground=WHITE, disabledforeground=MUTED, relief="flat", bd=0,
                             offrelief="flat", overrelief="flat", font=(FONT, 10, "bold"), cursor=ARROW, anchor="w", padx=10,
                             pady=5, takefocus=True, highlightthickness=1, highlightbackground=CARD, highlightcolor=CYAN_DIM)
        btn.pack(side="left", fill="x", expand=True)
        state = tk.Label(head, text="", bg=CARD, font=(FONT, 9, "bold"), padx=10, cursor=ARROW)
        state.pack(side="right")
        state.bind("<Button-1>", lambda e: btn["state"] != "disabled" and btn.invoke())

        def refresh(*_args):
            on = bool(var.get())
            state.configure(text="ON" if on else "OFF", fg=CYAN if on else MUTED)
            accent.configure(bg=CYAN if on else EDGE)
            btn.configure(selectcolor=SELECTED if on else CARD, bg=SELECTED if on else CARD)
            head.configure(bg=SELECTED if on else CARD)
            state.configure(bg=SELECTED if on else CARD)
        var.trace_add("write", refresh)
        refresh()
        self.lockables.append(btn)
        if tip:
            Tooltip(btn, tip)
            Tooltip(state, tip)
        return btn

    def _build_rage(self, parent):
        """Rage Click as the third option (Windows only): the same slim row; F6 anywhere or a click on it switches it."""
        card = self._card(parent)
        if IS_WINDOWS:                                          # (built everywhere, shown on Windows only)
            card.pack(fill="x", pady=2, padx=(0, 4))
        head = tk.Frame(card, bg=CARD)
        head.pack(fill="x")
        self.rage_accent = tk.Frame(head, bg=EDGE, width=3)
        self.rage_accent.pack(side="left", fill="y")
        name = tk.Label(head, text="Rage Click (F6)", bg=CARD, fg=WHITE, font=(FONT, 10, "bold"), anchor="w", padx=10, pady=5,
                        cursor=ARROW)
        name.pack(side="left", fill="x", expand=True)
        self.rage_bar = tk.Label(head, text=RAGE_IDLE, bg=CARD, fg=MUTED, font=(FONT, 9, "bold"), padx=10, cursor=ARROW)
        self.rage_bar.pack(side="right", fill="y")
        self._rage_parts = (head, name)
        for w in (name, self.rage_bar, head):
            w.bind("<Button-1>", lambda e: self.rage.toggle() if self.rage is not None else None)
            Tooltip(w, RAGE_TIP)

    def _build_wb(self, parent):
        """The World Boss option, valid for every mode: one ON / OFF button (ON opens the settings below it), the Boss 1 / Boss 2
        times (pre-filled for this PC's time zone, the bot works on the PC clock) and the place to go back to afterwards."""
        card = self._card(parent)
        card.pack(fill="x", pady=2, padx=(0, 4))
        self.wb_var = tk.BooleanVar(value=False)                 # always OFF when the window opens
        self.wb_open = False
        self._switch(card, WB_TITLE, self.wb_var, "Leaves your mode at the boss times you set, fights Leaf Village Defense, then "
                                                    "goes back to the place picked below. ON opens its settings.")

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
            line = tk.Frame(self.wb_frame, bg=CARD)
            line.grid(row=i + 2, column=0, columnspan=4, sticky="w", pady=2)
            tk.Label(line, text=f"Boss {i + 1}", bg=CARD, fg=WHITE, font=(FONT, 10), width=7, anchor="w").pack(side="left")
            for j, var in enumerate((self.boss_h[i], self.boss_m[i])):
                if j:
                    tk.Label(line, text=":", bg=CARD, fg=CYAN, font=(FONT, 12, "bold")).pack(side="left", padx=3)
                entry = tk.Entry(line, textvariable=var, width=3, justify="center", font=(FONT, 12),
                                 bg="#111111", fg=WHITE, insertbackground=CYAN, disabledbackground=CARD,
                                 disabledforeground=MUTED, relief="flat", highlightthickness=1,
                                 highlightbackground=CYAN_DIM, highlightcolor=CYAN, validate="key", validatecommand=digits)
                entry.pack(side="left")
                self.lockables.append(entry)
                var.trace_add("write", lambda *_a: self._refresh_summary())
        tk.Label(self.wb_frame, text="Empty hour = that boss is skipped.", bg=CARD, fg=MUTED,
                 font=(FONT, 8), justify="left", wraplength=WRAP).grid(row=4, column=0, columnspan=4, sticky="w", pady=(2, 0))
        note = tk.Frame(self.wb_frame, bg=CARD)
        note.grid(row=5, column=0, columnspan=4, sticky="we", pady=(6, 0))
        tk.Label(note, justify="left", wraplength=WRAP - 120, bg=CARD, fg=WHITE, font=(FONT, 9), anchor="w",
                 text=f"In game: 12:00 and 20:00 UTC. Pre-filled for this PC (UTC{format_offset(offset)}).").pack(side="left", anchor="w")
        tz = self._small_button(note, "Time zones (i)", self.show_utc)
        tz.pack(side="right", anchor="n", padx=(6, 0))
        Tooltip(tz, "A table of UTC time zones and the two boss times on each clock.")

        tk.Label(self.wb_frame, text=WB_BACK, bg=CARD, fg=WHITE, font=(FONT, 9, "bold")).grid(
            row=6, column=0, columnspan=4, sticky="w", pady=(10, 2))
        self.wb_return = tk.StringVar(value=WB_AUTO)
        self.wb_return.trace_add("write", lambda *_a: self._refresh_summary())
        self.wb_select = NeonSelect(self.wb_frame, self.wb_return, WB_GROUPS)
        self.wb_select.grid(row=7, column=0, columnspan=4, sticky="we")
        self.lockables.append(self.wb_select.field)
        Tooltip(self.wb_select.field, "Auto: the place of the mode you start (Squad Assembly: the card under PLAY; Story and Ranked "
                                      "Battle: Cultivation Trip). Or pick a place yourself.")

        self.wb_var.trace_add("write", lambda *_a: self._toggle_wb())
        self._toggle_wb()

    def _toggle_wb(self):
        """ON opens the settings under the button, OFF closes them."""
        self.wb_open = bool(self.wb_var.get())
        if self.wb_open:
            self.wb_frame.pack(fill="x", padx=(13, 10), pady=(4, 10))
        else:
            self.wb_frame.pack_forget()
        self._refresh_summary()

    def _build_spam(self, parent):
        """Spam Ninja Ultimate: the same ON / OFF button as World Boss. OFF = only the button; ON = what it does plus a red WARNING!
        and the supervise message."""
        card = self._card(parent)
        card.pack(fill="x", pady=2, padx=(0, 4))
        self.spam_var = tk.BooleanVar(value=False)               # always OFF when the window opens
        self._switch(card, SPAM_LABEL, self.spam_var, SPAM_TIP)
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
        row = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=BLACK, highlightcolor=CYAN_DIM, takefocus=True,
                       cursor=ARROW)
        row.pack(fill="x", pady=2, padx=(0, 4))
        accent = tk.Frame(row, bg=EDGE, width=3)                          # cyan while the row is selected
        accent.pack(side="left", fill="y")
        mark = tk.Label(row, text="›", bg=CARD, fg=MUTED, font=(FONT, 12, "bold"), width=2)          # > / >> when selected
        mark.pack(side="left", padx=(2, 0), anchor="n", pady=(3, 0))
        body = tk.Frame(row, bg=CARD)
        body.pack(side="left", fill="x", expand=True, padx=(0, 6), pady=4)
        name = tk.Label(body, text=mode["name"], bg=CARD, fg=WHITE, font=(FONT, 11, "bold"), anchor="w")
        name.pack(fill="x")
        detail = tk.Frame(body, bg=CARD)                                   # packed only while the row is selected
        tag = tk.Label(detail, text=mode.get("tag", ""), bg=CARD, fg=MUTED, font=(FONT, 8), anchor="w")
        tag.pack(fill="x")
        head1 = tk.Label(detail, text="OPEN FIRST", bg=CARD, fg=CYAN, font=(FONT, 8, "bold"), anchor="w")
        head1.pack(fill="x", pady=(6, 0))
        open_lbl = tk.Label(detail, text=mode["open"] + " Then press START.", bg=CARD, fg=WHITE, font=(FONT, 9), anchor="w",
                            justify="left", wraplength=WRAP - 40)
        open_lbl.pack(fill="x")
        head2 = tk.Label(detail, text="WHAT IT DOES", bg=CARD, fg=CYAN, font=(FONT, 8, "bold"), anchor="w")
        head2.pack(fill="x", pady=(4, 0))
        tip_lbl = tk.Label(detail, text=mode["tip"], bg=CARD, fg="#cfcfcf", font=(FONT, 9), anchor="w", justify="left",
                           wraplength=WRAP - 40)
        tip_lbl.pack(fill="x")
        more = tk.Label(detail, text=f"more in Help {SYM_CLOSED}", bg=CARD, fg=CYAN_DIM, font=(FONT, 8, "underline"), anchor="w",
                        cursor=ARROW)
        more.pack(fill="x", pady=(3, 0))
        more.bind("<Button-1>", lambda e, t=mode["name"].upper(): self.after(1, lambda: self.show_help(t)))
        more.bind("<Enter>", lambda e: more.configure(fg=CYAN))
        more.bind("<Leave>", lambda e: more.configure(fg=CYAN_DIM))
        parts = [row, mark, body, name, tag, detail, head1, open_lbl, head2, tip_lbl, more]
        Tooltip(name, f"{mode['name']}: {mode.get('tag', '')}. Click to see what to open in the game first.")
        Tooltip(more, f"Opens Help at {mode['name'].upper()}: the whole mode, step by step.")
        if mode.get("choices"):                                   # Squad Assembly: which card to play (chips above OPEN FIRST)
            self.squad_var = tk.StringVar(value=mode["choices"][0][0])
            self.squad_var.trace_add("write", lambda *_a: self._refresh_summary())
            head0 = tk.Label(detail, text="PLAY", bg=CARD, fg=CYAN, font=(FONT, 8, "bold"), anchor="w")
            head0.pack(fill="x", pady=(6, 2), before=head1)
            picks = tk.Frame(detail, bg=CARD)
            picks.pack(fill="x", before=head1)
            parts += [head0, picks]
            for value, label in mode["choices"]:
                rb = tk.Radiobutton(picks, text=label, variable=self.squad_var, value=value, indicatoron=0, bg=SWITCH_OFF,
                                    fg=WHITE, selectcolor=SWITCH_ON, activebackground=SWITCH_ON_HOVER, activeforeground=WHITE,
                                    disabledforeground=MUTED, font=(FONT, 8, "bold"), bd=0, relief="flat", padx=6, pady=2,
                                    cursor=ARROW, takefocus=True, highlightthickness=1, highlightbackground=EDGE,
                                    highlightcolor=CYAN)
                rb.pack(side="left", padx=(0, 4))
                self.lockables.append(rb)
                Tooltip(rb, {"blood": "Blood Clash: the left card of Squad Assembly.",
                             "infinite": "The Infinite Trial: the middle card (opens at Blood Clash floor 6000). While it is "
                                         "locked the bot plays Blood Clash.",
                             "weekly": "Weekly Assault: the right card. The bot stops by itself at 'Limit reached'."}[value])
        for widget in parts:
            if widget is not more:
                widget.bind("<Enter>", lambda e, r=row: self._hover_mode(r, True), add="+")
                widget.bind("<Leave>", lambda e, r=row: self._hover_mode(r, False), add="+")
        if not hasattr(self, "_accents"):
            self._accents = {}
        self._accents[id(row)] = accent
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
        """Tools, in the order a new player needs them: get MuMu Player, fix the resolution, check the connection, ask the bot where
        it is, copy the diagnostics, show / hide the tap dots. Each has a symbol in front (all in Consolas)."""
        self.tools_open = False
        self.tools_head = self._small_button(inner, f"{SYM_CLOSED} Explore", self._toggle_tools)
        self.tools_head.configure(anchor="w", font=(FONT, 10, "bold"), padx=8, pady=4)
        self.tools_head.pack(fill="x", pady=(0, 2), padx=(0, 4))
        self.tools_body = tk.Frame(inner, bg=BLACK)
        tool_args = dict(TOOLS)
        items = [
            ("\u2193", "Get MuMu Player", lambda: webbrowser.open(URL_MUMU), False, "Opens the MuMu Player website (download)."),
            ("\u25a1", "1920x1080 fix", lambda: webbrowser.open(URL_RESOLUTION), False,
             "Opens MuMu Player's guide to the resolution setting (the bot needs exactly 1920x1080)."),
            ("\u2194", "Check connection", lambda: self._launch_tool("Check connection", tool_args["Check connection"]), True,
             "Checks the connection to MuMu Player and the screen size; the answer is in the log."),
            ("\u2302", "Where am I?", lambda: self._launch_tool("Where am I?", tool_args["Where am I?"]), True,
             "Says which screen the bot recognises right now and which mode starts from it. Clicks nothing."),
            ("\u2261", "Copy diagnostics", self.copy_diagnostics, False,
             "Copies versions, files, the emulator check, your options and the last 50 log lines. Paste them into your message to "
             "the developers."),
            ("\u25cf", "Show tap dots", lambda: self._launch_tool("Show tap dots", tool_args["Show tap dots"]), True,
             "Draws a dot in MuMu Player wherever a tap lands, to check that taps hit the buttons."),
            ("\u25cb", "Hide tap dots", lambda: self._launch_tool("Hide tap dots", tool_args["Hide tap dots"]), True,
             "Switches the tap dots off again."),
            ("[ ]", "Potato PC mode", self._toggle_potato, False,
             "For slow PCs: no animations at all, and the bot looks at the screen at most once a second (less CPU; it reacts up to "
             "1 s later). Used from the next START. Remembered."),
        ]
        for symbol, text, command, locks, tip in items:
            b = self._button(self.tools_body, f"{symbol}  {text}", command, size=9, pady=4)
            if text == "Potato PC mode":
                self.potato_btn = b
            b.configure(anchor="w", padx=10)
            if not locks:
                self.lockables.remove(b)                         # links and diagnostics work while a mode runs too
            b.pack(fill="x", pady=2, padx=(0, 4))
            Tooltip(b, tip)

    UI_FILE = os.path.join(HERE, "_tmp", "ui.json")             # small window settings that survive updates (now: animations)

    def _load_ui(self):
        try:
            with open(self.UI_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:                                       # noqa: BLE001
            return {}

    def _potato_text(self):
        return f"{'[x]' if self.potato else '[ ]'}  Potato PC mode"

    def _toggle_potato(self):
        """Tools > Potato PC mode: no animations and (from the next START) at most one look at the screen per second.
        Remembered in _tmp/ui.json."""
        self.potato = not self.potato
        self.anim_on = not self.potato
        self.potato_btn.configure(text=self._potato_text(), fg=ORANGE if self.potato else WHITE)
        try:
            os.makedirs(os.path.dirname(self.UI_FILE), exist_ok=True)
            with open(self.UI_FILE, "w", encoding="utf-8") as f:
                ui = {k: v for k, v in self._load_ui().items() if k != "animations"}
                json.dump({**ui, "potato": self.potato}, f)
        except Exception:                                       # noqa: BLE001
            pass
        if self.potato:
            self.log_view.stop_motion()
            self._play_on, self._flash_w, self._flash_l = True, 0, 0
            self._refresh_status()

    def _toggle_tools(self):
        self.tools_open = not self.tools_open
        self.tools_head.configure(text=f"{SYM_OPEN} Explore" if self.tools_open else f"{SYM_CLOSED} Explore")
        if self.tools_open:
            self.tools_body.pack(fill="x", after=self.tools_head)
        else:
            self.tools_body.pack_forget()

    HEAD_ROW = 36                      # px: both rows of the log header are this tall, so left and right line up
    HEAD_GAP = 14                      # px between '> log', the up time and the PC time (all the same)

    def _build_log(self, right):
        """The log on the right, written over the Anbu mask, with its small tools."""
        # ONE grid of two rows, so the left and the right side sit on the same lines (both centred in the row):
        #   row 0: [> log  PC  Up]                    [Help  Discord  Donate]
        #   row 1: [Latest  Show  Folder  Clear]      [MuMu | ADB | 1920x1080   Recheck]
        head = tk.Frame(right, bg=BLACK)
        head.pack(fill="x")
        head.grid_columnconfigure(1, weight=1)
        for r in (0, 1):
            head.grid_rowconfigure(r, minsize=self.HEAD_ROW, uniform="head")

        top = tk.Frame(head, bg=BLACK)
        top.grid(row=0, column=0, sticky="w", pady=(0, 3))
        tk.Label(top, text="> log", bg=BLACK, fg=CYAN, font=(FONT, 10, "bold")).pack(side="left")    # no fixed width:
        # just the digits, no frame: first how long the window has been open, then this PC's time
        self.uptime_lbl = tk.Label(top, text="00:00:00", bg=BLACK, fg=WHITE, font=(FONT, 10))
        self.uptime_lbl.pack(side="left", padx=(self.HEAD_GAP, 0))                 # the same gap log | up | PC
        self.clock_lbl = tk.Label(top, text="--:--:--", bg=BLACK, fg=MUTED, font=(FONT, 10))
        self.clock_lbl.pack(side="left", padx=(self.HEAD_GAP, 0))
        tools = tk.Frame(head, bg=BLACK)
        tools.grid(row=1, column=0, sticky="w", pady=(3, 0))
        self.latest_btn = self._small_button(tools, f"{SYM_DOWN} Latest", lambda: self.log_view.jump_to_latest(), width=8)
        self.latest_btn.configure(state="disabled")
        self.latest_btn.pack(side="left")
        Tooltip(self.latest_btn, "Jump to the newest line (the log stops following when you scroll up).")
        self.filter_btn = self._small_button(tools, "Show: all", self._toggle_filter, width=10)
        self.filter_btn.pack(side="left", padx=(6, 0))
        Tooltip(self.filter_btn, "Switches the log between all lines and only the warnings and errors.")
        folder_btn = self._small_button(tools, "Folder", self.open_log_folder, width=8)
        folder_btn.pack(side="left", padx=(6, 0))
        Tooltip(folder_btn, "Opens the folder that holds bot_log.txt.")
        clear_btn = self._small_button(tools, "Clear", lambda: self.log_view.clear(), width=8)
        clear_btn.pack(side="left", padx=(6, 0))
        Tooltip(clear_btn, "Empties the log window (bot_log.txt is not touched). Ctrl+L.")

        links = tk.Frame(head, bg=BLACK)                         # Help - Donate - Discord, all three the same width: red, yellow,
        links.grid(row=0, column=2, sticky="e", pady=(0, 3))     # blue (a small nod to the developer's flag)
        for col in (0, 1, 2):
            links.grid_columnconfigure(col, weight=1, uniform="links")
        help_btn = HelpButton(links, self.show_help)
        help_btn.grid(row=0, column=0, sticky="nsew", padx=3)    # (the same padding on every column: equal widths)
        Tooltip(help_btn, "How every mode and option works, what the log lines mean, what to do when something goes wrong (F1).")
        Tooltip(self.clock_lbl, "This PC's time (the second clock). The World Boss times use this clock.")
        Tooltip(self.uptime_lbl, "How long this window has been open (the first clock).")
        donate = DonateButton(links, lambda: webbrowser.open(URL_DONATE))
        donate.grid(row=0, column=1, sticky="nsew", padx=3)
        Tooltip(donate, "Buy the developers a coffee: opens ko-fi.com/d3l3t3r in your browser.")
        discord = DiscordButton(links, lambda: webbrowser.open(URL_DISCORD))
        discord.grid(row=0, column=2, sticky="nsew", padx=3)
        Tooltip(discord, "Join the Discord server: opens discord.gg/JVZPZ5DWQZ in your browser.")
        checks = tk.Frame(head, bg=BLACK)                        # as wide as Help + Donate + Discord; MuMu starts where Help starts
        checks.grid(row=1, column=2, sticky="ew", pady=(3, 0))
        self._log_head = head
        self._build_ready(checks)                                # MuMu / ADB / 1920x1080 + Recheck, starting under Help

        self.log_view = LogView(right, find_background(), on_scroll=self._on_log_scroll)
        self.log_view.pack(fill="both", expand=True, pady=(6, 0))
        self.log_view.add("Set the options, click a mode, open the game on the screen it asks for, then press START.\n"
                          "MuMu Player must run at 1920x1080 with the game in English.")

    def _fit_scroll(self):
        """The scroll area is never shorter than the canvas: when everything fits, the wheel cannot push the list down and leave
        an empty gap above '> options' (it did on Windows)."""
        box = self.canvas.bbox("all") or (0, 0, 1, 1)
        self.canvas.configure(scrollregion=(0, 0, box[2], max(box[3], self.canvas.winfo_height())))
        if self._scroll_inner.winfo_reqheight() <= self.canvas.winfo_height():
            self.canvas.yview_moveto(0)

    def _wheel(self, event):
        if self._scroll_inner.winfo_reqheight() <= self.canvas.winfo_height():
            self.canvas.yview_moveto(0)                         # everything fits: nothing to scroll
            return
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
        wb = (f"ON {self._boss_times_preview()} -> {self._wb_place_label()}" if self.wb_var.get() else "OFF")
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
        unknown = os.path.join(HERE, "bot_unknown.txt")          # what the OCR read on the last unknown screen (of the last run)
        try:
            since = getattr(self, "run_started", 0) or time.time() - 3600         # only from the last run (an old one misleads)
            if os.path.isfile(unknown) and os.path.getmtime(unknown) >= since - 5:
                with open(unknown, encoding="utf-8", errors="replace") as f:
                    lines += ["", "OCR on the last unknown screen (bot_unknown.txt):", f.read()[:3000]]
        except Exception:                                       # noqa: BLE001
            pass
        debug_lines = []                                         # the details the window does not show (bot_debug.txt), last run
        try:
            since = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime((getattr(self, "run_started", 0) or time.time() - 3600) - 5))
            with open(os.path.join(HERE, "bot_debug.txt"), encoding="utf-8", errors="replace") as f:
                debug_lines = [ln.rstrip("\n") for ln in f if ln[1:20] >= since]
        except OSError:
            pass
        if debug_lines:
            lines += ["", f"Details not shown in the window (bot_debug.txt, last run, {len(debug_lines)} lines):"] + debug_lines[-40:]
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
            self._accents[id(entry["row"])].configure(bg=CYAN if on else EDGE)
            entry["mark"].configure(text="\u00bb" if on else "\u203a", fg=CYAN if on else MUTED)
            if on:
                entry["desc"].pack(fill="x")                             # what to open first and what the bot does
            else:
                entry["desc"].pack_forget()
        self._refresh_summary()
        self._update_controls()

    def _hover_mode(self, row, inside):
        """A row under the mouse lights up a little (only rows that are not selected; events only, no timer)."""
        entry = next((e for e in self.mode_rows if e["row"] is row), None)
        if entry is None or entry["mode"] is self.selected or self.state == "running":
            return
        for widget in entry["parts"]:
            widget.configure(bg=HOVER if inside else CARD)
        self._accents[id(row)].configure(bg=CYAN_DIM if inside else EDGE)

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
        parts = [self._mode_label(self.selected)]
        if self.selected.get("spam", True):
            parts.append(f"Spam {'ON' if self.spam_var.get() else 'OFF'}")
        if self.wb_var.get():
            parts.append(f"World Boss {self._boss_times_preview()} {SYM_ARROW} {self._wb_place_label()}")
        else:
            parts.append("World Boss OFF")
        return f" {SYM_DOT} ".join(parts)

    def _mode_label(self, mode):
        """'Squad Assembly: Weekly Assault' for the mode with choices, else the mode's name."""
        if mode.get("choices"):
            return f"{mode['name']}: {dict(mode['choices'])[self.squad_var.get()]}"
        return mode["name"]

    def _mode_args(self, mode):
        return [self.squad_var.get()] if mode.get("choices") else mode["args"]

    def _refresh_summary(self):
        """The line under START: what the next run uses. While a mode runs it is hidden: the status box says it in one line."""
        if self.state == "running":
            if self.summary.winfo_manager():
                self.summary.pack_forget()
        else:
            self.summary.configure(text=self._summary_text())
            if not self.summary.winfo_manager():
                self.summary.pack(fill="x", pady=(0, 2), after=self._top_row)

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

    def _blink_wl(self):
        """One tick of the W / L blink: on, off, on, off ... then back to the status colour."""
        base = ORANGE if self.run_warn else WL_FG
        for attr, label, color in (("_flash_w", self.wl_w, CYAN), ("_flash_l", self.wl_l, ERROR_FG)):
            n = getattr(self, attr)
            if n:
                n -= 1
                setattr(self, attr, n)
                label.configure(fg=color if n and (n // 4) % 2 else base)

    @staticmethod
    def _dark_title(win):
        """The title bar of a window (main, Help, Time zones) in the window's colours (Windows)."""
        if not IS_WINDOWS:
            return False
        try:
            win.update_idletasks()
            return style_title_bar(int(win.wm_frame(), 16))
        except Exception:                                       # noqa: BLE001
            return False

    def _anim(self):
        """ONE timer for every animation (ANIM_MS): the blinking cursor in the title, the play symbol of RUNNING (slow blink) and,
        while a mode runs, the motion behind the log (the mask floats, red 0 / 1 rain falls behind it). Each tick moves a few canvas
        items or changes one character: no image is made. It skips its work while the window is minimised, and when the PC is so busy
        that the ticks come late (slow PC + emulator) the motion stops by itself (the cursor keeps blinking)."""
        now = time.time()
        late = max(0.0, (now - self._anim_last) - getattr(self, "_anim_delay", ANIM_MS) / 1000)
        self._anim_last = now
        self._anim_lag = self._anim_lag * 0.9 + late * 0.1      # average delay of the last ticks
        if self._anim_lag > 0.15 and not self._anim_slow:
            self._anim_slow = True                              # the PC cannot keep up: keep the window still
        elif self._anim_slow and self._anim_lag < 0.02:
            self._anim_slow = False                             # it can again
        n = self._anim_n = self._anim_n + 1
        try:
            visible = self.wm_state() != "iconic"
        except Exception:                                       # noqa: BLE001
            visible = True
        running = self.state == "running"
        moving = running and self.anim_on and not self._anim_slow
        if visible and self.anim_on:
            if self._flash_w or self._flash_l:                  # a new Victory: W blinks cyan; a new Stage Failed: L blinks red
                self._blink_wl()
            if running and n % 16 == 0:                         # the play symbol blinks slowly (about once a second)
                self._play_on = not self._play_on
                text = self.status_main["text"]
                if text[:1] in (SYM_RUN, " "):
                    self.status_main.configure(text=(SYM_RUN if self._play_on else " ") + text[1:])
            if moving:
                self.log_view.start_motion()
                self.log_view.motion_step()
        if not moving or not visible:
            self.log_view.stop_motion()
        # nothing to animate (idle, Potato PC mode, minimised, a slow PC): the timer slows down to ANIM_IDLE_MS
        busy = visible and self.anim_on and (running or self._flash_w or self._flash_l)
        self._anim_delay = ANIM_MS if busy else ANIM_IDLE_MS
        self.after(self._anim_delay, self._anim)

    def _refresh_status(self):
        """The status box: line 1 = what runs (or IDLE / STOPPED), line 2 = the run time and W / L (while running, and the last run
        when idle), then up to two extra lines (Spam warning, next boss, error)."""
        subs = []                                                # extra lines: (text, colour)
        line2 = None                                             # (time text, colour of W / L) or None
        running = self.state == "running"
        if running:
            main = (f"{SYM_RUN if getattr(self, '_play_on', True) else ' '} RUNNING {SYM_DOT} "
                    f"{getattr(self, 'running_short', '') or self.running_name}")
            color = ORANGE if self.run_warn else GREEN
            line2 = (fmt_duration(time.time() - self.run_started), ORANGE if self.run_warn else WL_FG)
            if self.run_warn:
                subs.append((f"{SPAM_LABEL} is ON: keep an eye on the bot.", ORANGE))
            if self.run_boss_times:
                subs.append((self._next_boss_text(), WHITE))
        elif self.state == "error":
            main, color = f"{SYM_STOP} STOPPED WITH AN ERROR", ERROR_FG
            subs = [(self.error_text or "See the red lines in the log.", ERROR_FG), ("Fix the problem, then press START again.", WHITE)]
        elif self.last_run:
            main, color = f"{SYM_STOP} IDLE {SYM_DOT} last run: {getattr(self, 'last_run_name', '') or self.last_run}", WHITE
            if getattr(self, "last_run_time", ""):
                line2 = (f"took {self.last_run_time}", MUTED)
        else:
            main, color = f"{SYM_STOP} IDLE {SYM_DOT} nothing is running", WHITE
        self.status_main.configure(text=main, fg=color)
        if line2:
            self.status_time.configure(text=line2[0], fg=CYAN if running else MUTED)
            self.wl_w.configure(text=f"{self.wins} W")
            self.wl_sep.configure(text=" / ")
            self.wl_l.configure(text=f"{self.fails} L")
            if not self._flash_w:
                self.wl_w.configure(fg=line2[1])
            if not self._flash_l:
                self.wl_l.configure(fg=line2[1])
        layout = (bool(line2), len(subs))
        labels = (self.status_sub1, self.status_sub2)
        if layout != self._status_layout:                        # re-pack only when the lines change (no flicker)
            self._status_layout = layout
            for w in (self.status_line, self.status_line2) + labels:
                w.pack_forget()
            last = 1 + bool(line2) + len(subs)
            rows = [self.status_line] + ([self.status_line2] if line2 else []) + list(labels[:len(subs)])
            for i, w in enumerate(rows):
                w.pack(fill="x", padx=2, pady=(2 if i == 0 else 0, 2 if i == last - 1 else 0))
        for label, (text, fg) in zip(labels, subs):
            label.configure(text=text, fg=fg)

    def _update_controls(self):
        running = self.state == "running"
        self.start_btn.configure(state="normal" if (not running and self.selected is not None) else "disabled")
        if running:
            self.stop_btn.configure(state="normal", fg=MASK_RED, highlightbackground=MASK_RED_DIM)
        else:
            self.stop_btn.configure(state="disabled", highlightbackground=BTN_EDGE)
        self.start_btn.configure(highlightbackground=BTN_EDGE if running or self.selected is None else CYAN_DIM)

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
            self.help_row.pack(fill="x", pady=(4, 0), after=self._log_head)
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
        win = tk.Toplevel(self, cursor=ARROW)
        self.after(50, lambda w=win: self._dark_title(w))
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
        bar = NeonScrollbar(body)
        box = tk.Text(body, bg=CARD, fg=WHITE, font=(FONT, 10), wrap="word", relief="flat", padx=14, pady=10,
                      highlightthickness=1, highlightbackground=EDGE, yscrollcommand=bar.set, cursor=ARROW)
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
                    font=(FONT, 9), cursor=ARROW, pady=2, highlightthickness=1, highlightbackground=CYAN_DIM)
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
        win = tk.Toplevel(self, cursor=ARROW)
        self.after(50, lambda w=win: self._dark_title(w))
        self.help_win = win
        win.title("Help - " + WINDOW_TITLE)
        win.configure(bg=BLACK)
        w = min(920, self.winfo_screenwidth() - 80)
        h = min(680, self.winfo_screenheight() - 120)
        win.geometry(f"{w}x{h}+{self.winfo_x() + 40}+{self.winfo_y() + 40}")
        win.minsize(600, 360)
        win.transient(self)
        win.bind("<Escape>", lambda e: win.destroy())
        head = tk.Frame(win, bg=BLACK)
        head.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(head, text="> help", bg=BLACK, fg=CYAN, font=(FONT, 14, "bold")).pack(side="left")
        find_var = tk.StringVar()
        find = tk.Entry(head, textvariable=find_var, width=24, font=(FONT, 10), bg="#111111", fg=WHITE, insertbackground=CYAN,
                        relief="flat", highlightthickness=1, highlightbackground=CYAN_DIM, highlightcolor=CYAN)
        find.pack(side="right")
        self._help_found = tk.Label(head, text="find: Ctrl+F, Enter = next", bg=BLACK, fg=MUTED, font=(FONT, 8))
        self._help_found.pack(side="right", padx=(0, 8))
        win.bind("<Control-f>", lambda e: (find.focus_set(), "break")[1])
        find.bind("<Return>", lambda e: self._help_find(find_var.get()))
        self._help_from = "1.0"
        body = tk.Frame(win, bg=BLACK)
        body.pack(fill="both", expand=True, padx=14)
        self._help_titles = [text for kind, text in HELP if kind == "h"]
        # the contents on the left, in the style of the main window: slim rows with an accent bar; the section on screen lights up
        toc = tk.Frame(body, bg=BLACK)
        toc.pack(side="left", fill="y", padx=(0, 10))
        tk.Label(toc, text="> contents", bg=BLACK, fg=CYAN, font=(FONT, 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        self._help_rows = []
        for title in self._help_titles:
            row = tk.Frame(toc, bg=CARD, cursor=ARROW)
            row.pack(fill="x", pady=1)
            accent = tk.Frame(row, bg=EDGE, width=3)
            accent.pack(side="left", fill="y")
            label = tk.Label(row, text=title, bg=CARD, fg=WHITE, font=(FONT, 9), anchor="w", padx=8, pady=2, width=34,
                             cursor=ARROW)
            label.pack(side="left", fill="x", expand=True)
            for w in (row, label):
                w.bind("<Button-1>", lambda e, t=title: self._help_jump(t))
            self._help_rows.append((row, accent, label))
        self._help_current = None
        bar = NeonScrollbar(body)
        box = tk.Text(body, bg=CARD, fg=WHITE, font=(FONT, 10), wrap="word", relief="flat", padx=14, pady=10,
                      highlightthickness=1, highlightbackground=EDGE, yscrollcommand=lambda a, b: (bar.set(a, b), self._help_follow()),
                      cursor=ARROW)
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
        box.tag_configure("found", background=SWITCH_ON, foreground=WHITE)
        self._help_box, self._help_toc, self._help_marks, self._help_links = box, toc, {}, []
        self._help_mark(0)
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
                        box.tag_bind(tag, "<Enter>", lambda e: box.configure(cursor=ARROW))
                        box.tag_bind(tag, "<Leave>", lambda e: box.configure(cursor=ARROW))
                        box.insert("end", piece[len(url):], base)
                    elif piece:
                        box.insert("end", piece, base)
        box.configure(state="disabled")
        close = self._small_button(win, "Close (Esc)", win.destroy, width=12)
        close.pack(anchor="e", padx=14, pady=10)
        if section:
            self._help_jump(section)

    def _help_find(self, text):
        """Help search: the next place where text is (no matter upper or lower case), from where the last one was; it starts
        again at the top after the last one."""
        box = self._help_box
        box.tag_remove("found", "1.0", "end")
        text = text.strip()
        if not text:
            self._help_found.configure(text="find: Ctrl+F, Enter = next", fg=MUTED)
            return
        pos = box.search(text, self._help_from, nocase=1, stopindex="end") or box.search(text, "1.0", nocase=1, stopindex="end")
        if not pos:
            self._help_from = "1.0"
            self._help_found.configure(text="not found", fg=ORANGE)
            return
        end = f"{pos}+{len(text)}c"
        box.tag_add("found", pos, end)
        box.see(pos)
        self._help_from = end
        self._help_found.configure(text="Enter = next", fg=MUTED)

    def _help_mark(self, index):
        """Light up row index of the contents (the others plain)."""
        if index == self._help_current:
            return
        self._help_current = index
        for i, (row, accent, label) in enumerate(self._help_rows):
            on = i == index
            row.configure(bg=SELECTED if on else CARD)
            label.configure(bg=SELECTED if on else CARD, fg=CYAN if on else WHITE)
            accent.configure(bg=CYAN if on else EDGE)

    def _help_follow(self):
        """While the Help text scrolls: the section at the top of the view lights up in the contents."""
        box = getattr(self, "_help_box", None)
        if box is None or not self._help_marks:
            return
        top = box.index("@0,0")
        index = 0
        for i, title in enumerate(self._help_titles):
            mark = self._help_marks.get(title)                  # (not all there yet while the text is being filled)
            if mark is not None and box.compare(mark, "<=", top):
                index = i
        self._help_mark(index)

    def _help_jump(self, title):
        if title in self._help_marks:
            self._help_box.yview(self._help_marks[title])
            self._help_mark(self._help_titles.index(title))

    # ------------------------------------------------------ clock boxes (Up / PC)
    def _refresh_rage(self):
        """Idle: grey bar. On: red bar with the click counter. On but the mouse is over this window: orange, nothing is clicked."""
        if self.rage is None:
            return
        r = self.rage
        if not r.active:
            look = (RAGE_IDLE, MUTED, CARD, EDGE)
        elif r.blocked:
            look = ("PAUSED", ORANGE, "#3a2600", ORANGE)                      # the mouse is over this window: nothing is clicked
        else:
            look = (f"{SYM_RUN} ON {SYM_DOT} {r.clicks}", WHITE, MASK_RED, MASK_RED)
        text, fg, bg, edge = look
        self.rage_bar.configure(text=text, fg=fg, bg=bg)
        if hasattr(self, "rage_accent"):
            self.rage_accent.configure(bg=edge)
        self._rage_seen = r.version

    def _tick(self):
        elapsed = int(time.time() - self.started)
        hours, rest = divmod(elapsed, 3600)
        minutes, seconds = divmod(rest, 60)
        self.uptime_lbl.configure(text=f"{hours:02d}:{minutes:02d}:{seconds:02d}")
        self.clock_lbl.configure(text=time.strftime("%H:%M:%S"))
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

    SESSION_PATTERNS = (                                          # (key, pattern) counted for the summary at the end of a run
        ("runs", r"Run #\d+ over"), ("claims", r"Claim \(\d+\)"), ("tasks", r"Tasks: .* -> Go$"),
        ("hunts", r"Operation Hunt sent"), ("bosses", r"World Boss over"))
    SESSION_WORDS = (("runs", "run", "runs"), ("tasks", "task started", "tasks started"), ("claims", "claim", "claims"),
                     ("hunts", "Operation Hunt", "Operation Hunts"), ("bosses", "World Boss trip", "World Boss trips"))

    def _count_session(self, line):
        """Counts what the run did (runs, claims, tasks, hunts, World Boss trips) and the stamina at the start / the end."""
        session = getattr(self, "session", None)
        if session is None:
            return
        for key, pattern in self.SESSION_PATTERNS:
            if re.search(pattern, line):
                session[key] = session.get(key, 0) + 1
        m = re.search(r"(?<![\w/])(?<!under )(\d+) stamina", line)
        if m and not re.search(r"\bOnly \d+ stamina", line):
            session.setdefault("stamina_start", int(m.group(1)))
            session["stamina_end"] = int(m.group(1))

    def session_summary(self, name, seconds):
        """One line for the end of a run: what the mode did (only the parts that are not zero)."""
        s = getattr(self, "session", None) or {}
        parts = [name, fmt_duration(seconds)]
        if self.wins or self.fails:
            parts.append(f"{self.wins} {'Victory' if self.wins == 1 else 'Victories'} / {self.fails} Stage Failed")
        for key, one, many in self.SESSION_WORDS:
            n = s.get(key, 0)
            if n:
                parts.append(f"{n} {one if n == 1 else many}")
        if "stamina_start" in s:
            parts.append(f"stamina {s['stamina_start']} -> {s['stamina_end']}")
        return "Session summary: " + f" {SYM_DOT} ".join(parts)

    def _scan_line(self, line):
        """Victories / fails and the World Boss state, read from the bot's own log lines."""
        low = line.lower()
        self._count_session(line)
        if "boss slot" in low and "reached" in low:
            self.in_wb = True
        elif "world boss over" in low or "world boss skipped" in low:
            self.in_wb = False
        if "boss" in low:
            return                                              # World Boss lines are not victories of the mode
        wins, fails = self.wins, self.fails
        m = re.search(r"Victory \(#(\d+)\)", line)
        n = re.search(r"Stage Failed \(#(\d+)\)", line)
        if m:
            self.wins = max(self.wins, int(m.group(1)))
        elif n:
            self.fails = max(self.fails, int(n.group(1)))
        elif re.search(r"\bVictory ?(->|-)", line):
            self.wins += 1
        elif re.search(r"Stage Failed ?(->|-)", line):
            self.fails += 1
        if self.wins > wins and self.anim_on:
            self._flash_w = 24                                  # W blinks cyan for a moment (ticks of the animation timer)
        if self.fails > fails and self.anim_on:
            self._flash_l = 24                                  # L blinks red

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
                for line in chunk.replace("\r", "").rstrip("\n").split("\n"):     # (Windows ends lines with \r\n: the \r made
                                                                                    #  every line double in Copy diagnostics)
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
        short = getattr(self, "running_short", "") or name
        summary = f"{short} {SYM_DOT} {fmt_duration(time.time() - self.run_started)} {SYM_DOT} {self.wins} W / {self.fails} L"
        if code != 0 and not self.stopping:
            self.state = "error"
            self.error_text = (self.error_lines[-1] if self.error_lines else f"The bot ended with exit code {code}.")[:160]
            self.log_line(f"--- {name} stopped with an error (exit code {code}) ---", "error")
            self.after(1500, self._check_ready)                 # a missing emulator is the usual reason: show it
        else:
            self.state = "idle"
            self.last_run = summary
            self.last_run_name, self.last_run_time = short, fmt_duration(time.time() - self.run_started)
            self.log_line(f"--- {name} {'stopped' if self.stopping else 'finished'} ---")
        self.log_line(self.session_summary(short, time.time() - self.run_started))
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
        return {"BOT_BOSS_TIMES": ",".join(times), "BOT_WB_RETURN": self._wb_place()}

    def _wb_place(self):
        """The place the bot goes back to after the boss: the one picked, or for Auto the place of the selected mode."""
        value = self.wb_return.get()
        if value != WB_AUTO:
            return value
        mode = self.selected or {}
        if mode.get("choices"):
            return self.squad_var.get()
        return WB_AUTO_PLACE.get(mode.get("name"), "cultivation")

    def _wb_place_label(self):
        label = WB_RETURN_LABEL[self._wb_place()]
        return f"{label} (auto)" if self.wb_return.get() == WB_AUTO else label

    def start_selected(self):
        if self.selected is not None and self.state != "running":
            self.start_mode(self.selected)

    def start_mode(self, mode):
        if self.proc is not None:
            return
        name = self._mode_label(mode)
        taps_on = bool(self.spam_var.get()) and mode.get("spam", True)
        env = {"BOT_HERO_TAPS": "1" if taps_on else "0", "BOT_BOSS_TIMES": "",       # "" = no World Boss
               "BOT_POTATO": "1" if self.potato else "0"}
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
        self._launch(name, self._mode_args(mode), env, extra, warn, self._summary_text())
        if mode.get("choices") and self.proc is not None:       # Squad Assembly: the card's name is enough in the status line
            self.running_short = dict(mode["choices"])[self.squad_var.get()]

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
        self.running_short = name                               # the shorter name for the status line (start_mode sets it)
        self.stopping = False
        self.run_started = time.time()
        self.wins = self.fails = 0
        self.session = {}                                        # what this run did, for the summary at its end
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
        self.stop_btn.configure(state="disabled", highlightbackground=BTN_EDGE)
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
