# Publish a service

Copy [zkzhome’s IngressRoute](../zkzhome/ingress.yaml) into the service’s
Argo CD application. Set the namespace, host and backend Service and port.
Point the hostname at the public load balancer. For authenticated paths,
see [the printer routes](../claude-printer-mcp/ingress.yaml).

The [k3s Traefik configuration](../kube/traefik/helmchartconfig.yaml)
makes HTTPS the [default entrypoint](https://doc.traefik.io/traefik/reference/install-configuration/entrypoints/#asdefault).
Omit `tls` to inherit automatic issuance. Port 80 answers Let's Encrypt
HTTP-01 challenges and redirects other requests to HTTPS.

Traefik runs on a stable control-plane node. Its local-path volume stays
on that node when workers come and go. Restarts briefly interrupt HTTPS.
Losing that node requires restoring the volume or provisioning a fresh
claim and letting Traefik obtain new certificates.

Alloy flags ACME issuance errors in Traefik logs. Prometheus checks expiry
for loaded certificates. Neither detects a hostname that never triggers
a certificate request.
