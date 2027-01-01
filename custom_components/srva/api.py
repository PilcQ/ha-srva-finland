"""Client for the public Oma riista SRVA export."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import aiohttp

from .const import API_URL

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=60, sock_connect=10)
RETRY_DELAY = 5.0


class SrvaError(Exception):
    """The SRVA export could not be fetched or understood."""


class SrvaClient:
    """Fetch one calendar year of approved SRVA traffic and railway accidents."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def async_year(self, year: int) -> list[dict[str, Any]]:
        """Return every published accident of a calendar year."""
        last_error = ""
        for attempt in range(2):
            try:
                async with self._session.get(
                    API_URL,
                    params={"calendarYear": str(year)},
                    timeout=TIMEOUT,
                    headers={"Accept": "application/json"},
                ) as resp:
                    resp.raise_for_status()
                    data = await asyncio.to_thread(json.loads, await resp.read())
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                last_error = (
                    f"HTTP {err.status}"
                    if isinstance(err, aiohttp.ClientResponseError)
                    else type(err).__name__
                )
                _LOGGER.debug(
                    "SRVA fetch for %s failed (attempt %s): %s", year, attempt + 1, last_error
                )
                if attempt == 0:
                    await asyncio.sleep(RETRY_DELAY)
                continue
            if not isinstance(data, list):
                raise SrvaError(f"unexpected response type {type(data).__name__}")
            return data
        raise SrvaError(last_error)
