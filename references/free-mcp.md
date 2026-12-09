# Optional no-registration MCP sources

The offline example runs independently of MCP. The [generic MCP template](../config/free-mcp.example.json) lists optional network tools. Copy the needed server definitions into the user configuration of a stdio-capable MCP host. These launches use `uvx` and fetch packages on first run.

| Source | Use | Upstream |
| --- | --- | --- |
| SEC EDGAR | U.S. public filings. Set the contact User-Agent to an organization and reachable contact address in your own host settings. SEC fair-access rules apply. | [Server](https://pypi.org/project/sec-edgar-mcp/1.1.0/), [SEC APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) |
| Yahoo Finance | Aggregated public quote lookup. Confirm date, session, exchange, currency and adjustment basis. | [Server](https://pypi.org/project/mcp-server-yfinance/0.1.0a0/) |
| Fetch | Retrieve a public document for reading. Preserve the original URL. | [Server](https://pypi.org/project/mcp-server-fetch/2026.12.5/) |
| AKShare | AKTools exposes selected public China-market datasets over MCP. Endpoint coverage and availability can change. | [Upstream instructions](https://github.com/akfamily/akshare/blob/main/docs/mcp.md) |
| DuckDuckGo | Optional public web search. Add the entry below when useful. | [Server](https://pypi.org/project/duckduckgo-mcp-server/) |

Optional member inside `mcpServers`:

```json
"duckduckgo": {
  "command": "uvx",
  "args": ["duckduckgo-mcp-server"]
}
```

```sh
python3 nl.py sources discover --mcp-config config/free-mcp.example.json
```

Discovery reads an explicitly supplied file and reports the presence of a launch command or URL for known names. It does not start the tools, test their credentials or verify that the host can reach them. Terms and rate limits vary across upstream sources.
