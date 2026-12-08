"""Server tests: a mocked NBP API + an in-memory MCP client."""

from asyncio import tools
import json

import httpx2 as httpx
import pytest
from mcp import Client

from mcp_nbp_data import server
from mcp_nbp_data.nbp import NBPClient

# Sample responses in the NBP API format
RESPONSES = {
    "/api/exchangerates/rates/A/EUR/": {
        "table": "A", "currency": "euro", "code": "EUR",
        "rates": [{"no": "235/A/NBP/2026", "effectiveDate": "2026-12-04", "mid": 4.2512}],
    },
    "/api/exchangerates/rates/A/USD/": {
        "table": "A", "currency": "dolar amerykański", "code": "USD",
        "rates": [{"no": "235/A/NBP/2026", "effectiveDate": "2026-12-04", "mid": 3.6420}],
    },
    "/api/exchangerates/rates/A/EUR/2026-12-01/2026-12-03/": {
        "table": "A", "currency": "euro", "code": "EUR",
        "rates": [
            {"no": "232/A/NBP/2026", "effectiveDate": "2026-12-01", "mid": 4.2000},
            {"no": "233/A/NBP/2026", "effectiveDate": "2026-12-02", "mid": 4.2300},
            {"no": "234/A/NBP/2026", "effectiveDate": "2026-12-03", "mid": 4.2420},
        ],
    },
}

def fake_nbp(request: httpx.Request) -> httpx.Response:
    data = RESPONSES.get(request.url.path)
    if data is None:
        return httpx.Response(404, text="404 NotFound - Not Found - Brak danych")
    return httpx.Response(200, json=data)

@pytest.fixture
def anyio_backend():
    return "asyncio"

@pytest.fixture(autouse=True)
def mock_nbp(monkeypatch):
    client = NBPClient(cache=None, transport=httpx.MockTransport(fake_nbp))
    monkeypatch.setattr(server, "nbp", client)

@pytest.mark.anyio
async def test_list_tools():
    async with Client(server.mcp) as client:
        tools = await client.list_tools()
    names = {t.name for t in tools.tools}
    assert names == {"exchange_rate", "rate_history", "gold_price", "convert"}

@pytest.mark.anyio
async def test_exchange_rate():
    async with Client(server.mcp) as client:
        result = await client.call_tool("exchange_rate", {"code": "eur"})
    assert not result.is_error
    data = json.loads(result.content[0].text)
    assert data["currency"] == "EUR"
    assert data["mid_rate_pln"] == 4.2512

@pytest.mark.anyio
async def test_history_with_statistics():
    args = {"code": "EUR", "start": "2026-12-01", "end": "2026-12-03"}
    async with Client(server.mcp) as client:
        result = await client.call_tool("rate_history", args)
    data = json.loads(result.content[0].text)
    assert data["min"] == 4.2 and data["max"] == 4.242
    assert data["change_pct"] == 1.0

@pytest.mark.anyio
async def test_convert_eur_to_usd():
    args = {"amount": 100, "from_currency": "EUR", "to_currency": "USD"}
    async with Client(server.mcp) as client:
        result = await client.call_tool("convert", args)
    assert json.loads(result.content[0].text)["result"] == 116.73

@pytest.mark.anyio
async def test_missing_rate_returns_readable_error():
    async with Client(server.mcp) as client:
        result = await client.call_tool("exchange_rate", {"code": "EUR", "date": "2026-12-06"})
    assert result.is_error
    assert "weekends" in result.content[0].text

@pytest.mark.anyio
async def test_network_failure(monkeypatch):
    def failure(request):
        raise httpx.ConnectError("no network")
    broken = NBPClient(cache=None, transport=httpx.MockTransport(failure))
    monkeypatch.setattr(server, "nbp", broken)
    async with Client(server.mcp) as client:
        result = await client.call_tool("exchange_rate", {"code": "EUR"})
    assert result.is_error
    assert "connect" in result.content[0].text

@pytest.mark.anyio
async def test_range_too_long():
    args = {"code": "EUR", "start": "2026-01-01", "end": "2026-12-01"}
    async with Client(server.mcp) as client:
        result = await client.call_tool("rate_history", args)
    assert result.is_error
    assert "93" in result.content[0].text