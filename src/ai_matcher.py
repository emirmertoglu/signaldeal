import json
import logging
import os
from dataclasses import dataclass
from litellm import acompletion
from .config import settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are SignalDeal, an anti-FOMO deal-matching assistant.
Given a user's wishlist of needed products and an incoming deal channel message,
determine if the deal message is a GENUINE match for any item on the wishlist.

Rules:
- Match semantic intent (e.g. "Macbook Pro M5 Pro+" matches "Macbook Pro M5 Max", "M5 Pro 32GB", etc.).
- Respect price limits if specified (e.g. "< 600$").
- REJECT accessories, cases, cables, screen protectors, or unrelated bundles when the user wants the main device.
- Respond ONLY with valid JSON:
  {"match": true, "wish_id": <int>, "reason": "<short 1-sentence reason>"}
  or
  {"match": false, "wish_id": null, "reason": ""}
"""


@dataclass
class MatchResult:
    matched: bool
    wish_id: int | None = None
    reason: str = ""


async def evaluate_deal(
    message_text: str, wishes: list[tuple[int, str]]
) -> MatchResult:
    if not wishes or not message_text.strip():
        return MatchResult(matched=False)

    wishlist_str = "\n".join(f"- ID {wid}: {query}" for wid, query in wishes)
    user_prompt = (
        f"Wishlist:\n{wishlist_str}\n\n"
        f"Incoming Deal Message:\n{message_text[:2000]}"
    )

    if settings.ai_api_key:
        os.environ.setdefault("GEMINI_API_KEY", settings.ai_api_key)
        os.environ.setdefault("OPENAI_API_KEY", settings.ai_api_key)

    try:
        kwargs: dict = {
            "model": settings.ai_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 150,
        }
        if settings.ai_api_base:
            kwargs["api_base"] = settings.ai_api_base
        if settings.ai_api_key:
            kwargs["api_key"] = settings.ai_api_key

        response = await acompletion(**kwargs)
        raw = response.choices[0].message.content or ""
        raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        data = json.loads(raw)

        if data.get("match") is True:
            return MatchResult(
                matched=True,
                wish_id=data.get("wish_id"),
                reason=str(data.get("reason", "")),
            )
    except Exception as exc:
        logger.warning("AI evaluation failed: %s", exc)

    return MatchResult(matched=False)
