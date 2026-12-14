"""Link the checkout to agy and restore the previous setting on uninstall."""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent


def save(path, data):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(f.name, path)


def load(path):
    data = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    if not isinstance(data, dict):
        raise ValueError(f"Se esperaba un objeto JSON en {path}")
    return data


def windows_command(executable, script):
    if any(c in executable + script for c in '%!"'):
        raise ValueError("Ruta incompatible con cmd.exe")
    # The caller wraps the command for cmd /c. Quote only the individual paths.
    return f'"{executable}" -X utf8 "{script}"'


def configure(home, uninstall=False):
    settings = home / "settings.json"
    state = home / "agy-statusline.restore.json"
    data = load(settings)
    saved = load(state)
    script = ROOT / "statusline.py"
    if os.name == "nt":
        command = windows_command(sys.executable, str(script))
    else:
        command = shlex.join([sys.executable, "-X", "utf8", str(script)])
    entry = {"type": "command", "command": command}
    if state.exists() and (saved.get("installed") != data.get("statusLine")
                           or saved.get("root") != str(ROOT)):
        raise ValueError("La configuración o la ruta cambió. Revisa " + str(state))
    if uninstall:
        if not state.exists():
            print("Sin instalación registrada.")
            return
        data.pop("statusLine", None)
        if "previous" in saved:
            data["statusLine"] = saved["previous"]
    else:
        if saved and entry == data.get("statusLine"):
            print("Ya está instalada.")
            return
        if not saved:
            saved = {"root": str(ROOT)}
            if "statusLine" in data:
                saved["previous"] = data["statusLine"]
        saved["installed"] = entry
        data["statusLine"] = entry
    home.mkdir(parents=True, exist_ok=True)
    if settings.exists():
        backup = home / f"settings.json.{time.time_ns()}.bak"
        with backup.open("xb") as f:
            os.chmod(backup, 0o600)
            f.write(settings.read_bytes())
        print("Respaldo", backup)
    if not uninstall:
        save(state, saved)
    save(settings, data)
    if uninstall:
        state.unlink()
    print("Configuración actualizada en", settings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()
    if sys.version_info < (3, 9):
        sys.exit("Se requiere Python 3.9+")
    if not args.uninstall:
        for program in ("agy", "git"):
            if not shutil.which(program):
                print(f"Aviso: {program} no está en PATH")
    try:
        configure(Path.home() / ".gemini" / "antigravity-cli", args.uninstall)
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
