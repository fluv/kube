import unittest

from cluster import FIELDS, check, container_errors, storage_errors


class ClusterTests(unittest.TestCase):
    def test_only_existing_field_exempt(self):
        resources = {"requests": {"cpu": "10m", "memory": "1Mi"}}
        errors = list(container_errors({"resources": resources}, {"limits.cpu"}))
        self.assertEqual(len(errors), 1)
        self.assertIn("missing limits.memory", errors[0])
        resources["limits"] = {"memory": "2Mi"}
        self.assertFalse(list(container_errors({"resources": resources}, {"limits.cpu"})))
        resources["limits"]["cpu"] = "20m"
        self.assertIn("remove restored fields", next(container_errors(
            {"resources": resources}, {"limits.cpu"})))

    def test_handlers(self):
        for key in ("startupProbe", "readinessProbe", "livenessProbe"):
            for probe in ({}, {"httpGet": {}, "tcpSocket": {"port": "http"}}):
                self.assertIn(key, next(container_errors({key: probe}, FIELDS)))
            for handler in ("tcpSocket", "grpc", "exec", "httpGet"):
                self.assertFalse(list(container_errors({key: {handler: {}}}, FIELDS)))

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
            self.assertEqual(len(list(check("example", obj, {}))), 1, obj)


if __name__ == "__main__":
    unittest.main()
