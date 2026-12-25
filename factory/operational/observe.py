"""Internal live input to the store. No observation is a scheduling decision or a public answer."""

from __future__ import annotations

from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import uuid

from factory import ROOT
from factory.base.refs import OID
from . import database

REASONS = frozenset("""
    uncommitted invalid unschedulable blocked held waiting deferred queued running finished
    recorded-elsewhere superseded brief-wait invalid-brief claim-lost remote-claim remote-finished
    format-handover job-format operator-rehearsal runner-notice remote-notice last-refusal drain
    setup-permit remote-runner storage missing-job dependency-held dependency-blocked source-permission
""".split())

_LAST = {}  # by checkout, the last commit of each open job's file. Only heads that moved are asked about again.


def pipeline(root: Path):
    """Give the trusted pipeline its own read context. Never import code from the data checkout."""
    try:
        path = ROOT / "jobs/pipeline.py"
        if path.resolve(strict=True) != path:
            raise database.Error("local-unavailable")
        spec = importlib.util.spec_from_file_location("_itl_observer_" + uuid.uuid4().hex, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.ROOT = root.resolve(strict=True)
        module.SCHEMAS = ROOT / "verification/schema"
        return module
    except (Exception, SystemExit):
        raise database.Error("local-unavailable") from None


def read(root: Path, heads: tuple[str, ...], *, at: float, sides=None) -> dict:
    """Use the caller's pinned heads and clock. Never persist or print the returned private report."""
    try:
        jobs = pipeline(root)
        sides = jobs.result_heads(strict=True) if sides is None else dict(sides)
        if not heads or not all(re.fullmatch(OID, rev) for rev in (*heads, *sides)):
            raise database.Error("local-unavailable")
        when = datetime.fromtimestamp(at, timezone.utc)
        observer = SimpleNamespace(sides=sides, origins={}, at=when, last=_LAST.setdefault(root, {}))
        # Workload adapters refer to the calling module by name. Leave every other caller's module alone.
        sys.modules[jobs.__name__] = jobs
        try:
            with jobs.storage.one_look():
                view = jobs.lifecycle_view(jobs.load_config(), heads, for_now=True, observer=observer)
        finally:
            del sys.modules[jobs.__name__]
        if any(value != "available" for value in view["snapshot"]["views"].values()):
            raise database.Error("local-unavailable")
        view["snapshot"].update(queueHeads=heads, at=at)
        deadline = jobs.batch.collection_window_end(view, now=when)
        for row in view["jobs"]:
            if row["reason_code"] not in REASONS:
                raise database.Error("local-unavailable")
            if row["state"] == "finished":
                end = deadline if jobs.batch.local_finish(row) else jobs.remote_collection_window(view, row, now=when)
                row["window_ends_by"] = end.timestamp() if end else None
        return view
    except (Exception, SystemExit):
        raise database.Error("local-unavailable") from None
