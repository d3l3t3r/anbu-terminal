# START HERE - how to work on ANBU Terminal with the least tokens and no loss of quality

## A. For the user (Romanian)
**Lucrul se face în Cowork, legat de PC, cu folderul `C:\DEV\Anbu Terminal` conectat** (proiectul „Coding V3”).
1. Chat nou în proiect -> legat de PC -> folderul `C:\DEV\Anbu Terminal`.
2. Primul mesaj (copiază): `Continuă ANBU Terminal: citește dev/START_HERE.md, pornește dev kit-ul, spune-mi starea într-un rând. Apoi: <sarcina>`
3. Verifici răspunsul: hash-urile coincid cu NOTES.md și scrie „ALL GREEN”. De aici dai sarcina.
**Ca să cheltuiești mai puțin:** o sarcină pe mesaj; diagnosticele ca TEXT („Copy diagnostics”); poze doar când contează aspectul; scrie „scurt” când vrei răspunsuri scurte.
**La final de sesiune:** scrie `pack` -> se reface `anbu-dev.zip` în C:\DEV\Anbu Terminal.
**La release:** nimic nu pornește fără comanda ta (`release` = tot fluxul, versiunea o spui tu).

## B. For the assistant (English)
1. New chat: stage `C:\DEV\Anbu Terminal\anbu-dev.zip` (device_stage_files), unzip it into /mnt/user-data/outputs, `sha256sum bot.py gui.py`
   (must match NOTES.md AND the C:\DEV copies: if C:\DEV is newer, stage bot.py / gui.py from there), `cat dev/NOTES.md`, then
   `python3 dev/tests/run_tests.py` (~90 s). Reply in one line (hashes match? ALL GREEN?). Read nothing else before the task.
2. Never print whole files. Look with `grep -n` / `sed -n a,bp`. Edit with small Python replace scripts that `assert s.count(old)==1`.
3. Tests: always `run_tests.py`. A new fix = a test that fails on the old code; a new suite goes into SUITES. Never say "done" before ALL GREEN.
4. After each change: commit the changed files to C:\DEV\Anbu Terminal (bot.py, gui.py, dev\NOTES.md, dev\tests\...) with
   device_commit_files. Big files (anbu-dev.zip): SendUserFile first, then commit by fileUuid. Never touch installer\, releases\
   (except in a release), website\. Never use Google Drive as a code source.
5. Final answer: short, Romanian: cause, fix, tests (numbers). No code in chat.
6. Release (only on the user's command): CHANGELOG.md entry on top -> the anbu-release skill steps (build with its script, commit
   the zip + .sha256 to releases\ and G:\My Drive\NarutoBot\releases, rr/* to release-ready\ and the root, check the size on
   Drive, update claude/release-history.md), copy bot.py / gui.py to dev/versions/*_released-X.Y.Z.py.
7. Keep NOTES.md current (replace, not append; hashes line). `pack` = `python3 dev/pack.py` + commit anbu-dev.zip to C:\DEV.
