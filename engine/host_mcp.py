"""Project the existence of supported MCP labels from one explicit JSON file."""

import json


def configured_labels(path, labels):
    with path.open(encoding="utf-8") as stream:
        config = json.load(stream)
    if not isinstance(config, dict) or not isinstance(config.get("mcpServers"), dict):
        raise ValueError("expected a JSON object containing mcpServers")
    servers = config["mcpServers"]
    return {
        label for label in labels
        if label in servers and isinstance(servers[label], dict)
        and not servers[label].get("disabled", False)
        and any(isinstance(servers[label].get(key), str) and servers[label][key].strip()
                for key in ("command", "url"))
    }
