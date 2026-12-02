# Changelog

All notable changes to ANBU Terminal are listed here.

## [2.1.0] - 2026-12-02

### Added
- Squad Assembly: when the game takes your Spiritual Beasts off after a Stage Failed, the bot puts them back (X, Beasts, 1, Save) and carries on. Only after a Stage Failed, at most twice.

### Changed
- World Boss from Call of the Wind, Lost Tower and Tsukuyomi World goes straight through the Realm Adventure map to Leaf Village Defense and back, without the trip through the village.
- Safer when leaving a mode: the pause menu, pop-ups, result screens and the Back arrow are tapped only after the same screen was seen twice in a row, never in the middle of an animation.

### Fixed
- World Boss was missed from Call of the Wind: the "Continue to exit?" reminder got Cancel again and again. It now gets Confirm.
- The pause menu is found also with a bright skill flash behind it, and that screen is no longer taken for Low Power Mode.
- Windows 11: the taskbar button showed a blank page instead of the mask. If you pinned ANBU Terminal to the taskbar, pin it again once.

## [2.0.0] - 2026-11-17

### Added
- Sensory Exploration (Great Ninja War): claims every finished task, presses "Sensitivity improved!" only when it is free, opens every task in turn and starts it, sends the best Operation Hunt when nothing else is left, and stops by itself under 50 stamina (it never uses stamina items).
- Call of the Wind: ticks "Auto-select bonuses", climbs and counts each run in the log.
- Squad Assembly: Blood Clash, The Infinite Trial and Weekly Assault are one mode and all work the same way. Weekly Assault stops by itself at "Limit reached".
- World Boss can go back to Lost Tower, Call of the Wind or Tsukuyomi World after the boss, or "Auto" (back to the mode you were in).
- The bot wakes the game up when it goes into Low Power Mode.
- A session summary at the end of every run (time, victories, runs, tasks, claims, stamina).
- Tools > Potato PC mode for slow PCs: no animations and fewer looks at the screen.

### Changed
- New look: the mask behind the log with a red rain while a mode runs, a cleaner status, themed menus and scrollbars, Help with search and a contents list that follows what you read.
- Much faster on every PC: the text reading (OCR) stays open instead of starting at every look, the screen checks take about half the time, and no console windows flash.
- Clearer log: small hiccups show as "Huh? Still looking >.>"; real problems stay orange so "Show: problems" finds them. The details are in Copy diagnostics.
- Weekly Assault no longer needs naruto_config.txt.

### Fixed
- World Boss finds Leaf Village Defense when the map is scrolled.
- Log lines are no longer doubled in Copy diagnostics.
- The bot no longer stands still on a Victory hidden behind the game's Low Power Mode.

## [1.2.2] - 2026-11-08

### Fixed
- Ranked Battle no longer repeats matches or loses count of the attempts left on slow PCs.
- The log no longer counts a new fight every time the screen freezes for a moment inside one fight.
- The bot no longer crashes when Windows refuses to start MuMu Player's adb.exe for a moment; it tries again and, if it keeps failing, stops with a message that explains what to do.
- The bot connects to MuMu Player again by itself when the ADB program is restarted, instead of waiting 5 minutes and stopping.
- Updates are no longer blocked by the ADB program that stays open in the background.
- Reading text from the game (Ranked Battle, Tsukuyomi World) now also works on PCs where the Windows temp folder cannot be used.
- Starting a mode more than 15 minutes after a World Boss time no longer sends the bot to a boss that is already over.
- Fights no longer count as victories when a skill animation looks like the Victory title.
- The console speed test no longer hangs when MuMu Player's ADB stops answering.

### Changed
- Removed the "Fight over" lines (Blood Clash, Weekly Assault).
- Help explains the new messages.

## [1.2.1] - 2026-11-06

### Fixed
- Updates no longer fail with "ANBU Terminal is still running" when MuMu Player's ADB is running in the background. The update now replaces the files one by one instead of moving the whole folder.
- Starting ANBU Terminal while its window is already open now brings that window to the front instead of opening a second one.

## [1.2.0] - 2026-11-06

### Added
- Rage Auto Clicker: press F6 anywhere to start or stop it. It left-clicks where your mouse is, about 3 times a second with a random gap, and never clicks while the mouse is over its own windows. A thin bar under START / STOP shows its state.
- A Discord button between Help and Donate.
- Tsukuyomi World stops by itself when everything is cleared.
- Help has a new "Reading the log" section and uses colours for buttons, warnings and errors.

### Changed
- World Boss and Spam Ninja Ultimate now share the same ON / OFF button (grey = OFF, blue = ON). World Boss comes first and its settings open when you switch it ON.
- Switching Spam Ninja Ultimate ON shows what it does and a red WARNING! with the supervise message.
- Tsukuyomi World picks Sage Mode, then Izanagi, then any Genjutsu on the bonus screen, and no longer presses Refresh.
- A shorter log: Spam Ninja Ultimate is only mentioned when it is ON, and every mode starts with one short line.
- The window is a little wider at its smallest size.

### Fixed
- Fights could be counted as victories (the W counter went up on floors that were not won).
- Tsukuyomi World could stand still on the "Reset the bonus list?" window.

## [1.1.0] - 2026-11-04

### Added
- World Boss (Leaf Village Defense) now works with every mode: the bot leaves what it is doing, fights the boss until it is defeated and goes back to the place you choose (Cultivation Trip, Hellish / Wind / Fire / Water / Lightning Trial, Blood Clash or Weekly Assault). If a trial is closed that day, it goes to Cultivation Trip instead.
- A new window: START and STOP buttons, a status line with how long it has run and your victories / fails, the time of the next World Boss, a MuMu Player / ADB / 1920x1080 check with help links, and a Donate button.
- Modes show only their name; click one to see what to open in the game first and what the bot does.
- A clearer log: errors in red, warnings in orange, repeated lines folded together, and a "problems only" view.
- Tools: "What does the bot see?" tells you which screen the bot recognises, and "Copy diagnostics" copies what we need to help you.
- Keyboard shortcuts: Ctrl+Enter starts, Esc stops, F1 opens Help, Ctrl+L clears the log.
- The window and the taskbar show the Anbu mask, and a pinned taskbar button keeps it and starts ANBU Terminal.
- The bot now closes the Statistics window if a stray tap opens it, in every mode.

### Changed
- One Spam Ninja Ultimate option for all modes and for the World Boss fights (Ranked Battle ignores it).
- Faster: shorter waits after Challenge and Victory, and a quicker way of looking at the screen.
- Lost Tower and Tsukuyomi World press Skip again sooner.
- The bot stops with a clear message when MuMu Player is closed or its resolution is not 1920x1080.
- Blood Clash and Weekly Assault remind you to set the lineup, Tailed Beasts and pets before starting.

### Fixed
- Lost Tower did not start in Solo Mode.
- Skip was missed on the later waves of a Lost Tower fight.
- The "Congratulations!" screen in Lost Tower is now closed below the gold band.
- A very bright moment in a fight could be mistaken for the Pre-Battle screen and press Challenge by mistake.
- The bot no longer needs the old "WB" recording in naruto_config.txt, and says clearly when naruto_config.txt is missing or broken.

### Removed
- The "Test World Boss" button, the per-mode Spam Ninja Ultimate ticks and the World Boss switch inside Cultivation.

## [1.0.0] - 2026-11-03

### Added
- First public release.
