import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).resolve().parent / "promos.db"

PRICE_REGEX = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})*(?:,\d{2})?|\d+(?:[.,]\d{2})?)", re.IGNORECASE)
COUPON_REGEX = re.compile(r"(?:cupom|coupon)\s*[:\-]?\s*\n?\s*([A-Z0-9_-]{3,30})", re.IGNORECASE)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS promos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_title TEXT NOT NULL,
                text TEXT NOT NULL,
                url TEXT,
                price REAL,
                coupon TEXT,
                matched_keywords TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def extract_price(text: str) -> Optional[float]:
    match = PRICE_REGEX.search(text)
    if not match:
        return None
    raw = match.group(1)
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    elif raw.count(".") == 1 and len(raw.split(".")[1]) == 3:
        raw = raw.replace(".", "")
    try:
        return float(raw)
    except ValueError:
        return None


def extract_coupon(text: str) -> Optional[str]:
    match = COUPON_REGEX.search(text)
    if not match:
        return None
    candidate = match.group(1).strip()
    if candidate.lower() in {"de", "do", "da", "no", "na", "pix", "off"}:
        return None
    return candidate


def insert_promo(
    chat_title: str,
    text: str,
    url: Optional[str],
    matched_keywords: str,
    price: Optional[float] = None,
    coupon: Optional[str] = None,
) -> int:
    init_db()
    if price is None:
        price = extract_price(text)
    if coupon is None:
        coupon = extract_coupon(text)
    created_at = datetime.now().isoformat(timespec="seconds")

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO promos (chat_title, text, url, price, coupon, matched_keywords, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (chat_title, text, url, price, coupon, matched_keywords, created_at),
        )
        conn.commit()
        return cur.lastrowid


def search_promos(
    query: str = "",
    chat_title: str = "",
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    limit: int = 200,
) -> list[dict]:
    init_db()
    sql = "SELECT * FROM promos WHERE 1=1"
    params: list = []

    if query.strip():
        like = f"%{query.strip()}%"
        sql += " AND (text LIKE ? OR matched_keywords LIKE ? OR coupon LIKE ?)"
        params.extend([like, like, like])

    if chat_title.strip() and chat_title != "Todos":
        sql += " AND chat_title = ?"
        params.append(chat_title.strip())

    if min_price is not None:
        sql += " AND price IS NOT NULL AND price >= ?"
        params.append(min_price)

    if max_price is not None:
        sql += " AND price IS NOT NULL AND price <= ?"
        params.append(max_price)

    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def delete_promo(promo_id: int) -> None:
    init_db()
    with get_connection() as conn:
        conn.execute("DELETE FROM promos WHERE id = ?", (promo_id,))
        conn.commit()


def get_distinct_chats() -> list[str]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT chat_title FROM promos ORDER BY chat_title COLLATE NOCASE ASC"
        ).fetchall()
    return [r["chat_title"] for r in rows]


def get_price_stats(query: str = "", limit: int = 100) -> dict:
    init_db()
    sql = "SELECT id, price, created_at, chat_title FROM promos WHERE price IS NOT NULL"
    params: list = []

    if query.strip():
        like = f"%{query.strip()}%"
        sql += " AND (text LIKE ? OR matched_keywords LIKE ?)"
        params.extend([like, like])

    sql += " ORDER BY id ASC LIMIT ?"
    params.append(limit)

    with get_connection() as conn:
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

    if not rows:
        return {"count": 0, "min": None, "avg": None, "max": None, "series": []}

    prices = [r["price"] for r in rows]
    return {
        "count": len(prices),
        "min": min(prices),
        "avg": sum(prices) / len(prices),
        "max": max(prices),
        "series": rows,
    }
