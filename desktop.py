import sys
import threading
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


def _load_tray_icon() -> Image.Image:
    base = (
        Path(sys._MEIPASS)  # type: ignore[attr-defined]
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent
    )
    ico_path = base / "assets" / "telo.ico"
    if ico_path.exists():
        try:
            return Image.open(ico_path).convert("RGBA")
        except Exception:
            pass
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((6, 6, 58, 58), fill="#5E6AD2", outline="#FFFFFF", width=3)
    return img


def main() -> None:
    httpd = server.create_server("127.0.0.1", 0)
    port = httpd.server_port

    http_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    http_thread.start()

    if _env_bool("AUTO_START", False) and paths.SESSION_FILE.exists():
        server.monitor_controller.start()

    window = webview.create_window(
        "Telo",
        f"http://127.0.0.1:{port}",
        width=1200,
        height=780,
        min_size=(900, 600),
    )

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
        webview.start(gui="edgechromium")
    finally:
        quitting = True
        try:
            tray.stop()
        except Exception:
            pass
        server.monitor_controller.stop()
        httpd.shutdown()
        httpd.server_close()


if __name__ == "__main__":
    main()
