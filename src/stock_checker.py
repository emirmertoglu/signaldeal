from __future__ import annotations

import logging
import re
from typing import Literal
import httpx

logger = logging.getLogger(__name__)

StockStatus = Literal["in_stock", "out_of_stock", "unknown"]

_OUT_OF_STOCK_PATTERNS = (
    r"şu anda mevcut değil",
    r"stokta yok",
    r"tükendi",
    r"currently unavailable",
    r"out of stock",
    r"temin edilememektedir",
)
_IN_STOCK_PATTERNS = (
    r"sepete ekle",
    r"hemen al",
    r"stokta var",
    r"add to cart",
    r"buy now",
    r"in stock",
)


def parse_stock_from_html(html: str) -> StockStatus:
    """Infers stock availability from product page HTML (fail-open to unknown)."""
    if not html:
        return "unknown"
    low = html.lower()
    if "captcha" in low or "robot check" in low:
        return "unknown"
    if any(re.search(pat, low) for pat in _OUT_OF_STOCK_PATTERNS):
        return "out_of_stock"
    if any(re.search(pat, low) for pat in _IN_STOCK_PATTERNS):
        return "in_stock"
    return "unknown"


async def check_stock(url: str, timeout: float = 4.5) -> StockStatus:
    """
    Lightweight async stock check for product URLs.
    Never raises or blocks notifications; returns 'unknown' on anti-bot/network errors.
    """
    if not url:
        return "unknown"
    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=timeout,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                ),
                "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
            },
        ) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return "unknown"
            return parse_stock_from_html(resp.text[:150_000])
    except Exception as exc:
        logger.debug("Stock check failed for %s: %s", url, exc)
        return "unknown"
