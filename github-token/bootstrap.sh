#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
app=${APP_DIR:-$HOME/github-app}
host=github-token.gentoo-mine.ts.net
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
issue() {
  openssl req -new -newkey rsa:2048 -nodes -subj "/CN=$1" -keyout "$1.key" -out "$1.csr" 2>/dev/null
  printf '%s\n' 'basicConstraints=critical,CA:FALSE' "extendedKeyUsage=$2" "subjectAltName=DNS:$3" > extensions
  openssl x509 -req -in "$1.csr" -CA ca.crt -CAkey ca.key -CAcreateserial -days 180 -extfile extensions -out "$1.crt"
}
(
  cd "$tmp"
  openssl req -x509 -newkey rsa:2048 -nodes -subj /CN=broker-ca -days 181 -keyout ca.key -out ca.crt 2>/dev/null
  issue server serverAuth "$host"
  issue codex clientAuth codex
)
if [[ ${1:-} == --test ]]; then
  node test.js "$tmp"
  exit
fi
id codex >/dev/null
sudo -v
kubectl create namespace github-token --dry-run=client -o yaml | kubectl apply -f -
kubectl -n github-token create secret generic broker \
  --from-file="$app/private-key.pem" --from-file="$app/client-id.txt" --from-file="$app/installation-id.txt" \
  --from-file="$tmp/server.key" --from-file="$tmp/server.crt" --from-file="$tmp/ca.crt" --from-file="$tmp/codex.crt" \
  --dry-run=client -o yaml | kubectl apply --server-side -f -
sudo install -d -m700 /etc/github-token
sudo install -m600 "$tmp"/{ca.crt,codex.key,codex.crt} /etc/github-token/
sudo install -m644 github-token.socket github-token@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now github-token.socket
if kubectl -n github-token get deployment github-token -o name --ignore-not-found | grep -q github-token; then
  kubectl -n github-token rollout restart deployment/github-token
fi
