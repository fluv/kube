# Tailscale PAM connector

The apps application deploys a single k3s-pam connector in tailscale-pam.
It leaves the existing API proxy, per-device access and tailnet policy alone.
The connector can reach cluster services over the network. Treat PAM service
configuration as privileged. Review the initial admin grant and disable the
built-in SSH server before enrolling. A shell in this pod could access both
the connector credentials and the pod's service account.

## Before merging

1. In [Connectors](https://console.tailscale.com/admin/connectors), create a
   dedicated connector for k3s-pam and generate a connector token. Use the
   token, not the one-time invite code. Skip the generated Helm install.
   Leave services and discovery disabled.
2. From a trusted Bash session with the intended cluster admin context,
   check the context and run the following once. Stop if the namespace or
   any Secret already exists and inspect ownership before continuing.
   The last command reads the token with echo disabled.

```bash
kubectl config current-context
```

```bash
(
  set -eu
  set +x
  kubectl create namespace tailscale-pam
  kubectl -n tailscale-pam create secret generic tailzero-credentials
  kubectl -n tailscale-pam create secret generic tailzero-state
  IFS= read -rs -p 'Connector token> ' token
  echo
  test -n "$token"
  printf '%s' "$token" | kubectl -n tailscale-pam create secret generic tailzero-token --from-file=token=/dev/stdin
)
```

The empty Secrets hold the credential cache and node identity across pod
replacements. Precreating them avoids granting namespace-wide Secret creation.
Keep all three outside Argo CD. A missing token blocks container startup.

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

The deployment follows [upstream token mode](https://github.com/borderzero/helm-charts/tree/a80500dc5e0b03cc4573656da19f98c8c61d7442/charts/tailzero-connector)
without the chart's default API admin binding or Helm-managed token.
