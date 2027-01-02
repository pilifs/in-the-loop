"""Temporary planning tree, journal and two independent test signers. No installed entry point."""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import time
from types import MappingProxyType
import uuid

from engine.python import itl_work as itl
from factory.base.refs import key
from factory.rules.pair_dispatch import decode, digest, require
from factory.services.dispatch_files import Vault
from factory.services.dispatch_signing import KEYGEN, protected_sign
from factory.services.planning_selection import Desk, Verifier
from factory.services.selection_ledger import DeskPin, Ledger, OperatorPin, role
from factory.services.selection_review import Operator


def _signer(directory, actor, pin, *, attended=False):
    private = directory / actor
    if attended:
        from factory.services.dispatch_approval import foreground
        foreground()
        print("Create a disposable rehearsal key with a fresh test passphrase.", flush=True)
    options = [] if attended else ["-N", ""]
    subprocess.run([KEYGEN, "-q", "-t", "ed25519", *options, "-C", "", "-f", private],
                   check=True, env={"LC_ALL": "C"}, stdin=None if attended else subprocess.DEVNULL)
    verifier = pin(private.with_suffix(".pub").read_text().strip(), True)

    def sign(raw):
        doc = decode(raw)
        require(role(doc["action"]) == actor and doc["purpose"] == verifier.namespace, "wrong signer purpose")
        if attended:
            foreground()
            return protected_sign(raw, private, verifier)
        return subprocess.run([KEYGEN, "-Y", "sign", "-f", private, "-n", verifier.namespace],
                              input=raw, check=True, capture_output=True, timeout=5, env={"LC_ALL": "C"}).stdout

    return verifier, sign


class Journal(itl.Work):
    def __init__(self, top, pins, originals, commissions):
        repo = top / "repository"
        repo.mkdir()
        env = dict(PATH=os.environ["PATH"], HOME=str(top), XDG_STATE_HOME=str(top / "state"), TMPDIR=str(top),
                   ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1")

        def run(args, text, directory, timeout):
            result = subprocess.run(args, input=text, cwd=repo, env=env, timeout=timeout, capture_output=True)
            return result.returncode, result.stdout, result.stderr.decode()

        def setup(*args):
            subprocess.run(args, cwd=repo, env=env, timeout=5, capture_output=True, check=True)

        setup("git", "init", "-q")
        events = repo / ".itl/events"
        events.mkdir(parents=True)
        shutil.copy(Path(__file__).with_name("selection-events.toml"), events)
        setup("itl", "work", "init")
        setup("itl", "work", "kinds", "update", "--by", "service:planning-trial")
        super().__init__(repo, by=itl.service("planning-trial"), run=run, timeout=5)
        _bind(self, top, pins, originals, commissions)


def _bind(journal, top, pins, originals, commissions):
    require(not hasattr(journal, "pins"), "intake already bound")
    journal.repository = key(["fixture", uuid.uuid4().hex])
    journal.planning = top / "planning"
    journal.pins, journal.originals = MappingProxyType(pins), frozenset(originals)
    journal.commissions = frozenset(commissions)
    journal.context = key([journal.repository, pins["operator"].public, pins["desk"].public,
                           sorted(journal.originals), sorted(journal.commissions)])


def consent(display, challenge):
    """Scripted positive control for tests only. The default is refusal."""
    return challenge


class _Screen:
    def __init__(self, response, sign, attended):
        self.count = 0
        approved = None

        def clear():
            nonlocal approved
            approved = None

        def show(preview):
            nonlocal approved
            clear()
            view = decode(preview.encode())
            challenge = f"{view['action']} {view['count']} {view['digest']}"
            if attended:
                from factory.services.dispatch_approval import foreground
                import json
                foreground()
                print("Disposable rehearsal only. Inspect all selected pages and exclusions.")
                print(json.dumps(view, indent=2, ensure_ascii=True), flush=True)
                foreground()
            else:
                require(self.response and self.response(preview, challenge) == challenge, "operator did not submit")
            approved = preview

        def confirm(preview, raw):
            view = decode(preview.encode())
            require(approved == preview and view["document"] == decode(raw), "not the displayed selection")
            clear()
            self.count += 1
            return sign(raw)

        self.clear, self.show, self.confirm = clear, show, confirm
        self.response = response


PARENT = ("# Commission one campaign · Atlas\n\n- Parent — `campaign/atlas` · Edition 1\n"
          "- Product owner — Atlas owner · Home domain factory\n"
          "- Intake — One parent Q. Use the campaign manager as the sole campaign contact.\n"
          "\n## Workstreams and acceptance\nInternal tasks atlas/index and atlas/table.\n")
ATLAS = key(["campaign/atlas", 1, digest(PARENT.encode()), "manager", key("trial")])


class Trial:
    def __init__(self, top, respond, clock, originals, attended, commissions, *, joint=None):
        if joint is not None:
            from factory.services.campaign_fixture import Journal as CampaignJournal
            require(type(joint) is CampaignJournal and joint.root.parent == top and not attended,
                    "joint rehearsal requires the disposable campaign journal")
        self.root = top / "planning"
        self.root.mkdir()
        operator, self_sign = _signer(top, "operator", OperatorPin, attended=attended)
        desk, self._account = _signer(top, "desk", DeskPin)
        pins = {"operator": operator, "desk": desk}
        if joint is None:
            self.journal = Journal(top, pins, originals, commissions)
        else:
            _bind(joint, top, pins, originals, commissions)
            self.journal = joint
        self._vault, self._copies, self._clock = Vault(top / "private"), Vault(top / "execution"), clock
        self.screen = _Screen(respond, self_sign, attended)
        self.reopen()

    def reopen(self):
        log = Ledger(self.journal, self._vault, self._copies, self.journal.pins, self._clock)
        self.desk, self.verifier = Desk(log, self._account), Verifier(log)
        self.operator = Operator(log, self.root, self.screen)

    def page(self, name, edition=1, *, title=None, folder=None, body="Fix the label.", filename=None):
        domain, stem = name.split("/")
        advisor = domain == "advisor"
        author = "Product Advisor" if advisor else domain.capitalize() + " planner"
        home = "factory" if advisor else domain
        route = "General-purpose pair" if advisor else "Test / peer"
        place = folder or ("advisor" if advisor else "domains/" + domain)
        path = self.root / place / "handoffs" / (filename or stem + ".md")
        require(self.root in path.resolve().parents, "outside fixture")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {title or stem}\n\n- Home domain — {home} · Prepared by {author}\n"
                        f"- Handoff — `{name}` · Edition {edition} · Prepared 2026-01-01 00:00 UTC\n"
                        f"- Preferred pair — {route}\n- Dependencies — Independent\n\n{body}\n")
        return path

    def batch(self, *, advisor=True, hashed=True):
        """Both cover shapes in the December intake, with wholly invented IDs and pages."""
        author, count = ("advisor", 8) if advisor else ("factory", 7)
        columns = "Handoff ID | Home domain | Edition | Absolute Markdown file path | Preferred pair | Dependencies"
        if not advisor:
            columns = "Ref | " + columns
        lines = ["# Example collection", "", f"Batch `{author}/set` · Edition 2 · Prepared 2026-01-02 01:00 UTC",
                 "", "## Selection", "Earlier [e1](/elsewhere/old.md), unrelated other/a and other/b.", "",
                 "| " + columns + " |", "|" + " --- |" * (columns.count("|") + 1)]
        members, checks = [], []
        for n in range(1, count + 1):
            ed = 2 if advisor and n <= 5 else 1
            name = f"{author}/step-{n}"
            page = self.page(name, ed, filename=f"step-{n}-e{ed}.md")
            members.append(page)
            ref, route = f"CAM-{n:02}", "General-purpose pair" if advisor else "Test / peer"
            first = "" if advisor else f"{ref} | "
            lines.append(f"| {first}{name} | factory | {ed} | `{page}` | {route} | Independent |")
            sha = digest(page.read_bytes())
            checks.append(f"{sha}  {page.name}" if advisor else f"{ref}  {sha}")
        lines.extend(["", "## Coordination", "No extra work from references."])
        if hashed:
            lines.extend(["", "## Edition checks", "SHA-256", "```text", *checks, "```"])
        cover = members[0].parent / "batches/set.md"
        cover.parent.mkdir(exist_ok=True)
        cover.write_text("\n".join(lines) + "\n")
        return cover, members

    def parent(self):
        path = self.root / "campaigns/atlas/handoffs/commission.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(PARENT)
        return path


@contextmanager
def rehearsal(*, respond=None, clock=time.time, originals=(), attended=False, commissions=()):
    require(not attended or respond is None, "an attended review cannot use a script")
    with TemporaryDirectory(prefix="selection-") as folder:
        yield Trial(Path(folder).resolve(), respond, clock, originals, attended, commissions)
