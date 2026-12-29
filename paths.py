import os
import sys
from pathlib import Path

APP_NAME = "Telo"
APP_VERSION = os.getenv("TELO_VERSION", "0.1.3")


def get_data_dir() -> Path:
    """Return persistent directory for Telo data (.env, db, session, logs).

    Priority:
    1. TELO_DATA_DIR env var (Docker / custom volume)
    2. %APPDATA%\\Telo when packaged (PyInstaller / frozen)
    3. Project root in local development
    """
    env_dir = os.getenv("TELO_DATA_DIR", "").strip()
    if env_dir:
        path = Path(env_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    if getattr(sys, "frozen", False):
        appdata = os.getenv("APPDATA")
        base = Path(appdata) if appdata else Path.home() / ".config"
        path = base / APP_NAME
        path.mkdir(parents=True, exist_ok=True)
        return path

    return Path(__file__).resolve().parent


DATA_DIR = get_data_dir()
ENV_FILE = DATA_DIR / ".env"
DB_PATH = DATA_DIR / "promos.db"
SESSION_PATH = DATA_DIR / "monitor_session"
SESSION_FILE = DATA_DIR / "monitor_session.session"
LOG_FILE = DATA_DIR / "monitor.log"
