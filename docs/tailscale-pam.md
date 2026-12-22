# Tailscale PAM connector

The apps application deploys a single k3s-pam connector in tailscale-pam.
It leaves the existing API proxy, per-device access and tailnet policy alone.
The connector can reach cluster services over the network. Treat PAM service
configuration as privileged. Review the initial admin grant and disable the
built-in SSH server before enrolling. A shell in this pod could access both
the connector credentials and the pod's service account.

Argo CD renders the upstream Helm chart directly. The pinned image defaults to
UID 0 inside the container. The chart grants Secret creation in this namespace
and access to the two runtime Secrets. It has no cluster role with
`clusterRoleMode: none`. Keep this namespace dedicated to PAM. The parent
application applies a LimitRange before the connector application.

## Before merging

1. In [Connectors](https://console.tailscale.com/admin/connectors), select
   Kubernetes for k3s-pam. Leave services and discovery disabled. Use the
   invite code from the console and skip the generated Helm install.
2. In a trusted Bash session, verify the admin context and namespace.
   If missing, create it with `kubectl create namespace tailscale-pam`.
   The namespace must exist before the parent app syncs.

```bash
kubectl config current-context
kubectl get namespace tailscale-pam
```

3. If the bootstrap Secret already exists, skip this step. Otherwise enter
   the invite code at the hidden prompt.

```bash
(
  set -eu
  set +x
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

Check the running pod's resources after admission. Expect requests of 25m CPU
and 64Mi memory and limits of 500m and 256Mi. Cluster-wide KubePodCrashLooping
and KubeDeploymentReplicasMismatch alerts cover process and replica failures.
They cannot verify PAM connectivity.

To retire it, disable its services, revoke the token and remove the device
in Tailscale. Revert the application and manifests through a PR. The application
has no cascade finalizer, so explicitly check for a remaining deployment and
arrange admin cleanup of the namespace and stored identity.
