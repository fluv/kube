#!/bin/sh
# Run from anywhere with Helm 3. Review the diff before committing.
set -eu
cd "$(dirname "$0")"
chart=https://borderzero.github.io/helm-charts/tailzero-connector-0.5.0.tgz
output=$(helm template tailscale-pam "$chart" --namespace tailscale-pam -f values.yaml)
printf '%s\n' "$output" > ../connector.yaml
