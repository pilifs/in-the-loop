"""Read one bounded, confirmed interval of the existing ITL landing relay."""

import json
from pathlib import Path

from factory.base.refs import BASE, JOURNAL, full_sha, identifier
from factory.landing import landing_relay
from factory.landing.landing_record import CHAIN, KINDS, SCHEMA, VERSION
from factory.services import dark_box
import git_objects


def matches(event, name, doc, events):
    """The relay omits process details and qualifies references outside its retained chain."""
    kind = doc["kind"]
    data = {k: v for k, v in doc["data"].items() if k in KINDS[kind] and k != "process"}
    item = "landing/" + data["submission"] if "submission" in data else "landing-record"
    if (event["id"] != name or event["kind"] != kind or event["version"] != doc["version"]
            or event["data"] != data or event["actor"] != doc["actor"] or event["item"] != item
            or event.get("occurred") != doc.get("occurred") or len(event["inputs"]) != len(doc["inputs"])):
        return False
    for given, cause in zip(event["inputs"], doc["inputs"]):
        local = "landing-record/" + full_sha(cause)
        if given != local and (local in events or given != {"in": "landing-record", "id": cause}):
            return False
    return True


class Source:
    """The caller supplies a local Git repository, never a checkout to run."""

    def __init__(self, repo):
        self.repo = Path(repo).resolve(strict=True)

    def git(self, *args, **kwargs):
        kwargs["timeout"] = 10
        result = git_objects.git(self.repo, *args, **kwargs)
        result.check_returncode()
        return result

    def call(self, *args):
        return self.git(*args).stdout

    def ref(self, ref):
        return full_sha(self.call("show-ref", "--verify", "--hash", ref).decode().strip())

    def select(self, work, repository, record, after=None):
        """Check the complete interval (after, head] at one journal position.

        The caller can name an already checked boundary for a longer history.
        Later arrivals cannot change which record or tree we render.
        """
        identifier(repository)
        full_sha(record)
        if Path(self.call("rev-parse", "--show-toplevel").decode().strip()).resolve() != self.repo:
            raise ValueError("select a Git repository root")
        head = self.ref(CHAIN)
        rows = landing_relay.suffix(self.git, head, full_sha(after) if after else None, False)
        if not rows or record not in dict(rows):
            raise ValueError("selected landing missing from bounded relay interval")
        if after:
            if int(self.call("cat-file", "-s", after)) > 4 << 20:
                raise ValueError("oversized relay boundary")
            first = json.loads(self.call("cat-file", "commit", after).partition(b"\n\n")[2])
            if first.get("schema") != SCHEMA or first.get("version") != VERSION or first.get("kind") not in KINDS:
                raise ValueError("invalid relay boundary")
            rows.insert(0, (after, first))
        events = ["landing-record/" + oid for oid, _ in rows]
        page = work.ask({"value": landing_relay.CURSOR}, *({"show": name} for name in events))
        cursor, *answers = page["answers"]
        if cursor["value"] != head or not cursor["generation"]:
            raise ValueError("incomplete landing feed")
        seq = 0
        for (oid, doc), name, row in zip(rows, events, answers, strict=True):
            if not row or row["recorded"]["by"] != landing_relay.RECORDER or not seq < row["seq"] <= page["seq"]:
                raise ValueError("missing or unordered landing observation")
            seq = row["seq"]
            if not matches(row["event"], name, doc, events):
                raise ValueError("landing observation disagrees with Git")
            if oid == record:
                if doc["kind"] != "CommitLanded" or doc["journal"] != doc["data"]["landing"]:
                    raise ValueError("select a CommitLanded record")
                selected, position = row["event"], seq

        landing, revision = (full_sha(selected["data"][k]) for k in ("landing", "line"))
        base, journal = self.ref(BASE), self.ref(JOURNAL)
        initial = json.loads(self.call("cat-file", "commit", base).partition(b"\n\n")[2])
        descriptor = dark_box.descriptor(self, selected)
        if (initial["kind"] != "WriterInitialized" or initial["schema"] != dark_box.OLDER
                or initial["repository"] != repository or descriptor["repository"] != repository
                or descriptor["line"] != initial["line"] or descriptor["state"] != "accepted"
                or descriptor["candidate"] != revision):
            raise ValueError("wrong repository or unconfirmed landing")
        self.call("merge-base", "--is-ancestor", base, landing)
        self.call("merge-base", "--is-ancestor", landing, journal)
        if self.ref(CHAIN) != head:
            raise ValueError("landing feed moved during selection")
        header = self.call("cat-file", "commit", revision).partition(b"\n\n")[0]
        tree = full_sha(header.splitlines()[0].removeprefix(b"tree ").decode())
        if descriptor["tree"] != tree:
            raise ValueError("landing tree disagrees with Git")
        return dict(repository=repository, after=after, record=record, seq=position, landing=landing,
                    revision=revision, tree=tree)
