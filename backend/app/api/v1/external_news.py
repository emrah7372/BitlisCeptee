"""
Public endpoints: Bitlis Belediyesi haberleri + görsel proxy.

- /external/bitlis-news     : haber listesi (JSON, 10 dk cache)
- /external/bitlis-image    : görsel proxy (CORS bypass, yalnızca bitlis.bel.tr)
"""
from __future__ import annotations

import logging
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import Response

from app.services.bitlis_news_service import (
    BROWSER_HEADERS,
    FETCH_TIMEOUT_SECONDS,
    fetch_news,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/external", tags=["external"])

ALLOWED_IMAGE_HOSTS = {"bitlis.bel.tr", "www.bitlis.bel.tr"}
IMAGE_BROWSER_CACHE_SECONDS = 24 * 60 * 60  # 1 gün


@router.get("/bitlis-news", summary="Bitlis Belediyesi resmi haberleri")
async def get_bitlis_news(
    limit: int = Query(default=10, ge=1, le=20),
    refresh: bool = Query(default=False, description="Cache'i atla, taze çek"),
) -> dict:
    """
    bitlis.bel.tr'den alınan güncel haberler. Backend'de 10 dk Redis cache.
    Her kayıt resmi siteye yönlendiren `url` içerir; görseller `image_url`
    alanında proxy URL'leri olarak döner (CORS çözümü).
    """
    items = await fetch_news(limit=limit, force_refresh=refresh)
    return {
        "source": "bitlis.bel.tr",
        "count": len(items),
        "items": items,
    }


@router.get(
    "/bitlis-image",
    summary="bitlis.bel.tr görsel proxy",
    response_class=Response,
)
async def proxy_bitlis_image(
    u: str = Query(..., description="Hedef görsel URL'i (bitlis.bel.tr)"),
) -> Response:
    """
    Aynı origin'den görsel sunmak için proxy. SSRF koruması: yalnızca
    bitlis.bel.tr host'u ve https şeması kabul edilir.
    """
    parsed = urlparse(u)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_IMAGE_HOSTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only https://bitlis.bel.tr images are allowed.",
        )

    try:
        async with httpx.AsyncClient(
            timeout=FETCH_TIMEOUT_SECONDS,
            follow_redirects=True,
            headers=BROWSER_HEADERS,
        ) as client:
            upstream = await client.get(u)
            upstream.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("bitlis_image_proxy_failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Upstream image fetch failed.",
        )

    content_type = upstream.headers.get("content-type", "image/jpeg")
    if not content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Upstream did not return an image.",
        )

    return Response(
        content=upstream.content,
        media_type=content_type,
        headers={
            "Cache-Control": f"public, max-age={IMAGE_BROWSER_CACHE_SECONDS}",
        },
    )
