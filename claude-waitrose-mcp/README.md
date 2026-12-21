# claude-waitrose-mcp

Namespace hosting a single service:

- **waitrose-mcp** — MCP server exposing Waitrose product search and
  (once credentials are supplied) authenticated tools. Source in
  [fluv/waitrose-mcp](https://github.com/fluv/waitrose-mcp).

Tools exposed: `search_products`, `browse_products`,
`get_products_by_line_numbers`, `get_promotion_products`. Authenticated
tools (trolley, orders, slots) activate automatically when the server logs
in via `WAITROSE_USERNAME` / `WAITROSE_PASSWORD` at startup.

## Ingress auth

The ingress uses Traefik’s `mcp-auth` middleware (matching `claude-grocy` and
`claude-vestibule`). All paths — including `/healthz` — require credentials.
Kubernetes readiness/liveness probes are unaffected because they hit the pod
directly via the service IP, not through the ingress.

## Secrets (created out-of-band by Douglas)

Two Secrets in the `claude-waitrose-mcp` namespace. Neither is committed to
this repo.

**`basic-auth`** — Traefik Basic Auth credential:

```bash
htpasswd -c -B /tmp/claude/auth claude
# enter the desired password at the prompt
kubectl -n claude-waitrose-mcp create secret generic basic-auth \
  --from-file=auth=/tmp/claude/auth
rm /tmp/claude/auth
```

After creation, update the saved credentials in the claude.ai MCP
integrations console for the Waitrose connector.

**`waitrose-credentials`** — Waitrose account for authenticated tools:

```bash
kubectl -n claude-waitrose-mcp create secret generic waitrose-credentials \
  --from-literal=WAITROSE_USERNAME='<email>' \
  --from-literal=WAITROSE_PASSWORD='<password>'
```

The pod picks these up via `envFrom` and logs in at startup. Pod logs will
show `[INIT] Authenticated as <email>` on success.

## Lock-out recovery

Keep `mcp-auth` attached to the IngressRoute. Traefik's public entrypoint
handles the HTTP-to-HTTPS redirect. If Traefik cannot load the Secret, the
router may be unavailable. Check the Traefik logs and the `mcp-auth`
reference in `claude-waitrose-mcp`.

Restore the namespace’s `basic-auth` Secret from the credential store.
For a missing Secret, use the creation instructions above. For an existing
Secret, replace its single `auth` entry with the correct htpasswd data
through the same out-of-band process. Update the connector if credentials
changed. Verify that anonymous HTTPS requests to `/mcp` receive a 401
challenge and the authenticated connector works.

## Prerequisites before this app will run

The `ghcr.io/fluv/waitrose-mcp` package must be public for the cluster to
pull it without an `imagePullSecret`. GHCR packages inherit the source
repository's visibility on first publish; if the `fluv/waitrose-mcp`
repo is still private when the first image is pushed, the package needs
to be set to public explicitly (GitHub → Packages → *waitrose-mcp* →
Package settings → Change visibility → Public). Same pattern as
`claude-grocy`, `claude-vestibule`.

## Endpoints

- `https://waitrose.mcp.k3s.fluv.net/mcp` — MCP streamable HTTP endpoint
- `https://waitrose.mcp.k3s.fluv.net/healthz` — liveness endpoint

## Why `claude-waitrose-mcp` (namespace)

The `claude` Argo CD project permits destinations in namespaces matching
`claude` or `claude-*`. Naming the namespace `claude-waitrose-mcp` keeps
the app under that project without widening its destination allowlist.
