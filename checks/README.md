Run `pre-commit run cluster-regressions --all-files` on Linux (amd64 or arm64)
with Helm, jq and Git on PATH. The hook installs yq and a checksum-pinned
Conftest binary, runs `conftest verify -p checks` for the Rego tests and
checks manifests with `conftest test`.

The hook checks tracked YAML, including paused workloads and init containers.
For the Hetzner CSI and Prometheus MCP charts it also runs Helm with the
Application values, namespace and revision. This requires network access.
Both charts have had valid-looking overrides that failed after rendering
([#842](https://github.com/fluv/kube/pull/842), [#679](https://github.com/fluv/kube/pull/679)).
Upstream changes to HEAD or a matching chart version can affect the result.

Other charts get storage checks on explicit claim templates and enabled
persistence settings in their values. Their generated workloads are outside
the check. No cluster access is needed.
