import base64
import unittest

import project_consumer as consumer


class ConsumerObservations(unittest.TestCase):
    def test_provider_needs_the_registered_bundle_and_an_independent_instance(self):
        archive = {"file": "shipped.jar", "sha256": "ab" * 32}
        rule = dict(provider="example.Added", name="new", controlProvider="example.Baseline",
                    controlName="old", loader="platform parent, one bundle")
        descriptor = "example.Baseline\nexample.Added\n"
        identity = {"descriptorSha256": consumer.digest(descriptor.encode())}
        rows = [["interface", "shipped.jar"]]
        for cls, name in [("example.Added", "new"), ("example.Baseline", "old")]:
            rows.extend([["declared", cls], ["enumerated", cls, "shipped.jar"], ["selected", cls, name, "shipped.jar"]])
        read = dict(rows=rows, descriptor=descriptor, bundle="shipped.jar", loader=rule["loader"], callerClassSha256="cd"*32, **identity)
        facts, _, _ = consumer.service(read, archive, identity, rule)
        self.assertEqual(facts, {"advertised": True, "instantiated": True, "control": True})
        with self.assertRaisesRegex(consumer.Problem, "independent service"):
            consumer.service(read, archive, identity, {**rule, "controlProvider": rule["provider"]})
        rows[-1][-1] = "loose.jar"
        with self.assertRaisesRegex(consumer.Problem, "wrong class origin"):
            consumer.service(read, archive, identity, rule)

    def test_published_model_and_downstream_readback_are_checked_separately(self):
        raw = b'<project xmlns="urn:maven"><modelVersion>4.0.0</modelVersion></project>'
        rule = dict(consumerVersion="3", controlSentinel="base", gatedProfile="mixed", jdkGate="21",
                    gatedSentinel="jdk-only", plainSentinel="plain", nonmatchingProfile="unrelated")
        read = dict(older="3", control={"exit": 0, "sentinels": ["base"]}, producer={"exit": 0},
                    emittedPom=base64.b64encode(raw).decode(), pomSha256=consumer.digest(raw),
                    serialized={"modelVersion": "4.0.0", "dependencies": [], "profiles": []},
                    consumer={"exit": 0, "sentinels": ["base"]})
        self.assertFalse(consumer.pom(read, rule)[0]["profileRetained"])
        with self.assertRaisesRegex(consumer.Problem, "independent consumer"):
            consumer.pom({**read, "control": None}, rule)
        read["serialized"]["profiles"] = ["invented"]
        with self.assertRaisesRegex(consumer.Problem, "differs from the emitted POM"):
            consumer.pom(read, rule)
