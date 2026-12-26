This repository contains the configuration for my personal Kubernetes cluster.

I picked [k3s](https://k3s.io/) because it was light enough to share a VPS
with other services and portable enough to run on a Raspberry Pi.

## Getting this running

1. Install k3s with `--disable=coredns`. Keep Traefik enabled.
2. Run `kubectl apply -f kube/coredns/` for DNS.
3. Install [Argo CD](https://argo-cd.readthedocs.io/en/stable/getting_started/), then run `kubectl apply -f apps/apps.yaml`.

Keep [Argo CD](https://argocd.gentoo-mine.ts.net/) and Grafana private.
Anyone who can reach them has admin access.

## What’s outside Git

To restore [Mastodon](apps/mastodon.yaml), you’ll also need PostgreSQL
and Redis on the VPS, the media bucket in Google Cloud Storage and the
credentials for all three.

For workloads with `local-path` storage, back up the data before replacing
the node. A replacement pod on another node won’t have it.

See [control-plane recovery](docs/hetzner-recovery.md) and the
[network allocations](docs/network-allocations.md). There are separate
setup notes for [public HTTPS and MCP credentials](docs/traefik.md),
[Tailscale PAM](docs/tailscale-pam.md) and [UniFi logging](docs/unifi-syslog.md).
