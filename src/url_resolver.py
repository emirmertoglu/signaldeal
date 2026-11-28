from __future__ import annotations

import logging
import re
from dataclasses import dataclass
import httpx

logger = logging.getLogger(__name__)

_URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
_ASIN_RE = re.compile(r"/(?:dp|gp/product|gp/aw/d)/([A-Z0-9]{10})", re.IGNORECASE)
_SHORT_DOMAINS = (
    "amzn.to",
    "amzn.eu",
    "a.co",
    "ty.gl",
    "hb.link",
    "bit.ly",
    "t.co",
    "app.hb.biz",
    "onu.al",
    "link.amazon",
)
_IGNORED_DOMAINS = (
    "t.me/",
    "whatsapp.com/",
    "chat.whatsapp.com/",
    "instagram.com/",
    "x.com/",
    "twitter.com/",
    "google.com/search",
)


@dataclass(slots=True)
class ResolvedLink:
    original_url: str
    resolved_url: str
    asin: str | None = None

    @property
    def clean_url(self) -> str:
        if self.asin:
            base = f"https://www.amazon.com.tr/dp/{self.asin}"
            if "smid=A215JX4S9CANSO" in self.resolved_url:
                return f"{base}?smid=A215JX4S9CANSO"
            return base
        return self.resolved_url


def extract_urls(text: str, extra_urls: list[str] | None = None) -> list[str]:
    """Extracts unique HTTP/HTTPS URLs from message text and optional entity URLs."""
    seen: set[str] = set()
    urls: list[str] = []
    for raw in [*(m.group(0) for m in _URL_RE.finditer(text or "")), *(extra_urls or [])]:
        url = raw.rstrip(".,;:!?")
        if url and url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


def extract_asin(url: str) -> str | None:
    """Extracts a 10-character Amazon ASIN from a URL if present."""
    match = _ASIN_RE.search(url or "")
    return match.group(1).upper() if match else None


async def resolve_url(url: str, timeout: float = 4.0) -> ResolvedLink:
    """Follows redirects for short/tracking URLs and extracts ASIN when applicable."""
    asin = extract_asin(url)
    if asin:
        return ResolvedLink(original_url=url, resolved_url=url, asin=asin)

    low = url.lower()
    needs_resolve = any(domain in low for domain in _SHORT_DOMAINS) or "amazon." in low
    if not needs_resolve:
        return ResolvedLink(original_url=url, resolved_url=url)

    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=timeout,
            headers={"User-Agent": "Mozilla/5.0 (compatible; SignalDeal/2.0)"},
        ) as client:
            resp = await client.head(url)
            if resp.status_code >= 400:
                resp = await client.get(url)
            final_url = str(resp.url)
            return ResolvedLink(
                original_url=url,
                resolved_url=final_url,
                asin=extract_asin(final_url),
            )
    except Exception as exc:
        logger.debug("URL resolve failed for %s: %s", url, exc)
        return ResolvedLink(original_url=url, resolved_url=url)


async def resolve_first_product_link(
    text: str, extra_urls: list[str] | None = None
) -> ResolvedLink | None:
    """Resolves the first relevant product URL found in the message text."""
    urls = extract_urls(text, extra_urls=extra_urls)
    if not urls:
        return None
    for url in urls[:5]:
        low = url.lower()
        if any(ignored in low for ignored in _IGNORED_DOMAINS):
            continue
        return await resolve_url(url)
    return None
