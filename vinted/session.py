import base64
import importlib
import json
import logging
import time
from typing import Any

from vinted.constants import DEFAULT_HEADERS, SESSION_COOKIE_NAME, VINTED_BASE_URL

AsyncSession = importlib.import_module("curl_cffi.requests").AsyncSession

logger = logging.getLogger(__name__)


class VintedSession:
    def __init__(self):
        self._session: Any = None
        self._cookie_value: str | None = None

    async def initialize(self) -> None:
        logger.info("Initializing Vinted session...")
        if self._session is None:
            self._session = AsyncSession(impersonate="chrome")
        session = self._session
        assert session is not None
        response = await session.head(VINTED_BASE_URL, headers=DEFAULT_HEADERS)
        self._cookie_value = response.cookies.get(SESSION_COOKIE_NAME)
        logger.info(f"Session initialized — cookie: {'obtained' if self._cookie_value else 'MISSING'}")

    def _decode_jwt_payload(self, token: str) -> dict:
        parts = token.split(".")
        if len(parts) != 3:
            return {}
        payload = parts[1]
        payload += "=" * ((4 - len(payload) % 4) % 4)
        try:
            decoded = base64.b64decode(payload).decode("utf-8")
            return json.loads(decoded)
        except Exception:
            return {}

    def is_expired(self) -> bool:
        if not self._cookie_value:
            return True

        payload = self._decode_jwt_payload(self._cookie_value)
        exp = payload.get("exp")
        if not isinstance(exp, (int, float)):
            return True
        return time.time() >= exp

    async def refresh(self) -> None:
        logger.info("Refreshing Vinted session cookie...")
        if self._session is None:
            self._session = AsyncSession(impersonate="chrome")
        session = self._session
        assert session is not None
        response = await session.head(VINTED_BASE_URL, headers=DEFAULT_HEADERS)
        self._cookie_value = response.cookies.get(SESSION_COOKIE_NAME)

    async def get(self, url: str, params: dict | None = None) -> dict:
        if self._session is None or self._cookie_value is None:
            await self.initialize()

        if self.is_expired():
            await self.refresh()

        assert self._session is not None
        response = await self._session.get(
            url,
            params=params,
            headers=DEFAULT_HEADERS,
            cookies={SESSION_COOKIE_NAME: self._cookie_value or ""},
        )
        if response.status_code in (401, 403):
            logger.warning(f"Got {response.status_code} from Vinted — refreshing and retrying")
            await self.refresh()
            response = await self._session.get(
                url,
                params=params,
                headers=DEFAULT_HEADERS,
                cookies={SESSION_COOKIE_NAME: self._cookie_value or ""},
            )
        return response.json()
