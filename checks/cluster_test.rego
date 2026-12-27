package main

import rego.v1

test_resource_gap if {
    obj := {"kind": "Pod", "metadata": {"name": "example"}, "spec": {"initContainers": [{"name": "setup"}]}}
    errors := deny with input as obj
    count(errors) == 1
}

test_merged_probe if {
    probe := {"tcpSocket": {"port": "http"}, "httpGet": {"port": "http"}}
    c := {"name": "mcp", "livenessProbe": probe}
    obj := {"kind": "Deployment", "metadata": {"name": "mcp"}, "spec": {"template": {"spec": {"containers": [c]}}}}
    errors := deny with input as obj
    count(errors) == 2
}

test_claim_sizes if {
    large_enough({"size": "10G"})
    large_enough({"resources": {"requests": {"storage": "10240Mi"}}})
    not large_enough({"size": "9Gi"})
    not large_enough({})
}

test_retired_storage if {
    claim := {"spec": {"storageClassName": "longhorn"}}
    obj := {"kind": "Prometheus", "spec": {"storage": {"volumeClaimTemplate": claim}}}
    errors := deny with input as obj
    count(errors) == 1
}

test_chart_storage if {
    p := {"enabled": true, "storageClass": "hcloud-volumes", "size": "1Gi"}
    obj := {"kind": "Application", "spec": {"source": {"helm": {"valuesObject": {"singleBinary": {"persistence": p}}}}}}
    errors := deny with input as obj
    count(errors) == 1
}

test_zero_quantities if {
    every value in [0, "0", "0m", "0Mi", "0.0", "+00.00Gi", ".0", "0e3"] {
        budget := {"cpu": value, "memory": "16Mi"}
        c := {"name": "app", "resources": {"requests": budget, "limits": budget}}
        obj := {"kind": "Pod", "metadata": {"name": "example"}, "spec": {"containers": [c]}}
        errors := deny with input as obj
        count(errors) == 1
    }
}

test_nonzero_quantities if {
    every value in [1, "1m", "0.01", "0.5Gi", "1e-3"] {
        not missing_resource(value)
    }
}
