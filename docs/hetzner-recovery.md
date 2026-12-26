# Hetzner control-plane recovery (18 December 2026)

The current control plane is `hetz-m-4gb-hel1`, a 2 CPU / 4 GiB k3s server.
The historical two-node topology described elsewhere in this repository is not
currently available. Kubernetes API stability takes precedence over scheduling
application workloads; Pending pods are expected on this node.

Argo CD is available at https://argocd.gentoo-mine.ts.net/ through the Tailscale
operator. The existing Helm ingress configuration terminates TLS at Tailscale and
uses the HTTP Argo backend (`server.insecure=true`). Tailnet access is the
security boundary, as specified by the existing authentication configuration.

## State encoded in Git

- Argo CD manifest generation and Git remote lookups are limited to one at a
  time; the application controller uses two status workers and one operation
  worker. Unbounded recovery work caused CPU, memory and I/O contention.
- The Argo components already use `cluster-critical` in Git. Redis now has the
  recovery requests (10m CPU / 32Mi memory) and limits (200m / 128Mi).
- Tailscale's operator now uses `cluster-critical` rather than `cluster-low`.
- During single-node recovery the descheduler was suspended because its
  high-priority 500m CPU reservation preempted Argo. The resumed CronJob
  uses cluster-low priority and a 240-second start deadline. To pause it
  in Git set suspend to true. To resume with chart 0.37.0 use the string
  "false" so Helm emits an explicit false in the CronJob.
- The hcloud cloud-controller-manager has zero replicas until its `hcloud`
  secret is available. Creating credentials does not automatically resume it.
- Botsnack has zero replicas until its image is rebuilt. Two 2.85 GB compressed
  layers caused repeated interrupted unpack attempts and retained approximately
  24 GB under abandoned temporary containerd leases. Do not resume it merely
  because disk pressure has cleared.
- Longhorn's Application, StorageClass, settings, disk tagger, monitoring and
  recovery permissions are removed. All former Longhorn storage references now
  explicitly use `local-path`. Existing claims are empty, as confirmed by the
  cluster owner; the new standalone claim names end in `-local` so Argo can create
  them without attempting to mutate immutable storage classes. There is no data
  migration or backup requirement for these discarded fresh-cluster volumes.

## Handoff after merge

The branch does not change Applications to track an unmerged branch. After these
changes reach `main`, sync the `apps` parent first and verify the child Application
specifications reflect this configuration. The Argo CD Application itself has no
automated sync policy: selectively sync its ConfigMap/Redis and other changed
resources, then restart repo/controller pods if their environment has not loaded
the concurrency settings. Do not use Force/Replace across the entire app.

Emergency `argocd.argoproj.io/skip-reconcile=true` annotations currently pause
`botsnack`, `descheduler`, `hcloud-cloud-controller-manager`, `tailscale-operator`
and `longhorn`. These annotations are deliberately not desired state in Git.
Only remove each annotation once its updated Application configuration has reached
the cluster. Then allow targeted reconciliation; a mass sync is unnecessary.
Longhorn stays paused until the retirement sequence below is complete. The monitor
must not resume it.

The bootstrap Argo deployments used a different immutable selector from the Helm
chart. The server was recreated from Git while retaining its old pod until the
replacement was ready, then the orphan ReplicaSets were removed. Other bootstrap
components may need the same targeted migration. Never force-replace all Argo
resources to resolve one selector mismatch.

## Node configuration (outside Argo CD)

Merge these entries into `/etc/rancher/k3s/config.yaml` on this control-plane
server, preserving its networking, datastore and credential settings:

```yaml
kubelet-arg:
  - "kube-reserved=cpu=750m,memory=1280Mi"
  - "system-reserved=cpu=250m,memory=256Mi"
  - "eviction-hard=memory.available<300Mi,nodefs.available<5%,imagefs.available<5%"
```

These settings are already applied and leave approximately one CPU and 1.93 GiB
allocatable to pods. They are specific to this small control-plane node; do not
copy them into the autoscaler's worker cloud-init template.

Runtime-only systemd CPU weights were set to `system.slice=200` and
`k3s.service=1000`. They are not persistent across reboot. To retain them, an
administrator can run `systemctl set-property system.slice CPUWeight=200` and
`systemctl set-property k3s.service CPUWeight=1000` on this node (without
`--runtime`). No k3s restart is needed for CPU weights. Git cannot apply host
configuration; these instructions record the settings without pretending that
Argo manages them.

Built-in k3s CoreDNS and metrics-server pods were resized in place from 100m to
30m CPU. Those runtime-only changes revert on replacement. This repository's
CoreDNS already requests 30m. Do not introduce a second owner for the built-in
k3s deployments; consolidate the duplicate DNS installations separately.

## Incident checks

Use local `kubectl` for cluster operations; use `ssh root@hetz-m-4gb-hel1` only
for host/runtime checks. Confirm `/readyz`, node pressure conditions, k3s restart
count, disk/memory headroom and an actual HTTPS response from Argo over Tailscale.
Avoid repeatedly hard-refreshing every app while the repo server warms its cache.

Eighteen audited, abandoned temporary image-pull leases predating the current
k3s process were released using native containerd lease deletion and GC. Persistent
container leases and referenced resources were preserved. Never wipe containerd
directories or indiscriminately delete leases to reproduce this recovery.

The NGINX admission webhook's CA bundle was repaired from its existing admission
secret's public CA. Certificates and secrets are generated cluster state, not
Git content. Do not commit them.

## Longhorn retirement

The cluster was built yesterday and its owner confirmed there is no data to retain.
New local claims replace notebook, Tempo, Grocy, wiki database/images and trading
logs. Claude/lifestyle Prometheus and Alertmanager now request local-path too.
Local-path stores data on the node; it is not replicated storage and cannot be
moved to autoscaled nodes without a separate storage change.

The live Longhorn Application is temporarily protected with
`argocd.argoproj.io/sync-options=Prune=false` as well as its existing
`skip-reconcile=true`. This prevents the parent app from prematurely cascading
its deletion when the Git manifest disappears. This protection is intentional
handoff state, not an instruction to keep Longhorn installed.

1. Merge and sync the updated workload Applications. Verify their new `-local`
   claims bind through `rancher.io/local-path`, and pods no longer mount the old
   claims. Existing generated StatefulSet/Prometheus claims, if any, must also
   be audited before deleting their old empty volumes.
2. Delete the six obsolete standalone PVCs after their pods have switched:
   `claude-notebook/notebook-data`, `monitoring/tempo-storage`,
   `grocy/grocy-config`, `wiki-gsi/wiki-gsi-db`, `wiki-gsi/wiki-gsi-images`, and
   `telegram-trading/telegram-trading-logs`. Confirm no remaining PV or pod uses
   `driver.longhorn.io` before uninstalling.
3. Follow the [official Argo CD uninstall sequence](https://longhorn.io/docs/1.11.1/deploy/uninstall/#uninstalling-longhorn-using-argo-cd):
   set `deleting-confirmation-flag=true`, create the upstream **v1.11.3** uninstall
   Job, and wait for success before removing remaining Longhorn components.
   Argo CD does not run Helm PreDelete hooks, so simply pruning the Application
   is insufficient. Use local kubectl for this ordered runtime cleanup.
4. Delete the paused live Longhorn Application and clean up the uninstall
   resources following the upstream instructions. Do not remove finalizers or
   wipe runtime/storage directories as a shortcut.

Do not resume Longhorn's driver deployer or provisioners during this handoff.
The branch prepares retirement; it has not deleted any live PVC or uninstalled
Longhorn. The monitor must track this transition explicitly.

## Grafana database retirement (23 December 2026)

After #885, Grafana started on an empty SQLite database. After #887 the
replacement pod reused `grafana/storage-grafana-0`. All 25 dashboard IDs
matched the pre-cutover set, both Git Sync repositories reported success,
and Grafana returned Prometheus series and Loki logs. All five data sources
were registered.

Before pruning, CloudNativePG 1.30.2 managed `grafana/grafana-postgres`.
Its two PVCs had controller owner references to that Cluster. Both 10 GiB
Hetzner PVs had the Delete reclaim policy. Keep the operator in place while
the Cluster is removed. Recreating the manifest cannot recover deleted data.

After the prune, check that `grafana-postgres-1` and `grafana-postgres-2`,
their PVs and VolumeAttachments are gone and confirm both disks were released
in Hetzner. If anything remains, inspect owner references, events and CSI
controller errors before intervening. Check Grafana still uses the bound
1 GiB local SQLite claim. Operator retirement is a separate decision.

## Argo CD tracing

The controller and repo server send a 5% sample directly to Tempo over
plaintext OTLP/gRPC within the cluster. Traces include application names,
revisions and sanitized repository URLs. Keep Tempo private. The Pi's Alloy
OTLP receiver can stay paused. The sample does not change concurrency limits.

To add an in-cluster producer, label its pod template
`observability.fluv.io/send-traces: "true"` and set its service name and
OTLP trace exporter. For an SDK using OTLP/HTTP, use
`OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://tempo.monitoring.svc.cluster.local:4318/v1/traces`.
For gRPC use `tempo.monitoring.svc.cluster.local:4317` with plaintext
transport. Send traces only. Tempo does not accept metrics or logs.
Adding a producer requires no Tempo change.

The NetworkPolicy permits these ports from labelled pods across namespaces.
Grafana and the cluster Prometheus use port 3200. Verify NetworkPolicy
enforcement before relying on isolation. Anyone who can set pod labels can
opt in. Traffic is unencrypted and the label does not authenticate clients.
Use this only for trusted in-cluster senders. Exclude sensitive data, request
bodies and credentials from spans. Do not expose the receiver externally.

The parent reconciles the Application definitions. Tempo rolls automatically,
but the argocd Application requires a targeted manual sync. Check the diff
first and sync the repo server Deployment and application controller
StatefulSet once Tempo is ready. Both components restart.

TempoTraceIngestStopped checks one hour of batches and waits two more
hours while Tempo is up and reconciliation exceeds 300 runs per hour.
Expect an alert about three hours after the last batch, or after two hours
if the rule starts with an empty window. Repeated pod replacements and
container restarts are monitored separately.
Check for a positive
`sum(increase(tempo_distributor_traces_per_batch_count[15m]))` and use
Grafana Explore with Tempo to find slow reconciliations:

```traceql
{ resource.service.name = "argocd-controller" && name = "controller.CompareAppState" && duration > 2s }
```

Inspect child spans for checkout, manifest generation and diff time. A
sample can miss individual slow reconciliations. The alert checks overall
trace ingestion and cannot distinguish senders.

Tempo uses a disk-backed 2 GiB emptyDir. Pod replacement discards its WAL
and trace blocks. The old tempo-storage-local PVC remains unmounted and
node-local. It is not a backup and cannot survive losing its worker.
For rollback remove the OTLP arguments and ingestion alert together,
then sync the same two Argo workloads. Remount the old claim only after
checking its original node and contents.
