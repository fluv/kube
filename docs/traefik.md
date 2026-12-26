# Public HTTPS

Copy the [zkzhome route](../zkzhome/ingress.yaml) into the service’s app
and point DNS at the public load balancer. Omit `tls` for automatic issuance.
Keep port 80 open for HTTP-01. Test the hostname directly because a missing
certificate request produces neither an issuance error nor an expiry alert.

After node loss, restore the local Traefik volume or provision a fresh
claim for reissuance.

## MCP credentials

Use the Secret named in the service’s `mcp-auth.yaml`. Store one bcrypt
htpasswd entry under `auth` in the same namespace. For rotation, retain the
username and supply the entry through a protected mount. For Asda, run this in Bash.

```bash
set -eo pipefail
test -s /run/secrets/asda-mcp-auth
kubectl -n claude-asda-mcp create secret generic asda-mcp-auth \
  --from-file=auth=/run/secrets/asda-mcp-auth --dry-run=client -o yaml |
  kubectl apply --server-side -f -
```

Update saved connector credentials. Verify HTTP 401 on anonymous `/mcp`
requests and test an authenticated call. During lockout, keep the middleware
attached and restore the Secret from the credential store.
