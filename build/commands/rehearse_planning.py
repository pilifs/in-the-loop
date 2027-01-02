"""Rehearse the cutover of the planning data and the way back, on a made-up checkout. Part of `rehearse_move.py briefs`.

The commit that makes the switch and its first parent take turns. They differ in the watched inbox and the folder of new
definitions. Each step runs in a process of its own, with the code that would be installed then. So a program from before the cutover meets a queue from
after it, and the other way round. Only the delivery's own commit is replaced, by a plain one in the made-up checkout.
It reads no real inbox, queue or brief, and moves nothing.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

from factory.base import brief_paths, layout
from factory.base.git_pinned import GitPinned
from factory.base.places import scratch

OLD, NEW = brief_paths.INBOXES
# What decides the places. Everything else that is known of a brief is pinned in its queue entry.
SWITCH = (("factory/briefs/brief_inbox.py", f'INBOX = Path("{OLD}")', f'INBOX = Path("{NEW}")'),
          ("factory/briefs/brief_intake.py", "ACCEPTED = brief_paths.ACCEPTED[0]", "ACCEPTED = brief_paths.ACCEPTED[1]"))
# What the intake reads of a checkout, and the public files that say where drafts go.
INPUTS = ("llm-dlc/loops/brief-kinds.json", "llm-dlc/loops/*template.md", "llm-dlc/loops/domain-prompt-*.md")
# Names of the data in live code, settings and guides. Definitions, attachments and records keep theirs.
NAMED = r"briefs/(inbox|templates|preferences|README)|briefs/(accepted|artifacts)/?[\"'`]"
LIVE = ("*.py", "*.toml", "*.sh", ".claude/skills", "CLAUDE.md", "llm-dlc/*.md", "loops/*.md", "factory/*.md", "jobs/*.md", "briefs/README.md",
        ":!*/test_*", ":!briefs/artifacts", ":!verification", ":!llm-dlc/traces", ":!replays",
        ":!factory/services/rehearse_planning.py", ":!build/commands/rehearse_planning.py")

STEPS = """
import copy, hashlib, subprocess
from types import SimpleNamespace
from unittest.mock import patch
from factory.briefs import brief_inbox as inbox, brief_intake as intake, brief_queue as q, intake_delivery as delivery
from factory.briefs import queue_history, queue_state as state
def git(*args):
    return subprocess.run(["git", "-c", "user.name=Rehearsal", "-c", "user.email=rehearsal@example.invalid", *args], cwd=there,
                          check=True, capture_output=True).stdout
def publish(root, paths, title, body):
    git("add", "--", *paths)
    git("commit", "-qm", title)
head = SimpleNamespace(Landed=lambda root: SimpleNamespace(commit=git("rev-parse", "HEAD").decode().strip()),
                       landed_bytes=lambda root, path, rev: git("show", f"{rev}:{path}"))
verify, parser = delivery.verify, q.queue_parser()
def request(operation, name, *options): return copy.deepcopy(parser.parse_args(["intake", operation, name, *options]))
def preview(operation, name, *options):
    view = intake.prepare(q, there, state.read(there), request(operation, name, *options))[0]
    return {k: view[k] for k in ("preview", "copy", "mode")}
def admit(name, *options, **more):
    # Approve what a preview shows right now.
    return apply("preview", name, preview("preview", name, *options)["preview"], *options, **more)
def apply(operation, name, token, *options, automatic=False, interrupted=False):
    args = request(operation, name, *options)
    args.automatic, args.confirm = (token, None) if automatic else (None, token)
    with patch.object(delivery, "_finish", side_effect=RuntimeError("interrupted")) if interrupted else patch.object(inbox, "QUIET_SECONDS", 0):
        return delivery.apply(q, there, args, intake.prepare)
def resume(name): return delivery.finish(q, there, name)
def listing():
    said = inbox.notice(there) or {}
    woken = said.get("submissions", [])
    return {"left": said.get("leftBehind", {}).get("files", 0), "drafts": sorted([row["file"], row["status"]] for row in inbox.inventory(there, state.read(there))), "woken": sorted(row["file"] for row in woken)}
def ledger():
    data = state.read(there)
    rows = state.journal_rows(there)
    return {"differences": queue_history.replay(rows, data)["differences"], "approved": [[r["name"], r["definitionSha256"]] for r in rows if "definitionSha256" in r],
            "copies": {e["name"]: [e["copy"], bool(e["intake"]["pending"])] for e in data["entries"]}}
say = []
with (patch.object(q, "commit", side_effect=publish), patch.object(q.run_common, "enclosing_loop", return_value=None), patch.object(inbox, "QUIET_SECONDS", 0),
      patch.object(delivery, "verify", side_effect=lambda api, *args: verify(head, *args))):
    for name, args, options in asked:
        try: say.append(globals()[name](*args, **options))
        except (q.Problem, RuntimeError) as exc: say.append({"refused": str(exc)})
"""


# The chain of a maintenance service that has taken over new code once before, as it usually has.
HANDOVER = """
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
from factory.services import writer_service as service
before, after = asked
authority = SimpleNamespace(root=there, mode=lambda: {"mode": "active"}, lock=nullcontext)
kept = {}
def take(expected, environ):
    run = lambda *_, **__: SimpleNamespace(returncode=0, stdout=expected.encode())
    def replace(program, argv, environ):
        kept.clear()
        kept.update(environ)
        raise InterruptedError
    with patch.object(service, "restart_reason", return_value=(None, expected)):
        said = service.handover(authority, expected, ["made-up"], environ, run=run, replace=replace)
    return "taken" if kept.get(service.CARRY) == expected else said
say = [take(after, {service.CARRY: before}), take(before, dict(kept))]
kept.clear()
say.append(take(before, {}))
"""


def check(before: Path, after: Path) -> None:
    """Refuse two versions that differ in another way than the switch rehearsed here."""
    for path, old, new in SWITCH:
        for root, line in ((before, old), (after, new)):
            file = next((root / at for at in reversed(layout.places(path)) if (root / at).is_file()), root / path)    # an old name can lead there
            if [file.read_text().count(text) for text in (old, new)] != [line == old, line == new]:
                raise ValueError(f"{file.relative_to(root)} doesn't contain exactly one `{line}`. Give the commit that makes the switch")


class Checkout:
    """A made-up checkout with drafts, and the two versions of the code that take turns on it."""

    def __init__(self, folder: Path, before: Path, after: Path):
        self.root, self.code, self.said = folder, {"before": before, "after": after}, []

    def ask(self, when: str, *steps):
        from factory.services.rehearse_move import ask
        self.said = ask(self.code[when], self.root, STEPS, steps)
        return self.said

    def draft(self, inbox: str, mode: str, name: str, attachment: str | None = None, note: str | None = None):
        path = self.root / inbox / mode / f"{name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# The work of {name}\n\nDropped in {OLD}/{mode}/{name}.md.\n\n## Stopping point\nA passing test.\n")
        if note:
            path.with_suffix(".intake.md").write_text(note)
        if attachment:
            path.with_suffix(".artifacts").mkdir()
            (path.with_suffix(".artifacts") / "input.txt").write_text(attachment)

    def carry(self, source: str, target: str):
        """What a person does by hand in the same stop: every draft goes along, with its note and attachments. A name that is
        there already stops it before the first one moves."""
        drafts = {path: self.root / target / path.relative_to(self.root / source)
                  for path in sorted((self.root / source).glob("*/*")) if path.name != ".gitkeep"}
        if taken := [new.relative_to(self.root).as_posix() for new in drafts.values() if new.exists() or new.is_symlink()]:
            raise ValueError(f"already in the other inbox, compare them first: {', '.join(taken)}")
        for path, new in drafts.items():
            new.parent.mkdir(parents=True, exist_ok=True)
            path.rename(new)

    def exposed(self) -> list[str]:
        """Private files that Git would add. The queue's journal is public, and an admission that was cut off hasn't committed it yet."""
        from factory.services.rehearse_move import git
        return [line[3:] for line in git(self.root, "status", "--porcelain", "-uall").splitlines() if not line[3:].startswith("llm-dlc/loops/queue-journal/")]

    def committed(self, path: str) -> str | None:
        said = subprocess.run(["git", "-C", str(self.root), "show", f"HEAD:{path}"], capture_output=True, text=True)
        return None if said.returncode else said.stdout


def step(name, *args, **options):
    return name, args, options


def refused(answer, word: str):
    return word in answer.get("refused", "") or answer


def trial(at: Checkout) -> dict:
    """The cutover and the way back. Return each check with True or what was seen instead."""
    checks, files = {}, ("--artifacts", "yes")

    # Today's code: one brief is admitted, one is cut off after its reservation, and two drafts were only previewed.
    at.draft(OLD, "manual", "settled", attachment="settled")
    at.draft(OLD, "manual", "cut-off", attachment="cut off")
    at.draft(OLD, "manual", "waiting", attachment="waiting", note="private advice")
    at.draft(OLD, "auto", "routine")
    waiting, routine = step("preview", "preview", "waiting", *files), step("preview", "preview", "routine", "--reason", "Routine")
    first, = at.ask("before", step("preview", "preview", "settled", *files))
    settled, stopped, *previews = at.ask("before", step("apply", "preview", "settled", first["preview"], *files),
                                         step("admit", "cut-off", *files, interrupted=True), waiting, routine)
    old_waiting, old_routine = previews
    checks["an admission before the cutover can be cut off after its reservation"] = refused(stopped, "interrupted")
    checks["Git sees no draft in the old inbox"] = at.exposed() or True

    # The cutover. The new code is there first, then the drafts are carried over.
    unseen, = at.ask("after", step("listing"))
    checks["the previews stay valid until the switch"] = at.ask("before", waiting, routine) == previews or previews
    at.carry(OLD, NEW)
    checks["Git sees no draft in the new inbox"] = at.exposed() or True
    checks["drafts left behind are not watched, and their number is said"] = unseen == {"left": 8, "drafts": [], "woken": []} or unseen
    older, late = at.ask("before", step("listing"), step("apply", "preview", "waiting", old_waiting["preview"], *files))
    checks["a program from before the cutover sees an empty inbox and admits nothing"] = (
        older["drafts"] == older["woken"] == [] and refused(late, "found 0") is True or [older, late])
    seen, stale, stale_auto, recovered, repeated, undelegated, moved_waiting, moved_routine = at.ask(
        "after", step("listing"), step("apply", "preview", "waiting", old_waiting["preview"], *files),
        step("apply", "preview", "routine", old_routine["preview"], "--reason", "Routine", automatic=True), step("resume", "cut-off"),
        step("apply", "preview", "settled", first["preview"], *files), step("preview", "preview", "waiting", "--reason", "Try"), waiting, routine)
    checks["the new inbox keeps manual and automatic apart and wakes the watcher"] = seen == {
        "left": 0, "drafts": [[f"{NEW}/auto/routine.md", "needs watcher assessment"], [f"{NEW}/manual/cut-off.md", "admission pending"],
                   [f"{NEW}/manual/waiting.md", "needs user review"]],
        "woken": [f"{NEW}/{name}.md" for name in ("auto/routine", "manual/cut-off", "manual/waiting")]} or seen
    checks["a preview from before the cutover is stale"] = all(refused(said, "stale preview") is True for said in (stale, stale_auto)) or [stale, stale_auto]
    if checks["a preview from before the cutover is stale"] is not True:
        return checks    # an approval that should have been refused changes everything after it
    checks["the cut-off admission ends where it was approved"] = (
        recovered.get("copy") == "briefs/accepted/cut-off.md"
        and at.committed("briefs/artifacts/cut-off/input.txt") == "cut off" or recovered)
    checks["repeating an old approval admits nothing new"] = repeated.get("alreadyAdmitted") is True or repeated
    checks["only the switch made them stale"] = all(
        now.get("copy") == f"planning/accepted/{name}.md" and then["copy"] == f"briefs/accepted/{name}.md" and now["mode"] == then["mode"]
        for name, then, now in (("waiting", old_waiting, moved_waiting), ("routine", old_routine, moved_routine))) or [previews, moved_waiting, moved_routine]
    delegated, automatic, amendment = at.ask(
        "after", step("apply", "preview", "waiting", undelegated["preview"], "--reason", "Try", automatic=True),
        step("admit", "routine", "--reason", "Routine", automatic=True),
        step("preview", "update", "settled", "--set", "cycles=2", "--reason", "Shorter"))
    checks["a manual draft can't be admitted automatically"] = refused(delegated, "explicit auto drop")
    checks["a new definition goes to the new folder"] = automatic.get("copy") == "planning/accepted/routine.md" or automatic
    at.draft(NEW, "manual", "late")
    amended, pending, new_late = at.ask(
        "after", step("apply", "update", "settled", amendment["preview"], "--set", "cycles=2", "--reason", "Shorter"),
        step("admit", "waiting", *files, interrupted=True), step("preview", "preview", "late"))
    checks["an amendment stays at the approved place"] = amended.get("copy") == settled["copy"] == "briefs/accepted/settled.md" or amended
    checks["an admission after the cutover can be cut off too"] = refused(pending, "interrupted")

    # The way back. What the new code has approved keeps its place, and the next definition goes to the old folder again.
    checks["the new preview stays valid until the way back"] = at.ask("after", step("preview", "preview", "late")) == [new_late] or new_late
    at.carry(NEW, OLD)
    checks["Git sees no draft after the way back"] = at.exposed() or True
    back, stale, waited, change = at.ask(
        "before", step("listing"), step("apply", "preview", "late", new_late["preview"]), step("resume", "waiting"),
        step("preview", "update", "routine", "--set", "cycles=3", "--reason", "Longer"))
    checks["the old inbox is the only one again"] = back.get("drafts") == [
        [f"{OLD}/manual/late.md", "needs user review"], [f"{OLD}/manual/waiting.md", "admission pending"]] or back
    checks["a preview from after the cutover is stale on the way back"] = refused(stale, "stale preview")
    checks["an admission cut off after the cutover ends at its new place"] = (
        waited.get("copy") == "planning/accepted/waiting.md" and at.committed("planning/artifacts/waiting/input.txt") == "waiting" or waited)
    changed, last, ledger = at.ask("before", step("apply", "update", "routine", change["preview"], "--set", "cycles=3", "--reason", "Longer"),
                                   step("admit", "late"), step("ledger"))
    checks["a brief from after the cutover is amended at its place by the old code"] = changed.get("copy") == "planning/accepted/routine.md" or changed
    checks["the next definition goes to the old folder again"] = last.get("copy") == "briefs/accepted/late.md" or last
    checks["a draft that names the old inbox keeps its words"] = all(
        f"Dropped in {OLD}/{where}.md." in (at.committed(said["copy"]) or "") for where, said in (("manual/cut-off", recovered), ("auto/routine", automatic), ("manual/waiting", waited))) or [
        recovered, automatic, waited]
    receipts = [[said.get("name"), said.get("definitionSha256")] for said in (settled, recovered, automatic, amended, waited, changed, last)]
    checks["one decision for each approved revision"] = sorted(ledger["approved"], key=str) == sorted(receipts, key=str) or ledger["approved"]
    checks["the queue equals its journal"] = ledger["differences"] or True
    checks["no admission is left open and no brief is in both folders"] = all(
        not waits and at.committed(copy) is not None and sum(at.committed(path) is not None for path in brief_paths.copies(name)) == 1
        for name, (copy, waits) in ledger["copies"].items()) or ledger["copies"]
    checks["Git sees nothing private at the end"] = at.exposed() or True
    return checks


def rehearse(repo: Path, rev: str) -> dict:
    """Use a trusted local commit that makes the switch. Its first parent is the code from before it."""
    from factory.services import rehearse_move as move

    pin = GitPinned(repo, rev)
    templates = [path for path in pin.list_paths("llm-dlc/loops") if any(Path(path).match(pattern) for pattern in INPUTS)]
    inputs = pin.read_many([".gitignore", *templates, *(f"{inbox}/{mode}/.gitkeep" for inbox in (OLD, NEW) for mode in ("manual", "auto"))])
    with scratch("rehearse-planning-") as tmp:
        before, after, there = (Path(tmp).resolve() / name for name in ("before", "after", "checkout"))
        move.export(repo, move.git(repo, "rev-parse", f"{pin.sha}^1"), before)
        move.git(before, "init", "-q")
        move.commit(before, "Before")
        subprocess.run(["git", "clone", "-q", str(before), str(after)], check=True, capture_output=True)
        move.git(after, "rm", "-rq", ".")
        move.export(repo, pin.sha, after)
        check(before, after)
        move.commit(after, "Switch")
        for path, data in inputs.items():
            (there / path).parent.mkdir(parents=True, exist_ok=True)
            (there / path).write_bytes(data)
        move.git(there, "init", "-q")
        move.commit(there, "Made up")
        at = Checkout(there, before, after)
        with ThreadPoolExecutor(3) as pool:    # they only read the two copies of the code
            lists = [pool.submit(move.ask, code, tree, move.LISTS) for code, tree in ((before, before), (before, after), (after, after))]
            try:
                checks = trial(at)
            except KeyError as exc:
                raise RuntimeError(f"a step has to succeed here and didn't (no {exc}): {at.said}") from None
            was, said, now = (answer.result() for answer in lists)
        chain = move.ask(after, there, HANDOVER, [was["service"], now["service"]])
        checks["maintenance takes the switch over, and the exact code from before only after a fresh start"] = (
            chain == ["taken", "restart-limit", "taken"] or chain)
        for part, name in (("service", "maintenance"), ("queue", "the queue")):
            checks[f"{name} restarts for the switch, and its old and new code then agree"] = (
                was[part] != said[part] == now[part] and said["clean"] or [was[part], said[part], now[part]])
    found = subprocess.run(["git", "-C", str(repo), "grep", "-cE", NAMED, pin.sha, "--", *LIVE], capture_output=True, text=True).stdout
    hand = [f"{path} ({count})" for path, count in (line.split(":", 1)[1].rsplit(":", 1) for line in found.splitlines())]
    return {"folder": "briefs", "place": "planning", "rev": pin.sha, "files": len(SWITCH), "names": 0, "checks": checks,
            "ok": all(answer is True for answer in checks.values()), "byHand": hand}
