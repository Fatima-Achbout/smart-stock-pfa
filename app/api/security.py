"""Sécurité API : authentification par clé (comparaison à temps constant),
rate limiting en mémoire, en-têtes de sécurité.

Pourquoi hmac.compare_digest : une comparaison naïve de chaînes fuit le secret
par canal temporel (timing attack).
"""

from __future__ import annotations

import hmac
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyHeader

from app.config import Settings, get_settings

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(
    api_key: str | None = Depends(_api_key_header),
    settings: Settings = Depends(get_settings),
) -> str:
    """Dépendance FastAPI : refuse toute requête sans clé valide."""
    expected = settings.api_key.get_secret_value()
    if api_key is None or not hmac.compare_digest(api_key.encode(), expected.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clé API manquante ou invalide",
        )
    return api_key


class RateLimiter:
    """Fenêtre glissante par client (clé API ou IP). En production multi-instance,
    remplacer par Redis — l'interface reste identique (OCP)."""

    def __init__(self, max_per_minute: int) -> None:
        self._max = max_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, client_id: str) -> bool:
        now = time.monotonic()
        window = self._hits[client_id]
        while window and now - window[0] > 60.0:
            window.popleft()
        if len(window) >= self._max:
            return False
        window.append(now)
        return True


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


async def security_headers_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
    response = await call_next(request)
    for key, value in SECURITY_HEADERS.items():
        response.headers[key] = value
    return response
