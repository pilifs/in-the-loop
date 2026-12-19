"""One catalog per Git worktree. Project files are declarations, never imports."""
import argparse
import difflib
import json
import os
from pathlib import Path
import re
import sys
import tomllib

from itl_inference import decode, encode, pin, require
from itl_questions import validate, evaluate
from itl_workspace import Workspace, digest, directory, inventory, read, slug, write

GUIDE = b"""# Questions for this checkout

Run `itl questions list` from anywhere in this Git worktree.
`itl questions inspect` shows the active definitions, bindings and private paths.

Name projects in project.toml. For a first portable input add a [projects.demo]
table with title, fixture = "sample.jsonl" and sha256 set to its expected digest.
Place that approved inference inventory under projects/demo/fixtures/.
Keep private sources outside Git. Omit fixture and use `itl questions bind demo FILE`.

To count observations, save this as questions/overview.json and run
`itl ask global/overview --project demo`. Use --json for the checked result.

    {"schema":"itl-question/v1","title":"What was recorded?","operation":"overview"}

Project questions live in projects/<id>/questions/.
Use `itl questions copy global/overview trial` to make an editable private copy.
Try it with `itl ask global/overview --project demo --draft trial --save first`.
Recheck it with `itl questions verify first`. Review a candidate change with
`itl questions diff global/overview trial`. No command here runs project code.
"""
MANIFEST = b'schema = "itl-project/v1"\n'
ERRORS = (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, RecursionError)


def diagnostic(exc):
    if isinstance(exc, OSError):
        return exc.strerror or "unreadable file"
    return str(exc)


def manifest(raw):
    data = tomllib.loads(raw.decode("utf-8"))
    require(data.get("schema") == "itl-project/v1" and set(data) <= {"schema", "projects", "defaults"},
            "expected itl-project/v1 with optional projects and defaults")
    projects = data.get("projects", {})
    require(isinstance(projects, dict), "expected a table of projects")
    for name, config in projects.items():
        require(slug(name) != "global", "global is reserved")
        require(isinstance(config, dict) and set(config) <= {"title", "fixture", "sha256", "source", "defaults"},
                f"unexpected project settings for {name}")
        for key in ("title", "source"):
            if key in config:
                require(isinstance(config[key], str) and config[key].strip(), f"invalid {key} for {name}")
    for item in (data, *projects.values()):
        defaults = item.get("defaults", {})
        require(isinstance(defaults, dict) and set(defaults) <= {"measure"}
                and isinstance(defaults.get("measure", "-"), str) and defaults.get("measure", "-").strip(),
                "only a named measure is supported in defaults")
    return dict(sorted(projects.items())), data.get("defaults", {})


def check_source(config):
    if "fixture" in config:
        require(isinstance(config["fixture"], str) and re.fullmatch(r"[a-z0-9-]+[.]jsonl", config["fixture"]),
                "expected a fixture basename ending in .jsonl")
        require("sha256" in config and "source" not in config,
                "fixtures require a sha256 and cannot select a private source")
    if "sha256" in config:
        digest(config["sha256"])


def input_summary(project, config):
    fixture = config.get("fixture")
    info = dict(binding="fixture" if "fixture" in config else "private",
                expected=config.get("sha256") if isinstance(config.get("sha256"), str) else None,
                source_id=config.get("source", project))
    if isinstance(fixture, str) and re.fullmatch(r"[a-z0-9-]+[.]jsonl", fixture):
        info.update(source_id=fixture, file=f".itl/projects/{project}/fixtures/{fixture}")
    return info


def initialize(ws):
    # Check both destinations before filling in a missing file.
    missing = {}
    for name, data in (("project.toml", MANIFEST), ("README.md", GUIDE)):
        path = ws.itl / name
        try:
            raw = read(path)
            if name == "project.toml":
                projects, _ = manifest(raw)
                for config in projects.values():
                    check_source(config)
            else:
                raw.decode("utf-8")
        except FileNotFoundError:
            missing[path] = data
        except ERRORS as exc:
            raise ValueError(f"conflict at .itl/{name} · {diagnostic(exc)}") from None
    for path, data in missing.items():
        write(path, data)
    print("Created" if missing else "Kept", ".itl/README.md and .itl/project.toml")
    print("Start with itl questions list")


def declaration(raw):
    spec = decode(raw.decode("utf-8"))
    # Validate the shape now, resolve project defaults only on a specific target.
    if isinstance(spec, dict) and spec.get("operation") == "patterns" and isinstance(spec.get("question"), dict):
        if "measure" not in spec["question"] and isinstance(spec.get("measures"), list) and spec["measures"]:
            validate(dict(spec, question=dict(spec["question"], measure=spec["measures"][0])))
            return spec
    validate(spec)
    return spec


def discover(ws, projects, selected=None):
    entries, errors = {}, []
    for scope in ["global", *projects]:
        if selected and scope not in ("global", selected):
            continue
        base = ws.itl if scope == "global" else ws.itl / "projects" / scope
        folder = base / "questions"
        try:
            with directory(folder) as fd:
                names = sorted(os.listdir(fd))
        except FileNotFoundError:
            continue
        except ERRORS as exc:
            errors.append(f"{folder.relative_to(ws.root)} · {diagnostic(exc)}")
            continue
        for name in names:
            if not name.endswith(".json"):
                continue
            path = folder / name
            file = str(path.relative_to(ws.root))
            try:
                key = scope + "/" + slug(name[:-5])
                raw = read(path)
                spec = declaration(raw)
                entries[key] = (dict(id=key, scope=scope, file=file, title=spec["title"],
                                     operation=spec["operation"], definition_sha256=pin(raw)), raw)
            except ERRORS as exc:
                errors.append(f"{file} · {diagnostic(exc)}")
    return entries, errors


def select(entries, errors, name):
    if name not in entries:
        choices = [k for k in entries if k.endswith("/" + name)]
        raise ValueError("use a qualified question ID · choose " + ", ".join(choices or entries)
                         + "".join("\n" + line for line in errors))
    return entries[name]


def resolve(spec, args, defaults, config, origin):
    op = spec["operation"]
    values = {k: v for k, v in vars(args).items() if k in ("id", "against", "measure") and v is not None}
    require(op == "trace" or not values.keys() & {"id", "against"}, "only trace accepts --id or --against")
    require(op != "trace" or "id" in values, "trace requires --id")
    require(op == "patterns" or "measure" not in values, "only patterns accepts --measure")
    origins = {key: "invocation" for key in values}
    if op == "patterns":
        measure, source = spec["measures"][0], "first declared measure"
        for settings, where in ((defaults, "repository"), (config.get("defaults", {}), "project"),
                                (spec["question"], origin)):
            if "measure" in settings:
                measure, source = settings["measure"], where
        spec = dict(spec, question=dict(spec["question"], measure=measure))
        validate(spec)
        values.setdefault("measure", measure)
        origins.setdefault("measure", source)
        require(values["measure"] in spec["measures"], "choose a measure from " + ", ".join(spec["measures"]))
    return spec, values, origins


def calculate(history, spec, arguments):
    """Keep result equality independent of interpreter, paths and invocation syntax."""
    result = evaluate(history, spec, arguments)
    return dict(revision=history.revision, through=len(history),
                question_sha256=pin(encode([spec, arguments])), result_sha256=pin(encode(result)), **result)


def checks():
    return dict(inventory="pin matched", calculation="computed", original_source="unchecked",
                interpretation="unassessed")


ANSWER_LIMIT = 32 << 20


def ask(ws, entries, errors, projects, defaults, args, modules):
    entry, raw = select(entries, errors, args.name)
    scope = entry["scope"]
    if args.draft is not None:
        path = ws.draft(args.name, args.draft)
        raw = read(path, ws.private("work").parents[1])
    definition = declaration(raw)
    op = definition["operation"]
    require(op == entry["operation"], "private copy changed operation")
    if scope == "global":
        require(args.project or args.all, "choose --project or --all for a shared question")
        require(not args.all or op == "overview", "only global overview supports --all")
        targets = list(projects) if args.all else [args.project]
    else:
        require(not args.all and args.project in (None, scope), "target conflicts with project question")
        targets = [scope]
    require(targets, "no projects configured")
    if args.save is not None:
        slug(args.save)
        require(not args.all, "save one project's answer at a time")
    origin = "draft" if args.draft else "definition"
    report = dict(question=args.name, file=entry["file"], definition_sha256=pin(raw), origin=origin,
                  operation=op, implementation=modules, results=[])
    if args.draft:
        report.update(draft=args.draft, maintained_sha256=entry["definition_sha256"])
    if op == "patterns":
        report["measures"] = definition["measures"]
    for project in targets:
        config = projects[project]
        spec, values, origins = resolve(definition, args, defaults, config, origin)
        row = dict(project=project, question=args.name, arguments=values, origins=origins,
                   **input_summary(project, config))
        try:
            check_source(config)
            path = ws.source(project, config)
            history = inventory(path, row["expected"])
            row.update(calculate(history, spec, values), status="ok", checks=checks())
        except ERRORS as exc:
            row.update(status="error", error=diagnostic(exc))
        report["results"].append(row)
    if args.save and row["status"] == "ok":
        # No executable or local evidence path is supplied by the answer.
        data = encode(dict(schema="itl-question-answer/v1", definition=raw.decode(), resolved=spec,
                           report=report)) + b"\n"
        require(len(data) <= ANSWER_LIMIT, "answer too large to save")
        write(ws.answer(args.save), data, ws.journal.parent)
        report["saved"] = dict(name=args.save, sha256=pin(data))
    return report


def verify(ws, args, modules):
    if args.file:
        require(args.pin and args.inventory and not args.name,
                "use --file ANSWER with --pin SHA256 and --inventory FILE")
        raw = read(args.file.absolute(), limit=ANSWER_LIMIT)
    else:
        require(args.name, "supply an answer name or --file")
        raw = read(ws.answer(args.name), ws.journal.parent, ANSWER_LIMIT)
    if args.pin is not None:
        require(pin(raw) == digest(args.pin), "saved answer pin mismatch")
    packet = decode(raw)
    require(packet["schema"] == "itl-question-answer/v1" and isinstance(packet["definition"], str)
            and encode(packet) + b"\n" == raw, "expected a canonical saved answer")
    report = packet["report"]
    row, = report["results"]
    project = slug(row["project"])
    require(isinstance(report["question"], str), "missing question ID")
    scope, key = report["question"].split("/")
    require(scope in ("global", project) and project != "global", "mismatched question target")
    folder = Path(".itl") if scope == "global" else Path(".itl/projects") / project
    require(report["file"] == str(folder / "questions" / (slug(key) + ".json")), "incorrect definition path")
    require(row["binding"] in ("private", "fixture") and row["checks"] == checks(),
            "unsupported evidence or verification claim")
    if row["binding"] == "fixture":
        expected = input_summary(project, dict(fixture=row["source_id"], sha256=row["expected"]))
        require("file" in expected and row["file"] == expected["file"], "incorrect fixture path")
    else:
        require("file" not in row, "unexpected private location")
    spec = packet["resolved"]
    validate(spec)
    original = packet["definition"].encode()
    require(pin(original) == report["definition_sha256"], "definition pin mismatch")
    definition = declaration(original)
    if definition["operation"] == "patterns":
        definition["question"].setdefault("measure", spec["question"]["measure"])
    require(encode(spec) == encode(definition) and spec["operation"] == report["operation"],
            "saved definition differs")
    if args.inventory:
        path = args.inventory.absolute()
    else:
        projects, _ = settings(ws)
        config = projects[project]
        check_source(config)
        require(config["sha256"] == row["expected"], "project pin changed · supply --inventory FILE")
        path = ws.source(project, config)
    history = inventory(path, row["expected"])
    replayed = calculate(history, spec, row["arguments"])
    metadata = {"project", "question", "arguments", "origins", "expected", "source_id", "file", "binding", "status", "checks"}
    require(row["status"] == "ok" and row["question"] == report["question"]
            and encode(replayed) == encode({k: v for k, v in row.items() if k not in metadata}),
            "saved answer differs from replay")
    return dict(question=row["question"], project=project, sha256=pin(raw), pinned=args.pin is not None,
                revision=history.revision, result_sha256=replayed["result_sha256"],
                checks=dict(checks(), calculation="replayed"), implementation=modules,
                same_implementation=modules == report["implementation"])


def settings(ws):
    try:
        return manifest(read(ws.itl / "project.toml"))
    except FileNotFoundError:
        raise ValueError("no .itl/project.toml in this Git worktree · run itl init to create one") from None
    except ERRORS as exc:
        raise ValueError(f".itl/project.toml · {diagnostic(exc)}") from None


def listing(ws, projects, entries, errors, args, modules):
    inputs = {}
    for name, config in projects.items():
        item = input_summary(name, config)
        inputs[name] = item
        try:
            check_source(config)
        except ERRORS as exc:
            errors.append(f".itl/project.toml · {name} · {diagnostic(exc)}")
            continue
        if args.command == "inspect" and "fixture" not in config:
            try:
                ws.source(name, config)
                item["binding"] = "bound"
            except ERRORS as exc:
                item.update(binding="unbound", reason=diagnostic(exc))
    report = dict(projects=list(projects), filter=args.project, inputs=inputs,
                  catalog=[e for e, _ in entries.values()], errors=errors)
    if args.command == "inspect":
        paths = dict(root=str(ws.root), journal=str(ws.journal) if ws.journal else None)
        for key in ("answers", "work", "bindings"):
            try:
                paths[key] = str(ws.private(key))
            except ValueError:
                paths[key] = None
        report.update(paths=paths, implementation=modules, python=sys.version.split()[0])
    return report


def edit(ws, entries, errors, args):
    entry, raw = select(entries, errors, args.name)
    path = ws.draft(args.name, args.experiment)
    base = ws.private("work").parents[1]
    if args.command == "copy":
        write(path, raw, base)
        print(path)
        return
    new = read(path, base)
    require(declaration(new)["operation"] == entry["operation"], "private copy changed operation")
    target = Path(entry["file"])
    before = "a/" + str(target)
    if args.new_name:
        target = target.with_name(slug(args.new_name) + ".json")
        require(not (ws.root / target).exists(), "question already exists")
        raw, before = b"", "/dev/null"
    for line in difflib.unified_diff(raw.decode().splitlines(True), new.decode().splitlines(True),
                                     fromfile=before, tofile="b/" + str(target)):
        print(line, end="" if line.endswith("\n") else "\n\\ No newline at end of file\n")


def show(report):
    if "catalog" in report:
        print("Start at .itl/README.md")
        for key, value in report.get("paths", {}).items():
            print(key, value or "unavailable")
        for key, value in report.get("implementation", {}).items():
            print(key, value)
        for project, item in report["inputs"].items():
            print(project, item["binding"], item.get("reason", item.get("file", item["source_id"])))
        for q in report["catalog"]:
            print(f"{q['id']} · {q['operation']} · {q['title']}\n  {q['file']}")
        if not report["catalog"]:
            print("No questions here yet. Follow .itl/README.md to add one.")
        for error in report["errors"]:
            print(error, file=sys.stderr)
        return
    if "checks" in report:
        print(report["question"], report["project"], "replayed", report["result_sha256"])
        print("Answer pin", "matched" if report["pinned"] else "not supplied",
              "· same implementation", report["same_implementation"])
        print("Original sources unchecked · interpretation unassessed")
        return
    print(report["question"], "·", report["origin"], report["file"], report["definition_sha256"])
    for r in report["results"]:
        print(r["project"], "·", r["status"], "·", r["expected"])
        if r["status"] != "ok":
            print(r["error"])
        elif "records" in r:
            print(r["records"], "observations", r["kinds"], "· rows with gaps", len(r["gaps"]))
        elif "path" in r:
            print("Recorded ancestry including target", ", ".join(r["path"]))
            print("Direct links", r["links"])
            if "added_links" in r:
                print("Added vs", r["against"], r["added_links"], "· removed", r["removed_links"])
            print("Capture", r["capture"] or "unknown", "·", r["preview"]["reason"])
            print("Gaps", r["gaps"] or "none recorded", "· delivery and influence unknown")
        else:
            print(len(r["roster"]), r["population"], "cases · measure", r["measure"], "from", r["origins"]["measure"])
            for pair in r["pairs"]:
                print(pair["left"], "vs", pair["right"], "·", pair["changed"], "changed ·",
                      pair["same"], "same ·", pair["unresolved"], "unresolved")
                for field, label in (("changed_ids", "Changed"), ("unresolved_ids", "Unresolved"),
                                     ("gained_changed_ids", "New changes"), ("lost_changed_ids", "No longer changed")):
                    if pair.get(field):
                        ids = pair[field]
                        suffix = f" (showing 8 of {len(ids)})" if len(ids) > 8 else ""
                        print(" ", label, ", ".join(ids[:8]) + suffix)
            print("Examples in order", " | ".join(r["arms"]))
            for case, values in r["examples"].items():
                print(case, " | ".join("unresolved" if v is None else str(v) for v in values))
            print("Excluded observations", len(r["excluded"]), "· unknown keys", len(r["unknown"]))
            print("Use --json for every case and gap. No causal conclusion follows.")
            print("Available measures", ", ".join(report["measures"]), "· try --measure NAME")
    if "saved" in report:
        print("Saved", report["saved"]["name"], "· keep this pin separately", report["saved"]["sha256"])


def parser():
    cli = argparse.ArgumentParser(prog="itl", allow_abbrev=False)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("init", help="create only the guide and manifest")
    catalog = commands.add_parser("questions", help="discover and customize project questions")
    actions = catalog.add_subparsers(dest="command", required=True)
    for key, help_text in (("list", "list inert declarations"), ("inspect", "show private locations and loaded modules")):
        action = actions.add_parser(key, help=help_text, allow_abbrev=False)
        action.add_argument("--project")
        action.add_argument("--json", action="store_true")
    bind = actions.add_parser("bind", help="bind a checked private inventory", allow_abbrev=False)
    bind.add_argument("project")
    bind.add_argument("file", type=Path)
    bind.add_argument("--replace", action="store_true", help="switch an existing binding after verification")
    for key, help_text in (("copy", "copy a question privately"), ("diff", "show a proposed change without writing")):
        action = actions.add_parser(key, help=help_text, allow_abbrev=False)
        action.add_argument("name", metavar="SCOPE/NAME")
        action.add_argument("experiment")
        if key == "diff":
            action.add_argument("--as", dest="new_name", help="propose a new name in this scope")
    replay = actions.add_parser("verify", help="recompute a saved answer", allow_abbrev=False)
    replay.add_argument("name", nargs="?")
    replay.add_argument("--file", type=Path, help="received answer, requires --pin and --inventory")
    replay.add_argument("--inventory", type=Path)
    replay.add_argument("--pin")
    replay.add_argument("--json", action="store_true")
    query = commands.add_parser("ask", help="answer a qualified question", allow_abbrev=False)
    query.add_argument("name", metavar="SCOPE/NAME")
    targets = query.add_mutually_exclusive_group()
    targets.add_argument("--project")
    targets.add_argument("--all", action="store_true", help="shared overview, separately per project")
    query.add_argument("--id", help="observation to trace")
    query.add_argument("--against", help="compare direct links with this observation")
    query.add_argument("--measure", help="override the comparison measure once")
    query.add_argument("--draft", help="load an explicitly named private copy")
    query.add_argument("--save", help="save a new private answer by name")
    query.add_argument("--json", action="store_true")
    return cli


def run(ws, args, modules):
    if args.action == "init":
        return initialize(ws)
    if args.action == "questions" and args.command == "verify":
        return verify(ws, args, modules)
    projects, defaults = settings(ws)
    project = getattr(args, "project", None)
    if project is not None:
        require(project in projects, "unknown project · choose " + ", ".join(projects))
    if args.action == "questions" and args.command == "bind":
        config = projects[project]
        check_source(config)
        ws.bind(project, config, args.file, replace=args.replace)
        print("Bound", project, config["sha256"])
        return
    selected = project if args.action == "questions" else None
    entries, errors = discover(ws, projects, selected)
    if args.action == "ask":
        return ask(ws, entries, errors, projects, defaults, args, modules)
    if args.command in ("list", "inspect"):
        return listing(ws, projects, entries, errors, args, modules)
    return edit(ws, entries, errors, args)


def main(root, journal, modules, argv):
    args = parser().parse_args(argv)
    try:
        report = run(Workspace(root, journal), args, modules)
        if report is None:
            return 0
        if args.json:
            print(json.dumps(report, indent=2, allow_nan=False))
        else:
            show(report)
        return int(bool(report.get("errors")) or any(r["status"] != "ok" for r in report.get("results", [])))
    except ERRORS as exc:
        print("itl:", diagnostic(exc), file=sys.stderr)
        return 2
