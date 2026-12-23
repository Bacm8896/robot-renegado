"""Rutas base del juego, igual desde el código que desde un ejecutable de PyInstaller.

- Lectura (`assets/`): desde el código, la carpeta del proyecto; en el ejecutable (`sys.frozen`), la carpeta donde
  PyInstaller descomprime los datos (`sys._MEIPASS`).
- Perfiles (`saves/`): `RR_SAVE_DIR` manda sobre todo (las pruebas y el CI dependen de ella). Si no está: desde el código,
  `saves/` del proyecto, como siempre; en el ejecutable, una carpeta `saves/` junto al .exe si existe (modo portátil) o,
  si no, `%APPDATA%/RobotRenegado/saves` (en Linux y macOS, `~/.local/share/RobotRenegado/saves`). Así los perfiles no
  se pierden en la carpeta temporal de PyInstaller, que se borra al cerrar el juego."""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
APP_NAME = "RobotRenegado"


def frozen():
    """True si el juego corre como ejecutable de PyInstaller."""
    return bool(getattr(sys, "frozen", False))


def resource_root():
    """Carpeta de la que se leen los datos del juego (contiene `assets/`)."""
    if frozen() and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return PROJECT_ROOT


def assets_dir(*parts):
    return resource_root().joinpath("assets", *parts)


def save_dir():
    """Carpeta de los perfiles de guardado (ver el docstring del módulo)."""
    env = os.environ.get("RR_SAVE_DIR")
    if env:
        return env
    if not frozen():
        return str(PROJECT_ROOT / "saves")
    portable = Path(sys.executable).resolve().parent / "saves"
    if portable.is_dir():
        return str(portable)
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, APP_NAME, "saves")
