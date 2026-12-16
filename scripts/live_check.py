"""Check the real Oma riista SRVA export still answers the way the integration expects.

Run in CI (weekly and on pushes): python scripts/live_check.py
"""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
import sys

import aiohttp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from custom_components.srva.api import SrvaClient
from custom_components.srva.const import EVENT_TYPES, SPECIES
from custom_components.srva.model import parse


async def main() -> None:
    year = date.today().year
    async with aiohttp.ClientSession() as session:
        raw = await SrvaClient(session).async_year(year)
        if len(raw) < 50:
            raw += await SrvaClient(session).async_year(year - 1)
    assert len(raw) >= 50, f"only {len(raw)} accidents"
    parsed = [parse(r) for r in raw]
    ok = [a for a in parsed if a is not None]
    assert len(ok) >= 0.99 * len(raw), f"{len(raw) - len(ok)} of {len(raw)} could not be parsed"
    for acc in ok:
        assert 59.3 < acc.latitude < 70.2 and 19.0 < acc.longitude < 31.7, f"outside Finland: {acc}"
    unknown_species = {a.species_code for a in ok} - set(SPECIES)
    unknown_types = {a.event_type for a in ok} - set(EVENT_TYPES)
    assert not unknown_types, f"new event types: {unknown_types}"
    if unknown_species:
        print(f"::warning::new species codes: {unknown_species}")
    newest = max(ok, key=lambda a: a.time)
    print(f"{len(ok)} accidents, newest {newest.time.isoformat()} {newest.species_key}")


if __name__ == "__main__":
    asyncio.run(main())
