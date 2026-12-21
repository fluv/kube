# Publish a service

Copy [zkzhome’s IngressRoute](../zkzhome/ingress.yaml) into the service’s
Argo CD application. Set the namespace, host and backend Service and port.
Point the hostname at the public load balancer. For authenticated paths,
see [the printer routes](../claude-printer-mcp/ingress.yaml).

The [k3s Traefik configuration](../kube/traefik/helmchartconfig.yaml)
makes HTTPS the [default entrypoint](https://doc.traefik.io/traefik/reference/install-configuration/entrypoints/#asdefault).
Omit `tls` to inherit automatic issuance. Port 80 answers Let's Encrypt
HTTP-01 challenges and redirects other requests to HTTPS.

Traefik stores certificates on a local-path volume. A restart briefly
interrupts public access. Check Traefik logs for initial issuance failures.
Expiry alerts cover certificates Traefik has loaded.
