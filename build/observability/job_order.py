"""Order and supersession facts for indexed, collected jobs. Never a source of receipt status."""
import json
import os

from factory.base.refs import OID, encoded
from git_objects import git_blob_id
from factory.operational import database, project


class Order:
    """An immutable blob can supply the same facts across commits and layouts.

    The pipeline first checks both the live collected set and the index. Keep
    prerequisite edges for cycle and urgency checks, and resolver keys for jobs
    still waiting. Early setup and unrecognized shapes require the full specification.
    """
    def __init__(self, scope, rows=None):
        self.prefix = scope + ":"
        self.collecting = rows is None
        self.rows = rows if rows is not None else {}
        self.seen = set()

    def begin(self):
        self.seen.clear()

    def finish(self):
        for name in self.rows.keys() - self.seen:
            del self.rows[name]

    def lookup(self, job, blob):
        name = self.prefix + blob
        raw = self.rows.get(name)
        if raw is None:
            return None
        doc = json.loads(raw)
        if doc["type"] != "job_order" or doc["version"] != 1 or doc["blob"] != blob or not _valid(doc):
            raise database.Error("bad-briefing")
        # A misplaced copy of the same bytes has different duplicate handling.
        if doc["job"] != job:
            return None
        self.seen.add(name)
        spec = dict(id=job, submitted={"at": doc["at"]}, priority=doc["priority"],
                    needs=doc["needs"], labels={"readiness": doc["readiness"]})
        if doc["supersedes"] is not None:
            spec["supersedes"] = doc["supersedes"]
        return spec

    def remember(self, job, blob, spec, raw):
        if not self.collecting:
            return
        labels = spec.get("labels", {})
        submitted = spec.get("submitted")
        if (job != spec["id"] or not project._match(OID, blob) or not isinstance(submitted, dict)
                or not isinstance(labels, dict) or "proof-line" in labels or spec.get("supersededBy")):
            return
        doc = dict(type="job_order", version=1, blob=blob, job=job, at=submitted.get("at"),
                   priority=spec.get("priority", 0), supersedes=spec.get("supersedes"),
                   needs=spec.get("needs", []), readiness=labels.get("readiness", []))
        if _valid(doc) and git_blob_id(raw, len(blob)) == blob:
            name = self.prefix + blob
            self.rows[name] = encoded(doc)
            self.seen.add(name)


def _valid(doc):
    if doc.keys() != {"type", "version", "blob", "job", "at", "priority", "supersedes", "needs", "readiness"}:
        return False
    at, priority, supersedes = doc["at"], doc["priority"], doc["supersedes"]
    needs, readiness = doc["needs"], doc["readiness"]
    # Stay well below the 16 KiB document limit. Larger lists take the ordinary path.
    return (project._match(project.JOB, doc["job"]) and isinstance(at, str) and project._when(at)
            and type(priority) is int and -(2**63) <= priority < 2**63
            and (supersedes is None or project._match(project.JOB, supersedes))
            and isinstance(readiness, list) and len(readiness) <= 16
            and all(project._match(project.SHA, name) for name in readiness)
            and isinstance(needs, list) and len(needs) <= 32
            and all(isinstance(need, dict) and len(need) == 1 and
                    (project._match(project.JOB, need.get("job")) or project._match(project.SHA, need.get("readiness")))
                    for need in needs))


def available(pipe):
    """A replacement object can change the contents read under an otherwise immutable name."""
    if "GIT_REPLACE_REF_BASE" in os.environ:
        return False
    refs = pipe.git("for-each-ref", "--count=1", "--format=%(refname)", "refs/replace/", check=False)
    return not refs.returncode and not refs.stdout
