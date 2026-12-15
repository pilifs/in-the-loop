"""Private seed, field-level backfills and epoch comparisons. No operational replay."""

from collections import Counter, defaultdict
import json

from viewer_export import wire
from . import snapshot_inventory as inventory
from .files import VERSION, checked, load, put, stage

REASONS = {
    "job": "spec-bound receipt, lifecycle and conclusion",
    "issue": "pinned assessment, classification and VF-065",
    "change": "assessment order and individual evidence",
    "session": "host resolution, queue attribution and public metadata",
    "landing": "authoritative continuation fold",
    "usage-day": "fractional attribution and public fields",
    "brief": "explicit case path or pinned discovery",
    "site-copy": "factory copy only, preserve editorial state",
    "queue": "validated watcher observation",
    "case": "watcher entry or dead letter",
    "family": "watcher family and pinned round evidence",
    "commit-day": "reachable commits by UTC day",
    "trace-archive": "pinned trace metadata",
}


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def seed(folder, cut, report, data, *, source_digest, transforms, input_schema):
    """Use A's exact loader before making the directory visible to an operator."""
    raw = wire.ndjson_bytes(data)
    descriptor = dict(format=wire.SEED_FORMAT, stream=wire.STREAM, schema=wire.SCHEMA,
                      epoch=cut["epoch"], source=cut["source"], resume=cut["resume"],
                      coverage=report["coverage"], rows=len(data), rowsSha256=wire.sha256_hex(raw))
    dest = folder / "seed"
    put(dest / "rows.ndjson", raw)
    put(dest / "seed.json", descriptor)
    loaded = wire.load_seed_dir(dest)
    put(folder / "migration.json", dict(
        tool=VERSION, transforms=transforms, inputSchema=input_schema, outputSchema=wire.SCHEMA,
        sourceDigest=source_digest, source=cut["source"], epoch=cut["epoch"], seedId=loaded.seed_id,
        counts=report["counts"], coverage=loaded.coverage, rowsSha256=descriptor["rowsSha256"],
        mode="shadow" if loaded.incomplete or not loaded.resume else "anchored"))


def group(records):
    index = defaultdict(list)
    for item in records:
        index[item["type"], item["key"]].append(item["data"])
    return index


def plan(old, current, coverage, provenance, aliases=()):
    """Never equate an absent key under partial coverage with a deletion.

    A mapping line is {type, old, new:[...], reason}. Several lines may share
    targets. Splits and merges require authoritative evidence for each result.
    """
    previous = group(old)
    targets = group(current)
    if any(len(v) != 1 for v in targets.values()):
        raise wire.CollisionError("ambiguous target key")
    mapping = {}
    for alias in aliases:
        kind = alias["type"]
        key = kind, alias["old"]
        names = alias["new"]
        if (key not in previous or key in mapping or not alias["reason"].strip()
                or not isinstance(names, list) or len(set(names)) != len(names)
                or any((kind, name) not in targets for name in names)):
            raise ValueError("missing evidence or conflicting alias")
        mapping[key] = alias
    sources = defaultdict(list)
    excluded = []
    for key, copies in sorted(previous.items()):
        kind, name = key
        alias = mapping.get(key)
        dest = alias["new"] if alias else ([name] if key in targets else [])
        if not dest:
            excluded.append(dict(type=kind, key=name, copies=len(copies),
                                 disposition="retired" if coverage[kind] == "complete" else "withheld",
                                 reason=alias["reason"] if alias else REASONS[kind]))
        for new in dest:
            sources[kind, new].append(name)

    changes = []
    for (kind, key), (target,) in sorted(targets.items()):
        names = sources[kind, key]
        candidates = [item for name in names for item in previous[kind, name]]
        # Never choose one of multiple representations. Require a new source row.
        base = candidates[0] if len(candidates) == 1 else {}
        repair = {field: value for field, value in target.items()
                  if field not in base or wire.logical_hash(base[field]) != wire.logical_hash(value)}
        drop = sorted(base.keys() - target.keys())
        refs = provenance.get(kind, {}).get(key)
        if not refs:
            raise ValueError(f"source backfill required for {kind}/{key}")
        changes.append(dict(type=kind, key=key, old=names, copies=len(candidates),
                            reason=REASONS[kind], fields=sorted(repair), drop=drop,
                            backfill=repair, evidence=refs, before=wire.logical_hash(candidates)))
    return dict(changes=changes, exclusions=excluded, aliases=list(aliases))


def upgrade(old, mapping):
    """Apply a frozen migration without reading the direct seed or running the factory."""
    index = group(old)
    for change in mapping["changes"]:
        kind, key = change["type"], change["key"]
        originals = [v for name in change["old"] for v in index[kind, name]]
        if (wire.logical_hash(originals) != change["before"] or not change.get("evidence")
                or sorted(change.get("backfill", {})) != change["fields"]):
            raise ValueError(f"source backfill required for {kind}/{key}")
        data = dict(originals[0]) if len(originals) == 1 else {}
        for name in change["drop"]:
            del data[name]
        data.update(change["backfill"])
        wire.validate_record_key(kind, key, data)
        wire.validator().validate_element(kind, data, forbid_dev_only=True)
        yield dict(type=kind, key=key, data=data)


def compare(folder, root, git, old, origin, aliases=(), discrepancy=None, *, finding_assessments=False):
    # Backfill from the pinned sources independently of the direct normalized file.
    # The direct and migration paths share the historical decoders and evidence rules.
    report = load(root / "inventory/inventory.json")
    fresh = inventory.collect(git, root / "capture", finding_assessments=finding_assessments)
    if (fresh.coverage != report["coverage"]
            or fresh.provenance != load(root / "inventory/provenance.json")):
        raise ValueError("backfill evidence differs from the frozen inventory")
    mapping = plan(old, fresh.rows.values(), fresh.coverage, fresh.provenance, aliases)
    # Freeze the old values independently. The migration reads only these and the evidence patches.
    put(folder / "legacy.ndjson", wire.ndjson_bytes(old))
    put(folder / "mapping.json", mapping)
    changes = mapping["changes"]
    summary = dict(origin=origin, oldRows=len(old), targetKeys=len(changes),
                   aliases=list(aliases), discrepancy=discrepancy,
                   rebuilt=sum(c["copies"] != 1 for c in changes),
                   collisions=sum(len(v) > 1 for v in group(old).values()),
                   changes=Counter(c["type"] for c in changes if c["fields"] or c["drop"]),
                   exclusions=Counter(c["disposition"] for c in mapping["exclusions"]))
    if discrepancy and report["coverage"]["site-copy"] == "unavailable":
        # Keep each original draft flag. This is a proposal outside the factory and seed.
        put(folder / "proposed-copy.json", {"copy": [r["data"] for r in old if r["type"] == "site-copy"]})
    put(folder / "comparison.json", summary)


def migrate(root, guard):
    compared = checked(root / "compare")
    origin = load(root / "compare/comparison.json")["origin"]
    report = load(root / "inventory/inventory.json")
    cut = load(root / "capture/cut.json")

    def write(folder):
        mapping = load(root / "compare/mapping.json")
        old = rows(root / "compare/legacy.ndjson")
        provenance = load(root / "inventory/provenance.json")
        inputs = load(root / "inventory/inputs.json")
        for entry in mapping["changes"]:
            refs = provenance[entry["type"]][entry["key"]]
            if entry["evidence"] != refs or any(ref not in inputs for ref in refs):
                raise ValueError("missing source for backfill")
        result = list(upgrade(old, mapping))
        recovered = report["details"]["jobs"]["flatMatches"]
        actual = {r["key"]: r["data"]["status"] for r in result if r["type"] == "job"}
        if any(actual.get(key) != status for key, status in recovered.items()):
            raise ValueError("legacy job backfill disagrees with verified flat receipts")
        seed(folder, cut, report, result, source_digest=compared, input_schema=origin["schema"],
             transforms=["resolve aliases", "remove obsolete fields", "apply evidence backfill", "validate v2"])
        direct = wire.load_seed_dir(root / "build/seed")
        migrated = wire.load_seed_dir(folder / "seed")
        if direct.rows != migrated.rows or direct.seed_id != migrated.seed_id:
            raise ValueError("upgraded and direct seeds disagree")
        guard()

    stage(root / "migrate", {"comparison": compared, "direct": checked(root / "build")}, write)
    return load(root / "migrate/migration.json")
