# Public HTTPS with Traefik

K3s installs Traefik. The [HelmChartConfig](../kube/traefik/helmchartconfig.yaml)
sets the public HTTP redirect and the Let's Encrypt resolver once for the cluster.
The Tailscale operator handles private Ingresses separately.

## Publish a site

Put an [IngressRoute](../zkzhome/ingressroute.yaml) in the same namespace as
the Service. Set the host, Service name and Service port. Point DNS at the public
load balancer and keep ports 80 and 443 reachable. Traefik answers HTTP-01 on
port 80 and redirects other HTTP traffic to HTTPS. The websecure entrypoint
supplies TLS and the resolver. Omit the route's `tls` block because even an
empty block overrides those defaults.

For protected paths, attach the namespace's Basic Auth middleware to each
protected rule. The [printer](../claude-printer-mcp/printer-mcp-ingressroute.yaml)
shows how to keep document links separate. Match a path and its slash-prefixed
descendants explicitly to avoid matching unrelated paths with a common prefix.
The Argo CD public route exposes only its webhook. The notebook stays private.

## Certificate storage and recovery

Traefik stores the account and private keys in `/data/acme.json` on its
local-path PVC. Keep this file private and preserve the volume across upgrades.
A single replica with Recreate avoids overlapping writers. Traefik upgrades
briefly interrupt public access. Loss of the node-local volume requires recovery
or fresh issuance, which is subject to Let's Encrypt rate limits.

During cutover Argo CD reconciles apps independently. HTTPS may be unavailable
until Traefik issues new certificates. Check the HTTP redirect, certificate,
webhook path restrictions and MCP authentication after sync. A paused backend
can return 503. Traefik expiry alerts cover loaded certificates only. Check
Traefik logs for initial issuance failures.

Mastodon remains manually synced. Its upstream chart generates the web and
streaming Ingress rules and uses the same websecure resolver. The Prometheus
chart manages its admission
webhook certificate internally. The existing TF2 Ingress is managed separately
and loses cert-manager renewal when this change lands.

Revert the cutover commit to restore the old manifests. Preserve the ACME
volume if the Traefik configuration is rolled back.
