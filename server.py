import asyncio
import collections
import json
import logging
import mimetypes
import os
import sys
import tempfile
import threading
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, urlparse

import requests
from dotenv import dotenv_values, set_key
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError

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
RULES_FILE = paths.DATA_DIR / "rules.json"


class MemoryLogHandler(logging.Handler):
    def __init__(self, maxlen: int = 300) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._seq = 0
        self._entries: collections.deque[dict] = collections.deque(maxlen=maxlen)

    def emit(self, record: logging.LogRecord) -> None:
        level = "WARN" if record.levelname == "WARNING" else record.levelname
        if level not in ("INFO", "WARN", "ERROR"):
            level = "INFO"
        with self._lock:
            self._seq += 1
            self._entries.append(
                {
                    "id": self._seq,
                    "time": datetime.fromtimestamp(record.created).strftime("%H:%M:%S"),
                    "level": level,
                    "message": record.getMessage(),
                }
            )

    def get_entries(self) -> list[dict]:
        with self._lock:
            return list(reversed(self._entries))

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


memory_log_handler = MemoryLogHandler()
logging.getLogger("monitor-promos").addHandler(memory_log_handler)
logging.getLogger().addHandler(memory_log_handler)
server_logger = logging.getLogger("monitor-promos")


def _load_rules() -> list[dict]:
    if not RULES_FILE.exists():
        return []
    try:
        data = json.loads(RULES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_rules(rules: list[dict]) -> list[str]:
    RULES_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = RULES_FILE.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    os.replace(tmp, RULES_FILE)
    keywords: list[str] = []
    seen: set[str] = set()
    for rule in rules:
        if not rule.get("enabled"):
            continue
        for kw in rule.get("keywords", []) or []:
            clean = str(kw).strip()
            if clean and clean.lower() not in seen:
                seen.add(clean.lower())
                keywords.append(clean)
    paths.ENV_FILE.touch(exist_ok=True)
    set_key(str(paths.ENV_FILE), "KEYWORDS", ", ".join(keywords))
    return keywords


class TelegramAuthManager:
    """Dedicated asyncio thread keeping Telethon client state across send-code/sign-in."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._client: Optional[TelegramClient] = None
        self._phone: Optional[str] = None

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        with self._lock:
            if self._loop is None or self._loop.is_closed():
                ready = threading.Event()

                def runner() -> None:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    self._loop = loop
                    ready.set()
                    loop.run_forever()

                self._thread = threading.Thread(target=runner, daemon=True)
                self._thread.start()
                ready.wait(timeout=5)
            assert self._loop is not None
            return self._loop

    def _run_coro(self, coro, timeout: float = 25.0):
        loop = self._ensure_loop()
        return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=timeout)

    def _get_creds(self) -> tuple[int, str]:
        cfg = dotenv_values(paths.ENV_FILE) if paths.ENV_FILE.exists() else {}
        api_id = str(cfg.get("TELEGRAM_API_ID") or "").strip()
        api_hash = str(cfg.get("TELEGRAM_API_HASH") or "").strip()
        if not api_id or not api_hash:
            raise ValueError(
                "Salve TELEGRAM_API_ID e TELEGRAM_API_HASH antes de autenticar."
            )
        return int(api_id), api_hash

    async def _disconnect_locked(self) -> None:
        if self._client is not None:
            try:
                if self._client.is_connected():
                    await self._client.disconnect()
            except Exception:
                pass
            self._client = None

    def get_status(self) -> dict:
        if not paths.SESSION_FILE.exists():
            return {"authorized": False, "user": None}
        try:
            api_id, api_hash = self._get_creds()
        except ValueError:
            return {"authorized": False, "user": None}

        async def _check() -> dict:
            client = TelegramClient(str(paths.SESSION_PATH), api_id, api_hash)
            try:
                await client.connect()
                if not await client.is_user_authorized():
                    return {"authorized": False, "user": None}
                me = await client.get_me()
                name = (
                    f"@{me.username}"
                    if getattr(me, "username", None)
                    else getattr(me, "first_name", None) or "Conectado"
                )
                return {"authorized": True, "user": name}
            finally:
                if client.is_connected():
                    await client.disconnect()

        try:
            return self._run_coro(_check(), timeout=15)
        except Exception:
            return {"authorized": False, "user": None}

    def send_code(self, phone: str) -> dict:
        api_id, api_hash = self._get_creds()
        phone = phone.strip()
        if not phone:
            raise ValueError("Informe o número de telefone com DDI (ex.: +5511999999999).")

        async def _send() -> dict:
            await self._disconnect_locked()
            client = TelegramClient(str(paths.SESSION_PATH), api_id, api_hash)
            await client.connect()
            await client.send_code_request(phone)
            self._client = client
            self._phone = phone
            return {"ok": True}

        return self._run_coro(_send())

    def sign_in(self, phone: str, code: str, password: Optional[str] = None) -> dict:
        phone = (phone or self._phone or "").strip()
        code = code.strip()

        async def _login() -> dict:
            if self._client is None:
                api_id, api_hash = self._get_creds()
                client = TelegramClient(str(paths.SESSION_PATH), api_id, api_hash)
                await client.connect()
                self._client = client
            try:
                if password:
                    await self._client.sign_in(password=password)
                else:
                    await self._client.sign_in(phone=phone, code=code)
            except SessionPasswordNeededError:
                return {"ok": False, "needs_password": True}

            me = await self._client.get_me()
            name = (
                f"@{me.username}"
                if getattr(me, "username", None)
                else getattr(me, "first_name", None) or "Conectado"
            )
            await self._disconnect_locked()
            return {"ok": True, "user": name}

        return self._run_coro(_login())

    def logout(self) -> dict:
        async def _logout() -> dict:
            await self._disconnect_locked()
            if paths.SESSION_FILE.exists():
                try:
                    api_id, api_hash = self._get_creds()
                    client = TelegramClient(str(paths.SESSION_PATH), api_id, api_hash)
                    await client.connect()
                    try:
                        if await client.is_user_authorized():
                            await client.log_out()
                    finally:
                        if client.is_connected():
                            await client.disconnect()
                except Exception:
                    pass
            paths.SESSION_FILE.unlink(missing_ok=True)
            (paths.DATA_DIR / "monitor_session.session-journal").unlink(missing_ok=True)
            return {"ok": True}

        return self._run_coro(_logout(), timeout=15)

    def test_connection(self) -> dict:
        api_id, api_hash = self._get_creds()
        cfg = dotenv_values(paths.ENV_FILE) if paths.ENV_FILE.exists() else {}
        folder = str(cfg.get("TELEGRAM_FOLDER") or "").strip()

        async def _test() -> dict:
            client = TelegramClient(str(paths.SESSION_PATH), api_id, api_hash)
            try:
                await client.connect()
                if not await client.is_user_authorized():
                    raise RuntimeError("Telegram não autenticado.")
                me = await client.get_me()
                dialogs = await client.get_dialogs()
                name = (
                    f"@{me.username}"
                    if getattr(me, "username", None)
                    else getattr(me, "first_name", None) or "Conectado"
                )
                folder_chats: Optional[int] = None
                if folder:
                    ids = await monitor.get_folder_chat_ids(client, folder)
                    folder_chats = len(ids)
                return {
                    "ok": True,
                    "user": name,
                    "dialogs_count": len(dialogs),
                    "folder": folder or None,
                    "folder_chats": folder_chats,
                }
            finally:
                if client.is_connected():
                    await client.disconnect()

        return self._run_coro(_test(), timeout=20)


telegram_auth = TelegramAuthManager()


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
            server_logger.error("Erro no monitor: %s", exc)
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

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8"))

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

        if path == "/api/promos/history":
            qs = parse_qs(parsed.query)
            raw_id = qs.get("promo_id", [""])[0].strip()
            if not raw_id.isdigit():
                self._send_json([], 200)
                return
            promo_id = int(raw_id)
            with database.get_connection() as conn:
                base = conn.execute(
                    "SELECT id, product_id FROM promos WHERE id = ?", (promo_id,)
                ).fetchone()
                if not base:
                    self._send_json([], 200)
                    return
                if base["product_id"] is not None:
                    rows = conn.execute(
                        """
                        SELECT price, chat_title, url, similarity_score, created_at
                        FROM promos
                        WHERE product_id = ? AND price IS NOT NULL
                        ORDER BY id ASC
                        """,
                        (base["product_id"],),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT price, chat_title, url, similarity_score, created_at
                        FROM promos
                        WHERE id = ? AND price IS NOT NULL
                        """,
                        (promo_id,),
                    ).fetchall()
            history = [
                {
                    "date": str(r["created_at"])[:10] if r["created_at"] else "",
                    "price": float(r["price"]),
                    "channel": str(r["chat_title"] or ""),
                    "similarity": round(float(r["similarity_score"]))
                    if r["similarity_score"] is not None
                    else 100,
                    "url": str(r["url"] or ""),
                }
                for r in rows
            ]
            self._send_json(history)
            return

        if path == "/api/rules":
            self._send_json(_load_rules())
            return

        if path == "/api/logs":
            self._send_json(memory_log_handler.get_entries())
            return

        if path == "/api/telegram/status":
            self._send_json(telegram_auth.get_status())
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

        if path == "/api/rules":
            try:
                data = self._read_json()
                if not isinstance(data, list):
                    self._send_json({"error": "Formato inválido (esperado lista)"}, 400)
                    return
                keywords = _save_rules(data)
                self._send_json({"ok": True, "keywords": keywords})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/telegram/send-code":
            try:
                data = self._read_json()
                if monitor_controller.running:
                    monitor_controller.stop()
                result = telegram_auth.send_code(str(data.get("phone", "")))
                self._send_json(result)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/telegram/sign-in":
            try:
                data = self._read_json()
                result = telegram_auth.sign_in(
                    phone=str(data.get("phone", "")),
                    code=str(data.get("code", "")),
                    password=str(data.get("password") or "") or None,
                )
                self._send_json(result)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/telegram/logout":
            try:
                if monitor_controller.running:
                    monitor_controller.stop()
                self._send_json(telegram_auth.logout())
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/telegram/test":
            try:
                self._send_json(telegram_auth.test_connection())
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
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
            try:
                data = self._read_json()
            except json.JSONDecodeError:
                self._send_json({"error": "JSON inválido"}, 400)
                return

            paths.ENV_FILE.touch(exist_ok=True)
            for key, value in data.items():
                if isinstance(key, str) and value is not None:
                    set_key(str(paths.ENV_FILE), key, str(value))

            self._send_json({"ok": True})
            return

        if path == "/api/ntfy/test":
            try:
                data = self._read_json()
            except json.JSONDecodeError:
                self._send_json({"error": "JSON inválido"}, 400)
                return

            env_cfg = dotenv_values(paths.ENV_FILE) if paths.ENV_FILE.exists() else {}
            topic = str(data.get("topic") or env_cfg.get("NTFY_TOPIC") or "").strip()
            ntfy_server = str(
                data.get("server") or env_cfg.get("NTFY_SERVER") or "https://ntfy.sh"
            ).strip()

            if not topic:
                self._send_json({"error": "Tópico ntfy não informado"}, 400)
                return

            try:
                resp = requests.post(
                    f"{ntfy_server.rstrip('/')}/{topic}",
                    data="Notificação de teste do Telo funcionando!".encode("utf-8"),
                    headers={"Title": "Telo - Teste ntfy", "Priority": "default"},
                    timeout=10,
                )
                resp.raise_for_status()
                self._send_json({"ok": True})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 502)
            return

        if path == "/api/logs/clear":
            memory_log_handler.clear()
            self._send_json({"ok": True})
            return

        if path == "/api/data-dir/open":
            try:
                paths.DATA_DIR.mkdir(parents=True, exist_ok=True)
                if sys.platform == "win32":
                    os.startfile(str(paths.DATA_DIR))  # type: ignore[attr-defined]
                else:
                    import subprocess

                    cmd = "open" if sys.platform == "darwin" else "xdg-open"
                    subprocess.Popen([cmd, str(paths.DATA_DIR)])
                self._send_json({"ok": True, "data_dir": str(paths.DATA_DIR)})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)
            return

        self._send_json({"error": "Not found"}, 404)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/promos/"):
            raw_id = path.removeprefix("/api/promos/").strip()
            if not raw_id.isdigit():
                self._send_json({"error": "ID inválido"}, 400)
                return
            deleted = database.delete_promo(int(raw_id))
            if not deleted:
                self._send_json({"error": "Promoção não encontrada"}, 404)
                return
            self._send_json({"ok": True})
            return
        self._send_json({"error": "Not found"}, 404)


def create_server(host: str = HOST, port: int = PORT) -> ThreadingHTTPServer:
    database.init_db()
    backup.maybe_auto_backup_on_version_change()
    mimetypes.add_type("application/javascript", ".js")
    return ThreadingHTTPServer((host, port), TeloHandler)


def main() -> None:
    server = create_server(HOST, PORT)
    print(f"Telo Web UI rodando em http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
