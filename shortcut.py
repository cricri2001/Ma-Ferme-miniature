"""Crée l'icône de lancement sur le bureau (Linux et Windows)."""
import os
import struct
import subprocess
import sys
from pathlib import Path

import pwa

NAME = "Ma ferme miniature"


def _command():
    """Programme et argument à lancer. L'interpréteur du .venv est conservé tel quel."""
    if getattr(sys, "frozen", False):
        return sys.executable, ""
    program = Path(sys.executable)
    if os.name == "nt" and program.with_name("pythonw.exe").exists():
        program = program.with_name("pythonw.exe")
    return str(program), str(Path(__file__).resolve().parent / "main.py")


def _quote(value):
    """Argument d'une ligne Exec d'un fichier .desktop."""
    for char in ('\\', '"', '`', '$'):
        value = value.replace(char, "\\" + char)
    return '"' + value.replace("\\", "\\\\").replace("%", "%%") + '"'


def _linux_entry():
    """Inscrit le logiciel et son icône au menu des applications ; renvoie la fiche."""
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    icon = data / "icons" / "minifarm.png"
    icon.parent.mkdir(parents=True, exist_ok=True)
    icon.write_bytes(pwa.icon(256))
    command = " ".join(_quote(part) for part in _command() if part)
    entry = ("[Desktop Entry]\nType=Application\n"
             f"Name={NAME}\nExec={command}\nIcon={icon}\nTerminal=false\nCategories=Utility;\n")
    menu = data / "applications" / "minifarm.desktop"
    menu.parent.mkdir(parents=True, exist_ok=True)
    menu.write_text(entry, encoding="utf-8")
    return entry


def register():
    """À chaque démarrage : l'icône du logiciel apparaît sans rien avoir à faire."""
    if os.name == "nt":
        # Sans cet identifiant, la barre des tâches montre l'icône de Python.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MiniFarmManager")
    elif sys.platform.startswith("linux"):
        _linux_entry()


def _linux():
    entry = _linux_entry()
    try:
        found = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        found = ""
    desktop = Path(found) if found else Path.home() / "Desktop"
    if desktop == Path.home() or not desktop.is_dir():
        return "Raccourci ajouté au menu des applications."
    target = desktop / "minifarm.desktop"
    target.write_text(entry, encoding="utf-8")
    target.chmod(0o755)
    try:
        subprocess.run(["gio", "set", str(target), "metadata::trusted", "true"], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass
    return ("Icône créée sur le bureau et dans le menu des applications. Si le bureau le demande : "
            "clic droit sur l'icône, « Autoriser le lancement ».")


def _windows():
    folder = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "MiniFarmManager"
    folder.mkdir(parents=True, exist_ok=True)
    png = pwa.icon(256)
    icon = folder / "minifarm.ico"
    icon.write_bytes(struct.pack("<HHHBBBBHHII", 0, 1, 1, 0, 0, 0, 0, 1, 32, len(png), 22) + png)
    program, argument = _command()
    # Les valeurs passent par l'environnement pour éviter tout problème de guillemets.
    env = dict(os.environ, MF_NAME=NAME, MF_PROGRAM=program, MF_ICON=str(icon),
               MF_ARGUMENT=f'"{argument}"' if argument else "",
               MF_FOLDER=str(Path(argument or program).parent))
    script = ("$p = Join-Path ([Environment]::GetFolderPath('Desktop')) ($env:MF_NAME + '.lnk');"
              "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($p);"
              "$s.TargetPath = $env:MF_PROGRAM; $s.Arguments = $env:MF_ARGUMENT;"
              "$s.WorkingDirectory = $env:MF_FOLDER; $s.IconLocation = $env:MF_ICON; $s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], env=env, check=True,
                   capture_output=True, timeout=60)
    return "Icône créée sur le bureau."


def create_shortcut():
    return _windows() if os.name == "nt" else _linux()
