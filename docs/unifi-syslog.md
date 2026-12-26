# UniFi logs in Loki

Treat Loki access as access to full network logs. Select export categories
in UniFi under **Integration → System Logging / SIEM → SIEM Server**.

1. In the tailnet policy, add `tag:k8s-operator` as an owner of `tag:syslog`.
   Restrict UDP 1514 to the gateway LAN /32. Check wildcard grants.
2. Route the syslog Service’s Tailscale IPv4 address through the subnet router.
   Preserve the gateway source IP. Check for overlapping routes because
   `accept-routes` includes every approved route visible to the proxy.
3. Send UDP to that address on port 1514. Trigger an event in a selected
   category and check `{job="unifi"} |= "CEF:"` in Grafana Explore.

If the event is missing, compare `loki_source_syslog_entries_total{job="alloy-unifi"}`
before and after another event. If unchanged, check routing, grants and
NetworkPolicy. If it increased, check Alloy delivery errors and try
`{job="unifi"}` without the CEF filter. Use receipt time for the query.

Retest bare CEF after Alloy upgrades. UDP delivery is unconfirmed.
