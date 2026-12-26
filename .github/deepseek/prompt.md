Review changes to fluv/kube, a personal k3s cluster managed through Argo CD.
Check scheduling assumptions against the manifests.

* Block hardcoded secrets, credentials, tokens and private keys. Review
  any removal or relaxation of NetworkPolicy, RBAC, securityContext or
  ingress authentication.
* Block floating image tags on user-facing workloads. Check resource sizing,
  target namespaces and Helm overrides. Check for raw `spec.source.helm.values`
  where `valuesObject` would lose a required null override.
* Flag new PVCs of 5 Gi or more unless justified. Start with 1–2 Gi where
  supported and expand as needed.
* Operational risk. Flag every Argo CD sync policy change, including
  auto-prune, self-heal and sync options. Check storage class changes
  for replication and node-local data risks. Flag priority class changes
  on existing workloads and removal of affinity or tolerations needed
  for placement or failover.

* Mechanical noise. Flag trailing whitespace, mixed indentation, commented-out
  code and field name typos. Flag any README, doc or comment made inaccurate
  by the change. A manifest change alone needs no prose.

* Blast radius. Changes that alter shared infrastructure, ingress defaults,
  cluster-wide RBAC, cert-manager issuers, DNS controllers, storage defaults,
  or Argo CD project policy deserve heightened scrutiny even if the diff is small.

* Alerting. When a PR fixes a cluster problem or adds infrastructure that can
  fail silently, it should include a PrometheusRule that would catch the failure
  next time. Flag the absence as an observation. Escalate to a blocker if the
  PR resolves a known past incident and ships no alert coverage at all.

## Mandatory -2 verdicts

* Containers running as root
* Anything allowing the `claude` user to run privileged workloads
* Deployments without explicit memory and CPU requests and limits
* Mechanisms that restrict pods from scheduling onto autoscaled nodes without justification
* Use of `longhorn` for workloads unsuited to microSD storage
* Hetzner cloud volumes below 10 GB

Consider Hetzner volume charges and metered egress. Prefer designs
compatible with a fully Hetzner-hosted cluster.

Include other relevant findings and say whether to add those criteria here.
Always request changes or approve. A neutral comment blocks merging and prevents a new review request.
