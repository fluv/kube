# GitHub token broker

Copy apps/github-token.yaml and github-token/ into fluv/kube and merge through normal review. The existing recursive apps application discovers it. Requires the Tailscale Kubernetes operator, MagicDNS and tailnet access to github-token.gentoo-mine.ts.net TCP 443. Reserve that hostname. The Service passes TCP through to Node for mutual TLS.

On the agent host, as a trusted administrator with kubectl and sudo, review the files from a trusted checkout and run

    cd github-token
    APP_DIR=/home/codex/github-app bash bootstrap.sh
    kubectl -n github-token rollout status deployment/github-token

For manual deployment before Argo sync, run kubectl -n github-token apply -k . after bootstrap and before checking rollout. Wait for the Tailscale proxy to appear. As codex run

    ./gh-agent api repos/fluv/kube --jq .full_name

The App must be installed on fluv/kube with contents and pull request read permissions. Each connection returns one fresh newline-terminated token. No request bytes are required. GitHub installation tokens expire after one hour. Run gh-agent again to renew. The wrapper sets GH_TOKEN for one gh invocation. Avoid commands that print credentials.

Linux checks write permission on the mode 0600 Unix socket at connect time. Any codex process or root can request and copy a bearer token. The broker trusts the host's pinned certificate. It cannot independently verify Linux UIDs. Keep the client key root-only. For another account provision a distinct certificate, socket and unit with a separate explicit policy in broker.js. Never share the codex socket. Restrict who can change the workload or read its Secret, including via exec and GitOps. The App key grants broader authority than issued tokens. Move original key material out of agent access after provisioning and rotate any previously exposed App key.

Rerun bootstrap before 180 days to replace both certificates and CA. Expect a brief interruption during rollout. The script needs OpenSSL, systemd with LoadCredential and %d support, curl, sudo and kubectl. The wrapper requires Python 3 and gh. To disable local issuance stop and disable github-token.socket. Existing tokens remain usable until expiration or revocation.

Run bash bootstrap.sh --test with Node 22 and OpenSSL for isolated handler tests with generated keys and mocked GitHub. Run kubectl kustomize . to inspect rendered resources.
