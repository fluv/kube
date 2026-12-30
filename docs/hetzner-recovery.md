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

## Hand over DNS to k3s

The recovery cluster already has a bundled CoreDNS Deployment. On older
installations check every server for `--disable=coredns` or its config-file
equivalent. Enable bundled DNS and restart affected servers before retiring
the DaemonSet. With one bundled replica, DNS can be unavailable during pod
replacement or a node outage. We accept that trade-off for this cluster.

1. Keep the DaemonSet running. Verify the bundled Deployment is ready and
   its pod is an endpoint of `kube-system/kube-dns`. Check that the Service
   uses `internalTrafficPolicy: Cluster`. From each node's pod network,
   query both the bundled pod IP and Service IP over UDP and TCP for
   `kubernetes.default.svc.cluster.local.` and `saraneth.`. Compare the latter
   with the intended PostgreSQL and Redis host for Mastodon. Preserve that
   mapping across rebuilds. If it is missing, configure it in DNS before
   proceeding. Fresh installs also need this record before restoring Mastodon.
2. Before merging the manifest removal, verify live `Prune=false` and k3s
   ownership on the Service, ConfigMap, ServiceAccount, ClusterRole and
   ClusterRoleBinding. Record their UIDs. Check `Prune=confirm` on the
   DaemonSet. Schedule the merge when an operator can confirm pruning.
3. After Argo CD sees the removal, check pending deletions and approve only
   the DaemonSet prune. Keep all five shared objects. Check their UIDs and
   repeat the DNS queries. If resolution fails, restore the DaemonSet from
   the prior revision with cluster-wide routing.
4. Once the five objects are absent from desired state, remove their
   `argocd.argoproj.io/tracking-id` annotations, verify detachment, then
   remove their temporary `argocd.argoproj.io/sync-options` annotations.
   Preserve the k3s annotations and check the DNS records again.
