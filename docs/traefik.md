# Direct Traefik cutover

Merge [kube #868](https://github.com/fluv/kube/pull/868) and
[tf2-server #60](https://github.com/fluv/tf2-server/pull/60) together. Argo CD updates each app
independently. Public requests may fail while the nginx Application is
pruned and the Traefik ServiceLB pod starts on the public node.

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

Mastodon is currently absent and manually synced. Its chart selects only
websecure, so plain HTTP will return 404. Before restoring it, provision
redirect-https in its namespace and attach it to both entrypoints.

## Shared public Gateway

The cluster's [public Gateway](../kube/traefik/public-gateway.yaml) uses
Traefik's websecure entrypoint. Each hostname's listener accepts HTTPRoutes from
that app's namespace. The app routes define the allowed paths and backends.
Basic Auth stays in the app namespace and is attached to protected paths using a
Traefik Middleware filter. The [Traefik chart override](../kube/traefik/helmchartconfig.yaml)
redirects public HTTP to HTTPS on port 443 and exempts the HTTP-01 challenge path.
Changing this entrypoint configuration rolls the Traefik Deployment.

Each HTTPS listener uses the existing TLS Secret via a Secret-specific
ReferenceGrant in the app namespace. Standalone Certificates reproduce the
ingress-shim specs and renew the same Secrets. The old ingress-shim Certificates
are normally garbage-collected with their Ingresses. No new certificate Secret
names are needed for this cutover. Both HTTP-01 issuers still create temporary
Traefik Ingresses, so keep the Ingress provider and public port 80 enabled.

The TF2 repository owns its route, Certificate and ReferenceGrant. Merge the
cluster PR first and verify that the shared Gateway is accepted before merging
the TF2 PR. The TF2 listener can wait for its ReferenceGrant while the other
listeners serve traffic. If the TF2 PR lands first, its route waits for the
Gateway after Argo CD prunes its old Ingress.

After the merge, check Argo CD at the merged revision, the shared Gateway and
listeners for Programmed and ResolvedRefs, and each route for Accepted and
ResolvedRefs. Compare existing certificate serials and renewal times and check
the standalone Certificates are Ready. Test HTTP redirects, HTTPS, webhook path
restrictions, MCP authentication and unauthenticated printer docs. Paused
backends may be unavailable even when their routes and certificates are ready.
After backend traffic resumes, verify that the MCP 5xx alerts match the
associated Traefik service series. Check HTTP-01 again at the next renewal.

Revert both cutover PRs to restore the previous routing configuration.
