"""Client for the National Bank of Poland API (https://api.nbp.pl)."""

from typing import Any
import httpx2 as httpx
from mcp_nbp_data.cache import Cache

BASE_URL = "https://api.nbp.pl/api"


class NBPError(Exception):
    """An error we will show to the model in a readable form."""


class NBPClient:
    def __init__(
        self,
        cache: Cache | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.cache = cache
        # in tests the transport is replaced with httpx.MockTransport
        self.http = httpx.AsyncClient(
            base_url=BASE_URL,
            transport=transport,
            timeout=10.0,
            headers={"Accept": "application/json"},
        )

    async def _get(self, path: str) -> Any:
        if self.cache and (hit := self.cache.get(path)) is not None:
            return hit
        try:
            response = await self.http.get(path, params={"format": "json"})
        except httpx.HTTPError as e:
            raise NBPError(f"Could not connect to the NBP API ({type(e).__name__}).")
        if response.status_code == 404:
            raise NBPError(
                "No data for these parameters. NBP does not publish rates "
                "on weekends and public holidays - try a different date."
            )
        if response.status_code == 400:
            raise NBPError(f"Invalid request: {response.text.strip()}")
        response.raise_for_status()
        data = response.json()
        if self.cache:
            self.cache.set(path, data)
        return data

    async def rate(self, code: str, date: str | None = None) -> dict:
        path = f"/exchangerates/rates/A/{code}/" + (f"{date}/" if date else "")
        payload = await self._get(path)
        rate = payload["rates"][0]
        return {
            "currency": payload["code"],
            "name": payload["currency"],
            "date": rate["effectiveDate"],
            "mid_rate_pln": rate["mid"],
        }

    async def history(self, code: str, start: str, end: str) -> list[dict]:
        payload = await self._get(f"/exchangerates/rates/A/{code}/{start}/{end}/")
        return [{"date": r["effectiveDate"], "rate": r["mid"]} for r in payload["rates"]]

    async def gold(self, start: str, end: str) -> list[dict]:
        payload = await self._get(f"/cenyzlota/{start}/{end}/")
        return [{"date": r["data"], "price_pln_per_gram": r["cena"]} for r in payload]

    async def table(self) -> dict:
        payload = await self._get("/exchangerates/tables/A/")
        table = payload[0]
        return {
            "date": table["effectiveDate"],
            "rates": {r["code"]: r["mid"] for r in table["rates"]},
        }
