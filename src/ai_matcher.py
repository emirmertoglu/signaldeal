import asyncio
import json
import logging
import math
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
import litellm
from litellm import acompletion

litellm.drop_params = True
from . import config
from .db import Wish
from .i18n import t
from .target_price import normalize_currency, parse_price_amount

logger = logging.getLogger(__name__)

_semaphore: asyncio.Semaphore | None = None


def _get_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        limit = (
            config.settings.ai_max_concurrency
            if config.settings is not None
            else 3
        )
        _semaphore = asyncio.Semaphore(max(1, limit))
    return _semaphore


def _build_system_prompt(lang: str | None = None) -> str:
    note_lang = t("ai_note_language", lang=lang)
    return (
        "You are SignalDeal, an anti-FOMO deal-matching assistant.\n"
        "Given a user's wishlist of needed products and an incoming deal channel message,\n"
        "determine if the deal message is a GENUINE match for any item on the wishlist.\n\n"
        "Rules:\n"
        '- Match semantic intent (e.g. "Macbook Pro M5 Pro+" matches "Macbook Pro M5 Max", "M5 Pro 32GB", etc.).\n'
        "- Do NOT reject a genuine product match based on price; target price filtering is handled separately.\n"
        "- REJECT accessories, cases, cables, screen protectors, or unrelated bundles when the user wants the main device.\n"
        f"- Write the short 1-sentence reason in {note_lang}.\n"
        "- Extract the main product's final one-time payable checkout price (including coupon or basket/cart discounts when stated) as a plain number with no thousands separators (e.g. 35000 or 1299.5, otherwise null), and currency (e.g. 'TL', 'USD', 'EUR').\n"
        '- Strictly IGNORE old/strikethrough list prices and monthly installment amounts (e.g. "6x 6.500 TL").\n'
        "- Respond ONLY with valid JSON:\n"
        '  {"match": true, "wish_id": <int>, "price": <float|null>, "currency": "<str>", "reason": "<short 1-sentence reason>"}\n'
        "  or\n"
        '  {"match": false, "wish_id": null, "price": null, "currency": "TL", "reason": ""}\n'
    )


def extract_json_object(raw: str) -> dict:
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


_AI_PRICE_STR_RE = re.compile(
    r"^\s*(?:(?P<pre>[$€₺]|USD|EUR|TRY|TL)\s*)?"
    r"(?P<amount>\d[\d.,]*(?:\s*[kK])?)"
    r"(?:\s*(?P<post>[$€₺]|USD|EUR|TRY|TL))?\s*$",
    re.IGNORECASE,
)


def _sanitize_extracted_price(raw_price: object) -> float | None:
    if raw_price is None or isinstance(raw_price, bool):
        return None
    if isinstance(raw_price, (int, float)):
        val = float(raw_price)
        return val if math.isfinite(val) and val > 0 else None
    if isinstance(raw_price, str):
        match = _AI_PRICE_STR_RE.match(raw_price)
        if not match:
            return None
        pre = match.group("pre")
        post = match.group("post")
        if pre and post and normalize_currency(pre) != normalize_currency(post):
            return None
        return parse_price_amount(match.group("amount"))
    return None


@dataclass
class MatchResult:
    matched: bool
    wish_id: int | None = None
    reason: str = ""
    price: float | None = None
    currency: str = "TL"


async def evaluate_deal(
    message_text: str,
    wishes: Sequence[Wish | tuple[int, str]],
    lang: str | None = None,
) -> MatchResult:
    if not wishes or not message_text.strip():
        return MatchResult(matched=False)

    wishlist_lines = []
    for item in wishes:
        if isinstance(item, Wish):
            wid, query = item.id, item.query
        else:
            wid, query = item
        wishlist_lines.append(f"- ID {wid}: {query}")
    wishlist_str = "\n".join(wishlist_lines)
    user_prompt = (
        f"Wishlist:\n{wishlist_str}\n\n"
        f"Incoming Deal Message:\n{message_text[:2000]}"
    )

    ai_model = (
        config.settings.ai_model
        if config.settings is not None
        else "gemini/gemini-3.5-flash-lite"
    )
    ai_api_key = config.settings.ai_api_key if config.settings is not None else ""
    ai_api_base = config.settings.ai_api_base if config.settings is not None else None

    if ai_api_key:
        os.environ.setdefault("GEMINI_API_KEY", ai_api_key)
        os.environ.setdefault("OPENAI_API_KEY", ai_api_key)

    try:
        kwargs: dict = {
            "model": ai_model,
            "messages": [
                {"role": "system", "content": _build_system_prompt(lang=lang)},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 180,
        }
        if ai_api_base:
            kwargs["api_base"] = ai_api_base
        if ai_api_key:
            kwargs["api_key"] = ai_api_key

        async with _get_semaphore():
            response = await acompletion(**kwargs)

        raw = response.choices[0].message.content or ""
        data = extract_json_object(raw)

        if data.get("match") is True:
            wish_id = data.get("wish_id")
            parsed_price = _sanitize_extracted_price(data.get("price"))
            default_currency = (
                config.settings.default_currency if config.settings is not None else "TL"
            )
            raw_currency = data.get("currency")
            currency = normalize_currency(
                raw_currency if isinstance(raw_currency, str) else None,
                default=default_currency,
            )
            return MatchResult(
                matched=True,
                wish_id=int(wish_id) if wish_id is not None else None,
                reason=str(data.get("reason", "")),
                price=parsed_price,
                currency=currency,
            )
    except Exception as exc:
        logger.warning("AI evaluation failed: %s", exc)

    return MatchResult(matched=False)
