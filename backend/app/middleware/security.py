from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Injects a standard set of defensive HTTP security headers on every response.

    Protects against clickjacking, MIME-type sniffing, and similar
    browser-level attacks.  Lightweight — no request body inspection.

    Headers added:
      X-Content-Type-Options     nosniff          — prevent MIME sniffing
      X-Frame-Options            DENY             — block iframe embedding
      X-XSS-Protection           0                — disable legacy filter (modern
                                                    browsers use CSP instead;
                                                    the old filter can introduce bugs)
      Referrer-Policy            strict-origin-when-cross-origin
      Strict-Transport-Security  max-age=31536000  — HTTPS only, set when request
                                                    arrives over https
    """

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        response: Response = await call_next(request)
        h = response.headers
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("X-Frame-Options", "DENY")
        h.setdefault("X-XSS-Protection", "0")
        h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.url.scheme == "https":
            h.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )

        # Freshness directive for API traffic.
        #
        # Without this, Flutter Web + Chrome (and any CDN in front of us)
        # happily cache `/api/v1/announcements`-style responses for minutes
        # based on heuristics, which made admin-published changes look
        # broken. `no-cache` forces a revalidation on every request while
        # still allowing the browser to serve from cache with an ETag
        # (cheap). Static /media assets are intentionally skipped — those
        # are content-addressed (random filename per upload) so long
        # caching is actually what we want there.
        if request.url.path.startswith("/api/"):
            h["Cache-Control"] = "no-cache, no-store, must-revalidate"
            h["Pragma"] = "no-cache"
            h["Expires"] = "0"

        return response


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """
    Rejects requests whose declared Content-Length exceeds max_bytes.

    Defends against naive large-payload abuse (e.g., flooding with multi-MB
    JSON bodies) before the request even reaches FastAPI's validation layer.

    Upload endpoints (images, files) usually legitimately exceed the default
    JSON body limit. `upload_paths` is an allowlist of path prefixes that get
    the larger `upload_max_bytes` budget instead.

    Limitation: requests using chunked transfer encoding have no Content-Length
    header and bypass this check.  Enforce a body size limit at the reverse
    proxy (nginx/Caddy) in production to cover that gap.
    """

    def __init__(
        self,
        app,
        max_bytes: int,
        *,
        upload_paths: tuple[str, ...] = (),
        upload_max_bytes: int | None = None,
    ) -> None:
        super().__init__(app)
        self.max_bytes = max_bytes
        self.upload_paths = upload_paths
        self.upload_max_bytes = upload_max_bytes or max_bytes

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                declared = int(content_length)
            except ValueError:
                declared = 0  # malformed header — let FastAPI handle it downstream

            limit = self.max_bytes
            if self.upload_paths and any(
                request.url.path.startswith(p) for p in self.upload_paths
            ):
                limit = self.upload_max_bytes

            if declared > limit:
                limit_kb = limit // 1024
                return JSONResponse(
                    status_code=413,
                    content={
                        "success": False,
                        "message": (
                            f"Request body too large. "
                            f"Maximum allowed size is {limit_kb} KB."
                        ),
                        "error_code": "BAD_REQUEST",
                        "details": None,
                    },
                )

        return await call_next(request)
