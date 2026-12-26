# Vestibule

Prepare `vestibule-config` outside Git using `example.yaml` in the Vestibule
repo. Include `mcp.tool_name` for each exposed endpoint. Store the YAML under
`config.yaml` and provision [MCP authentication](../docs/traefik.md#mcp-credentials).

After config changes, restart `vestibule` and wait for readiness before
restarting `vestibule-mcp`. The tool manifest loads only at startup.
