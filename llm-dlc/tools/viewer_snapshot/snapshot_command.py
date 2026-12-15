"""Run a migration in a new private directory, or resume its last complete stage."""
import argparse
from pathlib import Path
import subprocess

from viewer_export import wire, readers
from . import snapshot_cut as capture
from . import files
from . import snapshot_inventory as inventory
from . import legacy
from . import seed_migration as migration


def initialize(root, git, args):
    if args.command == "capture" or (args.command == "inventory" and not (root / "capture").exists()):
        if not args.epoch or not args.rev:
            raise ValueError("a new capture needs --rev and --epoch")
        capture.capture(git, root, args.epoch, args.watcher_root, args.state_root, args.originals_home)
    digest = files.checked(root / "capture")
    cut = files.load(root / "capture/cut.json")
    if cut["sha"] != git.sha or args.epoch and args.epoch != cut["epoch"]:
        raise ValueError("pin or epoch differs from this capture")
    for key, value in (("watcher", args.watcher_root), ("state", args.state_root), ("originals", args.originals_home)):
        if value and str(value) != cut.get(key):
            raise ValueError("input root changed, select a new capture directory")
    return cut, digest


def comparison(root, args, git, cut, report, inventory_id):
    aliases = files.load(args.aliases) if args.aliases else []
    diff = None
    if args.fixture:
        if cut["resume"] or args.aliases:
            raise ValueError("the v1 test fixture is for offline comparison only")
        old, origin = legacy.read(readers.GitPinned(args.fixture, legacy.FIXTURE), git.sha)
        origin["schema"] = "in-the-loop@1"
        diff = legacy.discrepancy(old, report)
    elif args.previous:
        prior = wire.load_seed_dir(args.previous)
        if prior.epoch == cut["epoch"]:
            raise ValueError("a migration needs a fresh epoch")
        old = [dict(type=r.type, key=r.key, data=r.data) for r in prior.rows]
        origin = dict(schema=wire.SCHEMA, epoch=prior.epoch, seedId=prior.seed_id, source=prior.source)
    else:
        raise ValueError("choose --fixture VIEWER_REPO or --previous SEED_DIR")
    inputs = dict(inventory=inventory_id, origin=origin, aliases=wire.logical_hash(aliases))
    files.stage(root / "compare", inputs,
                lambda dst: migration.compare(dst, root, git, old, origin, aliases, diff,
                                              finding_assessments=args.finding_assessments))
    summary = files.load(root / "compare/comparison.json")
    if diff:
        summary["discrepancy"]["remaining"] = len(diff["remaining"])
        summary["discrepancy"]["briefs"]["ambiguous"] = len(diff["briefs"]["ambiguous"])
    summary["origin"].pop("schemaDigests", None)
    return summary


def run(root, args):
    revision = args.rev
    if not revision:
        files.checked(root / "capture")
        revision = files.load(root / "capture/cut.json")["sha"]
    git = readers.GitPinned(args.repo, wire.validate_sha40(revision))
    cut, digest = initialize(root, git, args)
    from viewer_export import disclosure
    disclosure.assert_current(git.repo_root, cut.get("disclosure"))
    if args.command == "capture":
        capture.recheck(git, root / "capture")
        return dict(source=cut["source"], resume=cut["resume"], observations=len(cut["watermarks"]),
                    outstanding=len(cut.get("dependencies", [])), gaps=cut["gaps"], captureId=digest)

    def index(tmp):
        inventory.collect(git, root / "capture", finding_assessments=args.finding_assessments).save(tmp, cut)

    inputs = dict(capture=digest, readers=inventory.readers_digest(), findingAssessments=args.finding_assessments)
    if args.command in ("inventory", "build"):
        inventory_id = files.stage(root / "inventory", inputs, index)
    else:
        inventory_id = files.checked(root / "inventory", inputs)
    report = files.load(root / "inventory/inventory.json")
    if args.command == "inventory":
        return {key: report[key] for key in ("source", "candidates", "counts", "coverage", "hostGaps")}
    if args.command == "compare":
        return comparison(root, args, git, cut, report, inventory_id)

    def build(tmp):
        data = migration.rows(root / "inventory/normalized.ndjson")
        migration.seed(tmp, cut, report, data, source_digest=inventory_id, input_schema="pinned factory inputs",
                       transforms=["reconcile receipts", "join evidence", "fold landings", "resolve archives",
                                   "validate v2"])
        capture.recheck(git, root / "capture")

    if args.command == "build":
        files.stage(root / "build", dict(inventory=inventory_id), build)
    else:
        files.checked(root / "build", dict(inventory=inventory_id))
    if args.command == "migrate" or (args.command == "verify" and (root / "migrate").exists()):
        comparison_id = files.checked(root / "compare")
        if files.load(root / "compare/receipt.json")["inputs"]["inventory"] != inventory_id:
            raise ValueError("comparison belonged to another inventory")
    if args.command == "migrate":
        result = migration.migrate(root, lambda: capture.recheck(git, root / "capture"))
    else:
        result = files.load(root / "build/migration.json")
    if args.command == "verify":
        seed = wire.load_seed_dir(root / "build/seed")
        if (seed.seed_id != result["seedId"] or cut["resume"] != seed.resume or cut["source"] != seed.source
                or seed.epoch != cut["epoch"] or report["coverage"] != seed.coverage
                or (root / "inventory/normalized.ndjson").read_bytes() != (root / "build/seed/rows.ndjson").read_bytes()):
            raise ValueError("seed differs from the reconciled inventory or cut")
        if (root / "migrate").exists():
            files.checked(root / "migrate", dict(comparison=comparison_id, direct=files.checked(root / "build")))
            if wire.load_seed_dir(root / "migrate/seed").seed_id != seed.seed_id:
                raise ValueError("migration does not match direct seed")
            result["identicalUpgrade"] = True
        result.update(verifiedRows=len(seed.rows), resume=seed.resume)
    capture.recheck(git, root / "capture")
    return result


def path(value):
    return Path(value).expanduser().resolve()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("capture", "inventory", "build", "compare", "verify", "migrate"):
        p = sub.add_parser(cmd)
        p.add_argument("--out", required=True, type=Path, help="private run directory outside all checkouts")
        p.add_argument("--repo", type=path, default=Path(__file__).resolve().parents[3])
        p.add_argument("--rev", help="full factory commit SHA, required for initial capture")
        p.add_argument("--epoch", help="fresh 32-hex stream identity, required for initial capture")
        p.add_argument("--schema", choices=[wire.SCHEMA], default=wire.SCHEMA)
        p.add_argument("--finding-assessments", action="store_true",
                       help="Include the optional public assessment on compatible viewer seeds")
        p.add_argument("--watcher-root", type=path, help="default integration workspace, omit for offline")
        p.add_argument("--state-root", type=path, help="factory trace state root")
        p.add_argument("--originals-home", type=path, help="factory archive root for withdrawal markers")
        if cmd == "compare":
            prior = p.add_mutually_exclusive_group(required=True)
            prior.add_argument("--fixture", type=path, help="viewer repository at the December 9 test pin")
            prior.add_argument("--previous", type=path, help="previous epoch seed")
            p.add_argument("--aliases", type=path, help="reviewed old to new key mappings")
    args = parser.parse_args(argv)
    if args.command == "capture" and not args.rev:
        parser.error("capture needs --rev and --epoch")
    try:
        with files.private(args.out.expanduser()) as root:
            print(wire.canonical_json(run(root, args)))
    except (OSError, ValueError, subprocess.CalledProcessError, wire.ExportError) as exc:
        parser.error(str(exc))
    return 0
