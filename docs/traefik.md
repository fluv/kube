# Direct Traefik cutover

Merge the kube and tf2-server changes together. Argo CD updates each app
independently. Public requests may fail while the nginx Application is
pruned and the Traefik ServiceLB pod starts on the public node.

- Check `kubectl get ingress -A` for twelve Traefik routes, nine Tailscale
  routes and the disabled notebook. Check both cert-manager HTTP-01 solvers.
- Confirm the nginx controller Service is gone, Traefik includes 37.27.252.66
  and both Traefik ServiceLB pods are Ready. Check Argo CD sync and controller
  logs if nginx still holds the ports.
- Verify HTTP redirects, valid HTTPS, and a Basic challenge for unauthenticated
  MCP requests. Check all six with authenticated clients including long streams.
  Traefik uses its native streaming and timeout defaults. The nginx 300 and
  3600 second timeout values do not translate directly. Check each auth Secret
  contains a single htpasswd file if Traefik reports middleware errors.
- Check printer docs separately, webhook path restrictions, and the HTTP-only
  zuzakistan.com route directly against the origin because DNS points elsewhere.
  Account for paused workloads. Keep the disabled notebook private.
- Check certificate renewal, PodMonitor discovery and the service label on
  Traefik metrics used by the MCP 5xx alerts.

For rollback, revert both squash merges. If Traefik still occupies the
public ports, use the k3s HelmChartConfig to set its service.type to
ClusterIP. Verify nginx ServiceLB schedules on the public node and test
HTTPS and auth again.
