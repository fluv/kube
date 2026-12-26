# Waitrose MCP

Provision [MCP authentication](../docs/traefik.md#mcp-credentials) separately
from `waitrose-credentials`. Set `WAITROSE_USERNAME` and `WAITROSE_PASSWORD`
in the latter and restart after rotation. Test an account tool such as
order lookup. Product search works anonymously.
