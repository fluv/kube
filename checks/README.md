Run `pre-commit run cluster-regressions --all-files` with Helm and Git on PATH.
Run the unit tests with `python3 -B checks/test_cluster.py` and PyYAML installed.

The hook checks tracked YAML, including paused workloads and init containers.
For the Hetzner CSI and Prometheus MCP charts it also runs Helm with the
Application values, namespace and revision. This requires network access.
Both charts have had valid-looking overrides that failed after rendering
([#842](https://github.com/fluv/kube/pull/842), [#679](https://github.com/fluv/kube/pull/679)).
Upstream changes to HEAD or a matching chart version can affect the result.

Other charts get storage checks on explicit claim templates and enabled
persistence settings in their values. Their generated workloads are outside
the check. No cluster access is needed.

Each line in `existing-gaps.txt` records fields already absent on one container.
Remove the corresponding fields when setting resources. Keep new containers
fully specified so namespace defaults cannot change their resource budgets.
