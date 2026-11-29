# PROJECT DAILY TASKS - analysis (2026-11-24, user video 2.mp4, 5:41, 1604x898)

Status: ANALYSIS ONLY. No code yet. Will be built as a separate module (daily_tasks.py) + a "TEST DAILY TASKS" button under
'> tools' in the GUI, NOT in the modes list, until it is tested on the real game.

## The hub: the Tasks window (Daily tab)
- Left tabs: Daily / Weekly / Achievements / Event Calendar / Feature Preview. Top: activity bar (points 0..120, chests at
  20/40/60/80/100/120, "Refreshes in hh:mm:ss"). Right: Pass panel (ignore).
- Rows: icon + points (10/20), task text, progress bar "n/m" or "Complete", 2 reward icons, button Go (blue) / Claim (gold) / Claimed (grey).
- The list scrolls (4 rows visible). Tasks are read by OCR TEXT, never by position (the order changes: done tasks move).
- One Claim claims ALL completed tasks ("Claim 16 reward(s) in total"); the chests are claimed too ("Claim 4 reward(s)").
- Opened from the village: "Tasks" button (bottom bar, seen at 4:40).
- After each task: back to the Tasks window (Back arrows / village -> Tasks), read the list again, decide the next one.

## The 18 tasks seen, the user's flow, and the decisions
 1. Perform 1 challenge in Ninja's Path - Go -> Preparation -> Challenge -> fight -> Pause -> 'Background Battle' (4th button of this
    pause menu) -> Friendly Reminder "After switching out of the battle, the system will keep clearing for you until you fail or
    exit the game" -> Confirm. Afterwards the "Congratulations, you cleared Ninja's Path ..." / "Obtain EXP/Gold" banners show over
    EVERY screen for the rest of the session: all detectors must ignore the top banner band.
 2. Upgrade any ninja 1 time - Go -> Develop -> ninja Stats page. The big button alternates "Breakthrough" / "Reach Lv. N"
    ("Upgrade to Lv. 380"): pressing Reach Lv levels up -> done. Breakthrough can refuse ("You must have at least 5 Lv 350
    ninjas!", "Level cap reached. Please go advance.") -> next ninja (side arrows). User wants: try level up, else breakthrough,
    else resonance.
 3. Claim autoplay rewards 2 times - Go -> Friendly Reminder (Task Intel would exceed the limit) -> Confirm -> Autoplay Earnings
    -> Claim -> Congratulations -> again (the 2nd claim has ~6 s of earnings, still counts).
 4. Enhance gear 1 time - Develop -> gear slot of the ninja -> Gear Details (Remove / Develop / Replace) -> Develop -> Gear
    Development, Refine tab. Itachi's gear: "The enhancement level cap has been reached. Awaken gear..." -> close, next ninja.
    Sasuke's Prime Kunai: Quick Add -> Refine -> done. User rule: weapon of ninja 1, else ninja 2, ... (stop after N tries).
 5. Send Friendship Points 1 time - Go -> Friends -> Quick Claim & Send (0/30 -> 30/30) -> X.
 6. Perform Quick Autoplay 1 time - Go -> Quick Autoplay -> 'Free' (Daily Attempts Left: 6) -> Friendly Reminder Confirm ->
    Congratulations. ONLY the Free button, never a paid one.
 7. Recruit ninjas 1 time (+ 8. Obtain 3 ninjas) - Go -> Recruitment. User pressed Advanced Recruitment 'Recruit x10'
    (vouchers 345 -> 335) -> cards -> tap to flip -> Confirm -> "Obtained from dismantling blue cards". x10 does both tasks.
 9. Perform 1 challenge in Mid-Ninja Exam (+ 10. Win 1 time) - Go -> exam screen: Skip ticked, 'Free Challenge', "Daily Free
    Attempts Left: 6" (OCR). Press Free Challenge until 0 (a Stage Failed result = tap out). Never press Challenge when it is not free.
11. Accept 3 dispatch tasks - Go -> Dispatch ("Each dispatch costs 1,500 Intel"): Claim All for completed ones, then per row
    Dispatch -> Dispatch window -> Quick Select -> Dispatch. Rows in progress show Speed Up (100 nephrite!) -> never. Free Refresh.
    The reward icon of a row tells the resource: user wants a 'nephrite missions only' option (refresh + scroll to find them)
    and an 'accept any' option.
12. Perform 1 challenge in Cultivation Trip - Go -> trial cards -> any open trial -> floor list -> Challenge -> fight -> Pause -> Exit.
    The bot already has all of this (Cultivation mode / World Boss).
13. Buy items from the Market 10 times - Market (Daily Offer, Lovebird, Village, Exam, Bet, Wind stores): 2 columns of items:
    name, price, currency icon (nephrite red gem / gold coin), Sold Out after buying. 'Free Refill' first, then 'Refill' costs a
    refill token (Cost: 1). User options: buy yes/no, which items (ticks: Breakthrough Scroll, Recruitment Voucher, ...), max
    nephrite per item, EXACTLY 10 buys. Seen prices: Recruitment Voucher 40 nephrite, Breakthrough Scroll 50-200 nephrite,
    Advanced Luck Token 150, Enhancement Stone 20, Exam Permit 20-60, Gold for nephrite.
14. Perform 1 challenge in Ninja Training - tabs EXP / Gold / Ninjutsu / Artifact / Mystic Scroll / Spiritual Beast.
    "Daily Free Sweep Attempts: 2" is SHARED by all tabs; Sweep -> Congratulations, twice. At 0 the box says "Daily Paid Sweep
    Attempts" and Sweep costs 50 nephrite ("Insufficient attempts") -> stop. User picks one tab.
15. Perform 1 challenge in Renegade Challenge - Go -> boss (Zetsu, "Attempts Left: 3") -> Challenge -> Preparation -> Challenge
    -> fight (has a Skip button) -> Chapter card -> back. After the first time there is also a Sweep button.
16. Defeat renegades 3 times in Great Ninja War - world map -> Search -> Regular: Stone / Sand / Leaf Village Renegade, level
    slider ("Can attack up to Lv.72") -> Search -> march screen (Quick Deploy / Save / March, March Time 47 s) -> wait. x3.
17. Complete 1 exploration task in Great Ninja War - Explore -> the exploration map (= Sensory Exploration, already in the bot)
    -> a mission -> Tasks window -> Go.
18. Gather from mines 1 time in Great Ninja War - Search -> Dojo / Gold Mine / ... -> Search -> Gather -> March.
Pop-ups seen: Limited-Time Special Offer (X), several Friendly Reminders (each one must be recognised by its TEXT: Confirm only
the ones we expect).

## Plan (phases)
- Phase 0: daily_tasks.py + config window (one tick per task + its options, saved to daily_config.json) + "TEST DAILY TASKS"
  under tools + DRY RUN (log what it would press, press nothing). Hub: open Tasks, read rows by OCR, scroll, Claim, chests.
- Phase 1 (safe, free): Friendship, Quick Autoplay (free), Claim autoplay x2, Mid-Ninja Exam (free), Ninja Training (free
  sweeps), Renegade Challenge, Ninja's Path background battle, Cultivation Trip 1 challenge.
- Phase 2 (account-dependent): Upgrade ninja, Enhance gear, Recruit / Obtain 3 ninjas, Dispatch.
- Phase 3 (spends resources / long): Market (prices by OCR, hard caps), Great Ninja War x3.
- Hard rules: never press a button that shows a nephrite cost unless a Market option allows that item and price; every task
  has a time limit and a 'give up -> back to Tasks' path; a task that failed is not retried in the same run.

## Needed from the user
- Full-size MuMu screenshots (not phone video) of each screen, especially icons: nephrite icon in Dispatch rewards, currency
  icons in the Market, the village Tasks button.
- Decisions: which Recruitment for 'Recruit 1' (Friendship x1 is cheaper; x10 also does 'Obtain 3'), Sweep vs Sweep All in
  Ninja Training, renegade level to search, Dojo vs Gold Mine, refill tokens in the Market yes/no.
