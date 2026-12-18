# Tailscale Kubernetes authentication and Hetzner autoscaling

## Credentials: create and apply locally

Copy [the placeholder manifests](examples/hetzner-bootstrap-secrets.yaml.example)
outside the checkout and edit them in your own editor. Do not paste credentials
into chat or commit the filled file. Populate:

- `kube-system/hcloud`, key `token`: a Read & Write API token for the Hetzner
  Cloud project containing this cluster and the `k3s-private` network.
- `kube-system/hcloud-init-data`, key `ts-auth-key`: a reusable, ephemeral-device
  Tailscale auth key with `tag:k3s`. Set an expiry and rotate before it expires.
- The same secret, key `k3s-token`: the full current server node token. Read it in
  your own terminal using `ssh root@hetz-m-4gb-hel1` and
  `cat /var/lib/rancher/k3s/server/node-token`.

Apply the filled file from your terminal:

```sh
kubectl apply -f /path/outside/repo/hetzner-bootstrap-secrets.yaml
```

The existing operator OAuth secret is separate and does not need to be replaced.
The bootstrap hook resolves the current project's `k3s-private` network ID from
Hetzner's API using a Secret-backed environment variable. It does not print the
token or auth keys. This avoids carrying the former cluster's network ID forward.

Once the changes are merged and both secrets exist, sync `hcloud-init-hook`.
Its PostSync Job generates the encoded `cluster-config` key and restarts the
autoscaler. Never use `--dry-run` output as an actual cluster-config: credentials
are intentionally redacted there. Check the hook Job and autoscaler pod logs;
provisioning capacity errors are separate from credential/configuration errors.

Autoscaler v1.37.0 matches Kubernetes v1.37. Worker cloud-init joins
`https://k3s.gentoo-mine.ts.net:6443` over Tailscale. This stable hostname is
present in the API certificate; the former `saraneth` endpoint is retired. The control-plane
server itself must have a persistent Tailscale identity; only autoscaled workers
should be ephemeral. Do not enable automated scale-down of nodes containing
irreplaceable local-path data without a separate storage plan.

## Authenticate to Kubernetes using Tailscale

The operator uses `apiServerProxyConfig.mode: "true"`, which authenticates the
calling tailnet identity and impersonates it to Kubernetes. The Helm chart adds
the required operator impersonation permissions. Kubernetes RBAC separately grants
`douglas@chippy.ch` cluster-admin; it does not grant every tailnet member access.

The existing Tailscale policy must permit your device to reach the operator on
TCP 443. The operator proxy is a different endpoint from the Argo CD ingress.
After merging, sync the operator and the `tailscale-douglas-cluster-admin`
ClusterRoleBinding. Configure a separate kubeconfig to test identity-based access
without relying on an existing client certificate:

```sh
KUBECONFIG="$HOME/.kube/tailscale-hetzner" tailscale configure kubeconfig tailscale-operator
KUBECONFIG="$HOME/.kube/tailscale-hetzner" kubectl auth whoami
KUBECONFIG="$HOME/.kube/tailscale-hetzner" kubectl get nodes
```

On this Mac the CLI is available at
`/Applications/Tailscale.app/Contents/MacOS/Tailscale` if `tailscale` is not on PATH.
Keep the original administrative kubeconfig available while verifying the new path.

See [Tailscale's API proxy documentation](https://tailscale.com/docs/kubernetes-operator/api-server-access)
for identity and RBAC behavior.
