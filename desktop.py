import ctypes
import sys
import threading
import time
from pathlib import Path

import pystray
import webview
from dotenv import dotenv_values
from PIL import Image, ImageDraw

import paths
import server


def _env_bool(key: str, default: bool) -> bool:
    if not paths.ENV_FILE.exists():
        return default
    raw = str(dotenv_values(paths.ENV_FILE).get(key, "")).strip().lower()
    if raw in ("true", "1", "yes", "on"):
        return True
    if raw in ("false", "0", "no", "off"):
        return False
    return default


def _get_ico_path() -> Path:
    base = (
        Path(sys._MEIPASS)  # type: ignore[attr-defined]
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent
    )
    return base / "assets" / "telo.ico"


def _load_tray_icon() -> Image.Image:
    ico_path = _get_ico_path()
    if ico_path.exists():
        try:
            return Image.open(ico_path).convert("RGBA")
        except Exception:
            pass
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((6, 6, 58, 58), fill="#5E6AD2", outline="#FFFFFF", width=3)
    return img


def _apply_win32_window_icon(title: str, ico_path: Path) -> None:
    if sys.platform != "win32" or not ico_path.exists():
        return
    user32 = ctypes.windll.user32
    wm_seticon = 0x0080
    icon_small = 0
    icon_big = 1
    image_icon = 1
    lr_loadfromfile = 0x0010

    hicon_big = user32.LoadImageW(None, str(ico_path), image_icon, 256, 256, lr_loadfromfile)
    hicon_small = user32.LoadImageW(None, str(ico_path), image_icon, 32, 32, lr_loadfromfile)
    if not hicon_big and not hicon_small:
        return

    for _ in range(20):
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            if hicon_big:
                user32.SendMessageW(hwnd, wm_seticon, icon_big, hicon_big)
            if hicon_small:
                user32.SendMessageW(hwnd, wm_seticon, icon_small, hicon_small)
            break
        time.sleep(0.15)


def _acquire_single_instance_lock() -> tuple[bool, int | None]:
    """Ensure only one Telo desktop instance runs on Windows."""
    if sys.platform != "win32":
        return True, None
    kernel32 = ctypes.windll.kernel32
    error_already_exists = 183
    mutex = kernel32.CreateMutexW(None, False, "Local\\TeloDesktopApp")
    if not mutex:
        return True, None
    if kernel32.GetLastError() == error_already_exists:
        kernel32.CloseHandle(mutex)
        return False, None
    return True, mutex


def _focus_existing_window(title: str) -> None:
    if sys.platform != "win32":
        return
    user32 = ctypes.windll.user32
    sw_show = 5
    sw_restore = 9
    hwnd = user32.FindWindowW(None, title)
    if not hwnd:
        return
    user32.ShowWindow(hwnd, sw_show)
    user32.ShowWindow(hwnd, sw_restore)
    user32.SetForegroundWindow(hwnd)


def main() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "telo.desktop.app"
            )
        except Exception:
            pass

    acquired, instance_mutex = _acquire_single_instance_lock()
    if not acquired:
        _focus_existing_window("Telo")
        return

    try:
        httpd = server.create_server("127.0.0.1", 18765)
    except OSError:
        httpd = server.create_server("127.0.0.1", 0)
    port = httpd.server_port

    http_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    http_thread.start()

    if _env_bool("AUTO_START", False) and paths.SESSION_FILE.exists():
        server.monitor_controller.start()

    ico_path = _get_ico_path()
    window = webview.create_window(
        "Telo",
        f"http://127.0.0.1:{port}",
        width=1200,
        height=780,
        min_size=(900, 600),
    )

    def on_shown() -> None:
        threading.Thread(
            target=_apply_win32_window_icon, args=("Telo", ico_path), daemon=True
        ).start()

    window.events.shown += on_shown

    quitting = False

    def show_window(_icon=None, _item=None) -> None:
        window.show()

    def quit_app(_icon=None, _item=None) -> None:
        nonlocal quitting
        quitting = True
        tray.stop()
        window.destroy()

    tray = pystray.Icon(
        "telo",
        _load_tray_icon(),
        "Telo",
        menu=pystray.Menu(
            pystray.MenuItem("Abrir Telo", show_window, default=True),
            pystray.MenuItem("Sair", quit_app),
        ),
    )

    def on_closing():
        if not quitting and _env_bool("MINIMIZE_TO_TRAY", True):
            window.hide()
            return False
        return True

    window.events.closing += on_closing

    tray_thread = threading.Thread(target=tray.run, daemon=True)
    tray_thread.start()

    try:
        webview_storage = paths.DATA_DIR / "webview"
        webview_storage.mkdir(parents=True, exist_ok=True)
        webview.start(
            gui="edgechromium",
            private_mode=False,
            storage_path=str(webview_storage),
        )
    finally:
        quitting = True
        try:
            tray.stop()
        except Exception:
            pass
        server.monitor_controller.stop()
        httpd.shutdown()
        httpd.server_close()
        if instance_mutex is not None and sys.platform == "win32":
            try:
                ctypes.windll.kernel32.CloseHandle(instance_mutex)
            except Exception:
                pass


if __name__ == "__main__":
    main()
