"""
Bitlis Belediyesi resmi sitesinden haber çekme servisi.

Kaynak: https://bitlis.bel.tr/tum-haberler/
Yöntem: WordPress HTML scrape (resmi REST API kapalı, RSS feed devre dışı).
Cache:  Redis, TTL 10 dk.
"""
from __future__ import annotations

import html as html_lib
import logging
import re
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Any

import httpx
import json as _json
from urllib.parse import quote

from app.redis_client import redis_client

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

NEWS_URL = "https://bitlis.bel.tr/tum-haberler/"
CACHE_KEY = "cache:v1:external:bitlis_news"
CACHE_TTL_SECONDS = 600  # 10 dk
FETCH_TIMEOUT_SECONDS = 15.0
IMAGE_PROXY_PATH = "/api/v1/external/bitlis-image"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Cache-Control": "no-cache",
}

TURKISH_MONTHS = {
    "ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4,
    "mayıs": 5, "mayis": 5, "haziran": 6, "temmuz": 7,
    "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9,
    "ekim": 10, "kasım": 11, "kasim": 11, "aralık": 12, "aralik": 12,
}

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class NewsItem:
    id: str
    title: str
    summary: str
    url: str
    image_url: str | None
    published_at: str | None  # ISO 8601 or None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

# Her haber kartı: <article class="post post-item ...">...</article>
_ARTICLE_RE = re.compile(
    r'<article[^>]*class="[^"]*post\s+post-item[^"]*"[^>]*>(.*?)</article>',
    re.DOTALL,
)
_ID_RE = re.compile(r"post-(\d+)")
_TITLE_LINK_RE = re.compile(
    r'<h2[^>]*class="entry-title[^"]*"[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
    re.DOTALL,
)
_IMAGE_RE = re.compile(
    r'<img[^>]*class="[^"]*wp-post-image[^"]*"[^>]*>',
)
_IMG_SRC_RE = re.compile(r'src="([^"]+)"')
_IMG_SRCSET_RE = re.compile(r'srcset="([^"]+)"')
_DATE_RE = re.compile(
    r'<span[^>]*class="[^"]*post-date\s+updated[^"]*"[^>]*>\s*([^<]+?)\s*</span>'
)
_EXCERPT_RE = re.compile(
    r'<div[^>]*class="post-excerpt"[^>]*>(.*?)</div>',
    re.DOTALL,
)
_TAG_STRIP_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _clean_text(raw: str) -> str:
    """Strip HTML tags and collapse whitespace; unescape entities."""
    text = _TAG_STRIP_RE.sub(" ", raw)
    text = html_lib.unescape(text)
    text = _WS_RE.sub(" ", text).strip()
    # WordPress excerpt uyarıcı "[…]" kaldır
    text = text.rstrip(" […]").rstrip()
    return text


def _parse_turkish_date(label: str) -> str | None:
    """'14 Nisan 2026' -> '2026-04-14T00:00:00'."""
    if not label:
        return None
    parts = label.strip().split()
    if len(parts) != 3:
        return None
    try:
        day = int(parts[0])
        month = TURKISH_MONTHS.get(parts[1].lower())
        year = int(parts[2])
        if not month:
            return None
        return datetime(year, month, day).isoformat()
    except (ValueError, IndexError):
        return None


def _best_image(img_tag: str) -> str | None:
    """Pick a medium-sized image from srcset (~768w), fallback to src."""
    srcset_m = _IMG_SRCSET_RE.search(img_tag)
    if srcset_m:
        best: tuple[int, str] | None = None
        for entry in srcset_m.group(1).split(","):
            entry = entry.strip()
            parts = entry.rsplit(" ", 1)
            if len(parts) != 2 or not parts[1].endswith("w"):
                continue
            url = parts[0].strip()
            try:
                width = int(parts[1].rstrip("w"))
            except ValueError:
                continue
            # 768 civarına yakın olanı seç (mobilde yeterli, bant genişliği dostu)
            score = abs(width - 768)
            if best is None or score < best[0]:
                best = (score, url)
        if best:
            return best[1]
    src_m = _IMG_SRC_RE.search(img_tag)
    return src_m.group(1) if src_m else None


def parse_news_html(html: str, limit: int = 10) -> list[NewsItem]:
    """Parse the listing page HTML into NewsItem objects."""
    items: list[NewsItem] = []
    for art_m in _ARTICLE_RE.finditer(html):
        block = art_m.group(0)
        inner = art_m.group(1)

        id_m = _ID_RE.search(block)
        post_id = id_m.group(1) if id_m else ""

        title_m = _TITLE_LINK_RE.search(inner)
        if not title_m:
            continue
        url = html_lib.unescape(title_m.group(1))
        title = _clean_text(title_m.group(2))
        if not title:
            continue

        image_url: str | None = None
        img_m = _IMAGE_RE.search(inner)
        if img_m:
            image_url = _best_image(img_m.group(0))

        date_m = _DATE_RE.search(inner)
        published_at = _parse_turkish_date(date_m.group(1)) if date_m else None

        excerpt = ""
        exc_m = _EXCERPT_RE.search(inner)
        if exc_m:
            excerpt = _clean_text(exc_m.group(1))

        items.append(
            NewsItem(
                id=post_id or url,
                title=title,
                summary=excerpt,
                url=url,
                image_url=image_url,
                published_at=published_at,
            )
        )

        if len(items) >= limit:
            break

    return items


# ---------------------------------------------------------------------------
# Fetcher
# ---------------------------------------------------------------------------


async def _fetch_remote_html() -> str:
    """Fetch the news listing page HTML from bitlis.bel.tr."""
    async with httpx.AsyncClient(
        timeout=FETCH_TIMEOUT_SECONDS,
        follow_redirects=True,
        headers=BROWSER_HEADERS,
    ) as client:
        response = await client.get(NEWS_URL)
        response.raise_for_status()
        return response.text


async def fetch_news(limit: int = 10, force_refresh: bool = False) -> list[dict[str, Any]]:
    """
    Return cached or freshly-scraped news from Bitlis Municipality.

    - Cache-first (Redis, 10 dk TTL).
    - On fetch/parse failure returns [] (caller handles fallback).
    """
    if not force_refresh:
        try:
            cached = await redis_client.get(CACHE_KEY)
            if cached:
                data = _json.loads(cached)
                return data[:limit]
        except Exception as exc:  # noqa: BLE001
            logger.warning("bitlis_news_cache_read_failed", exc_info=exc)

    try:
        html = await _fetch_remote_html()
    except httpx.HTTPError as exc:
        logger.warning("bitlis_news_fetch_failed: %s", exc)
        return []

    try:
        items = parse_news_html(html, limit=max(limit, 10))
    except Exception as exc:  # noqa: BLE001  — defensive: HTML shape may change
        logger.warning("bitlis_news_parse_failed", exc_info=exc)
        return []

    payload = [it.to_dict() for it in items]
    for entry in payload:
        original = entry.get("image_url")
        if original:
            entry["image_url"] = f"{IMAGE_PROXY_PATH}?u={quote(original, safe='')}"

    try:
        await redis_client.setex(
            CACHE_KEY, CACHE_TTL_SECONDS, _json.dumps(payload, ensure_ascii=False)
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("bitlis_news_cache_write_failed", exc_info=exc)

    return payload[:limit]
