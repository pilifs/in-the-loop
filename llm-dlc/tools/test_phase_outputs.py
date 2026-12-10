#!/usr/bin/env python3
"""One declaration of what a Proof Workflow phase writes (jobs/assembly_records.py: PHASE_FILES, PHASE_RULES): the
prompts name a phase's files from it and the landing admits a phase's files by it, so the two cannot drift.

Until 2026-12-04 the generate prompt had the brief author save two files beside the brief in its own words, the
landing kept a list of its own without them, and every generate land of the first live wave was refused until the
list was mended by hand (qulmkuty). The last two tests here take a real generation run, on a stand-in client in a
made-up jj repository, from `single_run.py generate` through the loop to `single_run.py land`.
Run: python3 llm-dlc/tools/test_phase_outputs.py
No model is called and nothing touches this repository or ~/.claude."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import single_run

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
sys.path.append(str(TOOLS.parents[1] / "jobs"))
from cost_tier import cost  # noqa: E402
import assembly_records as records  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

ENTRY = "pr-made-up-1-0a1b2c3d4e5f"
CASE = "verification/projects/made/up/1/" + "a" * 8 + "-" + "b" * 8
BRIEF = f"llm-dlc/loops/{ENTRY}-brief.md"
SCOPE = {"case": CASE, "generation": "c" * 64, "producer": ENTRY + "-generate"}


def a_case(root: Path) -> None:
    (root / CASE).mkdir(parents=True)
    (root / CASE / "comparison.json").write_text(json.dumps(
        {"entry": ENTRY, "url": "https://github.com/made/up/pull/1", "before": "1" * 40, "after": "2" * 40}))


def placeholders(text: str) -> set[str]:
    return set(re.findall(r"\{([a-z]+)\}", text))


class OneDeclaration(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        a_case(self.root)

    def lands(self, *paths: str) -> None:
        records.phase_outputs(self.root, SCOPE, lambda path: None, list(paths))

    def test_a_batch_the_case_named_for_its_entry_lands_and_another_entrys_is_refused(self):
        """The prompt says "the batches named for this entry": a case that names its batches by purpose
        (`ENTRY-coverage`, `ENTRY-paired`) lands their manifests and histories, as it does `ENTRY-proof`; a batch of
        another entry, or one whose name only begins like this entry's, is refused."""
        self.lands(f"verification/batches/{ENTRY}-proof.json", f"verification/batches/{ENTRY}-coverage.json",
                   f"verification/batches/history/{ENTRY}-coverage/{'d' * 64}.json",
                   f"verification/batches/{ENTRY}-paired.json", f"verification/batches/history/{ENTRY}-paired/{'e' * 64}.json")
        for other in ("verification/batches/pr-made-up-2-ffffffffffff-coverage.json",
                      f"verification/batches/{ENTRY}x-coverage.json",
                      f"verification/batches/history/{ENTRY}9/{'d' * 64}.json",
                      f"verification/batches/{ENTRY}-.json"):
            with self.subTest(other), self.assertRaisesRegex(ValueError, "cannot land"):
                self.lands(other)

    def test_a_declared_write_lands_from_a_fresh_base_and_a_stale_one_holds_the_whole_landing(self):
        """A case a round delegated with `writes` lands a file inside them when the line has not changed it since the
        phase began. When it has, the landing is refused before anything is applied, with both digests; and what
        nobody may declare stays refused whatever the scope says."""
        helper, other = "lib/python/made_up_adapter.py", "lib/python/another.py"
        scope = {**SCOPE, "writes": ["lib/python/made_up_adapter.py", "verification/projects/made/up/assets"]}
        began = {helper: b"def adapt(): return 1\n"}
        lands = lambda paths, line, scope_=scope: records.phase_outputs(self.root, scope_, began.get, paths, line.get)
        lands([helper, CASE + "/plan.json", "verification/projects/made/up/assets/index.json"], dict(began))
        with self.assertRaisesRegex(ValueError, "cannot land lib/python/another.py directly; keep the source patch"):
            lands([helper, other], dict(began))   # the control: beside the declared file, an undeclared one is a proposal's
        with self.assertRaisesRegex(ValueError, "cannot land lib/python/made_up_adapter.py directly"):
            lands([helper], dict(began), SCOPE)   # and with nothing declared the same file is one too
        moved = {helper: b"def adapt(): return 2\n"}
        with self.assertRaises(ValueError) as held:
            lands([CASE + "/plan.json", helper], moved)
        said = str(held.exception)
        for part in ("has a stale base", records.immutable.digest(began[helper])[:12], records.immutable.digest(moved[helper])[:12],
                     "held whole and nothing of it is applied", CASE + "/proposals/"):
            self.assertIn(part, said)
        with self.assertRaisesRegex(ValueError, "this phase began from no file"):
            records.phase_outputs(self.root, scope, lambda path: None, [helper], moved.get)   # someone else made the file meanwhile
        # What nobody may declare: the queue's records, the traces, a person's decisions, another case, the rendered inventory.
        for path in ("llm-dlc/allowlist.json", "llm-dlc/traces/x.jsonl", "llm-dlc/loops/rounds/campaign/1/declaration.json",
                     "verification/projects/made/up/2/x/review.json", "lib/tests/costs.json", "CLAUDE.md", "lib/../CLAUDE.md", ".claude/settings.json"):
            self.assertIsNotNone(records.declarable(path), path)
            if not path.startswith("llm-dlc/traces/"):   # the tools' own traces land by their own rule, declared or not
                with self.assertRaises(ValueError, msg=path):
                    lands([path], {}, {**SCOPE, "writes": [path]})
        for path in ("lib/python", "jobs/readiness.py", "examples/tools/find.py", "llm-dlc/tools/project_pr.py",
                     "verification/projects/apache/kafka/hints.md", "verification/projects/apache/kafka/assets"):
            self.assertIsNone(records.declarable(path), path)
        told = records.outputs_text(self.root, scope, "domain")
        self.assertIn("declared it writes beyond its own case: `lib/python/made_up_adapter.py`, `verification/projects/made/up/assets`", told)
        self.assertNotIn("declared it writes", records.outputs_text(self.root, SCOPE, "domain"))

    def test_two_siblings_measured_test_costs_both_land_and_one_projection_reads_them_together(self):
        """Each of two cases of a round measures the same test and commits its own observation: both landings are
        admitted (an observation is added, never changed), and the inventory's projection reads the two together."""
        import cost_observations
        one, two = dict(SCOPE, producer="pr-a-domain"), dict(SCOPE, producer="pr-b-domain")
        test = dict(tree="a" * 40, profile="debug", language="python", file="lib/python/test_made_up.py", name="T.test_x", scope="run alone",
                    outcome="passed")
        first = cost_observations.observation(self.root, attempt="pr-a.001", seconds=2.0, producer=one["producer"], **test)
        records.phase_outputs(self.root, one, lambda path: None, [first.relative_to(self.root).as_posix()], lambda path: None)
        landed = {first.relative_to(self.root).as_posix(): first.read_bytes()}
        second = cost_observations.observation(self.root, attempt="pr-b.001", seconds=4.0, producer=two["producer"], **test)
        records.phase_outputs(self.root, two, landed.get, [second.relative_to(self.root).as_posix()], landed.get)
        self.assertNotEqual(first, second)
        frozen = {"evidence": {"python": {}, "rust": {}}}
        tests = {"python": [{"file": test["file"], "name": test["name"]}], "rust": []}
        samples = cost_observations.project(self.root, frozen, tests, lambda sample: sorted(value for value, _ in sample["single"]))
        self.assertEqual(samples["python", test["file"], test["name"]], [2.0, 4.0], "neither sibling's measurement replaced the other's")
        first.write_bytes(first.read_bytes().replace(b"2.0", b"9.0"))
        with self.assertRaisesRegex(ValueError, "changed an already published record"):   # the control: a sibling cannot rewrite one
            records.phase_outputs(self.root, two, landed.get, [first.relative_to(self.root).as_posix()], landed.get)

    def test_a_file_a_prompt_names_is_a_file_the_landing_admits_and_the_reverse(self):
        """Every file a phase's template is given a name for lands, the phase is told every one of them when it
        starts, and a file added to the declaration reaches both at once."""
        for stage in records.STAGES:
            told = records.outputs_text(self.root, SCOPE, stage)
            for key, path in records.siblings(stage, BRIEF).items():
                self.lands(path)
                self.assertIn(f"`{path}`", told, f"the {stage} phase is told its {key}")
        self.assertEqual(single_run.generation_record(BRIEF), records.siblings("generate", BRIEF)["record"])
        self.assertEqual(single_run.setup_record(BRIEF), records.siblings("setup", BRIEF)["record"])
        extra = f"llm-dlc/loops/{ENTRY}-brief.made-up.json"
        with self.assertRaisesRegex(ValueError, "proposals"):
            self.lands(extra)  # the control: not declared, not landed
        self.assertNotIn(extra, records.outputs_text(self.root, SCOPE, "generate"))
        declared = {**records.PHASE_FILES, "generate": records.PHASE_FILES["generate"] + (("madeup", "beside", ".made-up.json", "a made-up file"),)}
        with mock.patch.object(records, "PHASE_FILES", declared):
            self.lands(extra)
            self.assertIn(f"`{extra}` (a made-up file)", records.outputs_text(self.root, SCOPE, "generate"))
            self.assertEqual(single_run.phase_files("generate", BRIEF)["madeup"], extra, "and `generate` has it to fill in")

    def test_the_templates_name_no_file_of_their_own(self):
        """A template's placeholders are the run's own (the input, the handoff, the brief) or the declaration's,
        each declared file of the generate phase is named in both of its texts, and no text spells a saved file's
        suffix out itself, which is how the prompt and the landing came apart."""
        own = {"generate": {"input", "handoff"}, "setup": {"brief"}}
        for stage, name in (("generate", single_run.GENERATE_TEMPLATE), ("generate", single_run.PLANNING_TEMPLATE),
                            ("setup", single_run.SETUP_TEMPLATE)):
            template = (TOOLS.parents[1] / name).read_text()
            texts = template.split("## First text", 1)[1]
            declared = {key for key, *_ in records.PHASE_FILES[stage]}
            self.assertLessEqual(placeholders(texts), own[stage] | declared, name)
            for suffix in (suffix for _, _, suffix, _ in records.PHASE_FILES[stage] if suffix != ".md"):
                self.assertNotIn(suffix, texts, f"{name} spells out {suffix}: name the file by its placeholder")
        first, cont = (TOOLS.parents[1] / single_run.GENERATE_TEMPLATE).read_text().split("## First text", 1)[1].split("## Continue message")
        for key, *_ in records.PHASE_FILES["generate"]:
            for text in (first, cont):
                self.assertIn("{" + key + "}", text, f"the generate texts name {key}")

    def test_the_rest_of_what_a_phase_may_land_is_told_from_the_same_rows(self):
        scope = {**SCOPE, "setup": "verification/setups/made-up-setup", "writes": ["lib/python/made_up_adapter.py"]}
        told = records.outputs_text(self.root, scope, "domain")
        for words in (f"`{CASE}/`", "`verification/setups/made-up-setup/`", "sync.py allow propose", "verification/jobs/",
                      "verification/batches/", "verification/readiness/", "--reserve-example", f"`{CASE}/proposals/`"):
            self.assertIn(words, told)
        self.assertNotIn("llm-dlc/traces", told, "what the tools write is the landing's to know, not the agent's")
        self.assertNotIn("setups", records.outputs_text(self.root, SCOPE, "domain"), "no setup folder, none named")
        # Each rule that is told is a rule the landing asks, by one table: nothing is told that is not checked.
        self.assertEqual(sum(1 for _, text, _ in records.PHASE_RULES if text), told.count("\n- ") - 0)
        with self.assertRaisesRegex(ValueError, "no phase"):
            records.outputs_text(self.root, SCOPE, "review")


# The stand-in client: one invocation is one turn. A working turn saves the files its text names as the phase's own
# (the line "this phase's own files: ..."), then whatever STANDIN_STRAY names, and commits as an agent's commit does.
STANDIN = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path

args = sys.argv[1:]
value = lambda flag: args[args.index(flag) + 1] if flag in args else None
prompt = value("-p")
session = value("--session-id") or value("--resume")
projects = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.getcwd())
work = prompt != "/compact" and not prompt.startswith(("The feature loop is ending", "This conversation goes on"))
with open(os.environ["STANDIN_LOG"], "a") as f:
    f.write(json.dumps({"prompt": prompt, "cwd": os.getcwd(), "work": work, "view": os.environ.get("ITL_PROOF_VIEW")}) + "\n")
if work:
    own = re.search(r"this phase's own files: (.*)", prompt)
    named = re.findall(r"`([^`]+)`", own.group(1)) if own else []
    for path in named + [p for p in os.environ.get("STANDIN_STRAY", "").split(",") if p]:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text("made up, for %s\n" % path)
    for move in [m for m in os.environ.get("STANDIN_MOVE", "").split(",") if m]:
        source, target = move.split(">")
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        os.rename(source, target)
    subprocess.run(["jj", "--quiet", "describe", "-m", "Made-up brief"], check=True)
    subprocess.run(["jj", "--quiet", "new"], check=True)
projects.mkdir(parents=True, exist_ok=True)
with open(projects / (session + ".jsonl"), "a") as f:
    f.write("{}\n")
print(json.dumps({"type": "result", "subtype": "success", "result": "The brief is complete (1 pull request).", "num_turns": 1,
                  "duration_ms": 1, "total_cost_usd": 0.5, "session_id": session, "uuid": "standin"}), flush=True)
'''


@cost("tool")
class AGenerateRunToItsLand(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.tmp / "checkout"
        tools = self.root / "llm-dlc/tools"
        tools.mkdir(parents=True)
        for name in ("feature-loop.sh", "loop-common.sh", "conductor.py", "agent_client.py", "unstale.py", "session_costs.py"):
            shutil.copy(TOOLS / name, tools / name)
        (self.root / "llm-dlc/loops").mkdir()
        for name in (single_run.GENERATE_TEMPLATE, single_run.GENERATE_HANDOFF):
            shutil.copy(TOOLS.parents[1] / name, self.root / name)
        (self.root / ".gitignore").write_text("llm-dlc/loop-summaries/\nverification/.state/\n")
        (self.root / "CLAUDE.md").write_text("- A made-up rule of this checkout.\n")
        a_case(self.root)
        self.list = f"{CASE}/{ENTRY}-urls.md"
        (self.root / self.list).write_text("https://github.com/made/up/pull/1\n")
        bin = self.tmp / "bin"
        bin.mkdir()
        (bin / "claude").write_text(STANDIN)
        (bin / "claude").chmod(0o755)
        self.log = self.tmp / "standin.jsonl"
        env = {"PATH": f"{bin}:{os.environ['PATH']}", "CLAUDE_CONFIG_DIR": str(self.tmp / "claude-config"), "STANDIN_LOG": str(self.log),
               "XDG_STATE_HOME": str(self.tmp / "state"), "XDG_CACHE_HOME": str(self.tmp / "cache"), "XDG_RUNTIME_DIR": str(self.tmp),
               "JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull, "ITL_NOTIFY": "off"}
        self.enterContext(mock.patch.dict(os.environ, env))
        for key in [k for k in os.environ if k.startswith(("RUN_STREAMS_", "FEATURE_LOOP_", "LOOP_WATCH_", "STANDIN_STRAY", "STANDIN_MOVE", "ANTIGRAVITY_"))] + \
                ["LOOP_CONDUCTOR", "TMUX", "TMUX_PANE", "IN_THE_LOOP_MODE", "ITL_PROOF_SCOPE", "ITL_PROOF_VIEW", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID",
                 "CLAUDE_CODE_ENTRYPOINT", "CODEX_THREAD_ID", "CODEX_SESSION_ID"]:
            os.environ.pop(key, None)
        self.jj("git", "init", "--colocate", str(self.root), cwd=self.tmp)
        self.jj("describe", "-m", "The made-up checkout")
        self.jj("new")
        self.addCleanup(self.end)

    def jj(self, *args, cwd=None):
        return subprocess.run(["jj", "--quiet", *args], cwd=cwd or self.root, check=True, capture_output=True, text=True).stdout

    def end(self):
        for path in (self.root / "llm-dlc/loop-summaries").glob("single-*/watch.json"):
            pid = (json.loads(path.read_text()).get("loop") or {}).get("pid")
            if pid and single_run.run_common.alive(pid):
                with contextlib.suppress(OSError):
                    os.killpg(int(pid), 9)

    def tool(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = single_run.main([str(a) for a in args], root=self.root)
        return status, out.getvalue(), err.getvalue()

    def generated(self, **env) -> str:
        """A generation run of the made-up entry, as the dispatcher starts one (its scope in the environment, a
        workspace of the comparison's own), run to the end of its one cycle. The run's name."""
        run = SCOPE["producer"]
        with mock.patch.dict(os.environ, {"ITL_PROOF_SCOPE": json.dumps(SCOPE), **env}):
            status, out, err = self.tool("generate", run, "--input", self.list, "--output", BRIEF, "--client", "claude",
                                         "--model", "claude-fable-5-2", "--effort", "high", "--workspace", "proof-line-madeup",
                                         "--memory", "none", "--cycles", "1", "--no-verification", "--verdict-wait", "5")
        self.assertEqual(status, 0, err + out)
        until = time.time() + 90
        while time.time() < until and single_run.Run(self.root, run).running():
            time.sleep(0.1)
        state = single_run.Run(self.root, run).read()
        self.assertEqual((state["loop"] or {}).get("status"), 0, (self.root / "llm-dlc/loop-summaries" / f"single-{run}" / "loop.log").read_text()[-2000:])
        return run

    def first_text(self) -> str:
        return next(json.loads(line) for line in self.log.read_text().splitlines() if json.loads(line)["work"])["prompt"]

    @cost("tool")
    def test_it_lands_with_exactly_the_files_its_prompt_declared(self):
        run = self.generated()
        declared = records.siblings("generate", BRIEF)
        text = self.first_text()
        for key in ("routing", "lookup"):
            self.assertIn(f"`{declared[key]}`", text.split("What this generate phase may put on the line")[0],
                          f"the template's own words name the {key} by the declaration")
        self.assertNotIn("{", text.split("What this generate phase may put on the line")[0])
        self.assertIn("What this generate phase may put on the line", single_run.Run(self.root, run).message.read_text(),
                      "a cycle after a compaction is told as well")
        before = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        status, out, err = self.tool("land", run)
        self.assertEqual(status, 0, err + out)
        landed = subprocess.run(["git", "diff", "--name-only", before, self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")],
                                cwd=self.root, capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(sorted(landed), sorted(declared.values()), "the brief, its record, the routing and the lookup, and nothing else")

    @cost("tool")
    def test_under_a_declared_view_its_checkout_holds_only_the_view_and_its_own_files_still_land(self):
        """A case a round delegated under a view that asks to narrow its checkout (llm-dlc/tools/worker_view.py; since
        2026-12-06 a view hides nothing unless it asks to): the run's start makes its workspace hold only the view
        before the client is given a word, the record says so, and the phase's own files land all the same, one of
        them a new file in a folder that is partly hidden."""
        import worker_view
        hidden = {"verification/projects/made/up/2/x-y/review.md": "a sibling's review\n",
                  "llm-dlc/loops/rounds/campaign/1/declaration.json": "{}\n", "llm-dlc/loops/campaign-brief.md": "the evaluator's brief\n"}
        for path, text in hidden.items():
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_text(text)
        self.jj("describe", "-m", "What the worker is not shown")
        self.jj("new")
        tree = worker_view.hidden(self.root, {"name": ENTRY, "project": CASE, "member": {"parent": "campaign", "round": "1", "slot": "a--blind"},
                                              "view": {"name": "before", "mode": "blind", "sha256": "e" * 64, "narrow": True}})
        self.assertEqual(tree["hide"], ["llm-dlc/loops/campaign-brief.md", "llm-dlc/loops/rounds/campaign", "verification/projects/made/up/2"])
        run = self.generated(ITL_PROOF_VIEW=json.dumps(tree))
        state = single_run.Run(self.root, run).read()
        self.assertEqual((state["view"]["enforced"], state["view"]["hidden"]), (True, 3), state["view"])
        self.assertEqual([(leg["leg"], leg["enforced"], leg["hide"]) for leg in state["views"]], [(1, True, tree["hide"])],
                         "each leg's record holds what it was started without: the round's receipt judges the run's log against it")
        rows = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual({row["view"] for row in rows}, {None}, "the list of what it is not shown is not in the session's own environment")
        folder = Path(state["folder"])
        for path in hidden:
            self.assertFalse((folder / path).exists(), f"{path} is not in the worker's checkout")
        self.assertTrue((folder / CASE / "comparison.json").is_file())
        self.assertNotIn("campaign", (folder / "verification/.state/assembly-worker").read_text(), "its own marker lists nothing that is hidden")
        before = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        status, out, err = self.tool("land", run)
        self.assertEqual(status, 0, err + out)
        landed = subprocess.run(["git", "diff", "--name-only", before, self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")],
                                cwd=self.root, capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(sorted(landed), sorted(records.siblings("generate", BRIEF).values()),
                         "its own files landed, the record under llm-dlc/loops/ among them, and nothing was removed from the line")
        for path in hidden:
            self.assertTrue((self.root / path).is_file(), f"the line keeps {path}")

    @cost("tool")
    def test_a_file_it_was_not_told_of_is_refused_at_its_land_and_sent_to_proposals(self):
        run = self.generated(STANDIN_STRAY="lib/shared.py")
        status, out, err = self.tool("land", run)
        self.assertEqual(status, 1, out)
        self.assertIn(f"{run} cannot land lib/shared.py directly; keep the source patch and base in {CASE}/proposals/", err + out)
        self.assertFalse((self.root / "lib/shared.py").exists(), "nothing of the phase reached the line")
        self.assertFalse((self.root / BRIEF).exists())

    @cost("tool")
    def test_what_a_case_writes_beyond_its_folder_is_the_queues_to_say_and_never_its_own_checkouts(self):
        run = self.generated(STANDIN_STRAY="lib/shared.py")
        marker = Path(single_run.Run(self.root, run).read()["folder"]) / "verification/.state/assembly-worker"
        marker.write_text(json.dumps({**json.loads(marker.read_text()), "writes": ["lib", "llm-dlc/tools"]}))   # as a session could
        status, out, err = self.tool("land", run)
        self.assertEqual(status, 1, out)
        self.assertIn("cannot land lib/shared.py directly", err + out, "a scope the worker widened in its own checkout admits nothing")
        # Nor does a marker that names another case, whose rules and declared writes would then be the ones asked.
        own = marker.read_text()
        marker.write_text(json.dumps({**json.loads(own), "case": CASE.rsplit("/", 1)[0] + "/another-pair"}))
        status, out, err = self.tool("land", run)
        self.assertEqual(status, 1, out)
        self.assertIn(f"the run {run} was started for {CASE}", err + out)
        marker.write_text(own)
        # Declared by the round and bound to the case's entry in the queue, the same file lands.
        queue = self.root / "llm-dlc/loop-summaries/queue.json"
        queue.parent.mkdir(parents=True, exist_ok=True)
        queue.write_text(json.dumps({"entries": [{"name": ENTRY, "project": CASE, "state": "generate", "done": [], "runs": {},
                                                  "work": {"type": "shared-change", "writes": ["lib/shared.py"]}}]}))
        status, out, err = self.tool("land", run)
        self.assertEqual(status, 0, err + out)
        self.assertTrue((self.root / "lib/shared.py").is_file())

    @cost("tool")
    def test_a_file_moved_into_the_case_is_a_file_removed_where_it_was_and_is_asked_as_one(self):
        run = self.generated(STANDIN_MOVE=f"CLAUDE.md>{CASE}/notes-of-the-case.md")
        status, out, err = self.tool("land", run)
        self.assertEqual(status, 1, out)
        self.assertIn("cannot land CLAUDE.md directly", err + out, "a rename is not read as one new file in the case's own folder")
        self.assertTrue((self.root / "CLAUDE.md").is_file())


if __name__ == "__main__":
    unittest.main()
