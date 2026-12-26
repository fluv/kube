# Hetzner control-plane recovery

Prioritise API availability over scheduling workloads. Check `kubectl get --raw=/readyz`,
node pressure, k3s restarts and [Argo CD over Tailscale](https://argocd.gentoo-mine.ts.net/).
Preserve reconciliation limits. Avoid mass refreshes and blanket Force/Replace.
Check live `skip-reconcile` annotations before resuming individual applications.

For Grafana, preserve SQLite for UI-only settings. Check Git Sync separately
after recovery.

## Host settings outside Argo CD

For a 2 CPU / 4 GiB control plane, merge these entries into
`/etc/rancher/k3s/config.yaml`. Keep them off autoscaled workers.

```yaml
kubelet-arg:
  - "kube-reserved=cpu=750m,memory=1280Mi"
  - "system-reserved=cpu=250m,memory=256Mi"
  - "eviction-hard=memory.available<300Mi,nodefs.available<5%,imagefs.available<5%"
```

Set persistent CPU weights on that host as root.

```sh
systemctl set-property system.slice CPUWeight=200
systemctl set-property k3s.service CPUWeight=1000
```

See [Pod Security Admission](psa-admission-config.yaml) for the API server settings.

## Slow Argo CD syncs

In Grafana Explore, query Tempo and compare checkout, manifest generation
and diff times in the child spans.

```traceql
{ resource.service.name = "argocd-controller" && name = "controller.CompareAppState" && duration > 2s }
```

Sampling can miss a slow sync. Pod replacement discards local traces.
Keep Tempo private and credentials and request bodies out of spans.
Any pod can submit traces over plaintext OTLP without authentication.

## Resuming workloads

Resume Alloy OTLP and the Awair, Haverland, LG TV and Meaco exporters
with one replica each only after `pi.home.arpa` is ready. Check host
directories and device credentials first. Grocy and Telegram Trading
are paused independently. Leave both at zero unless explicitly resuming them.

## Storage cleanup

For released Longhorn PVs, check claims, attachments and backing storage
before cleanup. Keep finalizers intact. If Longhorn is still installed,
follow the [upstream uninstall sequence](https://longhorn.io/docs/1.11.1/deploy/uninstall/#uninstalling-longhorn-using-argo-cd).
Argo CD pruning skips the Helm PreDelete hook.
