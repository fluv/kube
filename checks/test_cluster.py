import unittest

from cluster import check, container_errors, storage_errors


class ClusterTests(unittest.TestCase):
    def test_missing_resources(self):
        self.assertIn("limits.cpu", next(container_errors({})))
        resources = {"requests": {"cpu": "10m", "memory": "1Mi"},
                     "limits": {"memory": "2Mi"}}
        self.assertIn("missing limits.cpu", next(container_errors({"resources": resources})))
        resources["limits"]["cpu"] = "20m"
        self.assertFalse(list(container_errors({"resources": resources})))

    def test_handlers(self):
        values = {"memory": "2Mi", "cpu": "20m"}
        resources = {"requests": values, "limits": values}
        for key in ("startupProbe", "readinessProbe", "livenessProbe"):
            for probe in ({}, {"httpGet": {}, "tcpSocket": {"port": "http"}}):
                self.assertIn(key, next(container_errors({key: probe, "resources": resources})))
            for handler in ("tcpSocket", "grpc", "exec", "httpGet"):
                self.assertFalse(list(container_errors({key: {handler: {}}, "resources": resources})))

    def test_storage(self):
        for name, size, valid in [
            ("hcloud-volumes", "9Gi", False), ("hcloud-volumes", "10G", True),
            ("hcloud-volumes", "10240Mi", True), ("hcloud-volumes", None, False),
            ("longhorn", "20Gi", False), ("local-path", "1Gi", True), (None, "1Gi", False),
        ]:
            spec = {"storageClassName": name, "resources": {"requests": {"storage": size}}}
            self.assertEqual(not list(storage_errors(spec)), valid, (name, size))

    def test_nested_storage(self):
        claim = {"spec": {"storageClassName": "longhorn"}}
        for obj in [
            {"kind": "PersistentVolumeClaim", **claim},
            {"kind": "Prometheus", "spec": {"storage": {"volumeClaimTemplate": claim}}},
            {"kind": "StatefulSet", "spec": {"volumeClaimTemplates": [claim],
                                            "template": {"spec": {}}}},
            {"kind": "Application", "spec": {"source": {"helm": {"valuesObject": {
                "singleBinary": {"persistence": {"enabled": True,
                                                 "storageClass": "hcloud-volumes", "size": "1Gi"}}
            }}}}},
        ]:
            self.assertEqual(len(list(check("example", obj))), 1, obj)


if __name__ == "__main__":
    unittest.main()
