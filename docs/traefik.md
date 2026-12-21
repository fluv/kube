# Traefik public routing

## Original ingress-controller cutover

[The controller cutover](https://github.com/fluv/kube/pull/868) moved the
public entrypoints from ingress-nginx to Traefik. The shared Gateway migration
below replaces the remaining public Ingresses, including TF2's.

- At the original cutover, check `kubectl get ingress -A` for twelve Traefik Ingresses
  (eleven from this repo plus tf2-web from tf2-server), nine Tailscale
  routes and the disabled notebook. Check both cert-manager HTTP-01 solvers.
- Confirm the nginx controller Service is gone, Traefik includes 37.27.252.66
  and every Traefik ServiceLB pod is Ready. Check Argo CD sync and controller
  logs if nginx still holds the ports.
- Verify HTTP redirects, valid HTTPS, and a Basic challenge for unauthenticated
  MCP requests. All six MCP deployments were paused at cutover planning.
  Keep them paused. With empty services enabled, test the anonymous 401
  challenge now. Defer authenticated client and long stream tests until
  each backend resumes.
  Traefik uses its native streaming and timeout defaults. The nginx 300 and
  3600 second timeout values do not translate directly. Check each auth Secret
  is Opaque with a single htpasswd entry if Traefik reports middleware errors.
  The existing `auth` key works. Traefik 3.8.1 accepts any single key for
  [this Secret type](https://github.com/traefik/traefik/blob/v3.8.1/pkg/provider/kubernetes/crd/kubernetes.go#L1513-L1538).
- Check printer docs and webhook path restrictions separately. Account
  for paused workloads and keep the disabled notebook private.
- Check certificate renewal, PodMonitor discovery and the service label on
  Traefik metrics used by the MCP 5xx alerts. These alerts only cover
  requests reaching a service. A missing auth Secret can prevent router
  creation entirely. Verify the 401 challenge after credential changes.
- After verification and the rollback window, check for any remaining
  resources and owners in ingress-nginx. Have the operator retire the
  namespace only once it is confirmed unused. Keep ingress-nginx in the
  ingress AppProject destinations until the Application finalizer finishes
  and its Service is gone. Remove the destination with namespace cleanup.

For rollback, revert both merges while retaining the Traefik HelmChartConfig
with a temporary `service.spec.type: ClusterIP` setting nested under
`service` and `spec` in `spec.values`. Keep that override while nginx needs
the public ports. [Chart v40 and later](https://docs.k3s.io/networking/networking-services)
ignore the old `service.type` key. Verify nginx ServiceLB schedules on the public node and test
HTTPS and auth again.

## Bundled controller

K3s owns the chart, upgrades and Deployment. Argo CD manages only the
local chart overrides. Before sync, check for an existing HelmChartConfig
named traefik in kube-system. If present, reconcile its values with the
Git manifest and retain a single owner for that object.

Use the k3s Traefik installation with its Ingress, Gateway API and CRD providers, a
LoadBalancer Service exposing web and websecure on 80 and 443, and
Prometheus enabled on the named metrics container port (9100). Keep
metrics off the public Service. The bundled controller already sets
system-cluster-critical priority. Argo CD applies the resource bounds in
[HelmChartConfig](../kube/traefik/helmchartconfig.yaml) through the recursive
kube Application. Verify the k3s Helm rollout completes and the resulting
Deployment has the configured requests and limits. The resource values are initial estimates from
before public traffic moved. Check throttling, latency, memory peaks and
restarts under load and adjust these overrides accordingly. The rollback override above is temporary.

Mastodon is currently absent and manually synced. Its chart uses the websecure
entrypoint for its Ingress. The shared entrypoint redirect covers plain HTTP
when the app returns.

## Shared public Gateway

The [public Gateway](../kube/traefik/public-gateway.yaml) accepts ListenerSets
from all namespaces. To publish an app, put a [ListenerSet and HTTPRoute](../zkzhome/httproute.yaml)
alongside its Service. Point the ListenerSet at `gateway-public/public` and
set the hostname and TLS Secret name there. Attach the HTTPRoute to the local
ListenerSet. Routes default to the same namespace and match all paths unless
restricted. Use a Traefik Middleware filter for paths that need Basic Auth.

This homelab trusts anyone who can create ListenerSets with public TLS.
[Traefik shares a certificate store](https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/kubernetes/gateway-api/#listenersets)
across listeners, so a certificate from one namespace can affect another.

The parent Gateway specifies the issuer. cert-manager's ListenerSet
integration creates and renews a Certificate in each app namespace. The new
Secret names avoid conflicts with Certificates still owned by the old
Ingresses. Issuance uses the existing HTTP-01 solver. The
[Traefik chart override](../kube/traefik/helmchartconfig.yaml) redirects public
HTTP to HTTPS on port 443 and exempts the HTTP-01 challenge path. Changing the
entrypoint configuration rolls the Traefik Deployment.

The target cluster serves `ListenerSet` as `gateway.networking.k8s.io/v1`
and its Traefik 3.8.1 controller can reconcile ListenerSets. Automatic
issuance depends on cert-manager 1.22 with its ListenerSet integration
enabled. Upstream recommends [upgrading one cert-manager minor version at a time](https://cert-manager.io/docs/installation/upgrade/).
During cutover Argo CD applications can reconcile independently, so old
Ingresses can be pruned before the new certificates are ready.

The TF2 repository owns its listener and route. Merge the cluster PR first,
then merge the TF2 PR once the shared Gateway and cert-manager are ready. If
the TF2 PR lands first, its ListenerSet waits for the Gateway after Argo CD
prunes its old Ingress.

After the merge, check Argo CD at the merged revision. Using an operator
identity with Gateway API read access, check the shared Gateway and listeners
for Programmed and ResolvedRefs, and each route for Accepted and ResolvedRefs.
Check that the ListenerSet-generated Certificates in the app namespaces are
Ready. The first issuance can briefly leave HTTPS unavailable. Test HTTP
redirects, HTTPS, webhook path restrictions, MCP authentication and
unauthenticated printer docs. Paused
backends may be unavailable even when their routes and certificates are ready.
After backend traffic resumes, verify that the MCP 5xx alerts match the
associated Traefik service series. Check HTTP-01 again at the next renewal.

Revert both cutover PRs to restore the previous routing configuration.
