"""Packs everything a new chat needs into ONE file: /mnt/user-data/outputs/anbu-dev.zip (bot.py, gui.py, start_gui.bat, anbu_bg.jpg, dev/).
    python3 dev/pack.py"""
import os, zipfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "anbu-dev.zip")
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for name in ("bot.py", "gui.py", "start_gui.bat", "anbu_bg.jpg"):
        if os.path.exists(os.path.join(ROOT, name)): z.write(os.path.join(ROOT, name), name)
    for base, dirs, files in os.walk(os.path.join(ROOT, "dev")):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "_tmp")]
        for f in files: z.write(os.path.join(base, f), os.path.relpath(os.path.join(base, f), ROOT))
print(f"{OUT}: {os.path.getsize(OUT) / 1048576:.1f} MB")
