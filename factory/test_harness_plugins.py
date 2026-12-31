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

    def test_a_client_is_known_by_its_queue_name_and_only_for_what_it_declares(self):
        exposed = {name for name in itl_plugins.load(ROOT).manifests if name.startswith("harness.")}
        self.assertEqual(exposed, {harness_plugins.provider(client) for client in agent_client.ADAPTERS})
        for client in agent_client.ADAPTERS:
            report = harness_plugins.named(client)
            self.assertEqual((report["selected_by"], report["operations"], report["provides"], report["public"]),
                             ("exact ID", ["plan"], ["harness-plan/v1"], ["factory.clients.harness_plan.propose"]))
            self.assertEqual(report["answers"]["authorized"], "unknown")
            self.assertEqual("Not eligible for any queue role." in report["limits"], client in agent_client.OFFLINE_CLIENTS)
        with self.assertRaisesRegex(itl_plugins.PluginError, "is not listed"):
            harness_plugins.named("unknown")
        with self.assertRaisesRegex(itl_plugins.PluginError, "is not declared"):  # nobody chooses between implementations of a turn
            harness_plugins.named("codex", "harness-execution/v1")

    def test_both_reviews_keep_twelve_entries_and_need_no_agent(self):
        catalog = itl_plugins.load(ROOT)
        for project in ("java", "pelican"):
            report = catalog.resolve(interface="loop-review/v1", project=project)
            self.assertEqual(report["id"], f"{project}.run-review")
            self.assertEqual(report["settings"]["page_size"]["value"], 12)
            self.assertEqual([item["name"] for item in report["external"] if not item["optional"]], ["python"])


if __name__ == "__main__":
    unittest.main()
