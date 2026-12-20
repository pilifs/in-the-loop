#!/usr/bin/env python3
"""Tests for the settings a brief has by its kind (brief_queue.py, KINDS: llm-dlc/loops/brief-kinds.json): which
settings a brief or a Proof Workflow phase is started with when nothing is given with its entry, that an entry's own
still win, that `previous` is the last session of the same kind and client, that an entry queued before the kinds'
file resolves as it always did, and that a run's record names its kind and its settings.
Run: python3 llm-dlc/tools/test_queue_kinds.py
In process: no run is started (the run tool is a stand-in), no model is called, and nothing touches this repository,
~/.claude or ~/.cache. The kinds here are made up, so that a person's change to the real file fails no test."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import brief_queue
import single_run

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402,F401

REPO = Path(__file__).resolve().parents[2]
TEMPLATE = "# Texts\n\n## First text\n\nFirst of {name}: {{brief}}.\n\n## Continue message\n\nGo on, {name}: {{brief}}.\n"
A, B, X = (f"{c * 8}-{c * 4}-{c * 4}-{c * 4}-{c * 12}" for c in "abd")  # made-up session ids
# Made-up kinds: models that no person would put in the real file, so that a test never passes by a default.
KINDS = {"schema": brief_queue.KINDS_SCHEMA, "kinds": {
    "pull-requests": {"for": "proving pull requests", "settings": {
        "client": "codex", "model": "gpt-made-up-prs", "effort": "max", "session": "previous", "setup": "claude-made-up-setup",
        "setupEffort": "medium", "prompt": "aspirational", "generateClient": "codex", "generate": "gpt-made-up-author",
        "generateEffort": "ultra", "generateSession": "previous", "generateCompactAt": "500k"}},
    "product": {"for": "the tooling", "settings": {
        "client": "claude", "model": "claude-made-up-product", "effort": "high", "session": "previous", "setup": "none",
        "prompt": "aspirational-product"}},
    "proof-generate": {"for": "a case's author", "settings": {"generateClient": "codex", "generate": "gpt-made-up-case-author",
                                                              "generateEffort": "xhigh", "generateCompactAt": "400k"}},
    "proof-setup": {"for": "a case's setup", "settings": {"setup": "claude-made-up-case-setup", "setupEffort": "low"}},
    "proof-domain": {"for": "a case's proof", "settings": {"client": "codex", "model": "gpt-made-up-case", "effort": "high",
                                                          "prompt": "project"}}}}


def as_before(defaults: dict, entry: dict) -> dict:
    """An entry's settings as brief_queue.effective resolved them until the kinds' file (its code of 2026-12-04, kept
    here as the oracle): the queue's defaults under the entry's own, and nothing between."""
    s = {**brief_queue.DEFAULTS, **defaults, **entry.get("settings", {})}
    if entry.get("generatedBy"):
        s.update(prompt="project", generate="none")
        if entry.get("project") and s["setup"] == "none":
            s["setup"] = single_run.SETUP_MODEL
    elif entry.get("project") and s["generate"] == "none":
        s["generate"] = single_run.GENERATE_MODEL
    kind = s["kind"] if s.get("kind") in brief_queue.KIND_PROMPT else entry.get("kind")
    s["kind"] = kind if kind in brief_queue.KIND_PROMPT else "pull-requests"
    if s["prompt"] == brief_queue.BY_KIND:
        s["prompt"] = brief_queue.KIND_PROMPT[s["kind"]]
    return s


class World(unittest.TestCase):
    """A made-up checkout with the kinds' file, the templates, a folder of briefs, and a queue whose runs are
    recorded instead of started."""
    kinds = KINDS

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        # The made-up checkout lasts one test and nothing reads it after a power cut. The queue syncs every record
        # it writes, which was three quarters of the time of the tests built on this world.
        unsynced = mock.patch("os.fsync", lambda fd: None)
        unsynced.start()
        self.addCleanup(unsynced.stop)
        (self.root / "llm-dlc/loop-summaries").mkdir(parents=True)
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        if self.kinds is not None:
            (self.root / brief_queue.KINDS).write_text(json.dumps(self.kinds, indent=1) + "\n")
        for name in ("aspirational", "aspirational-product", "project"):
            (self.root / f"llm-dlc/loops/domain-prompt-{name}.md").write_text(TEMPLATE.format(name=name))
        self.briefs = self.root / "analysis"
        self.briefs.mkdir()
        (self.briefs / "tool-brief.md").write_text("# Make the tool refuse what it cannot read\n\nIt should say why.\n")
        (self.briefs / "other-brief.md").write_text("# Make the tool say more\n\nIn its report.\n")
        (self.briefs / "prs.md").write_text("- https://github.com/made/up/pull/1\n- https://github.com/made/up/pull/2\n")
        (self.briefs / "campaign-brief.md").write_text("# A campaign\n\nProve https://github.com/made/up/pull/7 and its neighbours.\n")
        self.started, self.commits = [], []

        def checkouts_pipeline(*args):
            raise AssertionError(f"the test reached the checkout's own job pipeline ({' '.join(args)}): stand in for it")

        def run_tool(root, command, run, *args):
            args = [str(a) for a in args]
            self.started.append((command, run, args))
            return {"session": args[args.index("--session") + 1] if "--session" in args else f"new-session-{len(self.started)}",
                    "model": args[args.index("--model") + 1] if "--model" in args else None}

        for p in (mock.patch.object(brief_queue, "run_tool", run_tool),
                  mock.patch.object(brief_queue, "onto_line", lambda root, w: "a stand-in"),
                  mock.patch.object(brief_queue, "take_inbox", lambda root: []),
                  mock.patch.object(brief_queue, "commit", lambda root, paths, title, body: self.commits.append((list(paths), title))),
                  mock.patch.object(brief_queue.run_common, "workspaces", lambda root: {}),
                  # The made-up checkout has no jobs. The job pipeline the queue would ask is the real checkout's
                  # (jobs/setup.py runs it where the code is): its view of every job there took 8 s and 2.7 GB a call,
                  # and a test's answer must not depend on it.
                  mock.patch("project_evidence.job_setup.queue_view", lambda: {}),
                  mock.patch("project_evidence.job_setup.pipeline", checkouts_pipeline),
                  mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *a: None),
                  mock.patch.object(brief_queue.single_run, "session_context", lambda folder, client, session: {"contextTokens": 1000}),
                  mock.patch.object(brief_queue.Path, "home", return_value=self.root / "home"),
                  mock.patch.dict(os.environ, {"BRIEF_QUEUE_INBOX": str(self.root / "no-inbox")})):
            p.start()
            self.addCleanup(p.stop)

    def queue(self, *args):
        """A queue command: (exit code, what it printed as data where it is data, what it said on stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = brief_queue.main([str(a) for a in args], root=self.root)
        text = out.getvalue()
        return code, (json.loads(text) if text.lstrip().startswith(("{", "[")) else text), err.getvalue()

    def add(self, brief: str, *more) -> dict:
        code, out, err = self.queue("add", self.briefs / brief, *more)
        self.assertEqual(code, 0, err)
        return out

    def next(self) -> tuple[str, str, list[str], dict]:
        """One `next`: the command the run tool was given, the run, its arguments, and the record of the start."""
        before = len(self.started)
        report = brief_queue.cmd_next(self.root, False)
        self.assertEqual(len(self.started), before + 1, report)
        command, run, args = self.started[-1]
        return command, run, args, json.loads(args[args.index("--queue-record") + 1])

    @staticmethod
    def given(args: list[str], *flags: str) -> tuple:
        return tuple(args[args.index(f) + 1] if f in args else None for f in flags)

    def entry(self, name: str) -> dict:
        return next(e for e in brief_queue.read(self.root)["entries"] if e["name"] == name)

    def log(self) -> list[dict]:
        return [json.loads(line) for line in brief_queue.queue_state.journal_bytes(self.root).decode().splitlines()]


class TheWorldHasNoJobs(World):
    def test_the_queue_view_is_the_worlds_own_and_the_checkouts_pipeline_is_never_run(self):
        import project_evidence
        self.assertEqual(project_evidence.job_setup.queue_view(), {})
        with self.assertRaisesRegex(AssertionError, "the checkout's own job pipeline \\(view --batch b\\)"):
            project_evidence.job_setup.pipeline("view", "--batch", "b")


class ABriefRunsWithItsKindsSettings(World):
    def test_a_product_brief_added_with_no_settings_runs_with_the_product_kinds_model_effort_session_and_texts(self):
        with brief_queue.locked(self.root) as data:  # the last product session of each client, and a campaign's
            brief_queue.record_session(data, "claude", A, "product")
            brief_queue.record_session(data, "claude", X, "pull-requests")
        added = self.add("tool-brief.md")
        self.assertEqual((added["kind"], added[brief_queue.SETTINGS_BY], added["settings"]), ("product", "kind", {}))
        self.assertEqual(added["runsWith"]["domain"]["model"], "claude-made-up-product (kind product)")
        self.assertNotIn("setup", added["runsWith"], "the product kind has no setup phase")
        command, run, args, record = self.next()
        # No setup run first: the kind's `setup` is none. The domain run is the kind's client, model and effort, in
        # the last session of the same kind and client, never the campaign's, which was the client's last.
        self.assertEqual((command, run), ("start", "tool"))
        self.assertEqual(self.given(args, "--client", "--model", "--effort", "--session"), ("claude", "claude-made-up-product", "high", A))
        first = Path(args[args.index("--prompt-file") + 1]).read_text()
        self.assertTrue(first.startswith("First of aspirational-product: "), first)
        # The run's record names the kind and the settings it ran with, each with where it came from.
        self.assertEqual((record["entry"], record["phase"], record["kind"]), ("tool", "domain", "product"))
        self.assertEqual({k: record["settings"][k] for k in ("client", "model", "effort", "session", "prompt")},
                         {"client": "claude", "model": "claude-made-up-product", "effort": "high", "session": "previous",
                          "prompt": "aspirational-product"})
        self.assertEqual({record["from"][k] for k in ("client", "model", "effort", "session", "prompt")}, {"kind product"})
        self.assertEqual(record["from"]["handover"], "built-in", "what the kind does not settle is the queue's default")
        started = self.log()[-1]
        self.assertEqual((started["action"], started["ranWith"], self.entry("tool")["ranWith"]["domain"]), ("start", record, record))
        reported = next(r for r in brief_queue.cmd_report(self.root) if r["name"] == "tool")["runs"][0]
        self.assertEqual((reported["run"], reported["ranWith"]["kind"], reported["ranWith"]["settings"]["model"], reported["ranWith"]["from"]["model"]),
                         ("tool", "product", "claude-made-up-product", "kind product"))

    def test_a_list_of_pull_requests_and_a_brief_that_proves_them_run_with_their_own(self):
        self.add("prs.md")
        command, run, args, record = self.next()
        self.assertEqual((command, run), ("generate", "prs-generate"))
        self.assertEqual(self.given(args, "--client", "--model", "--effort", "--compact-at"),
                         ("codex", "gpt-made-up-author", "ultra", "500k"))
        self.assertEqual((record["kind"], record["phase"], record["from"]["generate"]), ("pull-requests", "generate", "kind pull-requests"))
        self.assertEqual(self.entry("prs")["auto"], ["generate"], "`add` put the model there: nobody gave it")
        root = self.root
        self.setUp()  # another queue: a brief that names a pull request in a sentence
        shutil.rmtree(root, True)
        self.add("campaign-brief.md")
        command, run, args, record = self.next()
        self.assertEqual((command, run, self.given(args, "--client", "--model", "--effort")), ("setup", "campaign-setup", ("claude", "claude-made-up-setup", "medium")))
        self.assertEqual((record["kind"], record["settings"], record["from"]),
                         ("pull-requests", {"setupClient": "claude", "setup": "claude-made-up-setup", "setupEffort": "medium"},
                          {"setupClient": "built-in", "setup": "kind pull-requests", "setupEffort": "kind pull-requests"}))
        with brief_queue.locked(self.root) as data:  # the setup has landed and its notes are in: the domain run is due
            data["entries"][0]["done"] = ["setup-start", "setup-land", "notes"]
        command, run, args, record = self.next()
        self.assertEqual((command, self.given(args, "--client", "--model", "--effort")), ("start", ("codex", "gpt-made-up-prs", "max")))
        self.assertTrue(Path(args[args.index("--prompt-file") + 1]).read_text().startswith("First of aspirational: "))

    def test_an_entrys_own_setting_still_wins_and_the_queues_default_stands_under_the_kinds(self):
        data = brief_queue.read(self.root)
        data["kinds"]["product"]["proofModes"] = {"named-brief": "two-pr-fork"}
        named = {"name": "named-brief", "kind": "product", brief_queue.SETTINGS_BY: "kind"}
        self.assertEqual(brief_queue.resolved(data, named)[0]["proofMode"], "two-pr-fork")
        self.assertEqual(brief_queue.resolved(data, {**named, "settings": {"proofMode": "single-parent"}})[0]["proofMode"],
                         "single-parent")
        self.assertEqual(self.queue("defaults", "effort=low", "memory=7G")[0], 0)  # the queue's defaults: under a kind's
        self.add("tool-brief.md", "effort=xhigh", "session=new")
        command, run, args, record = self.next()
        self.assertEqual(self.given(args, "--client", "--model", "--effort", "--session", "--memory"),
                         ("claude", "claude-made-up-product", "xhigh", None, "7G"))
        self.assertEqual((record["from"]["effort"], record["from"]["session"], record["from"]["model"]), ("entry", "entry", "kind product"))
        # Without a setting of its own the kind's effort stands, over the queue's default.
        data = brief_queue.read(self.root)
        s, origin = brief_queue.resolved(data, {"name": "x", "kind": "product", "settings": {}, brief_queue.SETTINGS_BY: "kind"})
        self.assertEqual((s["effort"], origin["effort"], s["memory"], origin["memory"]), ("high", "kind product", "7G", "queue"))
        # `generate MODEL` typed with the entry is its own; `--generate` alone, or a list, leaves it to the kind.
        self.add("prs.md", "generate=gpt-made-up-typed")
        (self.briefs / "notes.md").write_text("# Notes to plan from\n\nWhat the tool could do next.\n")
        self.add("notes.md", "--generate", "generateKind=product-planning")
        typed, planned = self.entry("prs"), self.entry("notes")
        self.assertEqual((typed.get("auto"), brief_queue.effective(data, typed)["generate"]), (None, "gpt-made-up-typed"))
        self.assertEqual((planned["auto"], planned["settings"]["generate"]), (["generate"], single_run.GENERATE_MODEL))

    def test_a_kinds_change_reaches_an_entry_queued_under_the_kinds_and_none_queued_before(self):
        self.add("tool-brief.md")
        with brief_queue.locked(self.root) as data:
            data["entries"].append({"name": "before", "state": "queued", "source": "b.md", "copy": "b.md", "done": [], "runs": {},
                                    "kind": "product", "settings": {}})
        code, out, err = self.queue("defaults", "--kind", "product", "model=claude-made-up-later", "effort=xhigh")
        self.assertEqual(code, 0, err)
        data = brief_queue.read(self.root)
        by_name = {e["name"]: brief_queue.effective(data, e) for e in data["entries"]}
        self.assertEqual((by_name["tool"]["model"], by_name["tool"]["effort"]), ("claude-made-up-later", "xhigh"))
        self.assertEqual({k: by_name["before"][k] for k in ("client", "model", "effort", "setup", "prompt")},
                         {"client": "codex", "model": "gpt-6.3-astra", "effort": "max", "setup": single_run.SETUP_MODEL,
                          "prompt": "aspirational-product"}, "an entry queued before the kinds' file: the built-in defaults, as before")

    def test_a_kind_the_file_defines_can_be_named_and_one_it_does_not_define_is_refused(self):
        code, out, err = self.queue("defaults", "--kind", "campaign", "--new", "for=a campaign over lists, run by Codex",
                                    "client=codex", "model=gpt-made-up-campaign", "effort=max", "prompt=aspirational-product", "setup=none")
        self.assertEqual(code, 0, err)
        added = self.add("tool-brief.md", "kind=campaign")
        self.assertEqual(added["runsWith"]["domain"]["model"], "gpt-made-up-campaign (kind campaign)")
        command, run, args, record = self.next()
        self.assertEqual((self.given(args, "--client", "--model"), record["kind"]), (("codex", "gpt-made-up-campaign"), "campaign"))
        self.assertTrue(Path(args[args.index("--prompt-file") + 1]).read_text().startswith("First of aspirational-product: "))
        code, out, err = self.queue("add", self.briefs / "other-brief.md", "kind=research")
        self.assertEqual(code, 1)
        self.assertIn("kind is pull-requests, product, campaign or auto", err)
        code, out, err = self.queue("set", "tool", "kind=proof-domain")  # a phase of the Proof Workflow is not a kind of brief
        self.assertEqual(code, 1)
        self.assertIn("kind is pull-requests, product, campaign or auto", err)


class PreviousIsTheLastSessionOfTheSameKindAndClient(World):
    def run_of(self, brief: str, *more) -> str | None:
        self.add(brief, *more)
        return self.given(self.next()[2], "--session")[0]

    def test_a_product_brief_never_continues_a_campaigns_session_nor_the_reverse(self):
        with brief_queue.locked(self.root) as data:
            brief_queue.record_session(data, "claude", A, "product")
            brief_queue.record_session(data, "claude", B, "pull-requests")
        self.assertEqual(brief_queue.queue_state.legacy_sessions(brief_queue.read(self.root))["lastSessions"], {"claude": B}, "the client's last, as it was kept before")
        data = brief_queue.read(self.root)
        self.assertEqual([brief_queue.previous_session(data, "claude", k) for k in ("product", "pull-requests")], [A, B])
        self.assertIsNone(brief_queue.previous_session(data, "codex", "product"), "a Claude session is never a Codex run's")
        self.assertEqual(self.run_of("tool-brief.md"), A)
        # The run it started is now the kind's last, and the campaign's stays the campaign's.
        with brief_queue.locked(self.root) as data:
            data["entries"][0]["state"] = "done"
        data = brief_queue.read(self.root)
        self.assertEqual(brief_queue.queue_state.legacy_sessions(data)["lastSessionsByKind"], {"product": {"claude": A}, "pull-requests": {"claude": B}})
        self.assertEqual(self.run_of("campaign-brief.md", "client=claude", "model=claude-made-up-x", "effort=high", "setup=none"), B)

    def test_a_queue_from_before_sessions_were_kept_by_kind_gives_its_session_to_the_kind_that_last_ran_with_the_client(self):
        campaign = {"name": "campaign-before", "state": "done", "source": "c.md", "copy": "c.md", "done": ["domain-start", "domain-land"],
                    "runs": {}, "kind": "pull-requests", "settings": {"client": "claude", "model": "claude-made-up-x"}}
        # A Proof Workflow phase ran later with the same client: it had a session of its own, and is not counted.
        case = {**campaign, "name": "case", "project": "verification/projects/made/up/1/abc"}
        (self.root / brief_queue.QUEUE).write_text(json.dumps({"defaults": {}, "lastSession": X, "lastSessionClient": "claude",
                                                               "lastSessions": {"claude": X}, "entries": [campaign, case]}))
        data = brief_queue.read(self.root)
        self.assertEqual(brief_queue.last_kind_of(data, "claude"), "pull-requests")
        self.assertEqual((brief_queue.previous_session(data, "claude", "pull-requests"), brief_queue.previous_session(data, "claude", "product")),
                         (X, None))
        self.assertIsNone(self.run_of("tool-brief.md"), "the product brief starts a new session")
        # Where nothing says whose the client's session was (told by hand, before any run), any kind continues it.
        (self.root / brief_queue.QUEUE).write_text(json.dumps({"defaults": {}, "lastSessions": {"claude": X}, "lastSession": X,
                                                               "lastSessionClient": "claude", "entries": []}))
        self.assertEqual(self.run_of("tool-brief.md"), X)

    def test_an_entry_queued_before_continues_the_clients_last_session_as_it_always_did(self):
        with brief_queue.locked(self.root) as data:
            brief_queue.record_session(data, "codex", A, "product")
            brief_queue.record_session(data, "codex", B, "pull-requests")
            data["entries"].append({"name": "before", "state": "queued", "source": "b.md", "copy": "b.md", "done": [], "runs": {},
                                    "kind": "product", "settings": {"setup": "none"}})
        args = self.next()[2]
        self.assertEqual(self.given(args, "--client", "--model", "--session"), ("codex", "gpt-6.3-astra", B))

    def test_a_session_told_by_hand_is_for_the_kind_named_or_for_every_kind_of_the_client(self):
        self.assertEqual(self.queue("defaults", "--last-session", A, "--last-session-client", "claude", "--kind", "product")[0], 0)
        data = brief_queue.read(self.root)
        self.assertEqual((brief_queue.previous_session(data, "claude", "product"), brief_queue.previous_session(data, "claude", "pull-requests")),
                         (A, None))
        self.assertEqual(self.queue("defaults", "--last-session", B, "--kind", "product")[0], 0)  # the kind's own client
        self.assertEqual(brief_queue.queue_state.legacy_sessions(brief_queue.read(self.root))["lastSessionsByKind"], {"product": {"claude": B}})
        self.assertEqual(self.queue("defaults", "--last-session", X, "--last-session-client", "claude")[0], 0)
        data = brief_queue.read(self.root)
        self.assertEqual([brief_queue.previous_session(data, "claude", k) for k in ("product", "pull-requests")], [X, X])
        code, out, err = self.queue("defaults", "--last-session", A, "--kind", "proof-domain")
        self.assertEqual(code, 1)
        self.assertIn("a phase of the Proof Workflow starts in a session of its own", err)


class AnEntryQueuedBeforeKeepsItsSettings(World):
    # The shapes of the real queue on 2026-12-04 (llm-dlc/loop-summaries/queue.json), with made-up names: none has
    # SETTINGS_BY, since each was queued before the kinds' file was there.
    BEFORE = [
        {"name": "tooling-typed", "kind": "product", "settings": {"client": "claude", "model": "claude-fable-5-2", "effort": "high",
                                                                  "session": A, "prompt": "aspirational-product", "setup": "none"}},
        {"name": "product-untyped", "kind": "product", "settings": {"prompt": "aspirational-product", "setup": "none"}},
        {"name": "said-product", "kind": "pull-requests", "settings": {"kind": "product", "setup": "none"}},
        {"name": "campaign", "kind": "pull-requests", "settings": {"prompt": "aspirational-product"}},
        {"name": "no-kind", "settings": {}},
        {"name": "no-kind-held", "settings": {"holdAfter": "yes", "session": "new"}},
        {"name": "planning", "kind": "product", "brief": "llm-dlc/loops/planning-brief.md",
         "settings": {"generateKind": "product-planning", "generateSession": "new", "generate": "gpt-6.2-astra"}},
        {"name": "list", "kind": "pull-requests", "brief": "llm-dlc/loops/list-brief.md", "settings": {"generate": "gpt-6.2-astra"}},
        {"name": "list-brief", "kind": "pull-requests", "generatedBy": "list", "settings": {"generate": "none"}},
        {"name": "case", "kind": "pull-requests", "project": "verification/projects/made/up/1/abc", "brief": "llm-dlc/loops/case-brief.md",
         "settings": {"generate": "gpt-6.2-astra"}},
        {"name": "case-brief", "kind": "pull-requests", "project": "verification/projects/made/up/1/abc", "generatedBy": "case",
         "settings": {"generate": "none"}},
        {"name": "case-direct", "project": "verification/projects/made/up/2/abc", "settings": {}},
    ]

    def test_every_shape_of_the_real_queue_resolves_to_exactly_what_it_did(self):
        for defaults in ({}, {"client": "claude", "model": "claude-opus-5-5", "prompt": "aspirational", "setup": "none"}):
            (self.root / brief_queue.QUEUE).write_text(json.dumps({"defaults": defaults, "entries": [
                {"state": "queued", "source": "s.md", "copy": "s.md", "done": [], "runs": {}, **e} for e in self.BEFORE]}))
            data = brief_queue.read(self.root)
            self.assertEqual(set(data["kinds"]), set(KINDS["kinds"]), "the kinds' file is there, and read")
            for entry in data["entries"]:
                s, origin = brief_queue.resolved(data, entry)
                self.assertEqual(s, as_before(defaults, entry), entry["name"])
                self.assertFalse([k for k, v in origin.items() if v.startswith("kind ") and k != "prompt"], entry["name"])

    def test_the_brief_of_a_list_queued_before_resolves_as_its_list_does(self):
        lists = self.root / "lists"
        lists.mkdir()
        (lists / "old.md").write_text("- https://github.com/made/up/pull/1\n")
        (self.root / "llm-dlc/loops/old-brief.md").write_text("# The brief\n\nhttps://github.com/made/up/pull/1 is proved so.\n")
        (self.root / brief_queue.QUEUE).write_text(json.dumps({"defaults": {}, "entries": [
            {"name": "old", "state": "generate", "source": str(lists / "old.md"), "copy": "llm-dlc/loops/old.md", "kind": "pull-requests",
             "done": ["generate-start", "generate-land"], "runs": {"generate": "old-generate"}, "settings": {"generate": "gpt-6.2-astra"},
             "brief": "llm-dlc/loops/old-brief.md", "beside": str(lists / "old-brief.md"), "pullRequests": ["made/up#1"]}]}))
        with brief_queue.locked(self.root) as data:
            brief_queue.written_brief(self.root, data, data["entries"][0])
            made = next(e for e in data["entries"] if e["name"] == "old-brief")
            self.assertNotIn(brief_queue.SETTINGS_BY, made)
            self.assertEqual(brief_queue.effective(data, made), as_before({}, made))


class TheProofWorkflowsPhases(World):
    def case(self, data: dict, **more) -> dict:
        seed = self.briefs / "prs.md"
        made = brief_queue.make_entry(self.root, data, seed, name="case", over={"generate": single_run.GENERATE_MODEL}, auto=("generate",))
        made.update(project="verification/projects/made/up/1/abc", **more)
        return made

    def test_a_case_queued_under_the_kinds_has_each_phases_settings_and_a_change_reaches_it(self):
        with brief_queue.locked(self.root) as data:
            case = self.case(data)
            child = {"name": "case-brief", "state": "queued", "source": "c.md", "copy": "c.md", "done": [], "runs": {}, "kind": "pull-requests",
                     "settings": {"generate": "none"}, "generatedBy": "case", "project": case["project"], brief_queue.SETTINGS_BY: "kind"}
            data["entries"].append(child)
        data = brief_queue.read(self.root)
        s, origin = brief_queue.resolved(data, case)
        self.assertEqual({k: (s[k], origin[k]) for k in ("generate", "generateClient", "generateEffort", "generateCompactAt")},
                         {"generate": ("gpt-made-up-case-author", "kind proof-generate"), "generateClient": ("codex", "kind proof-generate"),
                          "generateEffort": ("xhigh", "kind proof-generate"), "generateCompactAt": ("400k", "kind proof-generate")})
        s, origin = brief_queue.resolved(data, child)
        self.assertEqual({k: (s[k], origin[k]) for k in ("setup", "setupEffort", "client", "model", "effort", "prompt", "generate")},
                         {"setup": ("claude-made-up-case-setup", "kind proof-setup"), "setupEffort": ("low", "kind proof-setup"),
                          "client": ("codex", "kind proof-domain"), "model": ("gpt-made-up-case", "kind proof-domain"),
                          "effort": ("high", "kind proof-domain"), "prompt": ("project", "kind proof-domain"), "generate": ("none", "workflow")})
        # The dispatcher starts each phase in a session of its own: the record says that it, not the kind, set it.
        record = brief_queue.ran_with(child, {**s, "session": "new"}, s, origin, "domain")
        self.assertEqual((record["kind"], record["settings"]["session"], record["from"]["session"], record["from"]["model"]),
                         ("proof-domain", "new", "dispatcher", "kind proof-domain"))
        self.assertEqual(brief_queue.ran_with(child, s, s, origin, "setup")["kind"], "proof-setup")
        # One command changes a phase's model for every case not yet started; a setting given with a case stands over it.
        self.assertEqual(self.queue("defaults", "--kind", "proof-setup", "setup=claude-made-up-later")[0], 0)
        data = brief_queue.read(self.root)
        self.assertEqual(brief_queue.effective(data, child)["setup"], "claude-made-up-later")
        self.assertEqual(brief_queue.effective(data, {**child, "settings": {"generate": "none", "setup": "claude-made-up-own"}})["setup"],
                         "claude-made-up-own")
        self.assertEqual(brief_queue.effective(data, {**case, "auto": [], "settings": {"generate": "gpt-made-up-typed"}})["generate"],
                         "gpt-made-up-typed")

    def test_a_phases_session_is_the_dispatchers_and_not_a_setting(self):
        for kind, pair in (("proof-domain", "session=previous"), ("proof-generate", "generateSession=previous"), ("proof-setup", "client=codex")):
            code, out, err = self.queue("defaults", "--kind", kind, pair)
            self.assertEqual(code, 1, pair)
            self.assertIn(f"the kind {kind} does not settle {pair.split('=')[0]}", err)
        self.assertIn("starts in a session of its own", self.queue("defaults", "--kind", "proof-domain", "session=previous")[2])
        self.assertIn("every Proof Workflow case has a setup phase", self.queue("defaults", "--kind", "proof-setup", "setup=none")[2])

    def test_a_product_planning_generated_brief_keeps_its_kinds_prompt_and_explicit_override(self):
        data = brief_queue.read(self.root)
        planned = {"name": "plan-brief", "state": "queued", "source": "p.md", "copy": "p.md", "done": [], "runs": {},
                   "kind": "product", "settings": {"generate": "none"}, "generatedBy": "plan", brief_queue.SETTINGS_BY: "kind"}
        s, origin = brief_queue.resolved(data, planned)
        self.assertEqual((s["prompt"], origin["prompt"]), ("aspirational-product", "kind product"))
        pr_list = {**planned, "name": "list-brief", "kind": "pull-requests"}
        s2, origin2 = brief_queue.resolved(data, pr_list)
        self.assertEqual((s2["prompt"], origin2["prompt"]), ("project", "workflow"))
        override = {**pr_list, "settings": {"generate": "none", "prompt": "aspirational"}}
        s3, origin3 = brief_queue.resolved(data, override)
        self.assertEqual((s3["prompt"], origin3["prompt"]), ("aspirational", "entry"))


class TheOneCommand(World):
    def test_defaults_shows_the_kinds_and_a_change_is_checked_logged_and_committed_with_the_file(self):
        code, shown, err = self.queue("defaults")
        self.assertEqual((code, shown["kindsFile"], set(shown["kinds"])), (0, brief_queue.KINDS, set(KINDS["kinds"])))
        self.assertEqual(shown["kinds"]["product"]["settings"], KINDS["kinds"]["product"]["settings"])
        self.assertEqual(shown["kinds"]["product"]["anEntryWithNoSettingsRunsWith"]["handover"], "compact (built-in)")
        self.assertEqual(shown["kinds"]["product"]["anEntryWithNoSettingsRunsWith"]["model"], "claude-made-up-product (kind product)")
        before = (self.root / brief_queue.KINDS).read_text()
        for pairs, why in ((("model=gpt-made-up",), "is not a Claude model"),                    # the kind's client is claude
                           (("effort=ultra",), "is an effort of Codex's alone"),
                           (("prompt=no-such-template",), "no prompt template"),
                           (("memory=7G",), "the kind product does not settle memory"),
                           (("generate=none",), "whether an entry has one is the entry's own"),
                           (("handover=sometimes",), "handover is compact, new, off")):
            code, out, err = self.queue("defaults", "--kind", "product", *pairs)
            self.assertEqual((code, (self.root / brief_queue.KINDS).read_text()), (1, before), pairs)
            self.assertIn(why, err, pairs)
        self.assertIn("no kind produkt", self.queue("defaults", "--kind", "produkt", "effort=high")[2])
        self.assertIn("is in llm-dlc/loops/brief-kinds.json already", self.queue("defaults", "--kind", "product", "--new", "effort=high")[2])
        self.assertEqual((self.commits, bool(brief_queue.queue_state.journal_bytes(self.root))), ([], False), "a refused change leaves nothing")
        # A client, its model and its effort that go together, in one command; `KEY=` takes a setting off the kind.
        code, out, err = self.queue("defaults", "--kind", "product", "client=codex", "model=gpt-made-up-other", "effort=ultra", "setup=")
        self.assertEqual(code, 0, err)
        kept = json.loads((self.root / brief_queue.KINDS).read_text())
        self.assertEqual(kept["kinds"]["product"]["settings"], {"client": "codex", "model": "gpt-made-up-other", "effort": "ultra",
                                                                "session": "previous", "prompt": "aspirational-product"})
        self.assertEqual((kept["schema"], kept["kinds"]["pull-requests"]), (KINDS["schema"], KINDS["kinds"]["pull-requests"]))
        self.assertEqual(out["changed"]["before"], KINDS["kinds"]["product"]["settings"])
        logged = self.log()[-1]
        self.assertEqual((logged["action"], logged["kind"], logged["settings"]["model"], logged["before"]["model"]),
                         ("defaults", "product", "gpt-made-up-other", "claude-made-up-product"))
        self.assertEqual(self.commits, [([brief_queue.KINDS, brief_queue.LOG], "Change the settings of the kind product")])
        # With the setting off the kind, the queue's default is what an entry of the kind resolves to.
        s, origin = brief_queue.resolved(brief_queue.read(self.root), {"name": "x", "kind": "product", "settings": {}, brief_queue.SETTINGS_BY: "kind"})
        self.assertEqual((s["setup"], origin["setup"]), (single_run.SETUP_MODEL, "built-in"))

    def test_a_queue_default_that_a_kind_settles_says_so(self):
        code, out, err = self.queue("defaults", "client=claude", "memory=9G")
        self.assertEqual(code, 0)
        self.assertIn("note: client is settled by the kind(s) pull-requests, product, proof-domain", err)
        self.assertNotIn("memory is settled", err)

    def test_a_runs_agent_does_not_change_what_later_runs_are_started_with(self):
        before = (self.root / brief_queue.KINDS).read_text()
        with mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *a: "feature-loop-single-made-up"):
            code, out, err = self.queue("defaults", "--kind", "product", "effort=xhigh")
            self.assertEqual((code, (self.root / brief_queue.KINDS).read_text(), self.commits), (1, before, []))
            self.assertIn("not changed from inside the loop feature-loop-single-made-up", err)
            self.assertEqual(self.queue("defaults")[0], 0, "reading them is anyone's")

    def test_a_kinds_file_that_cannot_be_taken_stops_the_queue_with_the_reason(self):
        path = self.root / brief_queue.KINDS
        for text, why in (("{not json", "cannot read the kinds' settings"),
                          (json.dumps({"schema": "another", "kinds": {}}), "is not the kinds' settings"),
                          (json.dumps({**KINDS, "kinds": {"product": {"settings": {"modle": "claude-x"}}}}), "the kind product does not settle modle"),
                          (json.dumps({**KINDS, "kinds": {"product": {"for": "no settings"}}}), "the kind product has no `settings` map")):
            path.write_text(text)
            with self.assertRaisesRegex(brief_queue.Problem, why):
                brief_queue.read(self.root)
            code, out, err = self.queue("list")
            self.assertEqual(code, 1)
            self.assertIn(why, err)

    def test_the_kinds_file_of_this_checkout_can_be_taken_and_covers_the_five_kinds(self):
        kinds = brief_queue.load_kinds(REPO)
        self.assertGreaterEqual(set(kinds), {"pull-requests", "product", *brief_queue.PROOF_KINDS})
        for name in brief_queue.PROOF_KINDS:  # every setting a phase reads is settled by its kind
            self.assertEqual(set(kinds[name]["settings"]), set(brief_queue.PROOF_KINDS[name]), name)
        for name in ("pull-requests", "product"):
            self.assertGreaterEqual(set(kinds[name]["settings"]), {"client", "model", "effort", "session", "handover", "handoverCompactAt",
                                                                   "setup", "setupEffort", "prompt"}, name)
            brief_queue.checked_kind(name, kinds[name]["settings"], root=REPO)  # the client, the model and the effort go together


class WithoutTheFile(World):
    kinds = None

    def test_in_a_checkout_without_the_file_nothing_has_a_kinds_settings(self):
        added = self.add("tool-brief.md")
        self.assertNotIn(brief_queue.SETTINGS_BY, added)
        data = brief_queue.read(self.root)
        self.assertNotIn("kinds", data)
        self.assertEqual(brief_queue.effective(data, self.entry("tool")), as_before({}, self.entry("tool")))
        code, out, err = self.queue("defaults", "--kind", "product", "effort=high")
        self.assertEqual(code, 1)
        self.assertIn("from before the kinds' settings", err)
        self.assertNotIn("kinds", self.queue("defaults")[1])


class TheRunsOwnRecord(unittest.TestCase):
    def test_a_run_started_by_the_queue_names_its_kind_and_settings_in_its_record_and_a_later_leg_keeps_them(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        (root / "llm-dlc/tools").mkdir(parents=True)
        (root / "llm-dlc/tools/feature-loop.sh").write_text("case $1 in single-agent) ;; esac\n")
        record = {"entry": "tool", "phase": "domain", "kind": "product", "settings": {"model": "claude-made-up-product"},
                  "from": {"model": "kind product"}}

        def start(*more):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = single_run.main(["start", "tool", "--client", "claude", "--model", "claude-made-up-product", "--effort", "high",
                                        "--memory", "1G", "--no-verification", *more], root=root)
            return code, out.getvalue(), err.getvalue()

        with mock.patch.object(single_run.run_common, "nested_run_refusal", lambda *a, **k: None), \
                mock.patch.object(single_run.run_common, "loops_in", lambda folder: []), \
                mock.patch.object(single_run.run_common, "detached", lambda command, cwd, log: 4242), \
                mock.patch.object(single_run.run_common, "alive", lambda pid: False), \
                mock.patch.object(single_run, "change_id", lambda folder: "made-up"):
            code, out, err = start("--prompt", "Do the brief.", "--queue-record", json.dumps(record))
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["queue"], {"entry": "tool", "phase": "domain", "kind": "product"})
            self.assertEqual(single_run.Run(root, "tool").read()["queue"], record)
            code, out, err = start()  # a restart by hand: the record of what the queue started it with stays
            self.assertEqual((code, single_run.Run(root, "tool").read()["queue"]), (0, record), err)
            for bad in ("{not json", "[1]"):
                code, out, err = start("--queue-record", bad)
                self.assertEqual(code, 1)
                self.assertIn("--queue-record takes the brief queue's record of the start", err)


if __name__ == "__main__":
    unittest.main()
