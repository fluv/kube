#!/usr/bin/env python3
"""
Render cloud-init-template.yaml into the HCLOUD_CLUSTER_CONFIG JSON expected
by the hetzner cluster-autoscaler (v9.x+ chart, post-HCLOUD_CLOUD_INIT format).

Reads tailscale auth key and k3s token from the existing hcloud-init-data
secret (data.ts-auth-key, data.k3s-token), substitutes them into the template,
and writes the resulting cluster-config JSON to data.cluster-config of the
same secret.

Per-pool labels are used by the autoscaler for scheduling simulation — predicting
which pods fit a node before it exists. They include kubernetes.io/os=linux
(fluv/kube#258) and the hcloud-specific labels that would be applied via
--node-label in cloud-init. The simulation labels must match the cloud-init labels
or the autoscaler may incorrectly predict that a pod can or cannot schedule.

Never prints secret values. Usage:
    python3 update-cluster-config-secret.py
    python3 update-cluster-config-secret.py --dry-run
"""
import argparse, base64, json, os, subprocess, sys
import urllib.request
from pathlib import Path

TEMPLATE = Path(__file__).parent / "cloud-init-template.yaml"
SECRET_NAME = "hcloud-init-data"
SECRET_NS = "kube-system"
IMAGE = "ubuntu-24.04"
# Resolve the current project's network rather than reusing a network ID from
# the former cluster. The token is supplied to the hook via a Secret-backed env.
NETWORK_NAME = "k3s-private"


def resolve_network_id():
    token = os.environ.get("HCLOUD_TOKEN", "").strip()
    if not token:
        raise ValueError("HCLOUD_TOKEN is required to resolve the private network")
    request = urllib.request.Request(
        "https://api.hetzner.cloud/v1/networks?name=" + NETWORK_NAME,
        headers={"Authorization": "Bearer " + token},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        networks = json.load(response)["networks"]
    matches = [n for n in networks if n["name"] == NETWORK_NAME]
    if len(matches) != 1:
        raise ValueError("Expected exactly one Hetzner network named " + NETWORK_NAME)
    return matches[0]["id"]


# Each entry requires "name" (autoscaler pool key) and "location" (Hetzner region,
# e.g. hel1/nbg1). Missing "location" raises KeyError at run time — intentional.
POOLS = [
    {"name": "hetz-4gb-nbg1",  "location": "nbg1"},
    {"name": "hetz-4gb-hel1",  "location": "hel1"},
    {"name": "hetz-8gb-hel1",  "location": "hel1"},
    {"name": "hetz-16gb-hel1", "location": "hel1"},
    {"name": "hetz-32gb-hel1", "location": "hel1"},
]

# Base labels for autoscaler scheduling simulation. The simulation labels must
# match what cloud-init actually applies via --node-label.
#   provided-by: set by hcloud CCM; CCM address reconciliation fails with Tailscale
#     IP (#450), so applied at join instead.
#   csi.hetzner.cloud/location: published by the CSI node driver as CSI topology,
#     not by CCM. Applied as a node label at join so simulation parity is preserved.
BASE_LABELS = {
    "kubernetes.io/os": "linux",
    "instance.hetzner.cloud/provided-by": "cloud",
    "storage.k3s.fluv.net/durable": "true",
}


def kubectl(*args, **kwargs):
    r = subprocess.run(["kubectl", *args], capture_output=True, text=True, **kwargs)
    if r.returncode != 0:
        print(f"kubectl error: {r.stderr.strip()}", file=sys.stderr)
        sys.exit(1)
    return r.stdout.strip()


def get_secret_values():
    raw = kubectl("get", "secret", "-n", SECRET_NS, SECRET_NAME, "-o", "json")
    data = json.loads(raw)["data"]
    if "ts-auth-key" not in data or "k3s-token" not in data:
        print("ERROR: secret missing ts-auth-key or k3s-token", file=sys.stderr)
        sys.exit(1)
    ts = base64.b64decode(data["ts-auth-key"]).decode().strip()
    k3s = base64.b64decode(data["k3s-token"]).decode().strip()
    return ts, k3s


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true",
                   help="Print rendered cluster-config JSON (with secrets redacted) without applying")
    args = p.parse_args()

    network_id = resolve_network_id()
    ts_key, k3s_token = get_secret_values()

    template = TEMPLATE.read_text()
    base_cloud_init = template.replace("__TAILSCALE_AUTH_KEY__", ts_key) \
                              .replace("__K3S_TOKEN__", k3s_token)

    def pool_config(pool):
        location = pool["location"]
        cloud_init = base_cloud_init.replace("__LOCATION__", location)
        labels = {**BASE_LABELS, "csi.hetzner.cloud/location": location}
        return {"cloudInit": cloud_init, "labels": labels, "networks": [network_id]}

    config = {
        "imagesForArch": {"amd64": IMAGE},
        "nodeConfigs": {pool["name"]: pool_config(pool) for pool in POOLS},
    }
    config_json = json.dumps(config, indent=2)

    if args.dry_run:
        # Redact secrets before printing
        redacted = config_json.replace(ts_key, "<TS_KEY_REDACTED>") \
                              .replace(k3s_token, "<K3S_TOKEN_REDACTED>")
        print(redacted)
        return

    # HCLOUD_CLUSTER_CONFIG must arrive at the autoscaler as base64-encoded JSON.
    # k8s decodes /data values once when mounting as env var, so double-encode:
    # outer for the secret wire format, inner for what the autoscaler parses.
    inner = base64.b64encode(config_json.encode()).decode()
    value = base64.b64encode(inner.encode()).decode()
    # Use add+replace to handle both first-time creation and updates
    test_get = kubectl("get", "secret", "-n", SECRET_NS, SECRET_NAME,
                       "-o", "jsonpath={.data.cluster-config}")
    op = "replace" if test_get else "add"
    patch = json.dumps([{"op": op, "path": "/data/cluster-config", "value": value}])

    print(f"Patching {SECRET_NS}/{SECRET_NAME} (op={op}, key=cluster-config)...")
    kubectl("patch", "secret", "-n", SECRET_NS, SECRET_NAME,
            "--type=json", f"--patch={patch}")
    print("Done.")


if __name__ == "__main__":
    main()
