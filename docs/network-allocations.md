# Network Allocations

| Range | Owner | Notes |
|---|---|---|
| `10.30.0.0/16` | Hetzner private network (`k3s-private`) | Hetzner node InternalIP, kubelet scrapes and pod overlay (flannel VXLAN via enp7s0) |
| `10.30.1.0/24` | └ nbg1 subnet | |
| `10.30.2.0/24` | └ fsn1 subnet | |
| `10.30.3.0/24` | └ hel1 subnet | |
| `10.42.0.0/16` | k3s pod CIDR | flannel overlay, assigned by kube-controller |
| `10.43.0.0/16` | k3s service CIDR | ClusterIPs, assigned by kube-apiserver |
| `10.250.0.0/16` | Reserved; do not allocate | |
| `100.64.0.0/10` | Tailscale | agent connections to the API server, cross-region access, Pi↔saraneth↔hcloud |
| `192.168.0.0/16` | Home LAN | Pi is on this network |
| `192.168.1.0/24` | Default VLAN | Trusted devices |
| `192.168.2.0/24` | Work VLAN | For corporate non-homelab devices |
| `192.168.3.0/24` | IoT VLAN | |
