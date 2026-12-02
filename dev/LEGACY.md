# ANBU Terminal – LEGACY (proiect încheiat pe 2026-12-02)

> Atașează acest fișier la începutul unui chat nou „ANBU Legacy”. Claude: citește-l tot înainte să răspunzi.
> Utilizatorul (d3l3t3r) s-a retras din joc și a închis proiectul. Chat-ul acesta e pentru **întrebări**, nu pentru dezvoltare.
> Discuția e în română; tot ce e în aplicație (cod, loguri, GUI, README, CHANGELOG) e în engleză.

## 1. Ce e ANBU Terminal
- Aplicație Windows care automatizează jocul mobil **Shinobi: Tailed Genesis** (Android), rulat în **MuMu Player** la 1920x1080, jocul în engleză.
- Recunoaște ecranul (pixeli cu Pillow + OCR: Windows OCR, opțional rapidocr) și apasă prin **ADB** (`127.0.0.1:16384`). Pe un ecran necunoscut nu apasă nimic.
- Lanț de pornire: scurtătura → `launcher.py` (update automat) → `gui.py` (fereastra, pythonw) → `bot.py` (motorul, proces separat).
- Moduri: Cultivation Trip + element trials, Story, Ranked Battle, Lost Tower, Squad Assembly (Blood Clash / The Infinite Trial / Weekly Assault),
  Call of the Wind, Sensory Exploration, Tsukuyomi World; World Boss (Leaf Village Defense) la ore alese, din orice mod; Rage Auto Clicker (F6),
  Spam Ninja Ultimate, Potato PC mode.
- Credite: © 2026 d3l3t3r, mulțumiri speciale lui jman.

## 2. Starea finală
- **Ultima versiune: 2.1.0** (2026-12-02), zip 337826 B, sha256 `54ba0e28b8cbeaead563482595e95d00f137786e329332eb90ed46335f2c2179`.
  bot.py `671d6ee6432d…`, gui.py `974a5d1f39e6…` (sha256, primele 12).
- 2.1.0 a adus: bestiile puse la loc în Squad Assembly după Stage Failed; World Boss din Call of the Wind / Lost Tower / Tsukuyomi direct prin
  harta Realm Adventure; tap-uri doar pe ecrane văzute de 2 ori la rând; fix „Continue to exit?” → Confirm; meniul de pauză recunoscut și cu
  flash luminos; iconița goală din bara de start pe Windows 11 (APP_ID nou `d3l3t3r.AnbuTerminal.2`).
- Teste: 26 de suite, 460/460 verificări (`python3 dev/tests/run_tests.py`, pe Linux, fără joc real).
- **Daily Tasks: ANULAT definitiv.** Nu se mai construiește. Planul vechi nu mai e valabil.
- Istoric: 1.0.0 (11-03) · 1.1.0 (11-04) · 1.2.0 (11-06) · 1.2.1 (11-06, launcher nou) · 1.2.2 (11-08) · 2.0.0 (11-17) · 2.1.0 (12-02).

## 3. Unde e totul
| Ce | Unde |
|---|---|
| Sursa de lucru | `C:\DEV\Anbu Terminal` (bot.py, gui.py, installer\, releases\, release-ready\, dev\) |
| Kit-ul de dezvoltare | `dev\` (NOTES.md, START_HERE.md, tests\, versions\) și arhiva `anbu-dev.zip` |
| Repo GitHub (privat) | https://github.com/d3l3t3r/anbu-terminal – pe PC: `C:\DEV\Anbu Git\anbu-terminal` (GitHub Desktop) |
| Release-uri publice | Google Drive `NarutoBot/releases` (id `1fVAPtnX0dzJi1GC3g-Cloy6tnBe6QvgT`), sincronizat în `G:\My Drive\NarutoBot\releases` |
| Installer | `install.ps1` (Drive id `1qomMtmO9fLNVyB8EdY5mDt6Wj070lbZb`), comanda de pe site |
| Site + instalare | https://anbu.coxet.com/ |
| Wiki-ul jocului | https://anbuscrolls.coxet.com/ (ANBU Scrolls, făcut cu AI prin reverse engineering pe APK) |
| La jucători | `C:\AnbuTerminal` (app\, app_backup\, venv\, scurtături pe Desktop și Start Menu) |
| Proiectul Claude „Naruto bot” | decisions.md, release-process.md, release-history.md, coding-session-prompt.md |

Link direct de descărcare din Drive: `https://drive.usercontent.google.com/download?id=ID&export=download&confirm=t`.

## 4. Cum funcționează update-ul (important pentru întrebări)
- La fiecare pornire, `launcher.py` citește folderul Drive, alege cea mai mare `anbu-terminal-X.Y.Z.zip`, verifică sha256, face backup în
  `app_backup\`, înlocuiește fișierele unul câte unul și revine la backup dacă apare o eroare. Logurile și setările utilizatorului rămân.
- **Cât timp fișierele rămân în Drive, jucătorii existenți și cei noi primesc 2.1.0.** Dacă golești sau ștergi folderul Drive, aplicația deja
  instalată merge în continuare, dar instalările noi nu mai funcționează.
- Rollback = publici o versiune **mai mare** cu codul vechi (launcher-ul doar urcă în versiune).

## 5. Dacă vreodată e nevoie de o reparație de urgență
1. Chat nou cu acces la `C:\DEV\Anbu Terminal`: citește `dev\START_HERE.md` și `dev\NOTES.md`, rulează testele.
2. Reparația + un test care pică pe codul vechi; testele trebuie să fie toate verzi.
3. Versiune nouă (2.1.1), intrare în CHANGELOG.md, apoi skill-ul `anbu-release` (zip plat cu bot.py, gui.py, naruto_config.txt,
   requirements.txt, README.txt, CHANGELOG.md, anbu_bg.jpg, anbu-mask.ico, launcher.py → `releases\` și `G:\My Drive\NarutoBot\releases\`).
4. Actualizează și repo-ul din `C:\DEV\Anbu Git\anbu-terminal`, apoi Commit + Push în GitHub Desktop.

## 6. Întrebări frecvente (răspunsuri scurte)
- *Nu pornește / „ADB”* → MuMu Player trebuie să fie pornit, la 1920x1080 landscape, instalat în Program Files; butonul Recheck din fereastră.
- *Nu recunoaște ecranul* → jocul în engleză; Windows OCR în engleză (Settings > Time & language > Language).
- *Iconița goală în bara de start (Win 11)* → rezolvat în 2.1.0; butonul fixat în bară se fixează din nou o dată.
- *Cum îl dezinstalez* → ștergi `C:\AnbuTerminal` și scurtăturile „ANBU Terminal” de pe Desktop și din Start Menu.
- *Pot da codul altcuiva?* → repo-ul e privat; dacă îl faci public, ține minte disclaimer-ul (proiect de fan, fără legătură cu jocul) și riscul
  legat de regulamentul jocului.
