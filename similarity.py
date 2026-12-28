import re
import unicodedata
from typing import Iterable, Optional

from rapidfuzz import fuzz

DEFAULT_SIMILARITY_THRESHOLD = 80.0

STOPWORDS = {
    "promo",
    "promocao",
    "oferta",
    "ofertas",
    "cupom",
    "cupons",
    "frete",
    "gratis",
    "imperdivel",
    "imperdiveis",
    "app",
    "pix",
    "desconto",
    "off",
    "no",
    "na",
    "de",
    "da",
    "do",
    "das",
    "dos",
    "em",
    "ate",
    "por",
    "para",
    "com",
    "sem",
    "e",
    "ou",
    "a",
    "o",
    "as",
    "os",
    "um",
    "uma",
    "envio",
    "imediato",
    "mercado",
    "livre",
    "amazon",
    "shopee",
    "magalu",
    "kabum",
    "pichau",
    "terabyte",
    "aliexpress",
    "parcelado",
    "juros",
    "aplique",
}

PRICE_OR_PROMO_LINE_RE = re.compile(
    r"(?:^R\$|\bR\$\s*\d|https?://|t\.me/|^\s*(?:de\s+R\$|por\s+R\$|ou\s+em\s+at[eé]|oferta\s+n[oa]|aplique\s+o\s+cupom|cupom\s*[:\-]))",
    re.IGNORECASE,
)

NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")
MULTISPACE_RE = re.compile(r"\s+")

ATTRIBUTE_PATTERNS: dict[str, re.Pattern] = {
    "inches": re.compile(r'(\d{2}(?:[.,]\d)?)\s*(?:"|pol|polegadas?)', re.IGNORECASE),
    "hz": re.compile(r"\b(\d{2,3})\s*hz\b", re.IGNORECASE),
    "storage": re.compile(r"\b(\d+(?:[.,]\d)?)\s*(gb|tb)\b", re.IGNORECASE),
    "gpu": re.compile(r"\b((?:rtx|gtx|rx)\s*\d{3,4}(?:\s*(?:ti|super|xt))?)\b", re.IGNORECASE),
    "resolution": re.compile(r"\b(4k|qhd|wqhd|fhd|full\s*hd|oled|amoled|mini\s*led)\b", re.IGNORECASE),
    "volume": re.compile(r"\b(\d+(?:[.,]\d)?)\s*(ml|l)\b", re.IGNORECASE),
    "meters": re.compile(r"\b(\d+[.,]\d{1,2})\s*m\b", re.IGNORECASE),
}

HOOK_WORDS_RE = re.compile(
    r"\b(?:varias?\s+opcoes|impossivel|imperdivel|vai\s+te\s+deixar|sem\s+o\s+braco|absurdo|corram|aproveit[ea]|nao\s+perca|ultimo|ultimas?)\b",
    re.IGNORECASE,
)


def strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _clean_line(line: str) -> str:
    # Remove leading symbols/emojis while preserving letters, numbers and basic punctuation
    cleaned = re.sub(r"^[^\w]+", "", line.strip(), flags=re.UNICODE)
    return MULTISPACE_RE.sub(" ", cleaned).strip()


def _is_hook_line(line: str) -> bool:
    plain = strip_accents(line)
    if HOOK_WORDS_RE.search(plain):
        return True
    letters = [c for c in plain if c.isalpha()]
    if len(letters) >= 12 and sum(c.isupper() for c in letters) / len(letters) > 0.85:
        return True
    if len(plain) < 8:
        return True
    return False


def extract_product_title(text: str) -> str:
    """Extrai o título provável do produto ignorando ganchos e linhas de preço/link."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not lines:
        return ""

    candidates: list[str] = []
    for raw in lines:
        if PRICE_OR_PROMO_LINE_RE.search(raw):
            continue
        cleaned = _clean_line(raw)
        if not cleaned:
            continue
        if _is_hook_line(cleaned):
            continue
        candidates.append(cleaned)
        if len(candidates) >= 1:
            return cleaned[:160]

    # Fallback: primeira linha não-vazia que não seja link/preço
    for raw in lines:
        if not PRICE_OR_PROMO_LINE_RE.search(raw):
            cleaned = _clean_line(raw)
            if cleaned:
                return cleaned[:160]

    return _clean_line(lines[0])[:160]


def normalize_title(title: str) -> str:
    """Lowercase, remove acentos/emojis/pontuação e stopwords promocionais."""
    text = strip_accents(title.lower())
    text = NON_ALNUM_RE.sub(" ", text)
    tokens = [t for t in text.split() if t and t not in STOPWORDS]
    return " ".join(tokens)


def extract_attributes(text: str) -> dict[str, set[str]]:
    """Extrai atributos-chave (polegadas, Hz, GB/TB, GPU, resolução, ml/L, m)."""
    plain = strip_accents(text.lower())
    attrs: dict[str, set[str]] = {}
    for name, pattern in ATTRIBUTE_PATTERNS.items():
        found: set[str] = set()
        for m in pattern.finditer(plain):
            value = "".join(g.strip() for g in m.groups() if g)
            value = value.replace(",", ".")
            value = MULTISPACE_RE.sub("", value)
            if value:
                found.add(value)
        if found:
            attrs[name] = found
    return attrs


def has_conflicting_attributes(
    attrs_a: dict[str, set[str]], attrs_b: dict[str, set[str]]
) -> bool:
    """Retorna True se ambos possuem o mesmo tipo de atributo com valores incompatíveis."""
    for key in attrs_a.keys() & attrs_b.keys():
        if attrs_a[key] and attrs_b[key] and not (attrs_a[key] & attrs_b[key]):
            return True
    return False


def compute_similarity(norm_a: str, norm_b: str) -> float:
    if not norm_a or not norm_b:
        return 0.0
    return float(fuzz.token_set_ratio(norm_a, norm_b))


def find_best_match(
    title: str,
    candidates: Iterable[dict],
    threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
) -> Optional[tuple[int, float]]:
    """
    Procura o melhor produto existente para `title`.
    Cada item em `candidates` deve ter `id`, `canonical_title` e `normalized_key`.
    Retorna `(product_id, score)` ou `None`.
    """
    norm_title = normalize_title(title)
    if not norm_title:
        return None

    attrs_title = extract_attributes(title)
    best_id: Optional[int] = None
    best_score = 0.0

    for cand in candidates:
        cand_norm = cand.get("normalized_key") or normalize_title(cand["canonical_title"])
        if not cand_norm:
            continue

        attrs_cand = extract_attributes(cand["canonical_title"])
        if has_conflicting_attributes(attrs_title, attrs_cand):
            continue

        score = compute_similarity(norm_title, cand_norm)
        if score >= threshold and score > best_score:
            best_score = score
            best_id = int(cand["id"])

    if best_id is None:
        return None
    return best_id, round(best_score, 2)
