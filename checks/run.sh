#!/usr/bin/env bash
set -euo pipefail
tmp=$(mktemp -d /tmp/kube-checks.XXXXXXXX)
trap '[[ $(realpath "$tmp") == /tmp/kube-checks.???????? ]] && rm -rf -- "$tmp"' EXIT

# Keep the verified binary in the pre-commit environment between runs.
version=0.71.1
tool="${VIRTUAL_ENV:-$tmp}/bin/conftest-$version"
if [[ ! -x $tool ]]; then
    arch=$(uname -m)
    case "$(uname -s)-$arch" in
        Linux-aarch64|Linux-arm64)
            arch=arm64
            sha=218c682e110ae7e826dc14a746a6f9b43eb782643dbe730b771fd305634e3f47 ;;
        Linux-x86_64)
            sha=c3f6b2a753bd56e377a1e51a95ae3e057f926f2e9139f7d5b5dfbbaf810f7985 ;;
        *) echo "Unsupported Conftest platform: $(uname -sm)" >&2; exit 1 ;;
    esac
    curl -fsSL --retry 2 --max-time 90 -o "$tmp/tool.tgz" \
        "https://github.com/open-policy-agent/conftest/releases/download/v$version/conftest_${version}_Linux_$arch.tar.gz"
    echo "$sha  $tmp/tool.tgz" | sha256sum -c -
    tar -C "$tmp" -xzf "$tmp/tool.tgz" conftest
    install -D "$tmp/conftest" "$tool"
fi

render() {
    local app=$1 output="$tmp/${1##*/}" release namespace
    echo "Rendering $app"
    release=$(yq -er '.spec.source.helm.releaseName // .metadata.name' "$app")
    namespace=$(yq -er '.spec.destination.namespace' "$app")
    yq -er '.spec.source.helm | if (keys - ["releaseName","values","valuesObject"]) != []
        then error("unhandled Helm options") else .valuesObject // .values // {} end' "$app" |
        helm template "$release" --namespace "$namespace" --skip-tests -f - "${@:2}" > "$output"
    grep -qx 'kind: Deployment' "$output" || { echo "Missing Deployment in $app"; exit 1; }
}

csi=apps/hetzner/csi-driver.yaml
echo "Checking chart source for $csi"
yq -e '.spec.source | .repoURL == "https://charts.hetzner.cloud" and .chart == "hcloud-csi"' "$csi" >/dev/null
render "$csi" hcloud-csi --repo https://charts.hetzner.cloud --version "$(yq -er .spec.source.targetRevision "$csi")"
grep -qx 'kind: DaemonSet' "$tmp/csi-driver.yaml" || { echo "Missing CSI DaemonSet"; exit 1; }

repo=https://github.com/pab1it0/prometheus-mcp-server.git
echo "Fetching Prometheus MCP chart"
timeout 90 git clone --quiet --depth=1 "$repo" "$tmp/mcp"
for app in apps/claude/prometheus-mcp{,-lifestyle}.yaml; do
    echo "Checking chart source for $app"
    yq -e --arg repo "$repo" '.spec.source | .repoURL == $repo and
        .targetRevision == "HEAD" and .path == "charts/prometheus-mcp-server"' "$app" >/dev/null
    render "$app" "$tmp/mcp/charts/prometheus-mcp-server"
done

"$tool" verify -p checks
git ls-files -z '*.yaml' '*.yml' > "$tmp/files"
mapfile -d '' -t manifests < "$tmp/files"
"$tool" test -p checks "${manifests[@]}" "$tmp"/*.yaml
