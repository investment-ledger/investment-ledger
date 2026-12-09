"""Public source catalog and explicit MCP configuration discovery."""

from .host_mcp import configured_labels

PROVIDERS = {
    "sec-edgar": ("SEC EDGAR", "US company filings"),
    "yfinance": ("Yahoo Finance", "aggregated historical quotes"),
    "fetch": ("Fetch", "public web documents"),
    "akshare": ("AKShare via AKTools", "China market datasets"),
    "duckduckgo": ("DuckDuckGo", "optional public web search"),
}


def discover(config=None):
    labels = configured_labels(config, PROVIDERS) if config is not None else set()
    return {
        "mode": "offline configuration inventory",
        "sources": [
            {"id": key, "name": name, "role": role,
             "status": "listed_in_config" if key in labels else "catalog_only"}
            for key, (name, role) in PROVIDERS.items()
        ],
    }
