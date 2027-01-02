"""One optional script snapshot in a disposable writer. No checkout or journal argument."""
from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess

from engine.python import itl_work as itl
from factory import ROOT
from factory.base.refs import BASE, CONTROL, JOURNAL, LINE, WriterError, key
from factory.landing import landing_relay, writer_outputs
from factory.landing.landing_record import KINDS
from factory.services import watcher_runner_lab


PATHS = ("verification/scripts.json", "verification/scripts.md")
RENDERER = "build/jobs/script_inventory.py"    # the code itself. The old name in jobs/ has other bytes
ACTOR = itl.service("snapshot-rehearsal")
REQUEST, OUTCOME = "InventorySnapshotRequested", "InventorySnapshotRecorded"
FEED = "landing-record/"


class Refused(ValueError):
    """The input or evidence was not sufficient to admit a snapshot."""


class Incomplete(Refused):
    """The journal cannot establish a complete cut."""


class Empty(Refused):
    """A verified interval contains no source landing."""


def require(condition, reason):
    if not condition:
        raise Refused(reason)


def digests(files):
    require(isinstance(files, dict) and set(files) == set(PATHS)
            and all(type(v) is bytes for v in files.values()), "expected the complete script pair")
    return {name: sha256(files[name]).hexdigest() for name in PATHS}


def message(selection):
    """Only offline provenance goes into the commit, never the private request."""
    return ("Snapshot the script inventory\n\n"
            f"ITL-Input: {selection['source']}\n"
            f"ITL-Renderer: {selection['renderer']}\n"
            f"ITL-Classifier: {selection['classifier']}")


def _feed(records, events, cursor):
    """Match every relay event, including the start record, with the writer's retained chain."""
    seen = [row for row in events if row["event"]["id"].startswith(FEED)]
    if not records or records[0]["kind"] != "LandingRecordStarted" or "lost" in records[0]["data"]:
        raise Incomplete("missing landing baseline")
    if (not seen or not cursor or seen[-1]["event"]["id"] != FEED + cursor or len(seen) > len(records)
            or any(row["seq"] != n for n, row in enumerate(events, 1))):
        raise Incomplete("missing relay cursor")
    for source, shown in zip(records, seen):
        event = shown["event"]
        facts = {k: v for k, v in source["data"].items() if k in KINDS[source["kind"]] and k != "process"}
        if (shown["recorded"]["by"] != landing_relay.RECORDER or event["id"] != FEED + source["id"]
                or event["kind"] != source["kind"] or event["version"] != source["version"]
                or event["data"] != facts or event["inputs"] != [FEED + i for i in source["inputs"]]):
            raise Incomplete("landing feed diverged")
    return events


def _interval(events, through, after):
    if type(after) is not int or type(through) is not int or not 0 <= after <= through:
        raise Refused("invalid journal interval")
    prefix = [row for row in events if row["seq"] <= through]
    landings = [r for r in prefix if r["event"]["kind"] == "CommitLanded" and r["event"]["id"].startswith(FEED)]
    if not landings or landings[-1]["seq"] != through:
        raise Incomplete("cut must end at a relayed landing")
    if after and not any(r["seq"] == after for r in landings):
        raise Incomplete("missing earlier landing")
    if not any(r["seq"] > after and not r["event"]["data"]["submission"].startswith("inventory-snapshot/")
               for r in landings):
        raise Empty("no source landing in the selected interval")
    return landings[-1]["event"], key([[r["seq"], r["event"], r["recorded"]] for r in prefix])


def _read_pair(writer, revision):
    """Read regular blobs at an exact Git commit without consulting the working tree."""
    files = {}
    for path in PATHS:
        row = writer.call("ls-tree", revision, "--", path)
        if row:
            require(row.startswith(b"100644 blob "), "unexpected inventory mode")
            files[path] = writer.call("cat-file", "blob", revision + ":" + path)
    return files


def _check_candidate(writer, pin, candidate):
    source = pin["source"]
    files = _read_pair(writer, candidate)
    require(digests(files) == pin["files"], "candidate differs from the selected pair")
    if source == candidate:
        return "unchanged"
    before = _read_pair(writer, source)
    changed = {path for path in PATHS if before.get(path) != files[path]}
    require(changed and set(writer.changes(source, candidate)) == changed, "unexpected candidate delta")
    parents, body = writer.call("show", "-s", "--format=%P%n%B", candidate).decode().split("\n", 1)
    require(parents == source and body.rstrip("\n") == message(pin), "wrong snapshot parent or provenance")
    return "committed"


def _edition():
    import script_inventory
    return sha256(Path(script_inventory.__file__).read_bytes()).hexdigest()


def _receipt(writer, submission):
    # A hard stop can leave the line ahead of its receipt or journal. Finish or
    # refuse that exact step before treating the movement as somebody else's.
    writer.settle_before_retry()
    return writer.receipt(submission)


class _Snapshots:
    def __init__(self, trial):
        self._trial = trial
        self._check()
        self.work = itl.Work(trial.root, by=ACTOR)
        self.renders = 0

    def _check(self):
        t = self._trial
        require(type(t) is watcher_runner_lab._Trial and t.isolated()
                and t.writer.baseline()["repository"] == t.repository, "outside the disposable writer")
        return t.writer

    def _events(self, *, complete):
        writer = self._check()
        chain = writer.record.read()
        cursor, generation = self.work.value(landing_relay.CURSOR)
        if not generation or (complete and cursor != chain["head"]):
            raise Incomplete("landing feed has not caught up")
        return _feed(chain["records"], list(self.work.events()), cursor)

    def close(self):
        """Capture the last available ITL landing sequence for a simulated cutoff."""
        feed = self._events(complete=True)
        end = next((r for r in reversed(feed) if r["event"]["kind"] == "CommitLanded"
                    and r["event"]["id"].startswith(FEED)), None)
        if not end:
            raise Empty("no admitted landing")
        return end["seq"]

    def _selection(self, through, after, mode, *, complete):
        writer = self._check()
        require(mode in ("manual", "daily"), "unknown selection mode")
        event, prefix = _interval(self._events(complete=complete), through, after)
        data = event["data"]
        receipt = writer.receipt(data["submission"])
        source = data["line"]
        if (not receipt or receipt["kind"] != "CommitLanded" or receipt["after"] != source
                or receipt["repository"] != self._trial.repository or receipt["descriptor"] != data["landing"]
                or receipt["attempt"] != data["attempt"] or not writer.ancestor(data["landing"], writer.ref(JOURNAL))
                or not writer.ancestor(source, writer.ref(LINE))
                or receipt["tree"] != writer.ref(source + "^{tree}")):
            raise Incomplete("no matching admission")
        writer.guard_candidate(source)
        return event["id"], dict(repository=receipt["repository"], mode=mode, after=after, through=through,
                                 prefix=prefix, baseline=writer.ref(BASE), control=writer.ref(CONTROL),
                                 source=source, tree=receipt["tree"], parent=source, views=["script-inventory-v1"])

    def _render(self, pin):
        import script_inventory
        writer = self._check()
        require(hasattr(script_inventory, "inventory_at"), "the paired inventory reader is unavailable")
        edition = _edition()
        entry = writer.call("ls-tree", pin["source"], "--", RENDERER)
        require(entry.startswith((b"100644 blob ", b"100755 blob "))
                and sha256(writer.call("cat-file", "blob", pin["source"] + ":" + RENDERER)).hexdigest() == edition,
                "the selected history cannot recover this renderer")
        self.renders += 1
        result = script_inventory.inventory_at(writer.root, pin["source"])
        files = dict(result.outputs)
        require((result.commit, result.tree) == (pin["source"], pin["tree"])
                and result.digests == digests(files)
                and result.renderer_sha256 == result.classifier_sha256 == edition, "unqualified render")
        return files, edition

    def _row(self, name, kind):
        self._check()
        row = self.work.show(kind + "/" + key(name))
        if not row:
            return None
        event = row["event"]
        require(row["recorded"]["by"] == ACTOR and event["actor"] == ACTOR and event["kind"] == kind
                and event["item"] == "snapshot/" + key(name), "wrong private record")
        return event

    def _record(self, name, kind, facts, inputs):
        change = itl.record(kind + "/" + key(name), kind, 1, "snapshot/" + key(name), facts,
                            actor=ACTOR, inputs=inputs)
        self.work.one(change, id="record/" + key(change))

    def preview(self, name, through, *, after=0, mode="manual"):
        """Freeze one private request and render once. No writer submission or delivery."""
        require(isinstance(name, str) and name.strip(), "missing request name")
        require(not self._row(name, REQUEST), "request already frozen, retry it by name")
        event, pin = self._selection(through, after, mode, complete=True)
        files, edition = self._render(pin)
        self._record(name, REQUEST, dict(pin, renderer=edition, classifier=edition, files=digests(files)), [event])
        return files

    def snapshot(self, name, through, *, after=0, mode="manual"):
        """One operation for an explicit request and a simulated daily close."""
        old = self._row(name, REQUEST)
        if old:
            pin = old["data"]
            require((through, after, mode) == (pin["through"], pin["after"], pin["mode"]),
                    "request identity already selected another interval")
            return self.admit(name)
        return self.admit(name, self.preview(name, through, after=after, mode=mode))

    def _moved(self, pin):
        writer = self._check()
        return (writer.ref(LINE), writer.ref(BASE), writer.ref(CONTROL)) != (pin["parent"], pin["baseline"], pin["control"])

    def _verify(self, request, files):
        pin = request["data"]
        event, selected = self._selection(pin["through"], pin["after"], pin["mode"], complete=False)
        edition = _edition()
        require(request["inputs"] == [event] and pin == dict(selected, renderer=edition, classifier=edition,
                                                          files=digests(files)), "selection or rendered files changed")

    def _fence(self, name, request, files, row):
        writer, pin = self._check(), request["data"]
        require(self._row(name, REQUEST) == request and not self._row(name, OUTCOME), "request changed")
        self._verify(request, files)
        require(not self._moved(pin) and row["before"] == pin["parent"]
                and row["submission"] == "inventory-snapshot/" + key(request)
                and row["paths"] == list(PATHS), "admission scope changed")
        # The writer can omit unavailable context. This operation needs the exact
        # selected landing as a cause, even when there was no page delivery.
        cause = request["inputs"][0].removeprefix(FEED)
        require(any(r["kind"] == "LandingRequested" and r["data"].get("attempt") == row["attempt"]
                    and cause in r["inputs"] for r in writer.record.read()["records"]), "missing landing cause")
        _check_candidate(writer, pin, row["candidate"])
        control = self._trial.controls()
        refused, _ = writer.page_check()
        if (not control["complete"] or not control["reliable"] or control["stopped"] or control["holds"] or control["heldResults"]
                or refused and any(refused(data, path) for path, data in files.items())):
            return "snapshot publication refused"
        return None

    def admit(self, name, files=None):
        """Retry by the original name. Git acceptance wins even after a later landing."""
        writer = self._check()
        with self._trial.guard():
            request = self._row(name, REQUEST)
            require(request is not None, "unknown snapshot request")
            pin = request["data"]
            submission = "inventory-snapshot/" + key(request)
            receipt = _receipt(writer, submission)
            saved = self._row(name, OUTCOME)
            if not receipt and not saved:
                if self._moved(pin):
                    disposition = "stale"
                else:
                    files = self._render(pin)[0] if files is None else dict(files)
                    self._verify(request, files)
                    self._trial.fault("before-writer", name)
                    try:
                        receipt = writer_outputs.publish(
                            writer, self._trial.services, submission, pin["parent"], files, message(pin),
                            because=(pin["source"],), fence=lambda row: self._fence(name, request, files, row))
                    except WriterError:
                        receipt = _receipt(writer, submission)
                        if not receipt:
                            if self._moved(pin):
                                disposition = "stale"
                            elif any(a["state"] == "blocked" for a in writer.pending_receipt(submission)["attempts"]):
                                disposition = "refused"
                            else:
                                raise  # No definitive answer. Keep the original request available.
                    self._trial.fault("after-writer", name)
            facts = dict(selection=key(request), source=pin["source"], files=pin["files"], submission=submission)
            if receipt:
                require(receipt["before"] == pin["parent"] and receipt["repository"] == pin["repository"]
                        and receipt["paths"] == list(PATHS) and receipt["evidence"]["integrity"]["errors"] == 0,
                        "wrong admission receipt")
                disposition = _check_candidate(writer, pin, receipt["after"])
                require(receipt["state"] == ("satisfied" if disposition == "unchanged" else "accepted"),
                        "unexpected writer disposition")
                facts.update(line=receipt["after"], descriptor=receipt["descriptor"])
            elif saved:
                disposition = saved["data"]["disposition"]
                require(disposition in ("stale", "refused"), "missing writer receipt")
            facts["disposition"] = disposition
            if saved:
                require(saved["data"] == facts and saved["inputs"] == [request["id"]], "inconsistent snapshot receipt")
            else:
                self._record(name, OUTCOME, facts, [request["id"]])
            return facts


@contextmanager
def rehearsal():
    """No existing checkout, writer or ITL journal can be selected."""
    with watcher_runner_lab.rehearsal() as trial:
        trial.services.repo.jj("new", trial.base).check_returncode()
        folder = trial.root / ".itl/events"
        folder.mkdir(parents=True, exist_ok=True)
        for source in (ROOT / ".itl/events/landings.toml", Path(__file__).with_name("inventory-snapshot.toml")):
            shutil.copyfile(source, folder / source.name)
        subprocess.run(["itl", "work", "kinds", "update", "--by", "service:snapshot-rehearsal"],
                       cwd=trial.root, check=True, capture_output=True, timeout=5)
        yield _Snapshots(trial)
