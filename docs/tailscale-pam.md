# Tailscale PAM connector

The apps application deploys a single k3s-pam connector in tailscale-pam.
It leaves the existing API proxy, per-device access and tailnet policy alone.
The connector can reach cluster services over the network. Treat PAM service
configuration as privileged. Review the initial admin grant and disable the
built-in SSH server before enrolling. A shell in this pod could access both
the connector credentials and the pod's service account.

## Before merging

1. In [Connectors](https://console.tailscale.com/admin/connectors), create a
   dedicated connector for k3s-pam and select Kubernetes.
   Use the invite code from the console. Skip the generated Helm install.
   Leave services and discovery disabled.
2. From a trusted Bash session with the intended cluster admin context,
   check the context and run the following once. Stop if the namespace or
   any Secret already exists and inspect ownership before continuing.
   The last command reads the invite code with echo disabled.

```bash
kubectl config current-context
```

```bash
(
  set -eu
  set +x
  kubectl create namespace tailscale-pam
  IFS= read -rs -p 'Invite code> ' code
  echo
  test -n "$code"
  printf '%s' "$code" | kubectl -n tailscale-pam create secret generic tailzero-bootstrap --from-file=inviteCode=/dev/stdin
)
```

Kubernetes expands `$(INVITE_CODE)` from that Secret in the process arguments.
Keep the bootstrap Secret present for restarts. The one-time code can be visible
to process inspection. Never paste the generated install command into Git or logs.
Argo CD creates two empty Secrets. The connector writes credentials and device
state to them. Keep their data out of Git and avoid replace or force syncs.

## Verify after merge

Check the apps and tailscale-pam revisions in Argo CD. Allow automatic sync.

```bash
kubectl -n tailscale-pam rollout status deployment/tailzero --timeout=180s
kubectl -n tailscale-pam get pods
```

Confirm the connector is online in the PAM console with no services exposed.
Pod readiness alone does not verify enrollment. Verify a later pod replacement
reuses the same device. Review alerts before and after rollout.

To retire it, disable its services, revoke the token and remove the device
in Tailscale. Revert the application and manifests through a PR. The application
has no cascade finalizer, so explicitly check for a remaining deployment and
arrange admin cleanup of the namespace and stored identity.

## Chart updates

Run `sh tailscale-pam/chart/render.sh` with Helm 3 after changing the pinned
chart URL or values. Commit the generated connector.yaml with the inputs.
Review `kubectl kustomize tailscale-pam` before pushing. The overlay enforces
non-root execution, sets resource bounds and removes Secret creation. The
[upstream chart](https://github.com/borderzero/helm-charts/tree/a80500dc5e0b03cc4573656da19f98c8c61d7442/charts/tailzero-connector)
does not expose those settings. Argo CD needs no global Helm plugin.

Cluster-wide KubePodCrashLooping and KubeDeploymentReplicasMismatch rules
cover process and replica failures. They cannot verify PAM connectivity.
