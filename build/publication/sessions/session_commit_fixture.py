"""Disposable, made-up test inputs for the commit rehearsal. No link from any live command."""
from pathlib import Path
import os
import shutil
import subprocess
from types import SimpleNamespace

from factory.base.refs import LINE
from factory.landing.commit_writer import Authority
from factory.older import sync
from factory.services import session_journal
from factory.services.session_capture import Scanner
from factory.services.session_commits import Commits


def environment(owner):
    env = session_journal._environment(owner.top)
    jj = shutil.which("jj")
    if not jj:
        raise RuntimeError("the local jj is required")
    env.update(PATH=os.pathsep.join([env["PATH"], str(Path(jj).parent)]),
               ITL_UNDER_TEST="1", ITL_LANDING_RELAY="off", JJ_USER="Fixture", JJ_EMAIL="writer@example.invalid",
               GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="writer@example.invalid",
               GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="writer@example.invalid")
    return env


class Checkout:
    def __init__(self, owner):
        self.owner = owner
        self.root = owner.workspace
        self.root.mkdir()
        self.jj("git", "init", "--colocate", ".").check_returncode()
        self.authority = Authority(self.root)
        self.base = self.snapshot({"handwritten.md": b"fixture\n"}, parents=[])
        self.authority.initialize(self.base, repository=owner.repo)
        with self.authority.ledger() as ledger:
            self.authority.reconcile(ledger)
        state = SimpleNamespace(STATE=owner.top / "state", REDACTION_POLICY=sync.REDACTION_POLICY,
                                full_audit=sync.full_audit, finding_id=self.finding,
                                Redactor=lambda at: Scanner(owner._state().policy))
        repo = SimpleNamespace(REPO=self.root, jj=self.jj, trace_owned=sync.trace_owned,
                               session_trailers=sync.session_trailers)
        self.services = SimpleNamespace(repo=repo, state=state,
                                        traces=SimpleNamespace(seal_run_records=sync.seal_run_records),
                                        decisions=SimpleNamespace(decision_problems=self.decisions))
        self.book = Commits(self.owner, self.authority, self.services)

    def jj(self, *args):
        return subprocess.run(["jj", *args], cwd=self.root, text=True, capture_output=True, timeout=8)

    def finding(self, kind, value):
        return Scanner(self.owner._state().policy).id_of(kind, value)

    def decisions(self, revision):
        # No decision files, delegations or human decisions belong in the empty fixture.
        paths = self.authority.call("ls-tree", revision, "--", "llm-dlc/allowlist.json", "llm-dlc/reviewed-findings.json")
        return ["unexpected fixture decision files"] if paths else []

    def snapshot(self, changes, parents=None, message="Fixture activity"):
        """Make a provider's immutable commit, independent of later working tree edits."""
        git = self.authority
        parents = [git.ref(LINE)] if parents is None else parents
        git.call("read-tree", parents[0] if parents else "--empty")
        for name, content in changes.items():
            path = self.root / name
            if path.resolve() != path or not path.is_relative_to(self.root) or name.startswith((".git/", ".jj/")):
                raise ValueError("invalid fixture path")
            path.parent.mkdir(exist_ok=True, parents=True)
            if content is None:
                path.unlink()
            else:
                path.write_bytes(content)
            git.call("--literal-pathspecs", "add", "--", name)
        tree = git.call("write-tree").decode().strip()
        oid = git.call("commit-tree", tree, *(a for p in parents for a in ("-p", p)), "-m", message).decode().strip()
        git.call("update-ref", "refs/heads/example", oid)
        self.jj("git", "import").check_returncode()
        return oid
