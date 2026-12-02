<p align="center">
  <img src="anbu-mask.ico" width="96" alt="ANBU Terminal">
</p>

<h1 align="center">ANBU Terminal</h1>

<p align="center">
  <b>Smart game automation for Windows: it reads the screen, decides, and taps.</b><br>
  One-line install · automatic updates · no admin rights<br>
  <sub>Final release <b>2.1.0</b> (December 2026) – the project is complete and no longer maintained.</sub>
</p>

<p align="center">
  <a href="https://anbu.coxet.com/">Website &amp; install</a> ·
  <a href="https://anbuscrolls.coxet.com/">ANBU Scrolls (game wiki)</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

---

<!-- Screenshot: put a picture of the window while a mode runs in docs/screenshot.png -->
<p align="center"><img src="docs/screenshot.png" width="820" alt="ANBU Terminal running"></p>

## What it is

ANBU Terminal is a Windows app that plays the daily grind of the mobile game **Shinobi: Tailed Genesis** (see [The game](#the-game)) running in
**MuMu Player**. It does not
replay a fixed list of clicks: it **looks at the screen** (pixel checks + OCR), works out which screen the game is on,
and only then decides what to tap. On a screen it does not recognise, it **touches nothing**.

It was built from scratch with AI-assisted development ("vibe coding") and shipped to real players as a full product:
installer, auto-updater, GUI, website, changelog and an automated test suite.

## The game

ANBU Terminal is built for **Shinobi: Tailed Genesis**, a ninja-themed mobile RPG for Android. Players collect ninjas,
build lineups and progress through many daily activities: towers and element trials, story stages, PvP (Ranked Battle),
squad events, exploration and scheduled World Boss fights. Most of this is the same routine every day – which is
exactly what ANBU Terminal automates. The game runs on the PC inside the MuMu Player emulator.

### ANBU Scrolls – the companion wiki

**[anbuscrolls.coxet.com](https://anbuscrolls.coxet.com/)** is a fan-made wiki for the game: ninjas, jutsu, awakening
tiers and more, all in one searchable place. It was also built with AI: the game's Android package (APK) and its live
client data were reverse-engineered and decoded into structured pages (current data: client pack 345274,
4 Nov 2026). It is the best place to look up what the game is about and how its ninjas work.

## Features

- **Many game modes** – Cultivation Trip and the element trials, Story, Ranked Battle, Lost Tower, Squad Assembly
  (Blood Clash, The Infinite Trial, Weekly Assault), Call of the Wind, Sensory Exploration, Tsukuyomi World.
- **World Boss on a schedule** – at the times you choose it leaves any mode, fights the boss, and goes back to where
  it was.
- **Screen recognition** – fast pixel tests for known screens and OCR (Windows OCR, or rapidocr) for text such as
  attempts left, floors and map labels. Portrait or landscape screenshots are both handled.
- **Safe by design** – a screen must be seen twice in a row before it is tapped, pop-ups are closed, the game's Low
  Power Mode is woken up, and nothing that costs premium currency is pressed.
- **Live GUI** – dark terminal look, live log with colours, wins / losses, run time, session summary, one-click
  diagnostics, Help with search.
- **Extras** – Rage Auto Clicker (F6), Spam Ninja Ultimate, a "Potato PC" mode for slow computers.

## Install

On the website **[anbu.coxet.com](https://anbu.coxet.com/)**: copy the install command, then
**Win + R → Ctrl + V → Enter**.

The installer:
1. installs Python if it is missing (no admin rights needed),
2. creates its own virtual environment in `C:\AnbuTerminal`,
3. adds **ANBU Terminal** shortcuts to the Desktop and the Start Menu.

**Requirements:** Windows 10 / 11, MuMu Player at **1920 × 1080**, the game in English.

## Automatic updates

Every start goes through a small launcher:

1. it looks for the newest `anbu-terminal-X.Y.Z.zip` release,
2. checks its **SHA-256**,
3. backs up the current version,
4. replaces the files one by one (user settings and logs are kept),
5. **rolls back** to the backup if anything fails.

Players never download anything by hand: they start the app and see `Downloading version X.Y.Z...`.

## How it works

```
shortcut ─► launcher.py ─► gui.py (window) ─► bot.py (engine, separate process)
             auto-update     Tkinter GUI          ADB ─► MuMu Player
                                                  screenshot ─► recognise ─► decide ─► tap
```

- **bot.py** – the engine. Talks to the emulator over ADB, takes screenshots, recognises screens with Pillow pixel
  tests and OCR, and runs one state machine per game mode.
- **gui.py** – the window. Starts the engine as a separate process and turns its output into the live log and the
  status panel.
- **launcher.py** – update, verify, back up, roll back, then start the GUI.

## Repository layout

```
bot.py               the engine (screen recognition, one state machine per mode)
gui.py               the window
naruto_config.txt    recorded tap configs (Weekly Assault)
requirements.txt     pinned dependencies
installer/
  install.ps1        the one-line installer (Python, venv, shortcuts)
  launcher.py        auto-update: download, SHA-256 check, backup, rollback, start
dev/
  NOTES.md           working notes, START_HERE.md, LEGACY.md (how to pick the project up again)
  tests/             run_tests.py + 26 suites + real screenshots in tests/data
  versions/          exact copies of released files (tests compare against them)
docs/                pictures for this page
```

## Tests

More than **450 automated checks in 26 suites**, run before every change and every release. They replay real
screenshots and recorded game situations (fights, pop-ups, the World Boss trip, Low Power Mode, animations in the middle
of a screen change) and check exactly what the bot taps.

```
# Linux, Python 3 + Pillow (the tests never touch a real game)
python3 dev/tests/run_tests.py
...
ALL GREEN: 26 suites, 460/460 checks
```

Every fix comes with a test that fails on the old code.

## Project timeline

| Version | Date | Highlights |
|---|---|---|
| 2.1.0 | 2026-12-02 | Final release: Spiritual Beasts put back in Squad Assembly, faster World Boss trips, safer taps |
| 2.0.0 | 2026-11-17 | Sensory Exploration, Call of the Wind, Squad Assembly, Low Power Mode wake-up, new look |
| 1.2.2 | 2026-11-08 | Stability fixes for slow PCs, ADB reconnect |
| 1.2.1 | 2026-11-06 | New launcher with in-place update and rollback |
| 1.2.0 | 2026-11-06 | Rage Auto Clicker, Discord button |
| 1.1.0 | 2026-11-04 | New GUI, World Boss from every mode |
| 1.0.0 | 2026-11-03 | First release |

## Disclaimer

ANBU Terminal and ANBU Scrolls are fan-made projects. They are not affiliated with, endorsed by or connected to
Shinobi: Tailed Genesis or its publisher; all game names and content belong to their owners.
Automation tools may be against a game's terms of service – use it at your own risk.

## Credits

**ANBU Terminal © 2026 d3l3t3r** – special thanks to **jman**.
