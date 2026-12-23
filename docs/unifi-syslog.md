# UniFi SIEM to Loki

The `alloy-unifi` Argo CD application runs a single Alloy receiver in the
existing `alloy` namespace. It accepts UDP 1514 through a dedicated Tailscale
Service proxy. The [raw syslog format](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.source.syslog/)
requires experimental mode in Alloy v1.23.0, so the application pins the chart
revision and leaves the cluster log DaemonSet unchanged. Update the pin when
upgrading Alloy and retest with a bare CEF datagram.

Changes to the receiver configuration update the Deployment pod template
checksum, triggering a rollout. The PodMonitor lets the existing AlloyDown
and AlloyDroppingLogs rules monitor the receiver. KubeDeploymentReplicasMismatch
covers unavailable replicas even when the scrape target disappears.

## Before merging

In the tailnet policy, allow the operator to assign the proxy tag. Merge
this entry into the existing `tagOwners` map, retaining other owners.

```json
"tag:syslog": ["tag:k8s-operator"]
```

Review existing wildcard grants. Allow only the intended sender to reach
`tag:syslog` on `udp:1514`. For routed traffic, use the gateway’s LAN /32 as
the source and preserve the source address through the subnet router.
Configure [custom tags at proxy creation](https://tailscale.com/docs/kubernetes-operator/reference/tags).

Use the `accept-routes` ProxyClass to enable subnet routes inside a proxy pod.
For UniFi, this setting is necessary for packets from the gateway’s LAN IP.
All approved routes visible to the proxy are in scope. Keep grants narrow
and check for overlaps with cluster networks. Only the syslog Service
uses this class here. Host routing is unchanged.

## Verify after sync

1. Check `kubectl -n alloy rollout status deployment/alloy-unifi` and
   `kubectl -n alloy get svc alloy-unifi`. Confirm the proxy has
   `tag:syslog` in Tailscale. Use the assigned Tailscale IPv4 address as
   the destination once the route from the gateway is working.
   Check the Service annotation `tailscale.com/proxy-class` is
   `accept-routes` and the Service condition is `TailscaleProxyReady=True`.
   A handshake alone does not confirm delivery of routed packets.
2. In [UniFi Network](https://help.ui.com/hc/en-us/articles/33349041044119-UniFi-System-Logs-SIEM-Integration),
   select **Integration → System Logging / SIEM → SIEM Server**, choose
   categories and set UDP port 1514. Trigger an event in a selected category.
3. In Grafana Explore query Loki for `{job="unifi"} |= "CEF:"` over the
   last five minutes. Check that the CEF extension arrived. Use
   `{job="unifi"}` for other formats. If empty, check the proxy IP and
   grants, then compare proxy pod labels in the tailscale namespace with
   the receiver NetworkPolicy and inspect Alloy delivery errors.
4. In Prometheus check `up{job="alloy-unifi"} == 1` and compare
   `loki_source_syslog_entries_total{job="alloy-unifi"}` before and after
   a test event. A rising counter with no matching Loki event points to
   delivery or query problems. No increase points to the path into Alloy.
   UniFi only sends selected events, so a quiet interval alone does not
   indicate failure. Repeat this check after route or policy changes.

Alloy uses receipt time and removes a leading syslog priority field.
Event details stay in the message body. Treat access to Loki as access to
full network logs. UDP has no delivery acknowledgement and large datagrams
may be lost to fragmentation. Events can be lost during restarts or outages.

For rollback disable the UniFi export, remove the application through Git
and confirm its child resources are gone. Retire the dedicated route and
grant when unused.
