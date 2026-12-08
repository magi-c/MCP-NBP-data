"""MCP server that gives AI assistants access to NBP data."""
import os
import statistics
from datetime import date
from typing import Annotated
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
from mcp_nbp_data.cache import Cache
from mcp_nbp_data.nbp import NBPClient, NBPError

mcp = MCPServer(
    "nbp-data",
    instructions="Exchange rates and gold prices from the National Bank of Poland.",
)
nbp = NBPClient(cache=Cache(os.getenv("NBP_DATA_CACHE", "cache.db")))

CurrencyCode = Annotated[
    str,
    Field(pattern=r"^[A-Za-z]{3}$", description="ISO 4217 code, e.g. EUR, USD, CHF"),
]
Date = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="Date in YYYY-MM-DD format")]


def _check_range(start: str, end: str, max_days: int) -> None:
    try:
        d_start, d_end = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        raise ToolError("Dates must use the YYYY-MM-DD format.")
    if d_start > d_end:
        raise ToolError("'start' must be earlier than 'end'.")
    if (d_end - d_start).days > max_days:
        raise ToolError(f"NBP returns at most {max_days} days per request.")


# ---------- TOOLS: actions the model can call ----------
@mcp.tool()
async def exchange_rate(code: CurrencyCode, date: Date | None = None) -> dict:
    """Mid exchange rate of a currency in PLN (NBP table A). Without a date, returns the latest rate."""
    try:
        return await nbp.rate(code.upper(), date)
    except NBPError as e:
        raise ToolError(str(e))
    
@mcp.tool()
async def rate_history(code: CurrencyCode, start: Date, end: Date) -> dict:
    """Exchange rates of a currency over a period (max 93 days) with statistics."""
    _check_range(start, end, 93)
    try:
        rates = await nbp.history(code.upper(), start, end)
    except NBPError as e:
        raise ToolError(str(e))
    values = [r["rate"] for r in rates]
    return {
        "currency": code.upper(),
        "rates": rates,
        "min": min(values),
        "max": max(values),
        "mean": round(statistics.mean(values), 4),
        "change_pct": round((values[-1] / values[0] - 1) * 100, 2),
    }


@mcp.tool()
async def gold_price(start: Date, end: Date) -> list[dict]:
    """Price of 1 g of gold (1000 fineness) in PLN over a period (max 367 days)."""
    _check_range(start, end, 367)
    try:
        return await nbp.gold(start, end)
    except NBPError as e:
        raise ToolError(str(e))


@mcp.tool()
async def convert(
    amount: Annotated[float, Field(gt=0, description="Amount to convert")],
    from_currency: CurrencyCode,
    to_currency: CurrencyCode,
) -> dict:
    """Converts an amount between currencies (PLN included) at the latest NBP mid rate."""
    async def rate_in_pln(code: str) -> float:
        if code == "PLN":
            return 1.0
        return (await nbp.rate(code))["mid_rate_pln"]

    src, dst = from_currency.upper(), to_currency.upper()
    try:
        result = amount * await rate_in_pln(src) / await rate_in_pln(dst)
    except NBPError as e:
        raise ToolError(str(e))
    return {"amount": amount, "from": src, "to": dst, "result": round(result, 2)}


# ---------- RESOURCES: data the client can attach as context ----------

@mcp.resource("nbp://table/A/latest", mime_type="text/plain")
async def latest_table() -> str:
    """The latest NBP table A of mid exchange rates."""
    table = await nbp.table()
    lines = [f"{code}: {rate}" for code, rate in table["rates"].items()]
    return f"NBP table A of {table['date']}\n" + "\n".join(lines)


# ---------- PROMPTS: ready-made templates for the user ----------

@mcp.prompt()
def currency_report(code: str, start: str, end: str) -> str:
    """Template asking for a report on how a currency's rate changed."""
    return (
        f"Prepare a short report on the {code.upper()} rate from {start} to {end}. "
        "Use the rate_history tool, give the min, max, mean and percentage "
        "change, and finish with one sentence of interpretation."
    )


def main() -> None:
    transport = os.getenv("MCP_TRANSPORT", "stdio")
    if transport == "streamable-http":
        mcp.run(
            transport="streamable-http",
            host=os.getenv("HOST", "127.0.0.1"),
            port=int(os.getenv("PORT", "8000")),
        )
    else:
        mcp.run()


if __name__ == "__main__":
    main()
