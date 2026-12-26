# Playwright MCP

After image upgrades, test [authentication](../docs/traefik.md#mcp-credentials),
navigate, wait ten seconds and take a snapshot in the same session.
A blank page can indicate lost session state. Use at most one replica because
browser contexts are in memory. The heartbeat patch accommodates clients
that omit the persistent SSE stream.
