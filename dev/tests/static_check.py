"""Static checks of bot.py and gui.py (what prepare-release looks at first). Prints 'STATIC OK' or the problems (lines start with '-')."""
import ast, os, re, sys
WBT = os.environ.get("WBT", "/tmp/wbt")
problems = []
for f in ("bot.py", "gui.py"):
    src = open(os.path.join(WBT, f), encoding="utf-8").read()
    try: tree = ast.parse(src, feature_version=(3, 10))
    except SyntaxError as e: problems.append(f"- {f}: does not parse as Python 3.10: {e}"); continue
    imp = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names: imp[(a.asname or a.name).split(".")[0]] = n.lineno
        elif isinstance(n, ast.ImportFrom):
            for a in n.names: imp[a.asname or a.name] = n.lineno
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    problems += [f"- {f}:{imp[k]} unused import {k}" for k in imp if k not in used]
    problems += [f"- {f}:{n.lineno} bare except" for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler) and n.type is None]
    for ln, line in enumerate(src.splitlines(), 1):
        if re.search(r"[ăâîșțşţĂÂÎȘȚŞŢ]", line): problems.append(f"- {f}:{ln} Romanian character: {line.strip()[:60]}")
        if re.search(r"(?<!\\)MuMuPlayer|MuMu Player ?\d", line): problems.append(f"- {f}:{ln} 'MuMuPlayer' / a MuMu version number: {line.strip()[:60]}")
        if re.search(r"gettempdir|%TEMP%|\bimport tempfile", line): problems.append(f"- {f}:{ln} the system temp folder is forbidden (use _tmp next to bot.py)")
        if re.search(r"C:\\\\Users|G:\\\\|C:\\\\DEV", line): problems.append(f"- {f}:{ln} an absolute path from the developer's PC")
    for n in ast.walk(tree):                                           # adb.exe must start through _run_adb (cwd = its own folder)
        if isinstance(n, ast.Call) and getattr(getattr(n.func, "value", None), "id", "") == "subprocess" and getattr(n.func, "attr", "") in ("run", "Popen"):
            if n.args and isinstance(n.args[0], ast.List) and n.args[0].elts and getattr(n.args[0].elts[0], "id", "") == "ADB":
                if not any(k.arg == "cwd" or k.arg is None for k in n.keywords): problems.append(f"- {f}:{n.lineno} adb.exe started without cwd")
print("STATIC OK" if not problems else "\n".join(problems))
