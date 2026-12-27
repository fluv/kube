"""Check the repository from its root, including workloads scaled to zero."""
from decimal import Decimal, InvalidOperation
from pathlib import Path
import subprocess
import sys
import tempfile

import yaml


FIELDS = {"requests.cpu", "requests.memory", "limits.cpu", "limits.memory"}
HANDLERS = {"httpGet", "tcpSocket", "grpc", "exec"}


def container_errors(container, allowed):
    resources = container.get("resources") or {}
    present = {f"{group}.{key}" for group in ("requests", "limits")
               for key, value in (resources.get(group) or {}).items() if value not in (None, "", 0, "0")}
    if allowed & present:
        yield f"remove restored fields {sorted(allowed & present)} from checks/existing-gaps.txt"
    missing = FIELDS - present - allowed
    if missing:
        yield ("missing " + ", ".join(sorted(missing)) +
               ". Check the rendered container. For hcloud-csi use controller.resources "
               "and node.resources (#842).")
    for key in ("livenessProbe", "readinessProbe", "startupProbe"):
        probe = container.get(key)
        if probe is None:
            continue
        handlers = [h for h in sorted(HANDLERS) if probe.get(h) is not None]
        if len(handlers) != 1:
            yield (f"{key} needs exactly one handler, found {handlers}. "
                   "When replacing a chart default, clear the old handler "
                   "with null in raw helm.values (#679).")


def storage_bytes(value):
    # Kubernetes quantities allow both decimal and binary suffixes.
    for power, letter in enumerate("KMGTPE", 1):
        if value.endswith(letter + "i"):
            return Decimal(value[:-2]) * 1024**power
        if value.endswith(letter if power > 1 else "k"):
            return Decimal(value[:-1]) * 1000**power
    return Decimal(value)


def storage_errors(spec):
    name = spec.get("storageClassName", spec.get("storageClass"))
    if not name:
        yield "set an explicit storage class. Use local-path only for node-local data."
    elif name == "longhorn" or name.startswith("longhorn-"):
        yield f"{name} is retired. Choose storage explicitly before migrating data."
    elif name == "hcloud-volumes":
        size = spec.get("size", spec.get("resources", {}).get("requests", {}).get("storage"))
        try:
            if storage_bytes(str(size)) < 10_000_000_000:
                yield f"hcloud-volumes requires at least 10 GB, got {size}. Use 10Gi or larger."
        except InvalidOperation:
            yield "expected a valid hcloud-volumes storage request of at least 10 GB"


def claims(data):
    """Include operator claim templates and Loki/Grafana persistence values."""
    if isinstance(data, list):
        for item in data:
            yield from claims(item)
    elif isinstance(data, dict):
        for key, value in data.items():
            if key == "volumeClaimTemplate" and value:
                yield value["spec"]
            elif key == "volumeClaimTemplates" and value:
                for claim in value:
                    yield claim["spec"]
            elif key == "persistence" and value and value.get("enabled") and not value.get("existingClaim"):
                yield value
            else:
                yield from claims(value)


def check(path, obj, baseline):
    kind = obj.get("kind")
    name = obj.get("metadata", {}).get("name")
    spec = obj.get("spec") or {}
    if kind == "PersistentVolumeClaim":
        for error in storage_errors(spec):
            yield f"{path} {name}: {error}"
    if kind == "HelmChartConfig":
        spec = spec.get("values") or yaml.safe_load(spec.get("valuesContent", ""))
    if kind == "Application":
        helm = spec.get("source", {}).get("helm", {})
        spec = helm.get("valuesObject") or yaml.safe_load(helm.get("values", ""))
    for claim in claims(spec):
        for error in storage_errors(claim):
            yield f"{path} {name}: {error}"

    if kind == "CronJob":
        spec = spec["jobTemplate"]["spec"]
    if kind in {"Deployment", "DaemonSet", "StatefulSet", "ReplicaSet", "Job", "CronJob"}:
        spec = spec["template"]["spec"]
    elif kind != "Pod":
        return
    for group in ("containers", "initContainers"):
        for container in spec.get(group) or []:
            identity = f"{path} {kind}/{name} {group}/{container['name']}"
            for error in container_errors(container, baseline.pop(identity, set())):
                yield f"{identity}: {error}"


def render(app, directory):
    spec = app["spec"]
    source = spec["source"]
    helm = source["helm"]
    release = helm.get("releaseName", app["metadata"]["name"])
    command = ["helm", "template", release, "--namespace", spec["destination"]["namespace"],
               "--skip-tests", "--values", "-"]
    revision = source["targetRevision"]
    if source.get("chart") == "hcloud-csi" and source["repoURL"] == "https://charts.hetzner.cloud":
        command += ["hcloud-csi", "--repo", source["repoURL"], "--version", revision]
        expected = {"Deployment", "DaemonSet"}
    elif (source["repoURL"] == "https://github.com/pab1it0/prometheus-mcp-server.git"
          and source.get("path") == "charts/prometheus-mcp-server" and revision == "HEAD"):
        repo = directory / "mcp"
        if not repo.exists():
            subprocess.run(["git", "clone", "--quiet", "--depth=1", source["repoURL"], str(repo)],
                           check=True, timeout=90)
        command.append(str(repo / source["path"]))
        expected = {"Deployment"}
    else:
        raise ValueError(f"Update the chart rendering check for {release}")
    if helm.keys() - {"values", "valuesObject", "releaseName"}:
        raise ValueError(f"Unsupported Helm options for {release}")
    if "valuesObject" in helm:
        values = helm["valuesObject"]
        for key in ("livenessProbe", "readinessProbe", "startupProbe"):
            probe = values.get(key) or {}
            if any(probe[h] is None for h in HANDLERS.intersection(probe)):
                raise ValueError(f"{release}: use raw helm.values to preserve null in {key} (#679)")
        values = yaml.safe_dump(values)
    else:
        values = helm.get("values", "")
    result = subprocess.run(command, input=values, text=True, stdout=subprocess.PIPE,
                            check=True, timeout=90)
    objects = [obj for obj in yaml.safe_load_all(result.stdout) if obj]
    missing = expected - {obj["kind"] for obj in objects}
    if missing:
        raise ValueError(f"{release} did not render {sorted(missing)}")
    return objects


def needs_render(obj):
    if obj.get("kind") != "Application":
        return False
    source = obj["spec"].get("source", {})
    return (obj["metadata"]["name"] in {"hcloud-csi-driver", "prometheus-mcp", "prometheus-mcp-lifestyle"}
            or source.get("chart") == "hcloud-csi"
            or source.get("path") == "charts/prometheus-mcp-server")


def main():
    baseline = {}
    for line in Path("checks/existing-gaps.txt").read_text().splitlines():
        identity, fields = line.split(": ")
        baseline[identity] = set(fields.split())
    paths = subprocess.check_output(["git", "ls-files", "-z", "*.yaml", "*.yml"], text=True)
    errors = []
    with tempfile.TemporaryDirectory() as temp:
        for path in paths.split("\0"):
            if not path:
                continue
            for obj in yaml.safe_load_all(Path(path).read_text()):
                if not obj:
                    continue
                errors.extend(check(path, obj, baseline))
                if needs_render(obj):
                    for rendered in render(obj, Path(temp)):
                        errors.extend(check(path, rendered, baseline))
    for identity in baseline:
        errors.append(f"{identity}: remove stale exception from checks/existing-gaps.txt")
    for error in errors:
        print(error, file=sys.stderr)
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
