import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

import paths
import similarity

DB_PATH = paths.DB_PATH
SCHEMA_VERSION = 1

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
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                canonical_title TEXT NOT NULL,
                normalized_key TEXT NOT NULL,
                keyword TEXT,
                min_price REAL,
                max_price REAL,
                avg_price REAL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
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
                product_id INTEGER REFERENCES products(id),
                similarity_score REAL,
                created_at TEXT NOT NULL
            )
            """
        )
        # Migração segura para bancos existentes
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(promos)").fetchall()
        }
        if "product_id" not in cols:
            conn.execute("ALTER TABLE promos ADD COLUMN product_id INTEGER REFERENCES products(id)")
        if "similarity_score" not in cols:
            conn.execute("ALTER TABLE promos ADD COLUMN similarity_score REAL")
        current_version = conn.execute("PRAGMA user_version").fetchone()[0]
        if current_version < SCHEMA_VERSION:
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.commit()


def delete_promo(promo_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM promos WHERE id = ?", (promo_id,))
        conn.commit()
        return cur.rowcount > 0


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


def _recalculate_product_stats_conn(conn: sqlite3.Connection, product_id: int) -> None:
    row = conn.execute(
        """
        SELECT
            MIN(price) AS min_price,
            MAX(price) AS max_price,
            AVG(price) AS avg_price
        FROM promos
        WHERE product_id = ? AND price IS NOT NULL
        """,
        (product_id,),
    ).fetchone()
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        """
        UPDATE products
        SET min_price = ?, max_price = ?, avg_price = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            row["min_price"] if row else None,
            row["max_price"] if row else None,
            round(row["avg_price"], 2) if row and row["avg_price"] is not None else None,
            now,
            product_id,
        ),
    )


def _match_or_create_product_conn(
    conn: sqlite3.Connection,
    text: str,
    matched_keywords: str,
    price: Optional[float],
    created_at: str,
    threshold: float = similarity.DEFAULT_SIMILARITY_THRESHOLD,
) -> tuple[int, float]:
    title = similarity.extract_product_title(text)
    normalized_key = similarity.normalize_title(title)

    candidates = [
        dict(r)
        for r in conn.execute(
            "SELECT id, canonical_title, normalized_key FROM products"
        ).fetchall()
    ]
    match = similarity.find_best_match(title, candidates, threshold=threshold)
    if match is not None:
        return match

    cur = conn.execute(
        """
        INSERT INTO products (canonical_title, normalized_key, keyword, min_price, max_price, avg_price, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            title or text[:120],
            normalized_key,
            matched_keywords or None,
            price,
            price,
            price,
            created_at,
            created_at,
        ),
    )
    return cur.lastrowid, 100.0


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
        product_id, score = _match_or_create_product_conn(
            conn=conn,
            text=text,
            matched_keywords=matched_keywords,
            price=price,
            created_at=created_at,
        )
        cur = conn.execute(
            """
            INSERT INTO promos (chat_title, text, url, price, coupon, matched_keywords, product_id, similarity_score, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                chat_title,
                text,
                url,
                price,
                coupon,
                matched_keywords,
                product_id,
                score,
                created_at,
            ),
        )
        _recalculate_product_stats_conn(conn, product_id)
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
        row = conn.execute(
            "SELECT product_id FROM promos WHERE id = ?", (promo_id,)
        ).fetchone()
        conn.execute("DELETE FROM promos WHERE id = ?", (promo_id,))
        if row and row["product_id"] is not None:
            _recalculate_product_stats_conn(conn, row["product_id"])
        conn.commit()


def update_product_title(product_id: int, new_title: str) -> bool:
    """Atualiza o título canônico (editável) e a normalized_key de um produto."""
    clean_title = new_title.strip()
    if not clean_title:
        return False
    init_db()
    norm_key = similarity.normalize_title(clean_title)
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE products
            SET canonical_title = ?, normalized_key = ?, updated_at = ?
            WHERE id = ?
            """,
            (clean_title, norm_key, now, product_id),
        )
        conn.commit()
        return cur.rowcount > 0


def list_products(limit: int = 200) -> list[dict]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT p.*, COUNT(pr.id) AS offers_count
            FROM products p
            LEFT JOIN promos pr ON pr.product_id = p.id
            GROUP BY p.id
            ORDER BY p.updated_at DESC, p.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_product_detail(product_id: int) -> Optional[dict]:
    init_db()
    with get_connection() as conn:
        product = conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
        if not product:
            return None
        offers = conn.execute(
            "SELECT * FROM promos WHERE product_id = ? ORDER BY id DESC",
            (product_id,),
        ).fetchall()
    data = dict(product)
    data["offers"] = [dict(o) for o in offers]
    return data


def backfill_products(
    reset: bool = False,
    threshold: float = similarity.DEFAULT_SIMILARITY_THRESHOLD,
) -> dict:
    """Agrupa promoções existentes em `products`. Se `reset=True`, reconstrói do zero."""
    init_db()
    with get_connection() as conn:
        if reset:
            conn.execute("UPDATE promos SET product_id = NULL, similarity_score = NULL")
            conn.execute("DELETE FROM products")

        rows = conn.execute(
            """
            SELECT id, text, matched_keywords, price, created_at
            FROM promos
            WHERE product_id IS NULL
            ORDER BY id ASC
            """
        ).fetchall()

        updated = 0
        touched_products: set[int] = set()
        for row in rows:
            product_id, score = _match_or_create_product_conn(
                conn=conn,
                text=row["text"],
                matched_keywords=row["matched_keywords"] or "",
                price=row["price"],
                created_at=row["created_at"],
                threshold=threshold,
            )
            conn.execute(
                "UPDATE promos SET product_id = ?, similarity_score = ? WHERE id = ?",
                (product_id, score, row["id"]),
            )
            touched_products.add(product_id)
            updated += 1

        for pid in touched_products:
            _recalculate_product_stats_conn(conn, pid)

        total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        conn.commit()
    return {"processed": updated, "total_products": total_products}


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
