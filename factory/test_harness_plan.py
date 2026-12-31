"""The catalog's plan beside every check that decides a client, model and effort today. No client is started."""
from itertools import product
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from engine.python import itl_plugins
from factory.areas import load
from factory.clients import agent_client, harness_plan as plans, harness_plugins

ROOT = Path(__file__).resolve().parents[1]
queue_settings, run_record, single_run = (load(f"factory.briefs.{name}") for name in ("queue_settings", "run_record", "single_run"))
CLIENTS = (*agent_client.ADAPTERS, "unknown")
MODELS = ("claude-fable-5-2", "claude-opus-5-6", "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-",
          "gpt-6.3-astra", "gpt-6.2-sol", "gemini-4-carbon", "gemini-4-neon", "gemini-4-carbon-high", "gemini-4-hydrogen",
          "fixture/local", "fixture/other", "llama-5", "opus", "")
EFFORTS = (*agent_client.EFFORTS, "mega", "")


class Parity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = itl_plugins.load(ROOT)

    def propose(self, *request, requires=()):
        return plans.propose(*request, requires, catalog=self.catalog)

    def accepted(self, check, *args):
        try:
            return check(*args)
        except agent_client.Problem:
            return None

    def test_every_request_gets_the_answer_of_the_client_that_decides_today(self):
        kept = 0
        for request in product(CLIENTS, MODELS, EFFORTS):
            today, report = self.accepted(agent_client.plan, *request), self.propose(*request)
            with self.subTest(request):
                self.assertEqual(report["outcome"], "refused" if today is None else "proposed", report["reasons"])
                if today is None:
                    self.assertTrue(report["reasons"])
                    continue
                kept += 1
                turn = plans.as_turn(report)
                # The offline workers add settings of their own to the same three fields.
                self.assertEqual(turn, {key: today[key] for key in turn})
                if request[0] in agent_client.CLIENTS:
                    self.assertEqual(turn, today)
        self.assertGreater(kept, 100)

    def test_a_queued_role_is_planned_exactly_where_the_queue_takes_its_settings(self):
        roles = (("domain", ("client", "model", "effort")), ("setup", ("setupClient", "setup", "setupEffort")),
                 ("review", ("reviewClient", "review", "reviewEffort")))
        for request in product(CLIENTS, MODELS, EFFORTS):
            if not all(request):
                continue  # The queue reads an empty setting as one that is not given.
            planned = self.propose(*request, requires=[plans.QUEUED])["outcome"] == "proposed"
            for role, keys in roles:
                over = dict(zip(keys, request, strict=True))
                with self.subTest(over):
                    self.assertEqual(self.accepted(queue_settings.checked_kind, "trial", over, ROOT) is not None, planned, role)

    def test_an_automatic_reviewer_opposes_the_family_and_not_only_the_client(self):
        for client, model in (("claude", "claude-opus-5-6"), ("codex", "claude-opus-5-6"), ("codex", "gpt-6.3-astra"),
                              ("agy", "claude-fable-5-2"), ("agy", "gemini-4-neon")):
            with self.subTest(client=client, model=model):
                reviewer = run_record.resolve_review("auto", "auto", "auto", client, model)
                domain, review = (self.propose(*request, requires=[plans.QUEUED]) for request in ((client, model, "high"), reviewer))
                self.assertNotEqual(domain["effective"]["family"], review["effective"]["family"])
        # The same model through another CLI is no second opinion, and the answer shows it.
        twice = [self.propose(client, "claude-sonnet-5-5", "high")["effective"]["family"] for client in ("claude", "agy")]
        self.assertEqual(twice, ["claude", "claude"])

    def test_a_run_starts_with_the_plan_and_keeps_the_client_it_has(self):
        run = SimpleNamespace(name="trial")
        def start(asked, stored):
            a = SimpleNamespace(client=asked, model=None, effort=None, session=None)
            return single_run.start_client(run, a, stored, True, ROOT)
        with patch.object(agent_client, "codex_ready", return_value=[]), patch.object(agent_client, "agy_ready", return_value=[]):
            for client in agent_client.CLIENTS:
                stored = dict(client=client, model="claude-fable-5-2", effort="max")
                report = self.propose(*stored.values(), requires=[plans.QUEUED])
                self.assertEqual(start(None, stored), (client, plans.as_turn(report)))
            with self.assertRaisesRegex(agent_client.Problem, "keeps the client it started with"):
                start("codex", dict(client="claude", model="claude-fable-5-2", effort="max"))


class Answers(unittest.TestCase):
    def test_the_controls_of_the_plan(self):
        for client, model, effort, effective, changed in (
                ("claude", "claude-opus-5-6", "high", ("claude-opus-5-6", "high"), []),
                ("codex", "claude-opus-5-6", "high", ("gpt-6.2-sol", "high"), ["model"]),
                ("agy", "claude-fable-5-2", "max", ("gemini-4-carbon", "high"), ["model", "effort"]),
                ("codex", "gpt-6.3-astra", "ultra", ("gpt-6.3-astra", "ultra"), []),
                ("pi", "fixture/local", "low", ("fixture/local", "low"), []),
                ("opencode", "fixture/local", "low", ("fixture/local", "low"), [])):
            with self.subTest(client=client, model=model):
                report = plans.propose(client, model, effort)
                self.assertEqual((report["effective"]["model"], report["effective"]["effort"]), effective)
                self.assertEqual([row["field"] for row in report["adjustments"]], changed)
                self.assertEqual(report["requested"], dict(model=model, effort=effort, requires=[]))

    def test_four_facts_stay_apart_and_nothing_is_probed(self):
        with patch("shutil.which", side_effect=AssertionError), patch("subprocess.Popen", side_effect=AssertionError):
            proposed = plans.propose("codex", "gpt-6.3-astra", "high", [plans.QUEUED])
            refused = plans.propose("pi", "fixture/local", "low", [plans.QUEUED])
            absent = plans.propose("unknown", "gpt-6.3-astra", "high")
        self.assertEqual(list(proposed["answers"].values()), ["yes", "yes", "unknown", "unknown"])
        self.assertEqual(proposed["tools"], [dict(name="codex", found="unknown")])
        self.assertEqual(list(refused["answers"].values()), ["yes", "no", "unknown", "unknown"])
        self.assertEqual(list(absent["answers"].values()), ["no", "unknown", "unknown", "unknown"])
        self.assertIn("unknown capability", plans.propose("codex", "gpt-6.3-astra", "high", ["telepathy"])["reasons"][0])

    def test_capabilities_are_those_of_the_queue_and_every_listed_client_has_an_implementation(self):
        listed = {name for name in itl_plugins.load(ROOT).manifests if name.startswith("harness.")}
        self.assertEqual(listed, set(plans.HARNESSES))
        for client in agent_client.ADAPTERS:
            capable = plans.HARNESSES[harness_plugins.provider(client)].capabilities
            self.assertEqual(plans.QUEUED in capable, client in agent_client.CLIENTS)
            self.assertEqual(plans.OFFLINE in capable, client in agent_client.OFFLINE_CLIENTS)

    def test_the_command_prints_the_answer_and_exits_by_its_outcome(self):
        def run(*argv):
            with redirect_stdout(io.StringIO()) as out:
                return plans.main(argv), json.loads(out.getvalue())
        code, report = run("--client", "codex", "--model", "claude-opus-5-6", "--effort", "high")
        self.assertEqual((code, report), (0, plans.propose("codex", "claude-opus-5-6", "high")))
        self.assertEqual(run("--client", "pi", "--model", "gpt-6.3-astra", "--effort", "low")[0], 1)


if __name__ == "__main__":
    unittest.main()
