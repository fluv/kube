# Tailscale PAM enrollment

Review the admin grant and disable built-in SSH before enrollment.
Keep the namespace dedicated to PAM. The pinned image defaults to UID 0.
The service account can create Secrets in this namespace and access the
credential and state Secrets. A pod shell also exposes internal services.

1. In [Connectors](https://console.tailscale.com/admin/connectors), select Kubernetes for `k3s-pam`. Leave services and discovery disabled. Skip the Helm install.
2. Verify the admin context and create `tailscale-pam` before the parent sync.
3. If `tailzero-bootstrap` is absent, enter the invite code in a trusted Bash session.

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

Keep the bootstrap Secret for restarts. The code is visible in process
arguments. Avoid force or replace syncs on the credential and state Secrets.

Verify enrollment in the PAM console and confirm the same device identity
after pod replacement. Pod readiness alone is insufficient.

On retirement, disable services, revoke the token and remove the device
in Tailscale. After removing the app from Git, check for a leftover
Deployment and stored identity before namespace cleanup.
