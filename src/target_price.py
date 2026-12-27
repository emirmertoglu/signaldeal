from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
import re

_CURRENCY_ALIASES: dict[str, str] = {
    "TL": "TL",
    "TRY": "TL",
    "₺": "TL",
    "USD": "USD",
    "$": "USD",
    "EUR": "EUR",
    "€": "EUR",
}

_INLINE_TARGET_RE = re.compile(
    r"(?:^|\s)(?:<=|<)\s*"
    r"(?:(?P<pre>[$€₺]|USD|EUR|TRY|TL)\s*)?"
    r"(?P<amount>\d[\d.,]*(?:\s*[kK])?)"
    r"(?:\s*(?P<post>[$€₺]|USD|EUR|TRY|TL))?"
    r"(?=\s|$)",
    re.IGNORECASE,
)

_STANDALONE_TARGET_RE = re.compile(
    r"^(?:(?:<=|<)\s*)?"
    r"(?:(?P<pre>[$€₺]|USD|EUR|TRY|TL)\s*)?"
    r"(?P<amount>\d[\d.,]*(?:\s*[kK])?)"
    r"(?:\s*(?P<post>[$€₺]|USD|EUR|TRY|TL))?$",
    re.IGNORECASE,
)

_INVALID_INLINE_TARGET_RE = re.compile(
    r"(?:^|\s)(?:<=|<)\s*"
    r"(?:(?:[$€₺]|USD|EUR|TRY|TL)\s*)?"
    r"(?:-?\d[\d.,]*(?:\s*[kK])?)"
    r"(?:\s*(?:[$€₺]|USD|EUR|TRY|TL))?"
    r"(?=\s|$)",
    re.IGNORECASE,
)

_CLEAR_TARGET_KEYWORDS = frozenset(
    {"clear", "kaldir", "kaldır", "sil", "remove", "none", "off", "yok", "0"}
)

_THOUSANDS_DOT_RE = re.compile(r"^[1-9]\d{0,2}(?:\.\d{3})+$")
_THOUSANDS_COMMA_RE = re.compile(r"^[1-9]\d{0,2}(?:,\d{3})+$")
_NUMERIC_CHARS_RE = re.compile(r"^\d[\d.,]*$")


class TargetDecisionStatus(str, Enum):
    NO_TARGET = "no_target"
    TARGET_MET = "target_met"
    PRICE_MISSING = "price_missing"
    CURRENCY_MISMATCH = "currency_mismatch"
    ABOVE_TARGET = "above_target"


@dataclass(frozen=True)
class ParsedWishInput:
    query: str
    target_price: float | None = None
    target_currency: str | None = None


@dataclass(frozen=True)
class ParsedTargetArg:
    clear: bool = False
    target_price: float | None = None
    target_currency: str | None = None


@dataclass(frozen=True)
class TargetDecision:
    status: TargetDecisionStatus
    should_notify: bool
    target_price: float | None = None
    target_currency: str | None = None
    deal_price: float | None = None
    deal_currency: str | None = None


def normalize_currency(raw: str | None, default: str = "TL") -> str:
    """Normalize currency symbols and codes (e.g. ₺/TRY/TL -> TL, $/USD -> USD, €/EUR -> EUR)."""
    fallback_clean = (default or "TL").strip().upper()
    fallback = _CURRENCY_ALIASES.get(fallback_clean, fallback_clean[:5] or "TL")
    if not raw or not isinstance(raw, str):
        return fallback
    cleaned = raw.strip().upper()
    if not cleaned:
        return fallback
    return _CURRENCY_ALIASES.get(cleaned, cleaned[:5])


def parse_price_amount(raw: str) -> float | None:
    """Parse a positive numeric price across Turkish and international formats."""
    if not raw or not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None

    multiplier = 1.0
    if text[-1] in ("k", "K"):
        multiplier = 1000.0
        text = text[:-1].strip()

    if not _NUMERIC_CHARS_RE.match(text):
        return None

    has_dot = "." in text
    has_comma = "," in text

    if has_dot and has_comma:
        if text.rfind(",") > text.rfind("."):
            # Turkish style: 35.000,50
            normalized = text.replace(".", "").replace(",", ".")
        else:
            # International style: 35,000.50
            normalized = text.replace(",", "")
    elif has_dot:
        if multiplier == 1.0 and _THOUSANDS_DOT_RE.match(text):
            normalized = text.replace(".", "")
        elif text.count(".") > 1:
            return None
        else:
            normalized = text
    elif has_comma:
        if multiplier == 1.0 and _THOUSANDS_COMMA_RE.match(text):
            normalized = text.replace(",", "")
        elif text.count(",") > 1:
            return None
        else:
            normalized = text.replace(",", ".")
    else:
        normalized = text

    try:
        value = float(normalized) * multiplier
    except ValueError:
        return None

    if not math.isfinite(value) or value <= 0:
        return None
    return value


def _resolve_matched_currency(
    pre: str | None,
    post: str | None,
    default_currency: str,
) -> str | None:
    if pre and post and normalize_currency(pre) != normalize_currency(post):
        return None
    return normalize_currency(post or pre, default=default_currency)


def has_invalid_inline_target(raw_text: str) -> bool:
    """Return True if input contains a non-positive or contradictory inline target expression."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return False
    if not _INVALID_INLINE_TARGET_RE.search(cleaned):
        return False
    return parse_wish_input(cleaned).target_price is None


def parse_wish_input(raw_text: str, default_currency: str = "TL") -> ParsedWishInput:
    """Extract an optional inline `< price` / `<= price` target from a wishlist query."""
    cleaned_raw = (raw_text or "").strip()
    if not cleaned_raw:
        return ParsedWishInput(query="")

    matches = list(_INLINE_TARGET_RE.finditer(cleaned_raw))
    if not matches:
        return ParsedWishInput(query=cleaned_raw)

    match = matches[-1]
    amount = parse_price_amount(match.group("amount"))
    if amount is None:
        return ParsedWishInput(query=cleaned_raw)

    currency = _resolve_matched_currency(
        match.group("pre"), match.group("post"), default_currency
    )
    if currency is None:
        return ParsedWishInput(query=cleaned_raw)

    before = cleaned_raw[: match.start()].strip()
    after = cleaned_raw[match.end() :].strip()
    cleaned_query = " ".join(part for part in (before, after) if part).strip()
    if not cleaned_query:
        return ParsedWishInput(query=cleaned_raw)

    return ParsedWishInput(
        query=cleaned_query,
        target_price=amount,
        target_currency=currency,
    )


def parse_target_arg(raw_arg: str, default_currency: str = "TL") -> ParsedTargetArg | None:
    """Parse standalone /target (/hedef) argument: positive price+currency, or a clear keyword."""
    cleaned = (raw_arg or "").strip()
    if not cleaned:
        return None
    if cleaned.lower().replace("\u0307", "") in _CLEAR_TARGET_KEYWORDS:
        return ParsedTargetArg(clear=True)

    match = _STANDALONE_TARGET_RE.match(cleaned)
    if not match:
        return None
    amount = parse_price_amount(match.group("amount"))
    if amount is None:
        return None

    currency = _resolve_matched_currency(
        match.group("pre"), match.group("post"), default_currency
    )
    if currency is None:
        return None
    return ParsedTargetArg(
        clear=False,
        target_price=amount,
        target_currency=currency,
    )


def evaluate_target_price(
    target_price: float | None,
    target_currency: str | None,
    deal_price: float | None,
    deal_currency: str | None,
    default_currency: str = "TL",
) -> TargetDecision:
    """Deterministically decide whether a matched deal satisfies a wish's target price."""
    valid_deal_price = (
        deal_price
        if deal_price is not None and math.isfinite(deal_price) and deal_price > 0
        else None
    )
    norm_deal_currency = (
        normalize_currency(deal_currency, default=default_currency)
        if valid_deal_price is not None
        else None
    )

    valid_target_price = (
        target_price
        if target_price is not None and math.isfinite(target_price) and target_price > 0
        else None
    )

    if valid_target_price is None:
        return TargetDecision(
            status=TargetDecisionStatus.NO_TARGET,
            should_notify=True,
            deal_price=valid_deal_price,
            deal_currency=norm_deal_currency,
        )

    norm_target_currency = normalize_currency(target_currency, default=default_currency)

    if valid_deal_price is None:
        return TargetDecision(
            status=TargetDecisionStatus.PRICE_MISSING,
            should_notify=True,
            target_price=valid_target_price,
            target_currency=norm_target_currency,
            deal_price=None,
            deal_currency=None,
        )

    if norm_deal_currency != norm_target_currency:
        return TargetDecision(
            status=TargetDecisionStatus.CURRENCY_MISMATCH,
            should_notify=True,
            target_price=valid_target_price,
            target_currency=norm_target_currency,
            deal_price=valid_deal_price,
            deal_currency=norm_deal_currency,
        )

    if valid_deal_price <= valid_target_price:
        return TargetDecision(
            status=TargetDecisionStatus.TARGET_MET,
            should_notify=True,
            target_price=valid_target_price,
            target_currency=norm_target_currency,
            deal_price=valid_deal_price,
            deal_currency=norm_deal_currency,
        )

    return TargetDecision(
        status=TargetDecisionStatus.ABOVE_TARGET,
        should_notify=False,
        target_price=valid_target_price,
        target_currency=norm_target_currency,
        deal_price=valid_deal_price,
        deal_currency=norm_deal_currency,
    )


def format_price(price: float, currency: str, lang: str = "en") -> str:
    """Format a price with localized thousands/decimal separators and normalized currency."""
    norm_curr = normalize_currency(currency)
    is_whole = abs(price - round(price)) < 1e-9
    formatted = f"{round(price):,}" if is_whole else f"{price:,.2f}"
    if lang == "tr":
        formatted = formatted.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{formatted} {norm_curr}"
