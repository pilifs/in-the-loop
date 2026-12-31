"""The checkout's own catalog, and the client names that the queue already uses."""
from pathlib import Path
import unittest

from engine.python import itl_plugins
from factory.clients import agent_client, harness_plugins

ROOT = Path(__file__).resolve().parents[1]


class HarnessPlugins(unittest.TestCase):
    def test_the_repository_catalog_has_no_problem(self):
        report = itl_plugins.load(ROOT).check()
        self.assertEqual(report["problems"], [])
        self.assertGreaterEqual(report["selections"], 4)

    def test_a_listed_client_is_known_by_its_queue_name_and_an_unlisted_one_is_refused(self):
        exposed = {name for name in itl_plugins.load(ROOT).manifests if name.startswith("harness.")}
        self.assertEqual(exposed, {"harness.codex", "harness.pi"})
        self.assertLessEqual(exposed, {harness_plugins.provider(client) for client in agent_client.ADAPTERS})
        for client in ("codex", "pi"):
            report = harness_plugins.named(client)
            self.assertEqual((report["selected_by"], report["operations"]), ("exact ID", ["plan"]))
            self.assertEqual(report["answers"]["authorized"], "unknown")
        for client in ("claude", "unknown"):
            with self.assertRaisesRegex(itl_plugins.PluginError, "is not listed"):
                harness_plugins.named(client)
        with self.assertRaisesRegex(itl_plugins.PluginError, "does not provide|is not declared"):
            harness_plugins.named("pi", "harness-execution/v1")

    def test_declared_entry_points_exist_and_pi_says_what_its_plan_refuses(self):
        # A test may import a provider. The resolver never does.
        self.assertEqual(harness_plugins.named("codex")["public"], ["factory.clients.agent_client.plan"])
        self.assertTrue(callable(agent_client.plan))
        self.assertFalse(agent_client.plan("pi", "fixture/local", "low")["queueEligible"])
        with self.assertRaises(agent_client.Problem):
            agent_client.plan("pi", "gpt-6.3-astra", "low")
        self.assertIn("Not eligible for any queue role.", harness_plugins.named("pi")["limits"])

    def test_both_reviews_keep_twelve_entries_and_need_no_agent(self):
        catalog = itl_plugins.load(ROOT)
        for project in ("java", "pelican"):
            report = catalog.resolve(interface="loop-review/v1", project=project)
            self.assertEqual(report["id"], f"{project}.run-review")
            self.assertEqual(report["settings"]["page_size"]["value"], 12)
            self.assertEqual([item["name"] for item in report["external"] if not item["optional"]], ["python"])


if __name__ == "__main__":
    unittest.main()
