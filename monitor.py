import argparse
import asyncio
import hashlib
import json
import logging
import os
import re
import time
import unicodedata
from typing import Optional

import requests
from dotenv import load_dotenv
from telethon import TelegramClient, events, utils
from telethon.tl.functions.messages import GetDialogFiltersRequest

import database
import paths

# Configuração de logs limpos no terminal
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("monitor-promos")

DEDUP_TTL_SECONDS = 600  # 10 minutos
URL_REGEX = re.compile(r"https?://[^\s<>\"'\]]+", re.IGNORECASE)


def normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower()


def load_rules() -> list[dict]:
    rules_file = paths.DATA_DIR / "rules.json"
    if not rules_file.exists():
        return []
    try:
        data = json.loads(rules_file.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def evaluate_rules(
    text: str,
    price: Optional[float],
    rules: list[dict],
    fallback_pattern: Optional[re.Pattern] = None,
) -> list[str]:
    norm_text = normalize_text(text)
    enabled_rules = [r for r in rules if r.get("enabled")]
    if enabled_rules:
        matched: list[str] = []
        seen: set[str] = set()
        for rule in enabled_rules:
            keywords = [str(k).strip() for k in (rule.get("keywords") or []) if str(k).strip()]
            if not keywords:
                continue
            exclude = [
                str(k).strip() for k in (rule.get("excludeKeywords") or []) if str(k).strip()
            ]
            mode = str(rule.get("matchMode") or "any").lower()
            min_price = rule.get("minPrice")
            max_price = rule.get("maxPrice")

            kw_hits = [
                k
                for k in keywords
                if re.search(rf"\b{re.escape(normalize_text(k))}\b", norm_text)
            ]
            if mode == "all":
                if len(kw_hits) != len(keywords):
                    continue
            elif not kw_hits:
                continue

            if any(
                re.search(rf"\b{re.escape(normalize_text(ex))}\b", norm_text)
                for ex in exclude
            ):
                continue

            if min_price is not None and (price is None or price < float(min_price)):
                continue
            if max_price is not None and (price is None or price > float(max_price)):
                continue

            for k in kw_hits:
                kl = k.lower()
                if kl not in seen:
                    seen.add(kl)
                    matched.append(kl)
        return matched

    if fallback_pattern is not None:
        return list(dict.fromkeys(m.lower() for m in fallback_pattern.findall(norm_text)))

    return []


def load_config() -> dict:
    load_dotenv(dotenv_path=paths.ENV_FILE, override=True)

    api_id = os.getenv("TELEGRAM_API_ID", "").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()
    ntfy_topic = os.getenv("NTFY_TOPIC", "").strip()
    ntfy_server = os.getenv("NTFY_SERVER", "https://ntfy.sh").strip() or "https://ntfy.sh"
    keywords_raw = os.getenv("KEYWORDS", "").strip()
    telegram_folder = os.getenv("TELEGRAM_FOLDER", "").strip()
    allowed_chats_raw = os.getenv("ALLOWED_CHATS", "").strip()

    if not api_id or not api_hash or not ntfy_topic:
        raise ValueError(
            "TELEGRAM_API_ID, TELEGRAM_API_HASH e NTFY_TOPIC são obrigatórios no .env"
        )

    keywords = [k.strip() for k in keywords_raw.split(",") if k.strip()]
    has_rule_keywords = any(
        r.get("enabled") and any(str(k).strip() for k in (r.get("keywords") or []))
        for r in load_rules()
    )
    if not keywords and not has_rule_keywords:
        raise ValueError("Configure ao menos uma regra ativa ou KEYWORDS no .env")

    allowed_chats = [
        c.strip().lower() for c in allowed_chats_raw.split(",") if c.strip()
    ]

    return {
        "api_id": int(api_id),
        "api_hash": api_hash,
        "ntfy_topic": ntfy_topic,
        "ntfy_server": ntfy_server,
        "keywords": keywords,
        "telegram_folder": telegram_folder,
        "allowed_chats": allowed_chats,
    }


def build_keyword_pattern(keywords: list[str]) -> re.Pattern:
    escaped = [re.escape(normalize_text(k)) for k in keywords]
    pattern = r"\b(?:" + "|".join(escaped) + r")\b"
    return re.compile(pattern, re.IGNORECASE)


def extract_first_url(text: str) -> Optional[str]:
    match = URL_REGEX.search(text)
    return match.group(0).rstrip(".,);!") if match else None


def is_duplicate(cache: dict[str, float], key: str) -> bool:
    now = time.monotonic()
    # Limpa entradas expiradas
    expired = [k for k, ts in cache.items() if now - ts >= DEDUP_TTL_SECONDS]
    for k in expired:
        del cache[k]

    if key in cache:
        return True

    cache[key] = now
    return False


def send_ntfy_sync(
    topic: str,
    title: str,
    message: str,
    click_url: Optional[str],
    server: str = "https://ntfy.sh",
) -> None:
    headers = {
        "Title": title.encode("utf-8"),
        "Priority": "urgent",
        "Tags": "rotating_light,computer",
    }
    if click_url:
        headers["Click"] = click_url

    response = requests.post(
        f"{server.rstrip('/')}/{topic}",
        data=message.encode("utf-8"),
        headers=headers,
        timeout=10,
    )
    response.raise_for_status()


async def get_folder_chat_ids(client: TelegramClient, folder_name: str) -> set[int]:
    result = await client(GetDialogFiltersRequest())
    filters = getattr(result, "filters", result)

    for f in filters:
        raw_title = getattr(f, "title", None)
        if raw_title is None:
            continue
        title = raw_title.text if hasattr(raw_title, "text") else str(raw_title)
        if title.strip().lower() == folder_name.lower():
            peers = list(getattr(f, "include_peers", [])) + list(
                getattr(f, "pinned_peers", [])
            )
            return {utils.get_peer_id(p) for p in peers}

    raise ValueError(f"Pasta '{folder_name}' não encontrada no Telegram.")


async def run_monitor(
    stop_event: Optional[asyncio.Event] = None,
    on_promo=None,
    on_status=None,
) -> None:
    database.init_db()
    config = load_config()
    rules = load_rules()
    fallback_pattern = build_keyword_pattern(config["keywords"]) if config["keywords"] else None
    dedup_cache: dict[str, float] = {}

    while not (stop_event and stop_event.is_set()):
        client = TelegramClient(str(paths.SESSION_PATH), config["api_id"], config["api_hash"])
        try:
            if on_status:
                on_status("Conectando...")
            await client.connect()
            if not await client.is_user_authorized():
                raise RuntimeError("Telegram não autenticado. Faça login em Configurações.")
            dialogs = await client.get_dialogs()
            if on_status:
                on_status("Rodando")
            logger.info(
                "Monitor iniciado! Escutando %d chats/canais. Palavras-chave: %s",
                len(dialogs),
                ", ".join(config["keywords"]),
            )
            if config["telegram_folder"]:
                folder_chat_ids = await get_folder_chat_ids(
                    client, config["telegram_folder"]
                )
                logger.info(
                    "Filtro TELEGRAM_FOLDER='%s' ativo (%d chats na pasta).",
                    config["telegram_folder"],
                    len(folder_chat_ids),
                )
            else:
                folder_chat_ids = None

            if config["allowed_chats"]:
                logger.info(
                    "Filtro ALLOWED_CHATS ativo: %s", ", ".join(config["allowed_chats"])
                )

            @client.on(events.NewMessage())
            async def handler(event: events.NewMessage.Event) -> None:
                if folder_chat_ids is not None and event.chat_id not in folder_chat_ids:
                    return

                text = event.raw_text or ""
                if not text.strip():
                    return

                chat = await event.get_chat()
                chat_title = (
                    getattr(chat, "title", None)
                    or getattr(chat, "username", None)
                    or getattr(chat, "first_name", None)
                    or str(event.chat_id)
                )
                chat_username = (getattr(chat, "username", None) or "").lower()

                if config["allowed_chats"]:
                    chat_id_str = str(event.chat_id).lower()
                    if (
                        chat_id_str not in config["allowed_chats"]
                        and chat_title.lower() not in config["allowed_chats"]
                        and (
                            not chat_username
                            or chat_username not in config["allowed_chats"]
                        )
                    ):
                        return

                price = database.extract_price(text)
                matches = evaluate_rules(text, price, rules, fallback_pattern)
                if not matches:
                    return
                matched_keywords = ", ".join(matches)

                url = extract_first_url(text)
                dedup_key = (
                    f"url:{url.lower()}"
                    if url
                    else f"txt:{hashlib.sha256(' '.join(text.lower().split()).encode()).hexdigest()}"
                )

                if is_duplicate(dedup_cache, dedup_key):
                    logger.info("Ignorando duplicata recente de [%s]", chat_title)
                    return

                promo_id = database.insert_promo(
                    chat_title=chat_title,
                    text=text,
                    url=url,
                    matched_keywords=matched_keywords,
                )
                if on_promo:
                    on_promo(promo_id)

                notif_title = f"{chat_title} - PROMO"
                try:
                    await asyncio.to_thread(
                        send_ntfy_sync,
                        config["ntfy_topic"],
                        notif_title,
                        text[:1000],
                        url,
                        config["ntfy_server"],
                    )
                    logger.info(
                        "ALERTA ENVIADO | Chat: %s | URL: %s", chat_title, url or "N/A"
                    )
                except Exception as exc:
                    logger.error("Falha ao enviar notificação ntfy: %s", exc)

            if stop_event:
                disconnect_task = asyncio.create_task(client.run_until_disconnected())
                stop_task = asyncio.create_task(stop_event.wait())
                done, pending = await asyncio.wait(
                    {disconnect_task, stop_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
                if stop_event.is_set():
                    break
            else:
                await client.run_until_disconnected()

        except KeyboardInterrupt:
            logger.info("Encerrando monitor por solicitação do usuário.")
            break
        except Exception as exc:
            logger.warning("Conexão perdida (%s). Reconectando em 5 segundos...", exc)
            await asyncio.sleep(5)
        finally:
            if client.is_connected():
                await client.disconnect()


async def run_self_test() -> None:
    config = load_config()
    logger.info("Iniciando teste de conexão com o Telegram e envio no ntfy...")

    client = TelegramClient(str(paths.SESSION_PATH), config["api_id"], config["api_hash"])
    try:
        await client.start()
        me = await client.get_me()
        dialogs = await client.get_dialogs()
        username = f"@{me.username}" if getattr(me, "username", None) else me.first_name
        logger.info(
            "Telegram OK! Conectado como %s (%d chats/canais visíveis).",
            username,
            len(dialogs),
        )
    finally:
        if client.is_connected():
            await client.disconnect()

    await asyncio.to_thread(
        send_ntfy_sync,
        config["ntfy_topic"],
        "TESTE - TELO",
        "Conexão com Telegram e notificação ntfy funcionando!",
        None,
        config["ntfy_server"],
    )
    logger.info(
        "ntfy OK! Notificação de teste enviada para o tópico '%s'.",
        config["ntfy_topic"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Monitor de promoções no Telegram")
    parser.add_argument(
        "--test",
        action="store_true",
        help="Testa a conexão com o Telegram e envia uma notificação de teste no ntfy.sh",
    )
    args = parser.parse_args()

    try:
        if args.test:
            asyncio.run(run_self_test())
        else:
            asyncio.run(run_monitor())
    except KeyboardInterrupt:
        pass
