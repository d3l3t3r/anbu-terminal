# =============================================================================
#  ANBU Terminal - installer
#
#  Run it with (Win + R, paste, Enter):
#    powershell -ep bypass -c "iex((New-Object Net.WebClient).DownloadString('<install.ps1 link>'))"
#
#  What it does:
#    1. Creates C:\AnbuTerminal
#    2. Checks MuMu Player and its 1920x1080 resolution (warns if something is wrong)
#    3. Finds Python 3.10+, or installs Python 3.12 for the current user (no admin needed)
#    4. Creates an isolated Python environment (venv) and installs the bot's packages
#    5. Downloads the newest release from Google Drive and verifies its SHA256
#    6. Creates "ANBU Terminal" shortcuts on the Desktop and in the Start Menu
#
#  Running it again repairs / reinstalls; bot_log.txt and user files are kept.
#  Compatible with Windows PowerShell 5.1 (Windows 10 / 11). ASCII only on purpose.
# =============================================================================

$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'      # Invoke-WebRequest is 10x slower with the progress bar

# ----------------------------------------------------------------- settings
$AppName            = 'ANBU Terminal'
$Root               = 'C:\AnbuTerminal'
$AppDir             = Join-Path $Root 'app'
$VenvDir            = Join-Path $Root 'venv'
$TmpDir             = Join-Path $Root '_tmp'                 # own temp folder: %TEMP% can be a broken short path (non-ASCII user names)
$ReleasesFolderId   = '1fVAPtnX0dzJi1GC3g-Cloy6tnBe6QvgT'
$FallbackVersion    = '1.0.0'
$FallbackZipId      = '1Jq_GvaftMalnrzkLQkrLh25IU7UnGKLW'
$FallbackSha256     = '3148f9dcb284cb8b6ab8bf78a70a1c3ac28621161456491a82ab5dc7410d2825'
$Assets             = @{                                     # files kept outside the release zip
    'anbu_bg.jpg'   = '1Zy8-yz0_b35esTmYn_oya96DDyERH_V-'
    'anbu-mask.ico' = '1hR4xbRciAhEDPrT_d5QMv-L6t8gIi6rX'
}
$PythonVersion      = '3.12.10'                              # last 3.12 release with a Windows installer
$PythonUrl          = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-amd64.exe"
$MuMuAdbAddresses   = @('127.0.0.1:16384', '127.0.0.1:7555')
$RequiredResolution = '1920x1080'

$script:Warnings = New-Object System.Collections.Generic.List[string]

# ----------------------------------------------------------------- output helpers
function Write-Banner {
    Write-Host ''
    Write-Host '  _ANBU-TERMINAL:  installer' -ForegroundColor Cyan
    Write-Host '  ------------------------------------------------' -ForegroundColor DarkGray
    Write-Host ''
}
function Write-Step([string]$Text) { Write-Host ''; Write-Host "  >> $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text)   { Write-Host "     [OK] $Text" -ForegroundColor Green }
function Write-Info([string]$Text) { Write-Host "          $Text" -ForegroundColor Gray }
function Write-Warn([string]$Text) {
    Write-Host "     [!]  $Text" -ForegroundColor Yellow
    $script:Warnings.Add($Text)
}

# ----------------------------------------------------------------- generic helpers
function Invoke-Native {
    <# Runs a console program and returns its output as text. Stderr is merged in and
       never turns into a PowerShell error (PowerShell 5.1 does that with 2>&1). #>
    param([string]$Exe, [string[]]$Arguments)
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $Exe @Arguments 2>&1 | ForEach-Object { "$_" }
        return [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = ($out -join "`n") }
    } finally {
        $ErrorActionPreference = $old
    }
}

function Get-DriveUrl([string]$Id) {
    # drive.google.com/uc?export=download only redirects to this host, and for big files it
    # answers with a "cannot scan for viruses" page. usercontent + confirm=t returns the raw file.
    return "https://drive.usercontent.google.com/download?id=$Id&export=download&confirm=t"
}

function Save-DriveFile([string]$Id, [string]$Path) {
    $tmp = "$Path.download"
    $wc = New-Object System.Net.WebClient
    $wc.Headers.Add('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AnbuTerminalInstaller/1.0')
    try { $wc.DownloadFile((Get-DriveUrl $Id), $tmp) } finally { $wc.Dispose() }
    $head = [System.IO.File]::ReadAllBytes($tmp) | Select-Object -First 15
    $text = [System.Text.Encoding]::ASCII.GetString([byte[]]$head)
    if ($text -match '^\s*<(!DOCTYPE|html)') {
        Remove-Item $tmp -Force
        throw "Google Drive returned a web page instead of the file (id $Id). The file is not shared publicly, was deleted, or the download quota was exceeded."
    }
    Move-Item $tmp $Path -Force
}

function Get-TextFromDrive([string]$Id) {
    $wc = New-Object System.Net.WebClient
    $wc.Headers.Add('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AnbuTerminalInstaller/1.0')
    try { return $wc.DownloadString((Get-DriveUrl $Id)) } finally { $wc.Dispose() }
}

function Write-TextNoBom([string]$Path, [string]$Text) {
    [System.IO.File]::WriteAllText($Path, $Text)              # .NET default = UTF-8 without BOM (Python reads it)
}

# ----------------------------------------------------------------- 1. MuMu Player
function Find-MuMu {
    <# Returns the MuMu install folder (from the uninstall registry keys), or $null. #>
    $keys = @(
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    foreach ($k in $keys) {
        $items = Get-ItemProperty $k -ErrorAction SilentlyContinue |
                 Where-Object { $_.DisplayName -match 'MuMu' }
        foreach ($i in $items) {
            foreach ($p in @($i.InstallLocation, $i.DisplayIcon, $i.UninstallString)) {
                if (-not $p) { continue }
                $p = ($p -replace '"', '') -replace ',\d+$', ''
                if (Test-Path $p -PathType Leaf) { $p = Split-Path $p -Parent }
                if (Test-Path $p -PathType Container) { return $p }
            }
        }
    }
    foreach ($base in @($env:ProgramFiles, ${env:ProgramFiles(x86)})) {        # common default folders
        if (-not $base) { continue }
        $dirs = Get-ChildItem (Join-Path $base 'Netease') -Directory -ErrorAction SilentlyContinue |
                Where-Object { $_.Name -match 'MuMu' }
        if ($dirs) { return $dirs[0].FullName }
    }
    return $null
}

function Find-MuMuAdb([string]$MuMuDir) {
    $dir = $MuMuDir
    for ($i = 0; $i -lt 2 -and $dir; $i++) {                 # the uninstaller may sit one level deeper
        $hit = Get-ChildItem $dir -Recurse -Filter 'adb.exe' -Depth 3 -ErrorAction SilentlyContinue |
               Select-Object -First 1
        if ($hit) { return $hit.FullName }
        $dir = Split-Path $dir -Parent
    }
    return $null
}

function Test-MuMu {
    Write-Step 'Checking MuMu Player'
    $mumu = Find-MuMu
    if (-not $mumu) {
        Write-Warn 'MuMu Player was not found. The bot will NOT work without it. Install MuMu Player from mumuplayer.com.'
        return
    }
    Write-Ok "MuMu Player found: $mumu"

    $pf = @($env:ProgramFiles, ${env:ProgramFiles(x86)}) | Where-Object { $_ }
    $inPf = $false
    foreach ($p in $pf) { if ($mumu.StartsWith($p, [StringComparison]::OrdinalIgnoreCase)) { $inPf = $true } }
    if (-not $inPf) {
        Write-Warn 'MuMu is not installed in C:\Program Files. The bot currently looks for MuMu only there - reinstall MuMu in the default folder.'
    }

    $adb = Find-MuMuAdb $mumu
    if (-not $adb) {
        Write-Warn "MuMu's adb.exe was not found, so the screen resolution could not be checked. It MUST be $RequiredResolution."
        return
    }

    $size = $null
    foreach ($addr in $MuMuAdbAddresses) {
        $null = Invoke-Native $adb @('connect', $addr)
        $r = Invoke-Native $adb @('-s', $addr, 'shell', 'wm', 'size')
        if ($r.ExitCode -eq 0 -and $r.Output -match '(\d{3,5})x(\d{3,5})') {
            $all = [regex]::Matches($r.Output, '(\d{3,5})x(\d{3,5})')
            $m = $all[$all.Count - 1]                           # "Override size" comes last and wins
            $size = '{0}x{1}' -f $m.Groups[1].Value, $m.Groups[2].Value
            break
        }
    }
    if (-not $size) {
        Write-Warn "MuMu is not running, so the resolution could not be checked. It MUST be $RequiredResolution (MuMu: Settings > Display > Resolution > Custom 1920 x 1080)."
    } elseif ($size -eq '1920x1080' -or $size -eq '1080x1920') {
        Write-Ok "MuMu resolution is $size"
    } else {
        Write-Warn "MuMu resolution is $size. The bot will NOT work: set it to $RequiredResolution (Settings > Display > Resolution > Custom), then restart MuMu."
    }
}

# ----------------------------------------------------------------- 2. Python
function Test-PythonExe([string]$Exe) {
    <# Returns 'X.Y' if $Exe is a usable Python 3.10+ with tkinter and venv, else $null.
       The code passed to python has no double quotes on purpose: PowerShell 5.1 strips them
       from native-command arguments. #>
    if (-not $Exe -or -not (Test-Path $Exe -PathType Leaf)) { return $null }
    # A Microsoft Store 'python.exe' alias without Python behind it fails the test below (exit code 9009).
    $r = Invoke-Native $Exe @('-c', 'import sys, tkinter, venv; print(*sys.version_info[:2], sep=chr(46))')
    if ($r.ExitCode -ne 0) { return $null }
    $v = ($r.Output -split "`n")[-1].Trim()
    if ($v -match '^3\.(\d+)$' -and [int]$Matches[1] -ge 10) { return $v }
    return $null
}

function Find-Python {
    $candidates = New-Object System.Collections.Generic.List[string]
    foreach ($minor in @('312', '311', '313', '314', '310', '315', '316')) {   # 3.12 first: optional rapidocr needs <= 3.12
        $candidates.Add((Join-Path $env:LOCALAPPDATA "Programs\Python\Python$minor\python.exe"))
        if ($env:ProgramFiles) { $candidates.Add((Join-Path $env:ProgramFiles "Python$minor\python.exe")) }
    }
    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) {
        foreach ($v in @('3.12', '3.11', '3.13', '3.14', '3.10', '3.15', '3.16')) {
            $r = Invoke-Native $py.Source @("-$v", '-c', 'import sys; print(sys.executable)')
            if ($r.ExitCode -eq 0) { $candidates.Add(($r.Output -split "`n")[-1].Trim()) }
        }
    }
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd) { $candidates.Add($cmd.Source) }

    foreach ($c in $candidates) {
        $v = Test-PythonExe $c
        if ($v) { return [pscustomobject]@{ Exe = $c; Version = $v } }
    }
    return $null
}

function Install-Python {
    Write-Info "Downloading Python $PythonVersion from python.org..."
    $setup = Join-Path $TmpDir "python-$PythonVersion-amd64.exe"
    $wc = New-Object System.Net.WebClient
    try { $wc.DownloadFile($PythonUrl, $setup) } finally { $wc.Dispose() }
    Write-Info 'Installing Python for the current user (this takes about a minute)...'
    $pyArgs = '/quiet InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Include_tcltk=1 Include_pip=1 Shortcuts=0'
    $p = Start-Process -FilePath $setup -ArgumentList $pyArgs -Wait -PassThru
    Remove-Item $setup -Force -ErrorAction SilentlyContinue
    if ($p.ExitCode -ne 0 -and $p.ExitCode -ne 3010) { throw "The Python installer failed (exit code $($p.ExitCode))." }
}

function Get-Python {
    Write-Step 'Checking Python'
    $found = Find-Python
    if (-not $found) {
        Install-Python
        $found = Find-Python
        if (-not $found) { throw 'Python was installed but cannot be found. Restart the PC and run the installer again.' }
        Write-Ok "Python $($found.Version) installed"
    } else {
        Write-Ok "Python $($found.Version) found: $($found.Exe)"
    }
    return $found.Exe
}

function New-Venv([string]$PythonExe) {
    Write-Step 'Preparing the Python environment'
    $venvPy = Join-Path $VenvDir 'Scripts\python.exe'
    if ((Test-Path $venvPy) -and (Test-PythonExe $venvPy)) {
        Write-Ok 'Existing environment is fine'
        return
    }
    if (Test-Path $VenvDir) { Remove-Item $VenvDir -Recurse -Force }
    $r = Invoke-Native $PythonExe @('-m', 'venv', $VenvDir)
    if ($r.ExitCode -ne 0) { throw "Could not create the Python environment:`n$($r.Output)" }
    Write-Ok 'Environment created'
}

function Install-Packages {
    Write-Step 'Installing Python packages'
    $venvPy = Join-Path $VenvDir 'Scripts\python.exe'
    $req = Join-Path $AppDir 'requirements.txt'
    $null = Invoke-Native $venvPy @('-m', 'pip', 'install', '--upgrade', 'pip', '--disable-pip-version-check', '-q')
    $r = Invoke-Native $venvPy @('-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-r', $req)
    if ($r.ExitCode -ne 0) { throw "pip install failed:`n$($r.Output)" }
    $hash = (Get-FileHash $req -Algorithm SHA256).Hash.ToLower()
    Write-TextNoBom (Join-Path $Root 'requirements.sha256') $hash
    Write-Ok 'Packages installed'
}

# ----------------------------------------------------------------- 3. the bot itself
function Get-LatestRelease {
    <# Reads the public releases folder and returns the newest anbu-terminal-X.Y.Z.zip. #>
    try {
        $wc = New-Object System.Net.WebClient
        $wc.Headers.Add('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AnbuTerminalInstaller/1.0')
        $wc.Encoding = [System.Text.Encoding]::UTF8
        try { $page = $wc.DownloadString("https://drive.google.com/embeddedfolderview?id=$ReleasesFolderId") } finally { $wc.Dispose() }
        $files = @{}
        $rx = [regex]'(?s)id="entry-([A-Za-z0-9_-]{10,})".*?class="flip-entry-title">([^<]+)<'
        foreach ($m in $rx.Matches($page)) {
            $files[[System.Net.WebUtility]::HtmlDecode($m.Groups[2].Value).Trim()] = $m.Groups[1].Value
        }
        $best = $null
        foreach ($name in $files.Keys) {
            if ($name -match '^anbu-terminal-(\d+)\.(\d+)\.(\d+)\.zip$') {
                $v = [version]("{0}.{1}.{2}" -f $Matches[1], $Matches[2], $Matches[3])
                if (-not $best -or $v -gt $best.V) { $best = [pscustomobject]@{ V = $v; Name = $name; Id = $files[$name] } }
            }
        }
        if ($best) {
            $sha = ''
            $shaId = $files["$($best.Name).sha256"]
            if ($shaId) { $sha = ((Get-TextFromDrive $shaId).Trim() -split '\s+')[0].ToLower() }
            return [pscustomobject]@{ Version = $best.V.ToString(); ZipId = $best.Id; Sha256 = $sha }
        }
    } catch {
        Write-Info "Could not read the releases folder ($($_.Exception.Message)), using the built-in release."
    }
    return [pscustomobject]@{ Version = $FallbackVersion; ZipId = $FallbackZipId; Sha256 = $FallbackSha256 }
}

function Install-Bot {
    Write-Step 'Downloading ANBU Terminal'
    $rel = Get-LatestRelease
    Write-Info "Version $($rel.Version)"
    $zip = Join-Path $TmpDir "anbu-terminal-$($rel.Version).zip"
    Save-DriveFile $rel.ZipId $zip
    if ($rel.Sha256) {
        $actual = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
        if ($actual -ne $rel.Sha256) { throw 'The download is corrupted (SHA256 mismatch). Run the installer again.' }
        Write-Ok 'Download verified (SHA256)'
    }

    $staging = Join-Path $Root '_install'
    if (Test-Path $staging) { Remove-Item $staging -Recurse -Force }
    Expand-Archive -Path $zip -DestinationPath $staging -Force
    Remove-Item $zip -Force
    if (-not (Test-Path (Join-Path $staging 'gui.py'))) { throw 'The release is incomplete (gui.py missing).' }

    if (Test-Path $AppDir) {
        # Reinstall: copy the new files over the old ones. The folder itself is never deleted or renamed,
        # because Windows refuses that while a program (for example MuMu's ADB server) uses it.
        # Logs and user files that are not part of the release stay where they are.
        Copy-Item -Path (Join-Path $staging '*') -Destination $AppDir -Recurse -Force
        Remove-Item $staging -Recurse -Force -ErrorAction SilentlyContinue
    } else {
        Move-Item $staging $AppDir
    }

    foreach ($name in $Assets.Keys) {
        $dst = Join-Path $AppDir $name
        if (-not (Test-Path $dst)) { Save-DriveFile $Assets[$name] $dst }
    }
    Copy-Item (Join-Path $AppDir 'launcher.py') (Join-Path $Root 'launcher.py') -Force
    Write-TextNoBom (Join-Path $Root 'version.json') ("{`"version`": `"$($rel.Version)`"}")
    Write-Ok "ANBU Terminal $($rel.Version) installed in $Root"
    return $rel.Version
}

# ----------------------------------------------------------------- 4. shortcuts
function New-Shortcuts {
    Write-Step 'Creating shortcuts'
    $shell = New-Object -ComObject WScript.Shell
    $targets = @(
        (Join-Path ([Environment]::GetFolderPath('Desktop')) "$AppName.lnk"),
        (Join-Path ([Environment]::GetFolderPath('Programs')) "$AppName.lnk")
    )
    foreach ($lnkPath in $targets) {
        $lnk = $shell.CreateShortcut($lnkPath)
        $lnk.TargetPath       = Join-Path $VenvDir 'Scripts\pythonw.exe'
        $lnk.Arguments        = '"' + (Join-Path $Root 'launcher.py') + '"'
        $lnk.WorkingDirectory = $Root
        $lnk.IconLocation     = (Join-Path $AppDir 'anbu-mask.ico') + ',0'
        $lnk.Description      = $AppName
        $lnk.Save()
    }
    Write-Ok 'Desktop and Start Menu shortcuts created'
}

# ----------------------------------------------------------------- main
function Install-AnbuTerminal {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    Write-Banner

    Write-Step "Preparing $Root"
    New-Item -ItemType Directory -Path $Root -Force | Out-Null
    New-Item -ItemType Directory -Path $TmpDir -Force | Out-Null
    Write-Ok 'Folder ready'

    Test-MuMu
    $python = Get-Python
    New-Venv $python
    $version = Install-Bot
    Install-Packages
    New-Shortcuts
    Remove-Item $TmpDir -Recurse -Force -ErrorAction SilentlyContinue

    Write-Host ''
    Write-Host '  ------------------------------------------------' -ForegroundColor DarkGray
    Write-Host "  ANBU Terminal $version is installed." -ForegroundColor Green
    if ($script:Warnings.Count -gt 0) {
        Write-Host ''
        Write-Host '  Before you start the bot, fix these:' -ForegroundColor Yellow
        foreach ($w in $script:Warnings) { Write-Host "   - $w" -ForegroundColor Yellow }
    }
    Write-Host ''
    $answer = Read-Host '  Start ANBU Terminal now? (Y/n)'
    if ($answer -notmatch '^[nN]') {
        Start-Process -FilePath (Join-Path $VenvDir 'Scripts\pythonw.exe') -ArgumentList ('"' + (Join-Path $Root 'launcher.py') + '"') -WorkingDirectory $Root
    }
}

try {
    Install-AnbuTerminal
} catch {
    Write-Host ''
    Write-Host '  INSTALLATION FAILED' -ForegroundColor Red
    Write-Host "  $($_.Exception.Message)" -ForegroundColor Red
    Write-Host ''
    Write-Host '  Check your internet connection and run the command again.' -ForegroundColor Gray
    Read-Host '  Press Enter to close'
}
