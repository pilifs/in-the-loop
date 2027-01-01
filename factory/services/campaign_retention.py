"""Connect ordinary cleanup to a disposable campaign journal. No live enrollment."""
from __future__ import annotations

from contextlib import contextmanager
import os

from factory.base import pairing
from factory.base.refs import key
from factory.landing import prune_workspaces as prune
from factory.rules.campaigns import require
from factory.services import campaign_workspaces, pair_moves


@contextmanager
def rehearsal(work):
    """Enroll once, before the fixture admits campaigns or offers cleanup. Losing the reader never opts out."""
    from factory.services.campaign_fixture import Journal
    require(type(work) is Journal and work.real, "cleanup needs the disposable workspace fixture")
    if work.retention is None:
        work.retention = _Retention(work)
    work.retention.validate()
    token = prune.campaign_source.set(work.retention)
    try:
        yield work.retention
    finally:
        prune.campaign_source.reset(token)


class _Retention:
    def __init__(self, work):
        self.work, self.root = work, work.root
        self.common = pairing.common_dir(self.root)
        self.repository = self.common / "itl/repository"
        self.identity = self.repository.read_bytes()
        self.marker = self.common / "itl" / prune.CAMPAIGN_MARK
        with self.marker.open("xb") as mark:
            mark.write(self.identity)

    def validate(self):
        require(self.work.retention is self and self.identity and
                self.identity == self.repository.read_bytes() == self.marker.read_bytes(),
                "restore the enrolled campaign journal before cleanup")

    def guard(self):
        # A name lock alone misses a forgotten workspace reached by its folder.
        return pairing.lock(self.common, "campaign-workspace-retention")

    def acquisitions(self, changes):
        """Revalidate the editor homes or the vacant integration location after taking the lock."""
        known, expected = pair_moves.run_common.workspaces(self.root), {}
        for change in changes:
            event = change.get("record", {})
            data = event.get("data", {})
            if event.get("kind") == "CampaignAdmitted":
                rows = data["members"]
                for member in rows:
                    path = known.get(member["workspace"])
                    require(path and path.is_dir() and key(str(path.resolve())) == member["folder"],
                            "restore the assigned workspace before reserving it")
            elif event.get("kind") == "CampaignBranch" and data["action"] == "open":
                path = self.work.place(data["workspace"])
                require(data["workspace"] not in known and not os.path.lexists(path) and
                        key(str(path.resolve())) == data["folder"], "integration workspace changed")
                rows = [data]
            else:
                continue
            for row in rows:
                for field in ("workspace", "folder"):
                    expected[pairing.reservation(field, row[field])] = data["campaign"]
        return expected

    @contextmanager
    def writing(self, changes):
        """Share the guard through the ITL compare-and-write. A prior cleanup can have finished before we took it."""
        puts = [change["put"] for change in changes if "put" in change and
                change["put"]["name"].startswith(("pairs/reserved/workspace/", "pairs/reserved/folder/"))]
        if not puts:
            yield
            return
        with self.guard():
            self.validate()
            if added := {p["name"]: p["value"] for p in puts if p["value"] is not None}:
                require(added == self.acquisitions(changes), "missing campaign workspace acquisition evidence")
            yield

    def snapshot(self, reader, spaces):
        """Compare the retained history to both indexes, including empty answers for cleanup candidates."""
        self.validate()
        cut = reader.ask({"status": {}})["head"]
        require(cut and cut == self.work.ask({"status": {}})["head"], "stale campaign reader")
        expected, found = {}, {}
        for campaign, row, label in campaign_workspaces.reservations(self.work):
            for field in ("workspace", "folder"):
                name = pairing.reservation(field, row[field])
                require(name not in expected, "conflicting campaign workspace reservations")
                expected[name] = campaign
                found[row[field]] = label
        for ws in spaces:
            expected.setdefault(pairing.reservation("workspace", ws.name), None)
            expected.setdefault(pairing.reservation("folder", key(str(ws.path.resolve()))), None)
        answer = reader.ask({"status": {}}, *({"value": name} for name in expected))
        require(cut == answer["head"] and
                [(r["name"], r["value"]) for r in answer["answers"][1:]] == list(expected.items()),
                "reconcile campaign history and workspace reservations")
        return found
