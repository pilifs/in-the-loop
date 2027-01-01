"""Internal live input to the store. No observation is a scheduling decision or a public answer."""

from __future__ import annotations

from contextlib import contextmanager, ExitStack
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import uuid

from factory import ROOT
from factory.base.refs import OID
from factory.operational import database, revision

REASONS = frozenset("""
    uncommitted invalid unschedulable blocked held waiting deferred queued running finished
    recorded-elsewhere superseded brief-wait invalid-brief claim-lost claim-uncertain remote-claim remote-finished
    format-handover job-format operator-rehearsal priority-hold runner-notice remote-notice last-refusal drain
    setup-permit remote-runner storage staging-unreadable missing-job dependency-held dependency-blocked source-permission
""".split())


def pipeline(root: Path):
    """Give the trusted pipeline its own read context. Never import code from the data checkout."""
    try:
        path = ROOT / "jobs/pipeline.py"
        path = ROOT / (revision.forward(path) or path)    # an old name would give an empty module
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


@contextmanager
def _attempts(state):
    """Read only checked local metadata, retaining the ordinary Attempt.state() liveness test."""
    from factory.operational import attempt_history as history

    with history._base(state) as (base, path):
        def read(_state, job):
            with history.observer._directory(history._job(job), base) as folder:
                # The reader validates the number against the folder. Keep just one full record in memory.
                for name in sorted(os.listdir(folder), key=lambda n: (int(n.partition("-")[0]), n)):
                    raw, _ = history._checked_record(folder, job, name)
                    yield history.attempts.Attempt(path / job / name, json.loads(raw))

        yield set(os.listdir(base)) if base is not None else set(), read


def _view(root, heads, at, sides, last, *, briefing, order=None):
    try:
        jobs = pipeline(root)
        reference = briefing and sides is None
        if order is not None and not reference:
            from factory.operational import job_order
            if not job_order.available(jobs):
                order = None
        if briefing:
            # Reads fills missing answers and drops heads. Never mutate the caller's saved hints.
            last = {} if reference else {head: dict(paths) for head, paths in (last or {}).items()}
        sides = jobs.result_heads(strict=True) if sides is None else dict(sides)
        if not heads or not all(re.fullmatch(OID, rev) for rev in (*heads, *sides)):
            raise database.Error("local-unavailable")
        when = datetime.fromtimestamp(at, timezone.utc)
        observer = SimpleNamespace(sides=sides, origins={}, at=when.replace(microsecond=0) if briefing else when,
                                   last=last, briefing=briefing, reference=reference, order=None if reference else order)
        # Workload adapters refer to the calling module by name. Leave every other caller's module alone.
        with ExitStack() as stack, jobs.storage.one_look():
            sys.modules[jobs.__name__] = jobs
            stack.callback(sys.modules.pop, jobs.__name__, None)
            config = jobs.load_config()
            if briefing:
                observer.attempts = stack.enter_context(_attempts(config["runner"]["state_dir"]))
            view = jobs.lifecycle_view(config, heads, for_now=True, observer=observer)
        if any(value != "available" for value in view["snapshot"]["views"].values()):
            raise database.Error("local-unavailable")
        if briefing:
            return view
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


def read(root: Path, heads: tuple[str, ...], *, at: float, sides=None, last=None, order=None) -> dict:
    """Use the caller's pinned heads and clock. Never persist or print the returned private report."""
    return _view(root, heads, at, sides, last if last is not None else {}, briefing=False, order=order)


def briefing(root: Path, heads: tuple[str, ...], *, at: float, sides=None, last=None, order=None) -> dict:
    """Private for_now report. Omitting sides requests an independent reading of all result heads."""
    return _view(root, heads, at, sides, last, briefing=True, order=order)
