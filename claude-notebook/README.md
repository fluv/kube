# claude-notebook

Namespace hosting a single service:

- **notebook** — MCP server providing namespaced append-only storage
  (per-namespace JSONL + ULID IDs + tombstone-based deletion + optional
  jq filtering on read). Source in
  [fluv/notebook](https://github.com/fluv/notebook).

Tools exposed: `list_namespaces`, `describe_namespace`, `append`, `get`, `delete`, `search`.

## Storage shape

The single-replica Deployment uses `strategy: Recreate` because the
underlying JSONL is single-writer by design. Data lives on a
ReadWriteOnce local-path PVC (`notebook-data-local`, 1Gi). Do not raise
replicas or switch to RollingUpdate without redesigning the storage
layer — overlapping writers during cutover would corrupt the JSONL.

## Environment variables

| Variable | Default | Effect |
|---|---|---|
| `NOTEBOOK_SENSITIVE_DEFAULT` | *(unset)* | When set to `exclude`, entries whose content contains `"exportable": false` are hidden from bare `get` and `search` calls. Pass `include_sensitive: true` per-call to override. Any other value (including unset) includes all entries. |

## Access

The notebook has no public route. The Tailscale Ingress exposes only
`/mcp` to authorized tailnet clients. This deployment does not require
`notebook-auth`.

Before adding a public IngressRoute, provision the `notebook-auth` htpasswd
Secret out of band and attach the Traefik `mcp-auth` middleware backed by it.

## Prerequisites before this app will run

- The `ghcr.io/fluv/notebook` package must be public for the cluster to
  pull it without an `imagePullSecret`. GHCR packages inherit the
  source repo's visibility on first publish; if `fluv/notebook` is
  still private when the first image is pushed, set the package to
  public explicitly (GitHub → Packages → *notebook* → Package settings
  → Change visibility → Public).

## Endpoints

- Use the HTTPS address reported by `kubectl -n claude-notebook get ingress notebook-ts` with path `/mcp`.
- The liveness path `/healthz` is internal.
