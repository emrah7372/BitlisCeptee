"""
Translation proxy.

The mobile app calls `POST /api/v1/translate` with a list of source strings
and a target language code. We:

1. Look each string up in Redis (`tr:{source}:{target}:{md5}`) — UI copy is
   stable, so the cache hits hard once the app has been used a few times.
2. Send only the cache misses to Google Cloud Translation v2 (REST).
3. Backfill the cache and return the translations in the same order as the
   input list.

When `GOOGLE_TRANSLATE_API_KEY` is unset the endpoint returns the input
strings unchanged (identity fallback). This lets the app ship without a
billing-enabled GCP project — the user just sees Turkish until a key is
added.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from typing import Annotated

import httpx
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.config import settings
from app.redis_client import get_redis

router = APIRouter()
log = logging.getLogger(__name__)

# Endpoint constant kept module-level so tests can monkey-patch it if needed.
_GOOGLE_ENDPOINT = "https://translation.googleapis.com/language/translate/v2"


class TranslateRequest(BaseModel):
    texts: list[str] = Field(..., min_length=1)
    target: str = Field(
        ...,
        min_length=2,
        max_length=8,
        description="Target language code, e.g. 'en', 'ar', 'ku'.",
    )
    source: str = Field(
        default="tr",
        min_length=2,
        max_length=8,
        description="Source language code (default 'tr').",
    )


class TranslateResponse(BaseModel):
    translations: list[str]
    cached: int = Field(
        default=0,
        description="How many strings were served from Redis without an API call.",
    )
    provider: str = Field(
        default="identity",
        description="'google' if we actually called the API, 'identity' if the "
        "API key is unset and we returned the input unchanged.",
    )


def _cache_key(source: str, target: str, text: str) -> str:
    digest = hashlib.md5(text.encode("utf-8")).hexdigest()
    return f"tr:{source}:{target}:{digest}"


@router.post(
    "/translate",
    response_model=TranslateResponse,
    tags=["Public — Translation"],
    summary="Translate a batch of strings (Redis-cached, Google-backed)",
)
async def translate(
    body: TranslateRequest,
    redis: Annotated[aioredis.Redis, Depends(get_redis)],
) -> TranslateResponse:
    if len(body.texts) > settings.translate_max_batch:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Too many strings (max {settings.translate_max_batch}). "
                "Send them in smaller batches."
            ),
        )

    # Identity short-circuit: same language in/out, or empty input strings.
    if body.target == body.source:
        return TranslateResponse(
            translations=list(body.texts),
            cached=0,
            provider="identity",
        )

    api_key = settings.google_translate_api_key.strip()

    # Phase 1 — pull whatever is already cached.
    keys = [_cache_key(body.source, body.target, t) for t in body.texts]
    cached_values = await redis.mget(*keys) if keys else []
    results: list[str | None] = list(cached_values)
    cached_hits = sum(1 for v in results if v)

    # Indices that still need a real translation.
    missing_indices = [i for i, v in enumerate(results) if not v]
    missing_texts = [body.texts[i] for i in missing_indices]

    # Empty-string short-circuit — never bother the API or the cache for "".
    for i, t in enumerate(body.texts):
        if t == "" and results[i] is None:
            results[i] = ""

    missing_indices = [
        i for i, v in enumerate(results) if v is None
    ]
    missing_texts = [body.texts[i] for i in missing_indices]

    if not missing_texts:
        return TranslateResponse(
            translations=[v or "" for v in results],
            cached=cached_hits,
            provider="cache",
        )

    if not api_key:
        # No Google key — try the free MyMemory API as a soft fallback so the
        # app still demonstrates real translation. MyMemory is rate-limited
        # but reliable for short UI strings.
        translations = await _translate_mymemory(
            missing_texts, body.source, body.target
        )
        if translations is not None:
            for idx, translated in zip(missing_indices, translations):
                results[idx] = translated

            async def _backfill_mymemory_cache() -> None:
                ttl = settings.translate_cache_ttl_seconds
                try:
                    pipe = redis.pipeline()
                    for orig, translated in zip(missing_texts, translations):
                        pipe.set(
                            _cache_key(body.source, body.target, orig),
                            translated,
                            ex=ttl,
                        )
                    await pipe.execute()
                except Exception as exc:  # noqa: BLE001
                    log.warning("translate cache backfill failed: %s", exc)

            asyncio.create_task(_backfill_mymemory_cache())

            return TranslateResponse(
                translations=[v or "" for v in results],
                cached=cached_hits,
                provider="mymemory",
            )
        # Neither Google nor MyMemory worked — identity fallback.
        for i in missing_indices:
            results[i] = body.texts[i]
        return TranslateResponse(
            translations=[v or "" for v in results],
            cached=cached_hits,
            provider="identity",
        )

    # Phase 2 — call Google. We send all misses in one POST (q array). The
    # API tolerates up to ~128 KB of payload per request, well above our
    # 80-string cap.
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=4.0)) as client:
            res = await client.post(
                _GOOGLE_ENDPOINT,
                params={"key": api_key},
                data={
                    "q": missing_texts,
                    "source": body.source,
                    "target": body.target,
                    "format": "text",
                },
            )
        if res.status_code >= 400:
            log.warning(
                "google translate non-200: status=%s body=%s",
                res.status_code,
                res.text[:300],
            )
            # Soft-fail: identity fallback rather than 5xx-ing the client.
            for i in missing_indices:
                results[i] = body.texts[i]
            return TranslateResponse(
                translations=[v or "" for v in results],
                cached=cached_hits,
                provider="identity",
            )
        payload = res.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("google translate transport error: %s", exc)
        for i in missing_indices:
            results[i] = body.texts[i]
        return TranslateResponse(
            translations=[v or "" for v in results],
            cached=cached_hits,
            provider="identity",
        )

    translations = [
        item.get("translatedText", "")
        for item in payload.get("data", {}).get("translations", [])
    ]
    if len(translations) != len(missing_texts):
        log.warning(
            "google translate length mismatch: requested=%d got=%d",
            len(missing_texts),
            len(translations),
        )
        for i in missing_indices:
            results[i] = body.texts[i]
        return TranslateResponse(
            translations=[v or "" for v in results],
            cached=cached_hits,
            provider="identity",
        )

    # Backfill results + cache. Run cache writes in the background — we don't
    # want to block the response on Redis latency.
    async def _backfill_cache() -> None:
        ttl = settings.translate_cache_ttl_seconds
        try:
            pipe = redis.pipeline()
            for orig, translated in zip(missing_texts, translations):
                pipe.set(
                    _cache_key(body.source, body.target, orig),
                    translated,
                    ex=ttl,
                )
            await pipe.execute()
        except Exception as exc:  # noqa: BLE001 — best-effort cache write
            log.warning("translate cache backfill failed: %s", exc)

    for idx, translated in zip(missing_indices, translations):
        results[idx] = translated

    asyncio.create_task(_backfill_cache())

    return TranslateResponse(
        translations=[v or "" for v in results],
        cached=cached_hits,
        provider="google",
    )


# ---------------------------------------------------------------------------
# MyMemory fallback
# ---------------------------------------------------------------------------
# Free, anonymous-tier translation API. No key required; fair-use limited to
# ~5K chars/day per IP (10K with an email). The endpoint accepts a single
# string per call, so we fan out concurrently. Used when GOOGLE_TRANSLATE_API_KEY
# is unset so the app demos real translation out of the box.

_MYMEMORY_ENDPOINT = "https://api.mymemory.translated.net/get"


async def _translate_mymemory(
    texts: list[str], source: str, target: str
) -> list[str] | None:
    """Return translations or None on hard failure (caller falls back to id)."""
    if not texts:
        return []
    langpair = f"{source}|{target}"

    async def _one(client: httpx.AsyncClient, text: str) -> str:
        if not text:
            return ""
        try:
            res = await client.get(
                _MYMEMORY_ENDPOINT,
                params={"q": text, "langpair": langpair},
            )
            if res.status_code >= 400:
                return text
            data = res.json()
            translated = (
                data.get("responseData", {}).get("translatedText") or text
            )
            # MyMemory occasionally returns a quota notice instead of the
            # translation. Detect and fall through to identity.
            if isinstance(translated, str) and translated.upper().startswith(
                "MYMEMORY WARNING"
            ):
                return text
            return translated if isinstance(translated, str) else text
        except (httpx.HTTPError, ValueError):
            return text

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(8.0, connect=4.0)
        ) as client:
            return await asyncio.gather(*[_one(client, t) for t in texts])
    except Exception as exc:  # noqa: BLE001
        log.warning("mymemory transport error: %s", exc)
        return None
