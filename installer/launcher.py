"""
ANBU Terminal launcher.

Started by the Desktop / Start Menu shortcut (venv\\Scripts\\pythonw.exe launcher.py).

What it does, in order:
  1. Shows a small "checking for updates" window.
  2. Lists the public Google Drive "releases" folder and finds the newest
     anbu-terminal-X.Y.Z.zip (plus its optional .sha256 file).
  3. If that version is newer than the installed one, downloads it, verifies it,
     backs up the app folder and replaces its files one by one (the folder itself is
     never renamed, so a running ADB server cannot block the update). Files that are
     not part of a release (bot_log.txt, user settings) are left alone. Reinstalls the
     Python packages if requirements.txt changed. Rolls back on any error.
     If the ANBU Terminal window is already open, the update waits for the next start.
  4. Starts gui.py and exits.

Any network problem only skips the update: the bot always starts with the version
that is already installed.

Folder layout (ROOT = the folder this file is in, normally C:\\AnbuTerminal):
  ROOT\\launcher.py          this file (replaced by a release when it contains a newer one)
  ROOT\\version.json         {"version": "X.Y.Z"} of the installed release
  ROOT\\requirements.sha256  hash of the requirements.txt that was last installed
  ROOT\\launcher_log.txt     what the launcher did
  ROOT\\venv\\               isolated Python environment
  ROOT\\app\\                the bot (bot.py, gui.py, naruto_config.txt, images, ...)
  ROOT\\app_backup\\         copy of the previous version, kept after each update
  ROOT\\release_files.json  the files the last release installed (to remove dropped ones)
"""

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import zipfile

# ---------------------------------------------------------------- settings
RELEASES_FOLDER_ID = "1fVAPtnX0dzJi1GC3g-Cloy6tnBe6QvgT"   # public Drive folder that holds the release zips
FALLBACK_RELEASE = {                             # used only if the folder listing cannot be read
    "version": "__FALLBACK_VERSION__",
    "zip_id": "__FALLBACK_ZIP_ID__",
    "sha256": "__FALLBACK_SHA256__",
}
APP_NAME = "ANBU Terminal"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AnbuTerminalLauncher/1.0"
TIMEOUT = 20                                     # seconds per network request
RELEASE_RE = re.compile(r"^anbu-terminal-(\d+)\.(\d+)\.(\d+)\.zip$", re.IGNORECASE)

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(ROOT, "app")
BACKUP = os.path.join(ROOT, "app_backup")
WORK = os.path.join(ROOT, "_update")
VERSION_FILE = os.path.join(ROOT, "version.json")
REQ_HASH_FILE = os.path.join(ROOT, "requirements.sha256")
LOG_FILE = os.path.join(ROOT, "launcher_log.txt")
MANIFEST_FILE = os.path.join(ROOT, "release_files.json")   # files installed by the last release
NO_WINDOW = 0x08000000 if os.name == "nt" else 0   # CREATE_NO_WINDOW


# ---------------------------------------------------------------- helpers
def log(msg):
    """Append one timestamped line to launcher_log.txt (never raises)."""
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def trim_log(max_bytes=512 * 1024):
    """Keep launcher_log.txt small: drop the older half when it grows past max_bytes."""
    try:
        if os.path.getsize(LOG_FILE) > max_bytes:
            with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
                data = f.read()
            with open(LOG_FILE, "w", encoding="utf-8") as f:
                f.write(data[len(data) // 2:])
    except OSError:
        pass


def parse_version(text):
    """'1.2.3' -> (1, 2, 3). Anything unreadable counts as (0, 0, 0)."""
    try:
        return tuple(int(p) for p in str(text).strip().split(".")[:3])
    except (TypeError, ValueError):
        return (0, 0, 0)


def installed_version():
    try:
        with open(VERSION_FILE, "r", encoding="utf-8-sig") as f:
            return str(json.load(f).get("version", "0.0.0"))
    except (OSError, ValueError, AttributeError):
        return "0.0.0"


def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def http_get(url):
    """Return (bytes, content_type) for a URL."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read(), resp.headers.get("Content-Type", "")


def drive_download_url(file_id):
    """Direct download link for a public Drive file.

    drive.google.com/uc?export=download only redirects here, and for big files it
    shows a 'cannot scan for viruses' page instead of the file. The usercontent host
    with confirm=t skips that page and returns the raw bytes."""
    return "https://drive.usercontent.google.com/download?id=%s&export=download&confirm=t" % file_id


def drive_download(file_id):
    data, ctype = http_get(drive_download_url(file_id))
    if "text/html" in ctype.lower():
        raise RuntimeError("Google Drive returned a web page instead of the file "
                           "(file not shared publicly, deleted, or download quota exceeded).")
    return data


# ---------------------------------------------------------------- finding the newest release
def list_drive_folder(folder_id):
    """Return {file name: file id} for a public Drive folder.

    Uses the 'embedded folder view' page, which is plain HTML and needs no API key."""
    page, _ = http_get("https://drive.google.com/embeddedfolderview?id=" + folder_id)
    text = page.decode("utf-8", errors="replace")
    files = {}
    for m in re.finditer(r'id="entry-([A-Za-z0-9_-]{10,})".*?class="flip-entry-title">([^<]+)<', text, re.S):
        files[html.unescape(m.group(2)).strip()] = m.group(1)
    return files


def latest_release():
    """Return {'version', 'zip_id', 'sha256'} of the newest release, or None."""
    try:
        files = list_drive_folder(RELEASES_FOLDER_ID)
        best = None
        for name, fid in files.items():
            m = RELEASE_RE.match(name)
            if m:
                ver = tuple(int(x) for x in m.groups())
                if best is None or ver > best[0]:
                    best = (ver, name, fid)
        if best:
            sha = ""
            sha_id = files.get(best[1] + ".sha256")
            if sha_id:
                try:
                    sha = drive_download(sha_id).decode("ascii", "ignore").strip().split()[0].lower()
                except Exception as e:                       # the hash is optional: zip CRCs are still checked
                    log("Could not read %s.sha256: %s" % (best[1], e))
            return {"version": ".".join(map(str, best[0])), "zip_id": best[2], "sha256": sha}
        log("No release zip found in the releases folder listing.")
    except Exception as e:
        log("Could not list the releases folder: %s" % e)
    if not FALLBACK_RELEASE["zip_id"].startswith("__"):
        return dict(FALLBACK_RELEASE)
    return None


# ---------------------------------------------------------------- is the GUI already open?
def find_gui_window():
    """Return the handle of an open ANBU Terminal main window that belongs to a Python process
    (not this launcher, not a browser tab with the same title), or None."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        found = []
        own_pid = os.getpid()

        def process_name(pid):
            h = kernel32.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return ""
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(len(buf))
                if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    return os.path.basename(buf.value).lower()
                return ""
            finally:
                kernel32.CloseHandle(h)

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def callback(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            if not buf.value.lower().startswith("anbu terminal"):
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value != own_pid and process_name(pid.value) in ("python.exe", "pythonw.exe"):
                found.append(hwnd)
                return False
            return True

        user32.EnumWindows(callback, 0)
        return found[0] if found else None
    except Exception as e:                                       # never block the start because of this check
        log("Window check failed: %s" % e)
        return None


def focus_window(hwnd):
    try:
        import ctypes
        user32 = ctypes.WinDLL("user32")
        user32.ShowWindow(hwnd, 9)                               # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


# ---------------------------------------------------------------- installing a release
class FilesInUse(Exception):
    """A file of the app folder could not be replaced because another program holds it."""

    def __init__(self, path):
        super().__init__(path)
        self.path = path


def release_files(base):
    """Relative paths of all files under base (no __pycache__)."""
    out = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            out.append(os.path.relpath(os.path.join(dirpath, name), base))
    return sorted(out)


def read_manifest():
    try:
        with open(MANIFEST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [str(x) for x in data.get("files", [])]
    except (OSError, ValueError, AttributeError):
        return []


def replace_file(src, dst, attempts=6):
    """Move src over dst. Retries for a few seconds, because antivirus scanners and Windows Search
    briefly lock freshly written files. Raises FilesInUse if dst stays locked."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise FilesInUse(dst)
            time.sleep(0.5)


def make_backup():
    """Copy the current app folder to app_backup (copying works even while ADB or the bot
    keeps the folder busy, unlike renaming it)."""
    if not os.path.isdir(APP):
        return None
    target = BACKUP
    shutil.rmtree(target, ignore_errors=True)
    if os.path.exists(target):                                  # an old backup is locked: use a fresh name
        target = BACKUP + time.strftime("_%Y%m%d_%H%M%S")
    shutil.copytree(APP, target, ignore=shutil.ignore_patterns("__pycache__"))
    return target


def restore(backup, changed):
    """Put back the files listed in changed from the backup (or remove them if they are new)."""
    for rel in changed:
        dst = os.path.join(APP, rel)
        src = os.path.join(backup, rel) if backup else ""
        try:
            if src and os.path.isfile(src):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
            elif os.path.isfile(dst):
                os.remove(dst)
        except OSError as e:
            log("Rollback could not restore %s: %s" % (rel, e))


def requirements_changed(app_dir):
    req = os.path.join(app_dir, "requirements.txt")
    if not os.path.isfile(req):
        return False
    try:
        with open(REQ_HASH_FILE, "r", encoding="utf-8") as f:
            old = f.read().strip()
    except OSError:
        old = ""
    return sha256_of(req) != old


def install_requirements(app_dir, status):
    req = os.path.join(app_dir, "requirements.txt")
    py = os.path.join(os.path.dirname(sys.executable), "python.exe")
    if not os.path.isfile(py):
        py = sys.executable
    status("Installing Python packages...")
    r = subprocess.run([py, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", req],
                       capture_output=True, text=True, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError("pip install failed:\n" + (r.stdout + r.stderr)[-1500:])
    with open(REQ_HASH_FILE, "w", encoding="utf-8") as f:
        f.write(sha256_of(req))


def apply_update(rel, status):
    """Download, verify and install one release, file by file. Rolls back on any error.

    The app folder itself is never renamed: Windows refuses that while any program (for example
    MuMu's ADB server started by the bot) has it as its working folder. Replacing the files
    inside it works in that case."""
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    zip_path = os.path.join(WORK, "release.zip")
    new_app = os.path.join(WORK, "app")

    status("Downloading version %s..." % rel["version"])
    data = drive_download(rel["zip_id"])
    if not data.startswith(b"PK"):
        raise RuntimeError("The downloaded file is not a zip archive.")
    with open(zip_path, "wb") as f:
        f.write(data)

    status("Verifying...")
    if rel.get("sha256") and sha256_of(zip_path) != rel["sha256"]:
        raise RuntimeError("SHA256 mismatch: the download is corrupted or was changed.")
    with zipfile.ZipFile(zip_path) as z:
        bad = z.testzip()
        if bad:
            raise RuntimeError("Corrupted file inside the zip: " + bad)
        for name in z.namelist():                         # refuse paths that escape the folder
            target = os.path.normpath(os.path.join(new_app, name))
            if not target.startswith(os.path.normpath(new_app) + os.sep):
                raise RuntimeError("Unsafe path in the zip: " + name)
        z.extractall(new_app)
    if not os.path.isfile(os.path.join(new_app, "gui.py")):
        raise RuntimeError("The release does not contain gui.py.")

    status("Installing version %s..." % rel["version"])
    new_files = release_files(new_app)
    old_files = read_manifest()
    backup = make_backup()
    changed = []
    try:
        for relpath in new_files:
            changed.append(relpath)
            replace_file(os.path.join(new_app, relpath), os.path.join(APP, relpath))
        if requirements_changed(APP):
            install_requirements(APP, status)
    except Exception:
        restore(backup, changed)                          # the previous version keeps working
        raise

    for relpath in old_files:                             # files the old release had and the new one dropped
        if relpath not in new_files:
            try:
                os.remove(os.path.join(APP, relpath))
            except OSError:
                pass
    write_json(MANIFEST_FILE, {"version": rel["version"], "files": new_files})

    new_launcher = os.path.join(APP, "launcher.py")       # self-update: takes effect next start
    if os.path.isfile(new_launcher):
        try:
            shutil.copy2(new_launcher, os.path.join(ROOT, "launcher.py"))
        except OSError as e:
            log("Could not replace launcher.py: %s" % e)

    write_json(VERSION_FILE, {"version": rel["version"]})
    shutil.rmtree(WORK, ignore_errors=True)
    log("Updated to %s" % rel["version"])


def check_and_update(status):
    """Return a short message for the user if something went wrong, else ''."""
    current = installed_version()
    status("Checking for updates...")
    rel = latest_release()
    if rel is None:
        log("Update check skipped (offline or folder unreachable). Installed: %s" % current)
        return ""
    if parse_version(rel["version"]) <= parse_version(current) and os.path.isfile(os.path.join(APP, "gui.py")):
        log("Up to date (%s)." % current)
        return ""
    log("Update available: %s -> %s" % (current, rel["version"]))
    if find_gui_window():
        log("Update postponed: the ANBU Terminal window is open.")
        return ("Version %s is ready, but ANBU Terminal is already open.\n"
                "Close its window, then start ANBU Terminal again to update." % rel["version"])
    try:
        apply_update(rel, status)
        return ""
    except FilesInUse as e:
        log("Update postponed, file in use: %s" % e.path)
        return ("Version %s could not be installed because another program is using this file:\n%s\n\n"
                "Close MuMu Player, then start ANBU Terminal again. If it keeps happening, restart the PC.\n"
                "Starting version %s for now." % (rel["version"], e.path, current))
    except Exception as e:
        log("Update failed: %s\n%s" % (e, traceback.format_exc()))
        return "The update to %s failed, starting version %s.\n\n%s" % (rel["version"], current, e)


# ---------------------------------------------------------------- starting the GUI
def start_gui():
    hwnd = find_gui_window()
    if hwnd:                                                # already open: bring it to the front
        focus_window(hwnd)
        return
    gui = os.path.join(APP, "gui.py")
    if not os.path.isfile(gui):
        raise FileNotFoundError("gui.py is missing in %s. Run the installer again." % APP)
    pyw = sys.executable
    cand = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if os.path.isfile(cand):
        pyw = cand
    subprocess.Popen([pyw, gui], cwd=APP, creationflags=NO_WINDOW)


def run_with_window():
    """Run the update in a thread while a small splash window shows the progress."""
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.title(APP_NAME)
    root.overrideredirect(True)
    root.configure(bg="black")
    w, h = 360, 110
    root.geometry("%dx%d+%d+%d" % (w, h, (root.winfo_screenwidth() - w) // 2, (root.winfo_screenheight() - h) // 2))
    try:
        root.iconbitmap(os.path.join(APP, "anbu-mask.ico"))
    except tk.TclError:
        pass
    tk.Label(root, text="_ANBU-TERMINAL:", fg="#3fd1c6", bg="black", font=("Consolas", 16, "bold")).pack(pady=(18, 6))
    var = tk.StringVar(value="Starting...")
    tk.Label(root, textvariable=var, fg="white", bg="black", font=("Consolas", 10)).pack()

    result = {"msg": "", "done": False, "status": "Starting..."}

    def worker():
        try:
            result["msg"] = check_and_update(lambda s: result.__setitem__("status", s))   # Tk is updated from poll()
        except Exception as e:                              # never block the start because of the updater
            log("Updater crashed: %s\n%s" % (e, traceback.format_exc()))
        result["done"] = True

    def poll():
        if var.get() != result["status"]:
            var.set(result["status"])
        if not result["done"]:
            root.after(100, poll)
            return
        if result["msg"]:
            root.withdraw()
            messagebox.showwarning(APP_NAME, result["msg"])
        try:
            start_gui()
        except Exception as e:
            log("Could not start the GUI: %s" % e)
            root.withdraw()
            messagebox.showerror(APP_NAME, str(e))
        root.destroy()

    threading.Thread(target=worker, daemon=True).start()
    root.after(100, poll)
    root.mainloop()


def main():
    trim_log()
    if "--check-only" in sys.argv:                          # for testing from a console
        print(check_and_update(print) or "OK")
        return
    try:
        run_with_window()
    except ImportError:                                     # no tkinter: update silently, then start
        check_and_update(lambda s: None)
        start_gui()


if __name__ == "__main__":
    main()
