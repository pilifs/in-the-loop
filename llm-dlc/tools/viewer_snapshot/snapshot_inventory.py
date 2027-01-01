"""One provenance index for Git objects, watcher observations and exclusions."""

from collections import Counter, defaultdict
import re
from pathlib import Path

from factory.base import layout
from viewer_export import wire
from .files import VERSION, put


def readers_digest():
    """Resume only with the same importer, current extractors and source rules."""
    tools = wire.TOOLS_DIR
    # Keep logical input names independent of the checkout layout. In particular, enumerate
    # the real snapshot package and schema directory, never a folder of compatibility stubs.
    paths = [*(tools / p.relative_to(wire.VIEWER_HOME) for pattern in ("viewer_snapshot/*.py", "viewer_export/schemas/v2/*.json")
               for p in wire.VIEWER_HOME.glob(pattern)),
             *(tools / name for name in (
                 "viewer_export/disclosure.py", "viewer_export/coverage_policy.py", "../site/policy.json", "../../factory/briefs/viewer-queue-regressions.json",
                 "viewer_export/readers.py", "viewer_export/wire.py", "viewer_export/ledger_reader.py",
                 "viewer_invalidations.py", "../../factory/base/brief_paths.py", "../../factory/base/layout.py",
                 "review_findings.py", "finding_confirmation.py", "finding_reports.py", "finding_decisions.py",
                 "viewer_export/finding_records.py",
                 "brief_lifecycle.py", "../../planning/briefs/brief_artifacts.py", *(f"../../factory/briefs/{name}.py" for name in ("queue_state", "queue_order", "queue_history")),
                 "review_candidates.py", "../../factory/landing/landing_timing.py",
                 "trace_publication.py", "promotion.py", "../../jobs/lifecycle.py", "../../verification/layout.py"))]
    return wire.logical_hash({str(p.relative_to(tools)): wire.sha256_hex(_reader_bytes(tools, p)) for path in paths for p in _places(tools, path)})


def _places(tools, path):
    """A tool outside this folder at each place where it is now. An old name can stay as a forward, and the code is behind it."""
    name = str(path.relative_to(tools))
    if not name.startswith("../../"):
        return [path]
    return [p for place in layout.places(name.removeprefix("../../")) if (p := tools / "../.." / place).is_file()] or [path]


def _reader_bytes(tools, path):
    name = path.relative_to(tools)
    if name.parts[0] in ("viewer_export", "viewer_snapshot", "brief_lifecycle.py", "viewer_invalidations.py"):
        return (wire.VIEWER_HOME / name).read_bytes()
    data = path.read_bytes()
    if name == Path("trace_publication.py"):
        target = "build/publication/archive/trace_publication.py"
        header = data.partition(b"\n")[2] if data.startswith(b"#!") else data
        if header.startswith(f'"""Moved to {target}.'.encode()):
            return (tools.parents[1] / target).read_bytes()
    return data


class Audit:
    def __init__(self):
        self.inputs = {}
        self.rows = {}
        self.provenance = defaultdict(dict)
        self.details = {}
        self.coverage = wire.default_coverage()
        self.gaps = defaultdict(list)

    def input(self, kind, path, raw_bytes, disposition="imported", *, origin="git",
              format="json", period=None, reason=None, key=None):
        if not period:
            match = re.search(r"(?:^|[/_-])(20[0-9]{2})[-/]?(0[1-9]|1[012])(?=[-/]|[0-3][0-9]-)", str(path))
            period = "-".join(match.groups()) if match else "undated"
        record = dict(type=kind, locator=str(path), origin=origin, format=format, period=period,
                      sha256=wire.sha256_hex(raw_bytes) if raw_bytes is not None else None,
                      disposition=disposition, reason=reason, key=key, reader=VERSION,
                      restriction="private evidence, normalized fields only")
        identity = wire.logical_hash(record)
        self.inputs[identity] = record
        return identity

    def row(self, kind, key, data, sources):
        if (kind, key) in self.rows:
            raise wire.CollisionError(f"ambiguous {kind}/{key}")
        sources = sorted(set(sources))
        if not sources or any(ref not in self.inputs for ref in sources):
            raise ValueError(f"missing provenance for {kind}/{key}")
        wire.validate_record_key(kind, key, data)
        wire.validator().validate_element(kind, data, forbid_dev_only=True)
        wire.assert_no_secrets(data, label=f"{kind}/{key}")
        self.rows[kind, key] = dict(type=kind, key=key, data=data)
        self.provenance[kind][key] = sources

    def detail(self, section, data):
        if section in self.details:
            raise ValueError(f"repeated audit section {section}")
        self.details[section] = data

    def partial(self, kind, reason):
        self.coverage[kind] = "partial"
        self.gaps[kind].append(reason)

    def complete(self, kind):
        if self.coverage[kind] != "partial":
            self.coverage[kind] = "complete"

    def save(self, folder, cut):
        dimensions = ("type", "format", "period", "origin", "disposition")
        groups = Counter(tuple(str(row[name]) for name in dimensions) for row in self.inputs.values())
        counts = Counter(t for t, k in self.rows)
        report = dict(reader=VERSION, readersSha256=readers_digest(), source=cut["source"], coverage=self.coverage,
                      counts={k: counts[k] for k in self.coverage}, candidates=len(self.inputs),
                      groups=[dict(zip(dimensions, key), count=count) for key, count in sorted(groups.items())],
                      gaps=self.gaps, hostGaps=cut["gaps"], details=self.details)
        put(folder / "inventory.json", report)
        put(folder / "inputs.json", self.inputs)
        put(folder / "provenance.json", self.provenance)
        put(folder / "normalized.ndjson", wire.ndjson_bytes([self.rows[k] for k in sorted(self.rows)]))


def collect(git, capture, *, finding_assessments=False):
    from . import snapshot_evidence as evidence, job_history, watcher_history as runtime, traces
    from .files import load
    from viewer_export.readers import GitPinned

    cut = load(capture / "cut.json")
    audit = Audit()
    if "disclosure" in cut:
        from viewer_export import disclosure
        view = cut["disclosure"]
        disclosure.assert_current(git.repo_root, view)
        bundle = disclosure.inventory(git.repo_root, view, finding_assessments,
                                      state=Path(cut["state"]) if "state" in cut else None,
                                      originals=Path(cut["originals"]) if "originals" in cut else None)
        audit.detail("jobs", dict(flatMatches={}))
        audit.detail("authorizedScope", dict(generation=view["generation"], source=view["commit"],
                                              inputCoverage=bundle.coverage, gaps=bundle.diagnostics))
        source = audit.input("public", view["commit"], wire.canonical_bytes(view),
                             origin="disclosure", format="authorized projection")
        for item in bundle.rows:
            audit.row(item["type"], item["key"], item["data"], [source])
        audit.coverage = wire.default_coverage("complete")
        return audit
    job_history.collect(git, audit)
    watcher = capture / "watcher" if cut["resume"] else None
    sessions = runtime.collect(git, audit, watcher, GitPinned(git.repo_root, cut["line"]))
    traces.collect(git, audit, capture, sessions)
    # Resolve optional finding links against this cut's verified public sessions.
    evidence.collect(git, audit, finding_assessments=finding_assessments)
    return audit
