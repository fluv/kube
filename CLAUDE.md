# Working on this cluster

Change desired state through Argo CD via PR. Keep secrets out of Git.
Keep writes namespace-scoped. Never bypass RBAC denials.
Follow the existing Helm format. Use `spec.source.helm.values` when
an override must preserve a literal `null` to remove a chart default.
Run `pre-commit run --all-files`.

Keep docs and comments accurate. If a change makes a sentence false,
fix or remove that sentence. Add prose only for decisions, constraints
or manual steps a maintainer cannot infer from the manifests.
Skip change summaries and inventories.

Edit dashboards in [fluv/grafana](https://github.com/fluv/grafana).
Dashboard ConfigMaps have no effect here.

Check firing alerts for cluster health. Include a PrometheusRule with
incident fixes to catch recurrence. Use `warning` for degradation and
`critical` for imminent failure or data loss.

For emergency patches to arrays, use strategic merge where supported
or targeted JSON Patch operations. JSON Merge Patch replaces whole arrays.
