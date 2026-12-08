# MCP NBP Data

[![CI](https://github.com/magi-c/MCP-NBP-data/actions/workflows/ci.yml/badge.svg)](https://github.com/magi-c/MCP-NBP-data/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![MCP SDK](https://img.shields.io/badge/MCP%20SDK-2.x-purple)

A [Model Context Protocol](https://modelcontextprotocol.io) server that gives AI assistants
(Claude Desktop, Cursor, VS Code and other MCP clients) live data from the
**National Bank of Poland (NBP)**: exchange rates, gold prices and currency conversion.

![Demo](docs/demo.gif)

Once connected, you can ask your assistant things like:

- *"What is today's mid rate for the euro?"*
- *"Convert 250 EUR to USD."*
- *"How did the Swiss franc move in November? Give me the min, max and mean."*
- *"How much did a gram of gold cost at the start of December?"*

The model calls the server's tools and answers from official NBP data instead of guessing
or relying on web search results.

## Features

### Tools

| Tool | What it does |
|---|---|
| `exchange_rate` | Mid rate of a currency in PLN (NBP table A), latest or for a given date |
| `rate_history` | Rates over a period (max 93 days) with min, max, mean and % change |
| `gold_price` | Price of 1 g of gold in PLN over a period (max 367 days) |
| `convert` | Converts an amount between any two currencies, PLN included, at the latest mid rate |

### Resource

| URI | Content |
|---|---|
| `nbp://table/A/latest` | The latest full NBP table A of mid exchange rates |

### Prompt

| Name | Purpose |
|---|---|
| `currency_report` | Template asking for a short report on a currency over a date range |

## Quick start

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/magi-c/MCP-NBP-data.git
cd MCP-NBP-data
uv sync
uv run mcp-nbp-data
```

The server uses the stdio transport by default, so it waits silently for MCP messages
on standard input. Stop it with `Ctrl+C`.

### Try it in MCP Inspector

```bash
npx @modelcontextprotocol/inspector uv run mcp-nbp-data
```

Connect to the server, then browse and run the tools, resource and prompt in the browser
(requires Node.js 18+).

### Connect to Claude Desktop

Add the server to `claude_desktop_config.json`, using the absolute path to your clone:

```json
{
  "mcpServers": {
    "nbp-data": {
      "command": "uv",
      "args": [
        "--directory",
        "C:\\path\\to\\MCP-NBP-data",
        "run",
        "mcp-nbp-data"
      ]
    }
  }
}
```

- The config file normally lives in `~/Library/Application Support/Claude/` (macOS) or
  `%APPDATA%\Claude\` (Windows). Builds of Claude Desktop installed as an MSIX package on
  Windows may keep it in a different folder: put the file next to the app's other data
  files (`Preferences`, `Local Storage`).
- If Claude cannot find `uv`, use the full path from `which uv` / `where uv` as `command`.
- Quit Claude Desktop completely and start it again. The server then appears under
  **+ → Connectors** in a new chat.

## Running over HTTP and in Docker

Set `MCP_TRANSPORT` to switch to the Streamable HTTP transport:

```bash
# macOS / Linux
MCP_TRANSPORT=streamable-http uv run mcp-nbp-data

# Windows (PowerShell)
$env:MCP_TRANSPORT="streamable-http"; uv run mcp-nbp-data
```

The server then listens at `http://127.0.0.1:8000/mcp`.

With Docker:

```bash
docker build -t mcp-nbp-data .
docker run --rm -p 8000:8000 mcp-nbp-data
```

| Variable | Default | Meaning |
|---|---|---|
| `MCP_TRANSPORT` | `stdio` | `stdio` or `streamable-http` |
| `HOST` | `127.0.0.1` | Bind address for HTTP (`0.0.0.0` in Docker) |
| `PORT` | `8000` | Port for HTTP |
| `NBP_DATA_CACHE` | `cache.db` | Path to the SQLite cache file |

## Architecture

```
MCP client (Claude Desktop, Inspector, ...)
        │  JSON-RPC over stdio or Streamable HTTP
        ▼
server.py   tools, resource and prompt; argument validation; error mapping
        │
        ▼
nbp.py      NBP API client: HTTP calls, response mapping, readable errors
        │
        ├──► cache.py   SQLite cache of API responses (1 hour TTL)
        └──► api.nbp.pl
```

| File | Responsibility |
|---|---|
| `src/mcp_nbp_data/server.py` | Defines the MCP tools, resource and prompt with `MCPServer`; picks the transport |
| `src/mcp_nbp_data/nbp.py` | Talks to the NBP API and turns its responses into clear, English-keyed dictionaries |
| `src/mcp_nbp_data/cache.py` | Key-value cache in SQLite with a time-to-live |

## Design decisions

- **Errors written for the model.** Expected problems (weekends and holidays without rates,
  date ranges over the API limit, network failures) are raised as `ToolError` with a clear
  message, so the assistant can correct its request instead of getting a generic failure.
- **Validation at the boundary.** Parameters are typed with Pydantic `Field` constraints
  (currency code pattern, date format, positive amounts). The same definitions produce the
  JSON Schema the model sees, and invalid arguments are rejected before any code runs.
- **Calculations in code, not in the model.** Conversions and statistics are computed in
  Python, so the numbers are deterministic.
- **Caching.** Models often repeat calls within one conversation; the SQLite cache makes
  repeated answers instant and reduces load on the NBP API.
- **Testable HTTP client.** The HTTP transport is injected, so tests replace it with a mock
  and never depend on the network or on today's rates.

## Testing

```bash
uv run pytest -v
```

The test suite runs a real MCP client connected to the server in memory, with the NBP API
mocked. It covers the happy paths, a date without published rates, a network failure and
a date range that is too long.

GitHub Actions runs the tests on Python 3.11, 3.12 and 3.13, then builds the Docker image,
starts it and checks that the server answers an MCP `initialize` request over HTTP.

## Limitations

- Only NBP table A (mid rates) is supported; buy and sell rates (table C) are not.
- NBP does not publish rates on weekends and public holidays.
- One request covers at most 93 days of exchange rates or 367 days of gold prices.
- The HTTP mode has no authentication, so it's meant for local use or a trusted network.

## Data source

Data comes from the public [NBP Web API](https://api.nbp.pl), which requires no API key.
This project is not affiliated with the National Bank of Poland.

## Tech stack

Python · MCP Python SDK 2.x · Pydantic · httpx2 · SQLite · pytest · uv · Docker · GitHub Actions
