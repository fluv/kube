package main

import rego.v1

pod := input.spec if input.kind == "Pod"
pod := input.spec.template.spec if input.kind in {"Deployment", "StatefulSet", "DaemonSet", "Job", "ReplicaSet"}
pod := input.spec.jobTemplate.spec.template.spec if input.kind == "CronJob"

containers contains c if {
    some group in {"containers", "initContainers"}
    some c in pod[group]
}

# A zero significand stays zero with any Kubernetes unit or exponent.
missing_resource(value) if value in {null, "", 0}
missing_resource(value) if {
    is_string(value)
    regex.match(`^[+-]?(0+(\.0*)?|\.0+)([a-zA-Z]+|[eE][+-]?[0-9]+)?$`, value)
}

deny contains msg if {
    some c in containers
    missing := {sprintf("%s.%s", [group, field]) |
        some group in {"requests", "limits"}
        some field in {"cpu", "memory"}
        missing_resource(object.get(c, ["resources", group, field], null))
    }
    count(missing) > 0
    msg := sprintf("%s/%s: set %s explicitly before LimitRange defaults apply (#842)", [input.metadata.name, c.name, concat(", ", sort(missing))])
}

handlers := {"httpGet", "tcpSocket", "grpc", "exec"}
probes := {"livenessProbe", "readinessProbe", "startupProbe"}

deny contains msg if {
    some c in containers
    some key in probes
    probe := c[key]
    probe != null
    count({h | some h in handlers; probe[h] != null}) != 1
    msg := sprintf("%s/%s: %s needs one handler. Clear chart defaults with null in raw helm.values (#679)", [input.metadata.name, c.name, key])
}

deny contains msg if {
    some key in probes
    some h in handlers
    input.spec.source.helm.valuesObject[key][h] == null
    msg := sprintf("Use raw helm.values to preserve the null override for %s.%s (#679)", [key, h])
}

claims contains input.spec if input.kind == "PersistentVolumeClaim"
claims contains claim.spec if some claim in input.spec.volumeClaimTemplates

# Operator claim templates and explicit persistence options in Helm values.
settings := input.spec if input.kind in {"Prometheus", "Alertmanager"}
settings := input.spec.values if input.kind == "HelmChartConfig"
settings := yaml.unmarshal(input.spec.valuesContent) if input.kind == "HelmChartConfig"
settings := input.spec.source.helm.valuesObject if input.kind == "Application"
settings := yaml.unmarshal(input.spec.source.helm.values) if {
    input.kind == "Application"
    not input.spec.source.helm.valuesObject
}

claims contains item.volumeClaimTemplate.spec if {
    walk(settings, [_, item])
    item.volumeClaimTemplate.spec
}

claims contains p if {
    walk(settings, [_, item])
    p := item.persistence
    p.enabled == true
    not p.existingClaim
}

class(claim) := object.get(claim, "storageClassName", object.get(claim, "storageClass", null))

retired(name) if name in {null, "", "longhorn"}
retired(name) if startswith(name, "longhorn-")

deny contains "Choose an explicit storage class. Longhorn is retired and local-path is node-local." if {
    some claim in claims
    retired(class(claim))
}

large_enough(claim) if {
    size := object.get(claim, "size", object.get(claim, ["resources", "requests", "storage"], ""))
    units.parse_bytes(sprintf("%v", [size])) >= 10000000000
}

deny contains "Hetzner volumes need at least 10 GB. Request 10Gi or more." if {
    some claim in claims
    class(claim) == "hcloud-volumes"
    not large_enough(claim)
}
