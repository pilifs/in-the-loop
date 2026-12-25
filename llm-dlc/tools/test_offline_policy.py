"""Offline resource selection, native registration and effective host permissions."""
from contextlib import closing, redirect_stderr, redirect_stdout
from html import escape
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from factory.base.problem import Problem
from factory.harness_fixture import WorkerProvider
from factory.clients import agent_client as adapter, managed_worker as worker, offline_policy as policy
from factory.clients import trial_transport as transport
from factory.clients import harness_standin as scripted
import client_events
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


# Whole paths let the changed-test selector find this check on a skill-only edit.
SKILL_FILES = (".claude/skills/brief/SKILL.md", ".claude/skills/briefs/SKILL.md",
               ".claude/skills/run-status/SKILL.md")


def resources(cwd):
    (cwd / "CLAUDE.md").write_text("Read only.\n")
    links = cwd / ".agents/skills"
    links.mkdir(parents=True)
    for source in map(Path, SKILL_FILES):
        name = source.parent.name
        (cwd / source.parent).mkdir(parents=True)
        shutil.copyfile(ROOT / source, cwd / source)
        (links / name).symlink_to("../../" + str(source.parent))


class PinnedSkills(unittest.TestCase):
    def test_checkout_matches_every_offline_pin(self):
        self.assertEqual({Path(path).parent.name for path in SKILL_FILES}, set(policy.APPROVED))
        for path in SKILL_FILES:
            with self.subTest(path=path):
                self.assertEqual(policy.source(ROOT, Path(path).parent.name)["path"], path)


class Resources(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name).resolve()
        resources(self.cwd)

    def test_only_pinned_explicit_skills_are_mounted(self):
        for client in ("pi", "opencode"):
            check = worker.instructions(client, self.cwd, ["briefs", "brief"])
            self.assertEqual(check["problems"], [])
            self.assertEqual(list(check["skills"]), ["brief", "briefs"])
            self.assertNotIn("Read only.", str(check))
            for invalid in (["publish"], ["orchestrate-run"], ["review-findings"], ["brief", "brief"], ["../brief"]):
                with self.assertRaises(Problem):
                    worker.plan(client, worker.MODEL, "low", skills=invalid)
            args = ["--client", client, "--skill", "brief"]
            out = StringIO()
            with redirect_stdout(out):
                self.assertEqual(adapter.main(["instructions", *args, "--cwd", str(self.cwd)]), 0)
            self.assertEqual(json.loads(out.getvalue())["skills"], policy.selection(["brief"]))
        with redirect_stderr(StringIO()):
            self.assertEqual(adapter.main(["instructions", "--client", "codex", "--skill", "brief"]), 2)
        name = "brief"
        link = self.cwd / ".agents/skills" / name
        link.unlink()
        link.symlink_to("../../.claude/skills/briefs")
        self.assertTrue(worker.instructions("pi", self.cwd, [name])["problems"])
        self.assertFalse(worker.instructions("pi", self.cwd)["problems"])
        file = self.cwd / ".claude/skills/briefs/SKILL.md"
        file.write_text("changed")
        self.assertTrue(worker.instructions("opencode", self.cwd, ["briefs"])["problems"])
        file.unlink()
        file.symlink_to(ROOT / ".claude/skills/briefs/SKILL.md")
        self.assertTrue(worker.instructions("pi", self.cwd, ["briefs"])["problems"])

    def test_native_lists_and_model_context_are_independent(self):
        with patch.object(policy, "ROOT", self.cwd / ".claude/skills"):
            inventory = policy.inventory(["brief"])
        item = inventory["brief"]
        for client in ("opencode", "pi"):
            if client == "opencode":
                good = dict(id="brief", name="brief", description=item["description"], path=item["path"], content=item["body"])
                wrong = [dict(good, content="other"), dict(good, autoinvoke=False), dict(good, path="/other")]
            else:
                good = dict(name="skill:brief", description=item["description"], source="skill", sourceInfo=dict(path=item["path"]))
                wrong = [dict(good, source="extension"), dict(good, sourceInfo=dict(path="/other"))]
            policy.verify_registered(client, inventory, [good])
            for rows in [[], [good, good], [dict(good, name="skill:other")], *([row] for row in wrong)]:
                with self.assertRaises(Problem):
                    policy.verify_registered(client, inventory, rows)
        own = dict(id="opencode", name="OpenCode", description="Built in.", path="skill://opencode/SKILL.md", content="Own.")
        good = dict(id="brief", name="brief", description=item["description"], path=item["path"], content=item["body"])
        policy.verify_registered("opencode", inventory, [own, good])
        for rows in ([own], [own, dict(good, path="skill://brief/SKILL.md")], [own, good, dict(own, path="/other")]):
            with self.assertRaises(Problem):
                policy.verify_registered("opencode", inventory, rows)
        # A cold location answers before it has loaded anything, and then its own skills come first.
        client = Mock()
        client.http.side_effect = [[], [own], [own, good]]
        transport.wait_for_skills(client, inventory, time.monotonic() + 10)
        self.assertEqual(client.http.call_count, 3)
        client.http.side_effect = [[own]]
        with self.assertRaises(Problem):
            transport.wait_for_skills(client, inventory, time.monotonic() - 1)
        text = "brief " + item["description"]
        policy.verify_context(inventory, dict(messages=[dict(role="system", content=text.replace("'", "&apos;"))]))
        with self.assertRaises(Problem):
            policy.verify_context(inventory, dict(messages=[dict(role="user", content=text)]))

    def test_denied_skills_never_reach_the_fixture_model(self):
        # /api/skill reports the bundled skill regardless of permission. Only the
        # model request tells us whether the client actually hid it.
        hidden = dict(id="report", name="Report", path="skill://report/SKILL.md",
                      description="Bundle a report & send it.", content="Private bundled skill instructions.")
        model = object.__new__(WorkerProvider)
        with patch.object(policy, "ROOT", self.cwd / ".claude/skills"):
            allowed = policy.inventory(["brief"])
        for skills in ({}, allowed):
            registry = [hidden] + [dict(id=name, name=name, path=item["path"], content=item["body"],
                                        description=item["description"]) for name, item in skills.items()]
            client = Mock()
            client.http.return_value = registry
            denied = transport.wait_for_skills(client, skills, time.monotonic() + 1)
            model.server = Mock(skills=skills, denied=denied, document="fixture_digest", summary="done", after_compact=False,
                                request_data=dict(prompt="a report", fresh=False, commands=["ok"]),
                                calls=["first", "result"], client="opencode", attempt="turn")
            intro = "OpenCode can report progress. " + " ".join(name + " " + item["description"]
                                                               for name, item in skills.items())
            user = dict(role="user", content="a report fixture_digest " + hidden["description"])
            shell = dict(function=dict(name="shell"))
            for stage in ("first", "result", "compact"):
                clean = dict(messages=[dict(role="system", content=intro), user], tools=[shell])
                if stage == "result":
                    clean["messages"].append(dict(role="tool", content="fixture_digest"))
                model.respond(stage, clean)
                for leak in (hidden["description"].replace("&", "&amp;"), hidden["path"], hidden["content"],
                             "<available_skills><skill><name>report</name></skill></available_skills>"):
                    with self.assertRaisesRegex(Problem, "denied skill"):
                        model.respond(stage, dict(clean, messages=[*clean["messages"], dict(role="developer", content=leak)]))
                for tool in [dict(name="skill", description=hidden["description"]),
                             dict(name="skill", parameters=dict(properties=dict(name=dict(enum=["report"]))))]:
                    with self.assertRaisesRegex(Problem, "denied skill"):
                        model.respond(stage, dict(clean, tools=[shell, dict(function=tool)]))

    def test_a_denied_skill_announced_after_the_first_turn_is_noticed(self):
        # OpenCode 2.6.7 lists a later skill without the catalog's outer tag. A provider
        # without system updates, such as the fixture, gets that notice as escaped user text.
        known, _, late = scripted.BUILT_INS
        with patch.object(policy, "ROOT", self.cwd / ".claude/skills"):
            allowed = policy.inventory(["brief"])

        def notice(name, description):
            return (f"New skills are available in addition to those previously listed:\n  <skill>\n    <id>{name}</id>\n"
                    f"    <name>{name}</name>\n    <description>{description}</description>\n  </skill>")

        def forms(text):
            wrapped = "hello\n<system-update>\n" + escape(text, quote=False) + "\n</system-update>"
            return [dict(role="system", content=text), dict(role="user", content=wrapped),
                    dict(role="user", content=[dict(type="text", text="hello"), dict(type="text", text=wrapped)])]

        check = lambda message, **options: policy.verify_context(allowed, dict(messages=[message]), denied=[known], **options)
        for item in (known, late):
            for message in forms(notice(item["id"], item["description"])):
                with self.assertRaisesRegex(Problem, "denied skill"):
                    check(message, require_selected=False)
        for message in forms(notice("brief", allowed["brief"]["description"])):
            check(message, require_selected=False)
            if message["role"] == "user":  # a notice inside user text is no proof that a selected skill is there
                with self.assertRaisesRegex(Problem, "missing skill"):
                    check(message)

    def test_removing_the_deny_rule_exposes_a_bundled_skill_to_the_check(self):
        rules = policy.opencode_permissions([])
        denied = policy.verify_registered("opencode", {}, scripted.BUILT_INS)
        self.assertFalse(scripted.advertised({}, rules))
        # A permissive last rule changes the model's list without changing /api/skill.
        visible = scripted.advertised({}, [*rules, dict(action="skill", resource="browser", effect="allow")])
        self.assertEqual(set(visible), {"browser"})
        body = dict(messages=[dict(role="system", content=visible["browser"]["description"])])
        with self.assertRaisesRegex(Problem, "denied skill"):
            policy.verify_context({}, body, denied=denied)
        with self.assertRaisesRegex(Problem, "incomplete"):
            transport.wait_for_skills(Mock(http=Mock(return_value=[])), {}, time.monotonic() - 1)

    def test_dispatch_requires_the_selected_pi_skill_and_no_extensions(self):
        with patch.object(policy, "ROOT", self.cwd / ".claude/skills"):
            skills = policy.inventory(["brief"])
            binding = Mock(record=dict(state="creating", profile=str(self.cwd), cwd=str(self.cwd)))
            with (patch.object(transport, "process") as spawn,
                  patch.object(transport.Pi, "request", return_value={"commands": []}) as rpc):
                with self.assertRaisesRegex(Problem, "resource count"):
                    with transport.pi_worker(["pi"], binding, {}, skills=skills):
                        self.fail("ran without the selected skill")
                argv = spawn.call_args.args[0]
                self.assertEqual(argv[-2:], ["--skill", skills["brief"]["path"]])
                self.assertTrue({"--no-extensions", "--no-mcp", "--no-skills", "--no-approve"} <= set(argv))
                rpc.assert_called_once_with("get_commands")

    def test_permissions_only_authorize_the_fixture_operation_and_named_skills(self):
        rules = policy.opencode_permissions(["brief"])
        self.assertEqual(rules[0], dict(action="*", resource="*", effect="deny"))
        self.assertEqual([(r["action"], r["resource"]) for r in rules if r["effect"] == "allow"],
                         [("shell", worker.CHECK), ("skill", "brief")])
        self.assertEqual([r["resource"] for r in policy.opencode_permissions([], 3) if r["effect"] == "allow"],
                         [worker.CHECK, worker.CHECK + " 2", worker.CHECK + " 3"])
        for broken in (["ok+"], ["+fail"], ["ok+fail; echo"], ["cancel"]):
            with self.assertRaises(Problem):
                policy.inspections(broken, stock=True)
        for client in ("pi", "opencode"):
            for requested in policy.MODES:
                profile = worker.plan(client, worker.MODEL, "low", sandbox=requested)
                observed = client_events.launch_policy(client, [], requested, True, Path("/outside"))
                self.assertEqual(profile["sandbox"], "workspace-write" if requested == "workspace-write" else "read-only")
                self.assertEqual(observed["sandbox"], profile["sandbox"])
                self.assertFalse(observed["journalGranted"] or observed["journalRequested"])
                self.assertFalse(profile["queueEligible"])
            with self.assertRaises(Problem):
                worker.plan(client, worker.MODEL, "low", sandbox="danger-full-access")
            # The run command takes its mode from here. Without a flag the others must not ask for another one.
            out = StringIO()
            with patch.dict(os.environ, AGENT_CLIENT_SANDBOX="workspace-write"), redirect_stdout(out):
                self.assertEqual(adapter.main(["plan", "--client", client, "--model", worker.MODEL, "--effort", "low"]), 0)
            self.assertEqual(json.loads(out.getvalue())["sandbox"], "workspace-write")


# Use the actual mount arguments and a short Python check. No server, RPC worker or model.
INSPECT = """
import json, os, sys
sys.path.insert(0, '/src')
from factory.clients import offline_policy as policy
from factory.clients import offline_transcript
from factory.clients.trial_transport import TREE, isolated
isolated()
request = json.loads(sys.stdin.buffer.readline())
print(json.dumps(dict(kind="prepared", reservation=request["reservation"])), flush=True)
assert sys.stdin.buffer.readline() == b'deliver\\n'
assert os.path.exists('/lab/bindings/authorized')
master, slave = os.openpty()
os.dup2(slave, 0)
assert os.isatty(0)
assert not os.access(TREE / 'CLAUDE.md', os.W_OK)
assert not os.access(TREE / '.git', os.W_OK)
assert not os.access('/src', os.W_OK)
assert not os.path.exists('/skills/publish')
assert not os.path.exists('/skills/run-status')
assert not os.path.exists('/src/llm-dlc/tools/sync.py')
assert not os.path.exists('/src/factory/commands')
assert not os.path.exists('/src/jobs/pipeline.py')
assert not os.path.exists(TREE / 'ignored')
assert not os.path.exists(TREE / 'work' / 'previous')
assert not os.path.exists(TREE / '.agents')
assert not os.path.exists(TREE / '.claude')
assert not any(k.startswith(('PI_SESSION_', 'OPENCODE', 'ANTIGRAVITY_')) for k in os.environ)
policy.check_mounts(TREE, sys.argv[1], policy.inventory(['brief']))
assert os.access(TREE / 'work', os.W_OK) == (sys.argv[1] == 'workspace-write')
print(json.dumps(dict(kind="checked")), flush=True)
"""


class Isolation(unittest.TestCase):
    def check_mode(self, mode):
        if not shutil.which("bwrap"):
            self.skipTest("requires bubblewrap")
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp).resolve()
            store = cwd / "private"
            store.mkdir()
            resources(cwd)
            (cwd / "ignored").touch()
            (cwd / "work").mkdir()
            (cwd / "work/previous").touch()
            settings = worker.plan("opencode", worker.MODEL, "low", skills=["brief"], sandbox=mode)
            argv = worker.command_for(store, cwd, "opencode", None, settings, True)
            inspect = [*argv[:argv.index("python3")], "python3", "-I", "-c", INSPECT, settings["sandbox"]]
            request = dict(reservation="fixture")
            env = dict(PATH=os.defpath, ITL_EVENT_CLI="parent", OPENCODE="parent", PI_SESSION_ID="parent",
                       AGENT_CLIENT_ITL_JOURNAL_WRITE="1", FEATURE_LOOP_REQUIRE_RESUME="parent")
            with (subprocess.Popen(inspect, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child,
                  closing(worker.exchange_stream(child, request, 3)) as stream):
                self.assertEqual(next(stream), dict(kind="prepared", **request))
                store.rename(cwd / "bound")
                (cwd / "bound/bindings/authorized").touch()
                self.assertEqual(list(stream), [dict(kind="checked")])
            self.assertEqual(list((cwd / "work").iterdir()), [cwd / "work/previous"])

    @cost("tool")
    def test_a_closed_control_pipe_cancels_a_background_job_too(self):
        # A shell starts background jobs with SIGINT ignored, and every process below inherits that.
        code = "import sys, time; sys.path.insert(0, sys.argv[1]); from factory import harness_trial as t; t.stop_on_eof(); time.sleep(9)"
        done = subprocess.run(["sh", "-c", 'trap "" INT; exec "$@"', "sh", sys.executable, "-c", code, str(ROOT)],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=8)
        self.assertIn(b"KeyboardInterrupt", done.stderr)

    @cost("tool")
    def test_auto_mounts(self):
        self.check_mode("auto")

    @cost("tool")
    def test_read_only_mounts(self):
        self.check_mode("read-only")

    @cost("tool")
    def test_disposable_work_mount(self):
        self.check_mode("workspace-write")


if __name__ == "__main__":
    unittest.main()
