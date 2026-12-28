import asyncio
import logging
import os
import threading
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

import monitor

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "monitor.log"
ENV_FILE = BASE_DIR / ".env"

# Garante que arquivos relativos (session, .env, log) fiquem na pasta do projeto
os.chdir(BASE_DIR)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8")],
)
logger = logging.getLogger("monitor-tray")


def create_icon(color: str) -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((6, 6, size - 6, size - 6), fill=color, outline="#ffffff", width=3)
    return img


class TrayApp:
    def __init__(self) -> None:
        self.loop: asyncio.AbstractEventLoop | None = None
        self.stop_event: asyncio.Event | None = None
        self.status = "Iniciando..."
        self.icon = pystray.Icon(
            "telegram-promo-monitor",
            create_icon("#f59e0b"),
            "Monitor de Promoções (Iniciando)",
            menu=pystray.Menu(
                pystray.MenuItem(lambda _: f"Status: {self.status}", None, enabled=False),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Testar ntfy", self.on_test_ntfy),
                pystray.MenuItem("Abrir log", self.on_open_log),
                pystray.MenuItem("Editar .env", self.on_open_env),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Sair", self.on_quit),
            ),
        )

    def _set_status(self, status: str, color: str) -> None:
        self.status = status
        self.icon.title = f"Monitor de Promoções ({status})"
        self.icon.icon = create_icon(color)

    def _run_async_monitor(self) -> None:
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.stop_event = asyncio.Event()
        self._set_status("Rodando", "#22c55e")
        try:
            self.loop.run_until_complete(monitor.run_monitor(self.stop_event))
        except Exception as exc:
            logger.exception("Erro fatal no monitor: %s", exc)
            self._set_status("Erro (ver log)", "#ef4444")
        finally:
            self.loop.close()

    def on_test_ntfy(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        def _send() -> None:
            try:
                config = monitor.load_config()
                monitor.send_ntfy_sync(
                    config["ntfy_topic"],
                    "TESTE - MONITOR DE PROMOS",
                    "Notificação ntfy.sh funcionando pelo system tray!",
                    None,
                )
                logger.info("Teste ntfy enviado pelo tray.")
            except Exception as exc:
                logger.error("Falha no teste ntfy: %s", exc)

        threading.Thread(target=_send, daemon=True).start()

    def on_open_log(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        LOG_FILE.touch(exist_ok=True)
        os.startfile(LOG_FILE)

    def on_open_env(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        if ENV_FILE.exists():
            os.startfile(ENV_FILE)

    def on_quit(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self._set_status("Encerrando...", "#6b7280")
        if self.loop and self.stop_event and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.stop_event.set)
        icon.stop()

    def run(self) -> None:
        thread = threading.Thread(target=self._run_async_monitor, daemon=True)
        thread.start()
        self.icon.run()


if __name__ == "__main__":
    TrayApp().run()
