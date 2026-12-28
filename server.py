import asyncio
import json
import mimetypes
import os
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, urlparse

from dotenv import dotenv_values, set_key

import backup
import database
import monitor
import paths
import updater

if getattr(sys, "frozen", False):
    UI_DIST = Path(sys._MEIPASS) / "ui" / "dist"  # type: ignore[attr-defined]
else:
    UI_DIST = Path(__file__).resolve().parent / "ui" / "dist"

PORT = int(os.getenv("TELO_PORT", "8000"))
HOST = os.getenv("TELO_HOST", "0.0.0.0")


class MonitorController:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._status: str = "Parado"

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def status(self) -> str:
        return self._status

    def _set_status(self, new_status: str) -> None:
        self._status = new_status

    def _run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        stop_event = asyncio.Event()
        with self._lock:
            self._loop = loop
            self._stop_event = stop_event
        try:
            loop.run_until_complete(
                monitor.run_monitor(
                    stop_event=stop_event,
                    on_status=self._set_status,
                )
            )
        except Exception as exc:
            self._status = f"Erro: {exc}"
        finally:
            with self._lock:
                self._loop = None
                self._stop_event = None
                self._thread = None
            loop.close()
            if not self._status.startswith("Erro:"):
                self._status = "Parado"

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._status = "Iniciando..."
            thread = threading.Thread(target=self._run, daemon=True)
            self._thread = thread
            thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        with self._lock:
            loop = self._loop
            stop_event = self._stop_event
            thread = self._thread
        if loop is not None and stop_event is not None and not loop.is_closed():
            loop.call_soon_threadsafe(stop_event.set)
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout)
        with self._lock:
            if not self.running and not self._status.startswith("Erro:"):
                self._status = "Parado"


monitor_controller = MonitorController()


class TeloHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI_DIST), **kwargs)

    def _send_json(self, payload: dict | list, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/status":
            self._send_json(
                {
                    "app": paths.APP_NAME,
                    "version": paths.APP_VERSION,
                    "data_dir": str(paths.DATA_DIR),
                    "db_exists": paths.DB_PATH.exists(),
                    "session_exists": paths.SESSION_FILE.exists(),
                    "monitor_running": monitor_controller.running,
                    "monitor_status": monitor_controller.status,
                }
            )
            return

        if path == "/api/promos":
            qs = parse_qs(parsed.query)
            limit = min(int(qs.get("limit", ["100"])[0]), 500)
            with database.get_connection() as conn:
                rows = conn.execute(
                    "SELECT * FROM promos ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            self._send_json([dict(r) for r in rows])
            return

        if path == "/api/config":
            cfg = dict(dotenv_values(paths.ENV_FILE)) if paths.ENV_FILE.exists() else {}
            self._send_json(cfg)
            return

        if path == "/api/backup":
            zip_path = backup.export_backup()
            data = zip_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header(
                "Content-Disposition", f'attachment; filename="{zip_path.name}"'
            )
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            try:
                zip_path.unlink(missing_ok=True)
            except OSError:
                pass
            return

        if path == "/api/update":
            qs = parse_qs(parsed.query)
            repo = qs.get("repo", [os.getenv("TELO_GITHUB_REPO", "juliowccs/telo")])[0].strip()
            if not repo:
                self._send_json({"error": "TELO_GITHUB_REPO não configurado"}, 400)
                return
            try:
                info = updater.check_for_update(repo)
                self._send_json(info.__dict__)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 502)
            return

        # SPA fallback: serve index.html for non-file routes
        requested = UI_DIST / path.lstrip("/")
        if not requested.exists() or requested.is_dir():
            index = UI_DIST / "index.html"
            if index.exists():
                content = index.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return

        # Ensure proper MIME types for Vite assets
        if path.endswith(".js"):
            self.extensions_map[".js"] = "application/javascript"
        elif path.endswith(".css"):
            self.extensions_map[".css"] = "text/css"
        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/monitor/start":
            try:
                monitor_controller.start()
                self._send_json({"ok": True, "status": monitor_controller.status})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/monitor/stop":
            monitor_controller.stop()
            self._send_json({"ok": True, "status": monitor_controller.status})
            return

        if path == "/api/backup/import":
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                self._send_json({"error": "Arquivo de backup vazio"}, 400)
                return
            payload = self.rfile.read(length)
            if monitor_controller.running:
                monitor_controller.stop()
            with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
                tmp.write(payload)
                tmp_path = Path(tmp.name)
            try:
                restored = backup.import_backup(tmp_path)
                self._send_json({"ok": True, "restored": restored})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            finally:
                tmp_path.unlink(missing_ok=True)
            return

        if path == "/api/config":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json({"error": "JSON inválido"}, 400)
                return

            paths.ENV_FILE.touch(exist_ok=True)
            for key, value in data.items():
                if isinstance(key, str) and value is not None:
                    set_key(str(paths.ENV_FILE), key, str(value))

            self._send_json({"ok": True})
            return

        self._send_json({"error": "Not found"}, 404)


def create_server(host: str = HOST, port: int = PORT) -> ThreadingHTTPServer:
    database.init_db()
    mimetypes.add_type("application/javascript", ".js")
    return ThreadingHTTPServer((host, port), TeloHandler)


def main() -> None:
    server = create_server(HOST, PORT)
    print(f"Telo Web UI rodando em http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
