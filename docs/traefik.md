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


## Zkzhome Gateway cutover

The k3s Gateway API CRDs support the `traefik-public` GatewayClass and
the Gateway and HTTPRoutes in `zkzhome/`. After sync, run
`kubectl get gatewayclass traefik-public` and
`kubectl -n zkzhome get gateway,httproute,certificate`. Check
`Accepted` on the class and routes, `Programmed` on the Gateway,
`ResolvedRefs` on the routes, and `Ready` on the Certificate.
Confirm HTTPS returns 200 for `/about` and HTTP redirects to HTTPS.

The standalone Certificate renews the existing `zuzakistan-com-tls`
Secret. The old Certificate has an Ingress owner reference and is
garbage-collected when that Ingress is pruned. Check that only the
standalone Certificate remains after sync. Certificate renewal uses a
temporary HTTP-01 Ingress on class `traefik`. Keep public port 80
reachable at each published A and AAAA address and verify the next renewal.

Revert the Gateway cutover commit to restore the Ingress.
