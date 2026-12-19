"""One catalog per Git worktree. Project files are declarations, never imports."""
import argparse
from contextlib import redirect_stdout
import difflib
from itertools import islice
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tomllib

from itl_inference import Ledger, decode, encode, pin, require, upstream_path
from itl_questions import (QuestionIndex, _add_sources, _case_readings, _case_settings, _challenge, _compare, _crossed,
                           _evaluate, case_examples, case_groups, case_records, check_examples, compare_inputs,
                           field_values, fields, preview_pair, record_fields, route_detail, setting_changes, template,
                           validate)
from itl_support import Study, agreement_evidence, impact_breakdown, impact_summary, profile, threshold_bounds
from itl_workspace import LIMIT, Workspace, digest, directory, inventory, opened, read, slug, write

GUIDE = b"""# Questions for this checkout

Run `itl questions list` from anywhere in this Git worktree.
`itl questions inspect` shows the active definitions, bindings and private paths.

Use `itl questions private` to find this worktree's drafts and saved answers.
Use `itl questions fields --answer NAME` to explore the original evidence.
Run another question on that input with `itl ask SCOPE/NAME --answer NAME`.
For a private draft add `--draft TRIAL`. Use `--save NEW` for a separate answer.
To prepare a copy for review, run `itl questions verify NAME --export FILE`
with a new path outside the worktree. Check the full answer for private data.
Replay also requires separate access to the intact inventory, even for a withdrawal.
For a received answer replace --answer NAME with --file ANSWER --pin SHA256 --inventory FILE.
Use `itl questions verify NAME --case ID` for one case and its sources. A received
answer uses the same three options in place of NAME.
Use `--roster` on verify, compare or challenge to find cases by result or reason.
Replace it with `--members N` to list all IDs in a numbered group.
Use `itl questions resume NAME --draft TRIAL` to replay a saved study and
edit its question again. Review the suggested command before asking on new data.

## Ask about your own runs

Run `itl init --history` once to add shared declarations. Review them under questions/.
After recording commands with `itl run -- PROGRAM [ARGS...]`, try these from any subdirectory.

    itl ask global/outcomes --local --save before
    itl questions where ID --local
    itl ask global/trace --local --id ID
    itl ask global/references --local --id ID
    itl ask global/outcomes --local --source ID

Use an invocation ID from the first answer. The lookup shows which decisions
listed it and which outcomes have a recorded dependency path from it.
To inspect just the saved study at its original head, use
`itl questions where ID --answer before`.
For a project inventory try `itl questions where ID --project NAME --input default`.
Exit zero is the starting expectation.
An unfinished invocation is unresolved. No command arguments or model requests are captured.
To accept exit 1 too, run `itl questions copy global/outcomes trial` and edit the
printed private file. Set "expected" to [{"Exit": 0}, {"Exit": 1}] and revise assumptions.
Use the saved reading to hold the journal head fixed.

    itl questions challenge before --draft global/outcomes trial --save alternative
    itl questions compare before alternative
    itl questions diff global/outcomes trial --as accepted

After another run, save a fresh answer with --save later and compare before later.
Add --upstream to find cases with changed inputs. Add --case ID too for the paths and sources.
If the rule changed too, use `itl questions compare before later --cross` to
check each rule on both histories. Add --case ID to see all four readings.
Use `itl questions verify before --show` to reopen the original. Each saved answer
retains a private inventory outside Git. Keep the answer pin independently.
Use `itl questions challenge before --template` for an editable question and
`itl questions challenge before --with QUESTION.json` to try it on that same evidence.
Use `itl questions verify before --local --pin SHA256` to check against the journal too.
If you recorded selections with itl pick, try `itl ask global/picks --local`.
It switches between the earliest success and list priority on the original candidates.

## Use another inventory

Name projects in project.toml. For a first portable input add a [projects.demo]
table with title, fixture = "sample.jsonl" and sha256 set to its expected digest.
Place that approved inference inventory under projects/demo/fixtures/.
Keep private sources outside Git. Omit fixture and use `itl questions bind demo FILE`.

With a checked input, try `itl questions fields --project demo`. This lists names
and direct links. To print a first editable question for an expected exit of zero,
add `--template command exit --expect 0`. Substitute your own kind, field and JSON
expectation. Use `--same-as FIELD` to compare two fields on one observation
or `--matches RELATION LABEL FIELD` for one linked field. Set question.where to
filter cases and context and group_by to break counts down by other fields.
To create a private draft before any
question is in Git, use the following with your own field names.

    itl questions fields --project demo --template command exit --expect 0 --draft results trial
    itl ask demo/results --draft trial --save first
    itl questions diff demo/results trial

Review the proposed patch before adding a question to Git. For an approved
fixture, add --check CASE for each example you want a fresh checkout to test.
Include an example where the question should abstain. Review the proposed
values and IDs against the source. After adoption run itl questions check demo/results.

To see the values of one field, add --values KIND FIELD to questions fields.
This can print private data. To compare two trials on the same tasks, try

    itl questions fields --project demo --template check passed --by task --pair trial before after --draft change trial

Repeat --by for a combination such as task and reader. Filter both trials
with --where FIELD JSON. To keep both readings when the earlier trial
used a cache, add --when before cached true. Add --also FIELD for a second measure.

To count cases across inputs, use the same --by fields with --expect or --matches.
For any number of runs per task, try --template job passed --by task --repeats.
One disagreement settles a case. Agreement needs two or more records and no gaps.
Save one answer per input with --input NAME --save LABEL. Run
`itl questions compare LEFT RIGHT --cross` to see which expectations hold on both.

To count observations, save this as questions/overview.json and run
`itl ask global/overview --project demo`. Use --json for the checked result.

    {"schema":"itl-question/v1","title":"What was recorded?","operation":"overview"}

Project questions live in projects/<id>/questions/.
To count outcomes against a plan, use an itl-frequency/v1 question like this.

    {"schema":"itl-frequency/v1","operation":"frequency","title":"Did the checks pass?",
     "input":"default","question":{"kind":"check","by":["task"],"where":{},"measure":"status"},
     "expected":["passed"],"roster":["build","test"],"examples":["test"],
     "assumptions":"Expect one recorded pass per scheduled task."}

For evidence requirements, export the Python kit with `itl python --inference DIR`
and `itl python --support DIR`. Use Projection to record evidence and cases.
To inspect an existing plan, use `itl questions fields --project demo`
and add --support GROUP for its values and gaps. Add --complete to
require every value, --agreement N to require N named origins with no
conflict or --threshold N YES NO to test for at least N YES votes.
Use --draft NAME TRIAL to start privately, ask each with --save and
compare the saved readings with `itl questions compare BEFORE AFTER`.
After saving a hypothetical withdrawal, use `itl questions recovery NAME`
to see which original records would restore each intact conclusion.
Add --restore-each to see which single record would restore the most.
Use `itl questions impact NAME` to test further losses one at a time.
Add `--by-origin` to test losing a whole source, or `--case ID` to inspect one case.
Add --id ID for one record and the cases that need it.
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
        require(isinstance(config, dict) and set(config) <= {
                "title", "fixture", "sha256", "source", "defaults", "inputs", "field_notes", "group_notes"},
                f"unexpected project settings for {name}")
        inputs = config.get("inputs", {})
        require(isinstance(inputs, dict), "expected a table of inputs")
        for slot in inputs:
            require(slug(slot) != "default", "default is reserved for the original project input")
        for key in ("title", "source"):
            if key in config:
                require(isinstance(config[key], str) and config[key].strip(), f"invalid {key} for {name}")
    for item in (data, *projects.values()):
        defaults = item.get("defaults", {})
        require(isinstance(defaults, dict) and set(defaults) <= {"measure"}
                and isinstance(defaults.get("measure", "-"), str) and defaults.get("measure", "-").strip(),
                "only a named measure is supported in defaults")
    return dict(sorted(projects.items())), data.get("defaults", {})


def source_settings(project, config, slot):
    if slot == "default":
        return config
    inputs = config.get("inputs", {})
    if slug(slot) not in inputs:
        names = ", ".join(["default", *sorted(inputs)])
        raise ValueError(f"no input {slot} for {project} · --input names · {names} · "
                         f"to inspect the default use itl questions fields --project {project}")
    item = inputs[slot]
    require(isinstance(item, dict) and set(item) <= {"source", "fixture", "sha256", "field_notes", "group_notes"}
            and isinstance(item.get("source", slot), str) and item.get("source", slot).strip(),
            f"invalid settings for {project}/{slot}")
    return item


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


HISTORY_QUESTIONS = {
    "outcomes": dict(schema="itl-frequency/v1", operation="frequency", input="default",
                     title="Which invocations ended outside the expected process outcomes?",
                     question=dict(kind="attempt", by=["record"], where={}, measure="outcome"),
                     expected=[{"Exit": 0}], examples=[], context=["session", "context", "files", "gap"],
                     assumptions="Count one outcome per recorded start. A missing completion stays unresolved. "
                                 "A process exit alone cannot establish task success."),
    "picks": dict(schema="itl-frequency/v1", operation="frequency", input="default",
                  title="Would a different order have changed which candidate won?",
                  question=dict(kind="choice", by=["record"], where={}, measure="winner_changed"),
                  expected=[False], examples=[], context=["pick", "alternative"],
                  assumptions="Compare earliest committed success with first listed success at each original pick. "
                              "Flag different winners. Require a unique winner under each rule."),
    "trace": dict(schema="itl-question/v1", operation="trace", title="Which inputs were recorded for this step?"),
    "references": dict(schema="itl-question/v1", operation="references", title="Where was this step referenced?"),
}


def initialize(ws, history=False):
    # Check all destinations before filling in a missing file.
    missing = {}
    files = {"project.toml": MANIFEST, "README.md": GUIDE}
    if history:
        for key, spec in HISTORY_QUESTIONS.items():
            files[f"questions/{key}.json"] = (json.dumps(spec, indent=2) + "\n").encode()
    for name, data in files.items():
        path = ws.itl / name
        try:
            raw = read(path)
            if name == "project.toml":
                projects, _ = manifest(raw)
                for name, config in projects.items():
                    check_source(config)
                    for slot in config.get("inputs", {}):
                        check_source(source_settings(name, config, slot))
            elif name == "README.md":
                raw.decode("utf-8")
            else:
                require(declaration(raw)["operation"] == HISTORY_QUESTIONS[path.stem]["operation"],
                        "another operation already uses this question name")
        except FileNotFoundError:
            missing[path] = data
        except ERRORS as exc:
            raise ValueError(f"conflict at .itl/{name} · {diagnostic(exc)}") from None
    for path, data in missing.items():
        write(path, data)
    if history:
        for name in files:
            print("Added" if ws.itl / name in missing else "Kept", ".itl/" + name)
        print("Review the shared questions, then try itl ask global/outcomes --local")
    else:
        print("Created" if missing else "Kept", ".itl/README.md and .itl/project.toml")
        print("Start with itl questions list or add questions about your runs with itl init --history")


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
                                     operation=spec["operation"], input=spec.get("input", "default"),
                                     definition_sha256=pin(raw)), raw)
            except ERRORS as exc:
                errors.append(f"{file} · {diagnostic(exc)}")
    return entries, errors


def select(entries, errors, name):
    if name not in entries:
        choices = [k for k in entries if k.endswith("/" + name)]
        raise ValueError("use a qualified question ID · choose " + ", ".join(choices or entries)
                         + "".join("\n" + line for line in errors))
    return entries[name]


def pattern_default(spec, defaults, config, origin):
    measure, source = spec["measures"][0], "first declared measure"
    for settings, where in ((defaults, "repository"), (config.get("defaults", {}), "project"),
                            (spec["question"], origin)):
        if "measure" in settings:
            measure, source = settings["measure"], where
    spec = dict(spec, question=dict(spec["question"], measure=measure))
    validate(spec)
    return spec, source


def resolve(spec, args, defaults, config, origin):
    op = spec["operation"]
    values = {k: v for k, v in vars(args).items() if k in ("id", "against", "measure") and v is not None}
    if args.group_by:
        require(op == "frequency", "only frequency accepts --group-by")
        validate(dict(spec, group_by=args.group_by))
        values["group_by"] = args.group_by
    if args.source is not None or args.via is not None:
        require(op in ("frequency", "patterns"), "only frequency and patterns accept --source and --via")
        require(args.source is not None or "routes" in spec, "--via requires --source or a declared route source")
        if args.source is not None:
            values["source"] = args.source
        if args.via is not None:
            values["via"] = args.via
    require(op == "trace" or "against" not in values, "only trace accepts --against")
    if op in ("trace", "references"):
        require("id" in values, f"{op} requires --id")
    else:
        require("id" not in values, "only trace and references accept --id")
    require(op == "patterns" or "measure" not in values, "only patterns accepts --measure")
    if args.without:
        require(op == "support", "only support questions accept --without")
        values["without"] = args.without
    if args.without_origin:
        require(op == "support", "only support questions accept --without-origin")
        values["without_origin"] = args.without_origin
    if args.withdraw_each:
        require(op == "support", "only support questions accept --withdraw-each")
        values["withdraw_each"] = True
    origins = {key: "invocation" for key in values}
    if "group_by" in spec:
        origins.setdefault("group_by", origin)
    for key in spec.get("routes", {}):
        origins.setdefault(key, origin)
    if op in ("support", "frequency") or (op == "patterns" and ("input" in spec or args.input is not None)):
        origins["input"] = "invocation" if args.input is not None else origin
    if op == "patterns":
        spec, source = pattern_default(spec, defaults, config, origin)
        values.setdefault("measure", spec["question"]["measure"])
        origins.setdefault("measure", source)
        if values["measure"] not in spec["measures"]:
            proposed = json.dumps([*spec["measures"], values["measure"]])
            raise ValueError("choose a measure from " + ", ".join(spec["measures"]) +
                             f' · to try another field, check its name and edit the private draft to use "measures": {proposed}'
                             " or add --also FIELD when creating a pair")
    return spec, values, origins


def calculate(history, spec, arguments, *, legacy_support=False, observations=None):
    """Keep result equality independent of interpreter, paths and invocation syntax."""
    if legacy_support:
        # Original packets discarded legible but unattributed observations.
        require(isinstance(arguments, dict) and set(arguments) <= {"without"}, "invalid legacy arguments")
        result = Study(history, spec, _legacy=True, _observations=observations).answer(**arguments)
    else:
        result = _evaluate(history, spec, arguments, observations=observations)
    return with_pins(history, spec, arguments, result)


def with_pins(history, spec, arguments, result):
    return dict(revision=history.revision, through=len(history),
                question_sha256=pin(encode([spec, arguments])), result_sha256=pin(encode(result)), **result)


def checks(*, projected=False):
    return dict(inventory="pin computed" if projected else "pin matched", calculation="computed", original_source="unchecked",
                interpretation="unassessed")


ANSWER_LIMIT = 32 << 20


def journal_source(history):
    scope = history["journal"]
    require(scope["kind"] == "scope" and scope["source"].startswith("itl/"), "expected a journal projection")
    return dict(binding="journal", expected=history.revision, source_id=digest(scope["source"][4:]),
                journal_first=digest(scope["facts"]["first"]))


def local_inventory(ws, at):
    require(ws.binary and os.path.isabs(ws.binary), "use the installed itl to read the local journal")
    if at is not None:
        digest(at)
    try:
        return Ledger.local(binary=ws.binary, cwd=ws.root, at=at, for_questions=True)
    except subprocess.CalledProcessError:
        raise ValueError("could not read that journal head · check itl inference in this worktree. "
                         "To record a first command use itl run -- PROGRAM [ARGS...]") from None


def project_inventory(ws, project, config, slot, row):
    selected = source_settings(project, config, slot)
    row.update(input_summary(project, selected))
    check_source(selected)
    return inventory(ws.source(project, selected, slot), row["expected"])


def new_target(ws, projects, name):
    """A new draft can propose a path. It cannot shadow a broken declaration."""
    require(name.count("/") == 1, "use a qualified question ID · SCOPE/NAME")
    scope, key = name.split("/")
    require(scope == "global" or scope in projects, "choose a registered project or global")
    folder = ws.itl if scope == "global" else ws.itl / "projects" / scope
    path = folder / "questions" / (slug(key) + ".json")
    try:
        read(path)
    except FileNotFoundError:
        return str(path.relative_to(ws.root))
    raise ValueError(f"{name} already exists · choose a new question name for a template "
                     f"or edit this one with itl questions copy {name} TRIAL")


def add_filter(filters, field, raw, option):
    require(field not in filters, f"{option} repeated filter field {field}")
    try:
        filters[field] = decode(raw)
    except ValueError as exc:
        sample = "ARM FIELD" if option == "--when" else "FIELD"
        raise ValueError(f"""{option} needs a JSON value · for a string try {option} {sample} '"name"'""") from exc


def pair_template(args, slot, q):
    arm, left, right = args.pair
    require(args.by, "use --by FIELD for the case key shared by the two arms")
    require(not (args.matches or args.expect or args.group_by),
            "--pair compares two readings directly · omit --matches, --expect and --group-by")
    measures = [q["measure"], *(args.also or ())]
    q.update(arm=arm, arms=[left, right])
    spec = dict(schema="itl-inference-study/v2", operation="patterns", input=slot,
                title=f"Did {q['measure']} differ between {left} and {right}?",
                assumptions="Require one reading on each side per observed case. Missing or duplicate readings stay unresolved.",
                question=q, measures=measures, compare=[[left, right]], examples=[])
    if args.when:
        spec["when"] = {}
        for side, field, raw in args.when:
            add_filter(spec["when"].setdefault(side, {}), field, raw, "--when")
        spec["assumptions"] = ("Require every case condition on a unique reading of its named arm. "
                               "Count only eligible cases. Missing or duplicate partners stay unresolved.")
        if not spec["when"].get(left, {}).keys().isdisjoint(measures):
            spec["assumptions"] += " Select by the first arm's outcome. This comparison describes that subset only."
    return spec


def frequency_template(args, slot, q, data):
    kind, measure = args.template
    require(data and measure in data["fields"], "unknown kind or field · check questions fields")
    require(q["where"].keys() <= data["fields"].keys(), "unknown filter field")
    require(set(args.by or ()) <= data["fields"].keys(), "unknown case field")
    require(not args.also, "use --also FIELD with --pair")
    require(args.matches or args.expect or args.repeats or args.same_as,
            "choose --expect JSON, --same-as FIELD, --matches RELATION LABEL FIELD or --repeats")
    expected = [decode(v) for v in args.expect] if args.expect else [True]
    assumptions = "Review the expected outcomes and any filters."
    title = f"Which {kind} observations have unexpected {measure} values?"
    if args.same_as:
        require(args.same_as in data["fields"], "unknown --same-as field · check questions fields")
        q["same_as"] = args.same_as
        title = f"Do {measure} and {args.same_as} agree on each selected {kind}?"
        assumptions = "Compare exact values on the same observation. Both must be available."
    elif args.matches:
        relation, label, field = args.matches
        relations = [r["relation"] for r in data["links"] if r["label"] == label]
        if relation not in relations:
            hint = "check the exact link label under this kind in questions fields"
            if relations:
                hint = ("for this label use relation " + " or ".join(relations)
                        + " · use the field on the earlier record as the last argument")
            else:
                options = [shlex.join(["--matches", r["relation"], r["label"], field]) for r in data["links"]
                           if r["label"] == relation and relation.isprintable() and field.isprintable()]
                if options:
                    hint = "put the relation before the label · try " + " or ".join(options[:3])
            raise ValueError("no such relation and label for this kind · " + hint)
        q["matches"] = dict(relation=relation, label=label, field=field)
        title = f"Does {measure} on each selected {kind} match {field} on the linked record?"
        assumptions = "Require one matching link per selected observation. Keep missing values unresolved."
    if args.repeats:
        q["repeats"] = "all"
        title = f"Do repeated {kind} records agree on {measure}?"
        assumptions = ("Compare all matching observations per case. One disagreeing pair suffices for false. "
                       "True needs at least two observations and no missing values. Count each record once.")
    elif args.by:
        assumptions = "Require one matching observation per case. " + assumptions
    elif not args.matches:
        assumptions = "Count each recorded observation once. " + assumptions
    schema = "itl-frequency/v2" if args.same_as or args.repeats or len(args.by or ()) > 1 else "itl-frequency/v1"
    spec = dict(schema=schema, title=title, operation="frequency", input=slot, question=q,
                expected=expected, assumptions=assumptions, examples=[])
    if args.group_by:
        require(set(args.group_by) <= data["fields"].keys(), "unknown grouping field")
        spec.update(context=args.group_by, group_by=args.group_by)
    return spec


def support_template(args, slot, plan):
    group = plan["group"]
    if args.complete:
        rule = dict(type="all")
        title = f"Does every required {group} record have a value?"
        assumptions = "Require a value for every planned ID. An empty plan cannot establish coverage."
    elif args.agreement is not None:
        rule = dict(type="agreement", minimum=args.agreement)
        title = f"Which values in {group} have uncontested support?"
        sources = "one named origin" if args.agreement == 1 else f"{args.agreement} distinct named origins"
        assumptions = (f"Require at least {sources} per case. "
                       "Any conflicting value prevents agreement, including an unattributed one.")
    else:
        raw, first, other = args.threshold
        require(raw.isascii() and raw.isdecimal(), "--threshold needs a positive integer then two choice labels")
        n = int(raw)
        # Keep outcome identities stable when a reviewer varies the minimum.
        rule = dict(type="threshold", minimum=n, choices=[first, other], outcomes=args.outcomes or ["met", "below"])
        title = f"Is the count of {first} in {group} at least {n}?"
        assumptions = (f"Count each planned ID once toward a minimum of {n} for {first}. "
                       f"A missing or unrecognized value could be {first} or {other}. "
                       "Require the same outcome under every completion.")
    spec = dict(schema="itl-support/v1", operation="support", input=slot, group=group, rule=rule,
                title=title, assumptions=assumptions, examples=[])
    validate(spec)
    review = dict(group=group, rule=rule, maximum=plan["widths"][-1]["inputs"] if plan["widths"] else 0,
                  origins=plan["origins"])
    if "project_note" in plan:
        review["project_note"] = plan["project_note"]
    if args.threshold:
        unknown = [v for v in plan["values"] if v["value"] not in rule["choices"]]
        review["unrecognized"] = sum(v["count"] for v in unknown)
        review["examples"] = [v["value"] for v in unknown[:3]]
        review["unseen"] = [c for c in rule["choices"] if not any(v["value"] == c for v in plan["values"])]
    return spec, review


def group_notes(projects, scope):
    project, slot = scope["project"], scope["input"]
    notes = source_settings(project, projects[project], slot).get("group_notes", {})
    require(isinstance(notes, dict) and all(
        key.strip() and isinstance(note, str) and note.strip() and note.isprintable()
        for key, note in notes.items()), f"expected group_notes.GROUP with single-line text for {project}/{slot}")
    return notes


def field_notes(projects, scope):
    """Project vocabulary for exploration only. Keep it out of questions and replay."""
    project, slot = scope["project"], scope["input"]
    notes = source_settings(project, projects[project], slot).get("field_notes", {})
    require(isinstance(notes, dict) and all(
        kind.strip() and isinstance(fields, dict) and all(
            key.strip() and isinstance(note, str) and note.strip() and note.isprintable()
            for key, note in fields.items()) for kind, fields in notes.items()),
        f"expected field_notes.KIND.FIELD with single-line text for {project}/{slot}")
    return notes


def saved_inventory(ws, args, modules, observations):
    require(args.input is None and args.at is None, "the saved answer fixes the input and cutoff · omit --input and --at")
    packet, verified, history = replay(ws, args, modules, observations=observations)
    row, = packet["report"]["results"]
    spec = packet["resolved"]
    answer = dict(verified=verified, operation=spec["operation"], received=bool(args.file),
                  name=args.name, supplied_inventory=args.inventory is not None)
    if "question" in spec:
        answer["key"] = case_key(spec)
    scope = dict(project=row["project"], input=row.get("input", "default"), **evidence_source(row),
                 expected=history.revision, answer=answer)
    if "view" in row:
        scope.update(view_sha256=row["view_sha256"], withheld=len(row["view"]["without"]))
        if row["arguments"].get("withdraw_each"):
            scope["sweep"] = True
    return history, scope, row.get("view", {})


def case_key(spec):
    return {k: spec["question"][k] for k in ("kind", "by", "arm") if k in spec["question"]}


def explore(ws, projects, args, modules):
    require(args.support is None or not args.local, "a support study needs a project inventory with a case roster")
    require(not args.outcomes or args.threshold, "use --outcomes MET BELOW with --threshold N YES NO")
    support_rule = args.complete or args.agreement is not None or args.threshold
    require(args.support is not None or not support_rule, "use --support GROUP with a support rule")
    require(not args.when or args.pair, "use --when ARM FIELD JSON with --pair")
    if args.same_as is not None:
        require(args.same_as and args.template and not (args.matches or args.pair or args.repeats),
                "use --same-as FIELD with --template KIND FIELD and without --matches, --pair or --repeats")
    require(not args.repeats or (args.by and not args.pair and not args.matches),
            "use --repeats with --by KEY and without --pair or --matches")
    require(args.template or not any((args.matches, args.expect, args.group_by, args.by, args.pair, args.also)),
            "use --template KIND FIELD to start a frequency or paired question")
    require(not args.where or args.template or args.values, "use --where with --values or --template")
    require(not args.draft or args.template or support_rule,
            "use --template KIND FIELD or --support GROUP with --complete, --agreement N or --threshold N YES NO")
    where = {}
    for field, raw in args.where or ():
        add_filter(where, field, raw, "--where")
    observations = {} if args.support is not None else None
    if projects is None:
        h, scope, view = saved_inventory(ws, args, modules, observations)
        hidden = view.get("without", [])
    else:
        h, scope = selected_inventory(ws, projects, args)
        hidden = []
    if hidden:
        # Withdrawals apply only to evidence used by support rules. Other
        # record types may carry derived answers. Do not expose them here.
        require(not (args.values or args.template or args.id is not None),
                "this view withholds evidence · inspect the visible plan with --support GROUP")
        if args.support is None:
            cases = fields(h, kind="case")["case"]
            return dict(fields={"case": {k: cases[k] for k in ("records", "support_groups")}}, scope=scope)
    if args.id is not None:
        return dict(detail=record_fields(h, args.id), scope=scope)
    if args.support is not None:
        require(scope["binding"] != "journal", "a support study needs a project inventory with a case roster")
        try:
            plan = profile(h, args.support, without=hidden, _observations=observations)
        except ValueError as exc:
            raise ValueError(f"{exc} · inspect groups with itl questions fields {fields_target(scope)}") from None
        notes = group_notes(projects, scope) if args.project else {}
        if args.support in notes:
            plan["project_note"] = notes[args.support]
        if not support_rule:
            return dict(support=plan, scope=scope)
        spec, review = support_template(args, scope["input"], plan)
        return write_template(ws, projects, args, scope, spec, support=review)

    notes = field_notes(projects, scope) if args.project else {}
    if args.project and projects[args.project].get("inputs"):
        scope["other_inputs"] = [k for k in ["default", *sorted(projects[args.project]["inputs"])]
                                 if k != scope["input"]]
    if args.values:
        result = field_values(h, *args.values, where=where)
        kind, field = args.values
        if field in notes.get(kind, {}):
            result["project_note"] = notes[kind][field]
        return dict(discovery=result, scope=scope)
    if not args.template:
        vocabulary = fields(h)
        for kind, data in vocabulary.items():
            for key, stats in data["fields"].items():
                if key in notes.get(kind, {}):
                    stats["project_note"] = notes[kind][key]
        groups = vocabulary.get("case", {}).get("support_groups", {})
        if groups and args.project:
            hints = group_notes(projects, scope)
            for key, stats in groups.items():
                if key in hints:
                    stats["project_note"] = hints[key]
        return dict(fields=vocabulary, scope=scope)

    kind, measure = args.template
    q = dict(kind=kind, by=args.by or "observation", where=where, measure=measure)
    preview = None
    if args.pair:
        spec = pair_template(args, scope["input"], q)
        preview = preview_pair(h, spec)
        if args.when:
            selected = {key: notes[kind][key] for _, key, _ in args.when if key in notes.get(kind, {})}
            if selected:
                preview["project_notes"] = selected
    else:
        spec = frequency_template(args, scope["input"], q, fields(h, kind=kind).get(kind))
        validate(spec)
    return write_template(ws, projects, args, scope, spec, preview=preview)


def write_template(ws, projects, args, scope, spec, *, preview=None, support=None):
    data = json.dumps(spec, indent=2, allow_nan=False) + "\n"
    require(len(data) <= LIMIT, "template too large")
    if "answer" in scope:
        answer = scope["answer"]
        answer["comparable"] = ("legacy" not in answer["verified"] and answer["operation"] == spec["operation"]
                                and ("key" not in answer or answer["key"] == case_key(spec)))
    if args.draft:
        key, trial = args.draft
        if "answer" in scope:
            require("/" in key, "choose --draft SCOPE/NAME TRIAL for an earlier answer, e.g. --draft global/review trial")
            question_path(key, scope["project"])
            require(scope["binding"] != "journal" or key.startswith("global/"), "use --draft global/NAME TRIAL for a journal")
            name = key
            projects, _ = settings(ws)
        else:
            require("/" not in key, "use --draft NAME TRIAL with a new question name without the project prefix "
                    "· for example --draft alternative trial · use questions copy to edit an existing question")
            name = ("global" if args.local else args.project) + "/" + slug(key)
        target = new_target(ws, projects, name)
        path = ws.draft(name, trial)
        write(path, data.encode(), ws.private("work").parents[1])
        report = dict(created=str(path), question=name, trial=trial, target=target, scope=scope)
        if preview is not None:
            report["preview"] = preview
        if support is not None:
            report["support"] = support
        return report
    print(data, end="")
    with redirect_stdout(sys.stderr):
        show_exploration(scope)
        if support is not None:
            show_support_rule(support)
        elif preview is not None:
            show_preview(preview)
            print("Review the case key, ordered arms and assumptions.")
        else:
            print("Edit question.where to filter records. Set context and group_by to lists of fields for a breakdown.")
        if "answer" in scope and scope["answer"]["comparable"]:
            print("Try this declaration with itl questions challenge", saved_target(scope["answer"]), "--with QUESTION.json")
        print("To try this privately in a worktree, repeat with", draft_flag(scope))


def selected_inventory(ws, projects, args):
    require(args.local or args.at is None, "--at requires --local")
    require(not args.local or args.input is None, "--local cannot select a project input")
    slot = slug(args.input if args.input is not None else "default")
    project = args.project or "local"
    config = {} if args.local else projects[project]
    scope = dict(project=project, input=slot)
    if args.local:
        h = local_inventory(ws, args.at)
        scope.update(journal_source(h))
    else:
        h = project_inventory(ws, project, config, slot, scope)
    return h, scope


def where(ws, entries, errors, projects, defaults, args, modules):
    h, scope = selected_inventory(ws, projects, args)
    slot = scope["input"]
    config = {} if args.local else projects[args.project]

    index = QuestionIndex(h)
    skipped = {}
    for name in args.question or entries:
        entry, raw = select(entries, errors, name)
        if entry["operation"] not in ("patterns", "frequency", "support"):
            require(not args.question, f"{name} has no cases")
            continue
        if slot != entry["input"] and not args.question:
            skipped[name] = "input " + entry["input"]
            continue
        try:
            require(not args.local or entry["input"] == "default", "--local requires the default input")
            spec = declaration(raw)
            if spec["operation"] == "patterns":
                spec, _ = pattern_default(spec, defaults, config, "definition")
            if args.local and spec["operation"] == "frequency" and "roster" not in spec:
                kind = spec["question"]["kind"]
                if next(h.ids(kind), None) is None:
                    skipped[name] = f"no {kind} records at this head"
                    continue
            index.add(name, spec)
        except ERRORS as exc:
            errors.append(f"{name} · {diagnostic(exc)}")
    try:
        report = index.lookup(args.id)
    except ValueError as exc:
        if args.local:
            hint = "check the ID and --at with itl ask global/outcomes --local"
            if len(args.id) >= 8:
                candidates = (key for kind in ("attempt", "choice") for key in h.ids(kind)
                              if key.startswith(args.id[:8]))
                similar = list(islice(candidates, 4))
                if similar:
                    hint += " · check full IDs starting the same way · " + ", ".join(similar)
        else:
            inputs = ["default", *sorted(config.get("inputs", {}))]
            hint = f"check the ID on input {slot} · available --input names · " + ", ".join(inputs)
        raise ValueError(" · ".join([str(exc), hint, *errors])) from None
    for name, study in report["studies"].items():
        entry = entries[name][0]
        study.update(file=entry["file"], definition_sha256=entry["definition_sha256"], input=entry["input"])
    return dict(lookup=report, scope=scope, skipped=skipped, errors=errors, implementation=modules)


def save_answer(ws, name, raw, spec, report, *, projection=None):
    """Write one complete calculation before adding any display-only fields."""
    data = encode(dict(schema="itl-question-answer/v1", definition=raw.decode(), resolved=spec,
                       report=report)) + b"\n"
    require(len(data) <= ANSWER_LIMIT, "answer too large to save")
    path = ws.answer(name)
    if projection is not None:
        ws.keep_projection(projection)
    write(path, data, ws.journal.parent)
    return dict(name=name, sha256=pin(data))


def ask_targets(projects, scope, definition, args):
    require(args.pin is None and args.inventory is None, "use --pin or --inventory with --answer or --file")
    require(args.local or args.at is None, "--at requires --local")
    if args.local:
        require(scope == "global" and args.input is None and definition.get("input", "default") == "default",
                "--local requires a shared question on the default input, without --input")
        targets = ["local"]
    elif scope == "global":
        require(args.project or args.all, "choose --project, --all or --local for a shared question, or reuse --answer or --file")
        require(not args.all or definition["operation"] in ("overview", "support", "frequency"),
                "only shared overview, frequency and support accept --all")
        targets = list(projects) if args.all else [args.project]
    else:
        require(not args.all and args.project in (None, scope), "target conflicts with project question")
        targets = [scope]
    require(targets, "no projects configured")
    return targets


def ask(ws, entries, errors, projects, defaults, args, modules):
    if args.draft is not None and args.question not in entries:
        target = new_target(ws, projects, args.question)
        entry = dict(file=target, scope=args.question.split("/")[0])
    else:
        entry, raw = select(entries, errors, args.question)
    scope = entry["scope"]
    if args.draft is not None:
        path = ws.draft(args.question, args.draft)
        raw = read(path, ws.private("work").parents[1])
    definition = declaration(raw)
    op = definition["operation"]
    require(op == entry.get("operation", op), "private copy changed operation")
    earlier = args.name is not None or args.file is not None
    observations = {} if earlier else None
    if earlier:
        history, source, view = saved_inventory(ws, args, modules, observations)
        question_path(args.question, source["project"])
        targets = [source["project"]]
        if source["binding"] == "journal":
            require(scope == "global" and definition.get("input", "default") == "default",
                    "a journal needs a shared question on the default input")
        if source.get("withheld"):
            require(op == "support", "this view withholds evidence · choose a support question")
            require(not args.without and not args.without_origin,
                    "the saved withdrawal is fixed · use the intact answer to choose another")
    else:
        targets = ask_targets(projects, scope, definition, args)
    if args.save is not None:
        slug(args.save)
        require(not args.all, "save one project's answer at a time")
    require(args.case is None or op in ("patterns", "support", "frequency"),
            "only comparisons, frequency and support accept --case")
    slot = source["input"] if earlier else slug(
        args.input if args.input is not None else definition.get("input", "default"))
    journal = args.local or (earlier and source["binding"] == "journal")
    origin = "draft" if args.draft else "definition"
    report = dict(question=args.question, file=entry["file"], definition_sha256=pin(raw), origin=origin,
                  operation=op, implementation=modules, results=[])
    if args.draft:
        report["draft"] = args.draft
        if "definition_sha256" in entry:
            report["maintained_sha256"] = entry["definition_sha256"]
    if op == "patterns":
        report["measures"] = definition["measures"]
    for project in targets:
        config = {} if journal else projects.get(project, {})
        spec, values, origins = resolve(definition, args, defaults, config, origin)
        row = dict(project=project, question=args.question, arguments=values, origins=origins,
                   input=slot, expected=None)
        try:
            if earlier:
                row.update(evidence_source(source), expected=history.revision)
                origins.update(input="invocation", inventory_answer_sha256=source["answer"]["verified"]["sha256"])
                if source.get("withheld"):
                    # Keep the starting withdrawal, never a sweep, filter or
                    # measure from the prior calculation.
                    option = "without_origin" if "without_origin" in view else "without"
                    values[option] = view[option]
                    origins[option] = "answer"
            elif args.local:
                history = local_inventory(ws, args.at)
                row.update(journal_source(history))
            else:
                history = project_inventory(ws, project, config, slot, row)
            if journal and op == "frequency" and "roster" not in spec:
                kind = spec["question"]["kind"]
                require(next(history.ids(kind), None) is not None, f"no {kind} records at this journal head")
            calculated = calculate(history, spec, values, observations=observations)
            if args.case is not None:
                check_case_id(args.case, "case outside the roster", calculated)
            row.update(calculated, status="ok", checks=checks(projected=journal))
        except ERRORS as exc:
            row.update(status="error", error=diagnostic(exc))
        report["results"].append(row)
    if args.save and row["status"] == "ok":
        report["saved"] = save_answer(ws, args.save, raw, spec, report, projection=history if args.local else None)
    if earlier:
        report["input_answer"] = source["answer"]  # no private labels in the saved packet
    if args.case:
        report["focus"] = args.case  # presentation only, never truncate a saved answer
    if op == "patterns" and row["status"] == "ok":
        # A pattern study has one target. Read only the displayed case back from
        # the checked ledger. Keep the original v1 answer and digest unchanged.
        first = row["roster"][0]
        if "selection" in row:
            pair = row["pairs"][0]
            first = next(iter(pair["changed_ids"] or pair["unresolved_ids"] or pair["same_ids"]), first)
        key = args.case or next(iter(row["examples"]), first)
        report["citation"] = dict(case=key, sources=slot_sources(history, row["cases"][key]))
    return report


def slot_sources(history, slots):
    return {r["id"]: history[r["id"]]["source"] for records in slots.values() for r in records}


def replay(ws, args, modules, *, observations=None, export=None):
    if export is not None:
        require(args.name and not args.file, "use --export with a private saved answer name only")
        export = export.absolute()
        require(not export.is_relative_to(ws.root), "choose a new private file outside the worktree")
    if args.file:
        require(args.pin and args.inventory and not args.name,
                "use --file ANSWER with --pin SHA256 and --inventory FILE")
        raw = read(args.file.absolute(), limit=ANSWER_LIMIT)
    else:
        require(args.name and "/" not in args.name and "." not in args.name,
                "use a saved name from itl ask SCOPE/NAME --save baseline, then pass baseline here. "
                "Redirected --json output cannot be replayed. For a received answer use --file ANSWER "
                "with --pin SHA256 and --inventory FILE")
        raw = read(ws.answer(args.name), ws.journal.parent, ANSWER_LIMIT)
    if args.pin is not None:
        require(pin(raw) == digest(args.pin), "saved answer pin mismatch")
    packet = decode(raw)
    require(packet["schema"] == "itl-question-answer/v1" and isinstance(packet["definition"], str)
            and set(packet) == {"schema", "definition", "resolved", "report"}
            and encode(packet) + b"\n" == raw, "expected a canonical saved answer")
    report = packet["report"]
    require(set(report) <= {"question", "file", "definition_sha256", "origin", "operation", "implementation",
                            "results", "draft", "maintained_sha256", "measures", "challenge_sha256"}
            and report["origin"] in ("definition", "draft") and isinstance(report["implementation"], dict),
            "invalid answer metadata")
    row, = report["results"]
    require(isinstance(row["origins"], dict), "invalid argument origins")
    project = slug(row["project"])
    require(isinstance(report["question"], str), "missing question ID")
    require(report["file"] == question_path(report["question"], project), "incorrect definition path")
    journal = row["binding"] == "journal"
    require(row["binding"] in ("private", "fixture", "journal") and row["checks"] == checks(projected=journal),
            "unsupported evidence or verification claim")
    require(journal == ("journal_first" in row) and isinstance(row.get("source_id"), str),
            "invalid evidence source")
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
    slot = slug(row.get("input", "default"))  # v1 packets written before named inputs
    explicit = spec["operation"] in ("support", "frequency", "patterns") and row["origins"].get("input") == "invocation"
    if "challenge_sha256" in report:
        # A reference only. Never open another answer or follow it for evidence.
        digest(report["challenge_sha256"])
        slug(report["draft"])
        require(report["origin"] == "draft" and "maintained_sha256" not in report
                and spec["operation"] in ("support", "frequency", "patterns")
                and row["origins"] == challenge_origins(spec, row["arguments"]), "invalid challenge metadata")
        explicit = True
    require(spec["operation"] in ("trace", "overview", "references") or explicit or slot == spec.get("input", "default"),
            "saved input differs from the question")
    if journal:
        require(report["question"].startswith("global/") and project == "local"
                and slot == spec.get("input", "default") == "default",
                "invalid journal target")
    reproject = getattr(args, "local", False)
    if reproject:
        require(journal and args.name and not args.inventory, "use --local with a named local journal answer only")
        history = local_inventory(ws, digest(row["source_id"]))
        require(history.revision == row["expected"], "journal projection pin mismatch")
    elif args.inventory:
        history = inventory(args.inventory.absolute(), row["expected"])
    elif journal:
        history = ws.projected(row["expected"])
    else:
        projects, _ = settings(ws)
        config = source_settings(project, projects[project], slot)
        check_source(config)
        require(config.get("sha256") == row["expected"], "project pin changed · supply --inventory FILE")
        history = inventory(ws.source(project, config, slot), row["expected"])
    if journal:
        require(all(row[k] == value for k, value in journal_source(history).items()), "journal identity differs")
    legacy = spec["operation"] == "support" and "support_version" not in row
    replayed = calculate(history, spec, row["arguments"], legacy_support=legacy, observations=observations)
    metadata = {"input", "project", "question", "arguments", "origins", "expected", "source_id", "file", "binding", "status", "checks"}
    if journal:
        metadata.add("journal_first")
    require(row["status"] == "ok" and row["question"] == report["question"]
            and encode(replayed) == encode({k: v for k, v in row.items() if k not in metadata}),
            "saved answer differs from replay")
    if observations is not None:
        # Retain the freshly checked rows for the next calculation in this
        # command. Only the installed reader's observations enter the cache.
        row.update(replayed)
    verification = dict(question=row["question"], project=project, sha256=pin(raw), pinned=args.pin is not None,
                        revision=history.revision, result_sha256=replayed["result_sha256"],
                        checks=dict(checks(), calculation="replayed"), implementation=modules,
                        same_implementation=modules == report["implementation"])
    if reproject:
        verification["checks"]["original_source"] = "local journal projection matched"
        verification["journal_head"] = row["source_id"]
    if "inventory_answer_sha256" in row["origins"]:
        require(row["origins"].get("input") == "invocation", "invalid inventory origin")
        verification["inventory_answer_sha256"] = digest(row["origins"]["inventory_answer_sha256"])
    if "challenge_sha256" in report:
        verification["challenge_sha256"] = report["challenge_sha256"]
    if legacy:
        verification["legacy"] = "Earlier reader omitted gap sources and ignored unattributed values in agreement."
    if export is not None:
        # Copy the exact bytes we just checked. Never reopen the original by name
        # or substitute the current implementation's metadata for the saved one.
        write(export, raw)
        verification["exported"] = dict(bytes=len(raw), withdrawal=bool(row.get("view", {}).get("without")))
    return packet, verification, history


def saved_study(packet, verification, args):
    name, file = args.name, args.file
    report = packet["report"]
    require(report["operation"] in ("support", "frequency", "patterns"),
            f'choose a support, frequency or patterns answer · {report["operation"]} has no cases'
            f' · draft a new question with itl questions fields {answer_target(args)}')
    row, = report["results"]
    info = dict(name=file.name if file else name, question=row["question"], project=row["project"],
                input=row.get("input", "default"), received=bool(file), definition=packet["resolved"],
                implementation=report["implementation"], verified=verification)
    if "journal_first" in row:
        info["journal_head"] = row["source_id"]
    return row, info


def saved_lookup(ws, args, modules):
    require(args.input is None and args.at is None and args.question is None,
            "a saved answer fixes the input, cutoff and question · omit --input, --at and --question")
    observations = {}
    packet, verification, history = replay(ws, args, modules, observations=observations)
    row, info = saved_study(packet, verification, args)
    name, spec = info["question"], info["definition"]
    scope = dict(project=info["project"], input=info["input"], binding=row["binding"], source_id=row["source_id"])
    if args.id not in history and args.id in row["cases"] and spec["operation"] != "support":
        target = replay_options(args.name, received=args.file, pinned=args.pin, inventory=args.inventory)
        raise ValueError("that is a case ID · use itl questions verify " + target + " --case=" + shlex.quote(args.id))
    index = QuestionIndex(history, _observations=observations)
    index._add(name, spec, row["arguments"], replayed=row, legacy="legacy" in verification)
    report = index.lookup(args.id)
    study = report["studies"][name]
    study.update(definition_sha256=packet["report"]["definition_sha256"],
                 question_sha256=row["question_sha256"], input=scope["input"])
    if "expected" in spec:
        study["expected"] = spec["expected"]
    if "where" in spec.get("question", {}):
        study["where"] = spec["question"]["where"]
    return dict(lookup=report, scope=scope, skipped={}, errors=[], implementation=modules,
                answer=dict(name=info["name"], received=info["received"], verified=verification,
                            supplied_inventory=args.inventory is not None))


def recovery(ws, args, modules):
    observations = {}
    packet, verification, history = replay(ws, args, modules, observations=observations)
    require(packet["report"]["operation"] == "support" and "legacy" not in verification,
            "recovery needs a current support answer with a hypothetical withdrawal")
    row, info = saved_study(packet, verification, args)
    require(row["view"]["without"], "save one support view with --without ID or --without-origin NAME")
    info["supplied_inventory"] = args.inventory is not None
    study = Study(history, info["definition"], _observations=observations)
    view = {k: row["arguments"][k] for k in ("without", "without_origin") if k in row["arguments"]}
    if args.restore_each or args.id is not None:
        result = study.restorations(**view, record=args.id)
    else:
        result = study.recovery(**view, case=args.case)
    require(result["view_sha256"] == row["view_sha256"] and result["policy_sha256"] == row["policy_sha256"],
            "recovery view or policy differs from replay")
    return dict(answer=info, total=len(study), recovery=result, recovery_sha256=pin(encode(result)))


def impact(ws, args, modules):
    """Replay the baseline, then try further withdrawals without changing the saved view."""
    grouped = args.group_by or args.by_link is not None
    require(not grouped or (args.id is None and not args.by_origin),
            "group single withdrawals · omit --id and --by-origin")
    observations = {}
    packet, verification, history = replay(ws, args, modules, observations=observations)
    require(packet["report"]["operation"] == "support" and "legacy" not in verification,
            "impact needs a current support answer")
    row, info = saved_study(packet, verification, args)
    info["supplied_inventory"] = args.inventory is not None
    view = row["view"]
    report = dict(answer=info, total=len(row["roster"]), counts=row["counts"], view_sha256=row["view_sha256"])
    require(args.id is None or args.case is None, "choose --id for a record or --case for a case")
    if args.case is not None:
        check_case_id(args.case, "case outside the roster", row)
        report["case"] = args.case
    cases = row["cases"] if args.case is None else {args.case: row["cases"][args.case]}
    if args.by_origin:
        study = Study(history, info["definition"], _observations=observations)
        table = study._origin_impact(cases, view, None)
        report.update(origin_impact=table, origin_impact_sha256=pin(encode(table)))
    elif args.id is None:
        # A case selection restricts the trial counts as well as the citations.
        trials = replayed_impact(history, info, row, observations, selected=cases if args.case is not None else None)
        summary = impact_summary(trials, include_leaders=args.case is None)
        if "leaders" in summary:
            # Keep the original summary projection stable for existing consumers.
            report["leaders"] = summary.pop("leaders")
        report.update(summary=summary, impact=trials, impact_sha256=pin(encode(trials)))
        if grouped:
            selected = dict(row, roster=list(cases), cases=cases, impact=trials)
            table = impact_breakdown(history, selected, group_by=args.group_by or (), by_link=args.by_link)
            report.update(breakdown=table, breakdown_sha256=pin(encode(table)))
    else:
        study = Study(history, info["definition"], _observations=observations)
        matches = study.uses(args.id, without=row["arguments"].get("without", ()),
                             without_origin=row["arguments"].get("without_origin", ()))
        require(matches or args.id in history, f"unknown observation or requirement {args.id}")
        report = dict(record=args.id, matches=matches, **report)
        cases = {hit["case"]: row["cases"][hit["case"]] for hit in matches}
    if args.id is None and args.case is None:
        return dict(**report, view=view, cases=cases, citations=row["citations"], gap_sources=row["gap_sources"])
    visible = dict.fromkeys(k for case in cases.values() for k in case["visible"])
    gaps = dict.fromkeys(k for case in cases.values() for k in case["gaps"])
    return dict(**report, cases=cases, withheld_count=len(view["without"]),
                withheld_origins=view.get("without_origin", []),
                citations={k: row["citations"][k] for k in visible},
                gap_sources={k: row["gap_sources"][k] for k in gaps if k in row["gap_sources"]})


def replayed_impact(history, info, row, observations, *, selected=None):
    if "impact" in row and selected is None:
        return row["impact"]
    study = Study(history, info["definition"], _observations=observations)
    return study._impact(row["cases"] if selected is None else selected, row["view"], None)


def replay_options(name, *, received, pinned, inventory, named=False):
    """Keep follow-up commands on the original evidence without printing private paths."""
    if received:
        return "--file ANSWER --pin SHA256 --inventory FILE"
    return (("--answer " if named else "") + name + (" --pin SHA256" if pinned else "")
            + (" --inventory FILE" if inventory else ""))


def answer_target(args):
    return replay_options(args.name, received=args.file, pinned=args.pin, inventory=args.inventory, named=True)


def saved_target(answer, *, named=False):
    return replay_options(answer["name"], received=answer["received"], pinned=answer["verified"]["pinned"],
                          inventory=answer["supplied_inventory"], named=named)


def lookup_hint(args, key="ID"):
    return "itl questions where " + shlex.quote(key) + " " + answer_target(args)


def question_path(name, project):
    require(name.count("/") == 1, "use a qualified question ID · SCOPE/NAME")
    scope, key = name.split("/")
    require(scope in ("global", project) and project != "global", "mismatched question target")
    folder = Path(".itl") if scope == "global" else Path(".itl/projects") / project
    return str(folder / "questions" / (slug(key) + ".json"))


def challenge_origins(spec, view):
    # Only the support invocation belongs to the evidence view. The proposal
    # supplies all other settings, including its own measure and routes.
    origins = {key: "challenge" if spec["operation"] == "support" else "draft" for key in view}
    origins["input"] = "challenge"
    if "group_by" in spec:
        origins["group_by"] = "draft"
    for key in spec.get("routes", {}):
        origins[key] = "draft"
    return origins


def evidence_source(row):
    return {k: row[k] for k in ("binding", "source_id", "file", "journal_first") if k in row}


def save_challenge(ws, args, raw, first, left, second, right):
    """Keep the replayed evidence identity and the new calculation, never the old result."""
    name, trial = args.draft
    spec, view = second["definition"], second["arguments"]
    op = spec["operation"]
    journal = left["binding"] == "journal"
    if journal:
        require(name.startswith("global/") and spec.get("input", "default") == "default",
                "saving a journal study needs a global draft on the default input")
    source = evidence_source(left)
    row = dict(right, **source, project=first["project"], question=name, input=first["input"],
               expected=right["revision"], arguments=view, origins=challenge_origins(spec, view),
               status="ok", checks=checks(projected=journal))
    report = dict(question=name, file=question_path(name, first["project"]), origin="draft", draft=trial,
                  operation=op, definition_sha256=second["definition_sha256"], implementation=second["implementation"],
                  challenge_sha256=first["verified"]["sha256"], results=[row])
    if op == "patterns":
        report["measures"] = spec["measures"]
    return save_answer(ws, args.save, raw, spec, report)


def challenge(ws, args, modules):
    require(not (args.template and wants_roster(args)), "use --roster or --members with --with or --draft")
    if args.save is not None:
        require(args.draft, "use --save with --draft SCOPE/NAME TRIAL in a worktree")
        slug(args.save)
    observations = {}
    packet, verification, history = replay(ws, args, modules, observations=observations)
    left, first = saved_study(packet, verification, args)
    spec, settings = first["definition"], left["arguments"]
    require("legacy" not in verification,
            "cannot challenge legacy support under the same reader · compare separate saved answers instead")
    if args.template:
        require(args.id is None, "use --id with --with QUESTION.json or --draft SCOPE/NAME TRIAL")
        if args.case is not None:
            require(args.case in left["cases"], "case outside the saved roster · for a record ID try "
                    + lookup_hint(args, args.case))
            _add_sources(first, history, left, args.case)
            with redirect_stdout(sys.stderr):
                print("Saved reading", args.case, "· input", first["input"])
                show_cited(first, left["cases"][args.case])
        if spec["operation"] == "support" and spec["rule"]["type"] == "agreement":
            print("Edit rule.minimum to change the number of distinct origins required. "
                  "Known values must still agree. Review the title and assumptions too.", file=sys.stderr)
        elif spec["operation"] == "support":
            print('Edit rule to change what qualifies. "all" checks completeness. For a binary vote try '
                  '{"type":"threshold","choices":["yes","no"],"outcomes":["accept","defer"],"minimum":2}. '
                  'Use your own codes and outcomes. The first choice counts toward the minimum.', file=sys.stderr)
        elif spec["operation"] == "frequency":
            print("Edit expected to change what is flagged, or question.measure to count a different field.", file=sys.stderr)
            if spec.get("context"):
                print('To break down counts, set "group_by" to a list of fields from "context".', file=sys.stderr)
            print("Review assumptions after changing the rule.", file=sys.stderr)
        else:
            print("Edit question.measure or the ordered pairs in compare to change the study.", file=sys.stderr)
            if "where" in spec["question"]:
                print('Use top-level "when": {"ARM": {"FIELD": "value"}} to select whole cases.', file=sys.stderr)
        print("Use --case ID to see the saved reading. --with keeps the input and any withdrawals fixed.", file=sys.stderr)
        print(json.dumps(template(spec, settings), indent=2, allow_nan=False))
        return
    if args.draft:
        name, trial = args.draft
        question_path(name, first["project"])
        try:
            raw = read(ws.draft(name, trial), ws.private("work").parents[1])
        except FileNotFoundError:
            raise ValueError("private draft not found · check itl questions private in this worktree") from None
    else:
        raw = read(args.proposal.absolute())
    proposed = decode(raw.decode("utf-8"))
    if isinstance(proposed, dict) and proposed.get("operation") == "patterns":
        require("measure" in proposed.get("question", {}), "choose question.measure in the proposal · "
                "use questions resume for a draft with the original settings")
    result = _challenge(history, spec, settings, proposed, left, observations)
    view = result["arguments"]
    right = with_pins(history, proposed, view, result["proposal"])
    second = dict(name=trial if args.draft else args.proposal.name, question=name if args.draft else proposed["title"],
                  project=first["project"],
                  input=first["input"], definition=proposed, definition_sha256=pin(raw),
                  implementation=modules, arguments=view)
    if "journal_head" in first:
        second["journal_head"] = first["journal_head"]
    for info, row in ((first, left), (second, right)):
        _add_sources(info, history, row, args.case)
    delta = result["comparison"]
    # Execution here uses one installed reader. The original producer's
    # reported module identities remain separately visible in verification.
    delta["same"].update(implementation=True, input=True)
    first["arguments"] = settings
    report = compared(args, left, right, first, second, delta)
    if args.save is not None:
        report["saved"] = save_challenge(ws, args, raw, first, left, second, right)
        report["saved"]["supplied_inventory"] = args.inventory is not None
    if "roster" in report:
        # A warning can concern a case outside the requested group.
        report["edits"] = {k: v for k, v in result["edits"].items() if k != "unrecognized"}
        return report
    return dict(edits=result["edits"], **report, proposal=right)


def focused_challenge(report):
    """Keep the requested case or withdrawal, with pins for the full study."""
    key = "case" if "case" in report else "trial"
    proposal = report["proposal"]
    fields = ("revision", "through", "question_sha256", "result_sha256", "counts", "view", "view_sha256")
    summary = {k: proposal[k] for k in fields if k in proposal}
    if "without_origin" in proposal.get("view", {}):
        # Arguments carry the selector. Keep the full pin without repeating
        # thousands of unrelated record IDs in a one-case response.
        summary["withheld_count"] = len(summary.pop("view")["without"])
    return dict(edits=report["edits"], scope="focused " + key, **{k: report[k] for k in (key, "saved") if k in report},
                answers=report["answers"], comparison={k: report["comparison"][k] for k in ("same", "sizes")},
                proposal=summary)


def focused_upstream(report):
    """Leave full case rows and unrelated paths out of an input comparison."""
    summary = {k: report["comparison"][k] for k in ("same", "sizes", "settings")}
    if "upstream" in report:
        delta = report["comparison"]
        for k in ("counts", "gained", "lost", "changed", "flagged", "cleared", "different_values", "eligibility",
                  "thresholds", "uncertainty"):
            if k in delta:
                summary[k] = delta[k]
        if "pairs" in delta:
            def counts(p):
                return p and {k: p[k] for k in ("changed", "same", "unresolved")}

            summary["pairs"] = [dict(p, before=counts(p["before"]), after=counts(p["after"])) for p in delta["pairs"]]
        return dict(scope="upstream across rosters", upstream=report["upstream"],
                    answers=report["answers"], comparison=summary)
    return dict(scope="upstream of one case", case=report["case"], answers=report["answers"], comparison=summary)


def comparison(ws, args, modules):
    local = [name for name in (args.first, args.second) if name is not None]
    require(len(local) + bool(args.left_file) + bool(args.right_file) == 2,
            "supply two saved names, replacing either with --left-file or --right-file and its pin and inventory")
    names = iter(local)
    sweep = args.withdraw_each or args.id is not None
    require(not wants_roster(args) or not (args.cross or args.upstream or sweep),
            "use --roster or --members on the two saved views · omit --upstream, --cross and --withdraw-each")
    require(not (args.cross and sweep), "use --case ID with --cross instead of --id or --withdraw-each")
    require(not sweep or args.case is None, "use --id for a withdrawal or --case for a baseline reading")
    require(not args.upstream or not (args.cross or sweep),
            "use --upstream on two saved readings · omit --cross, --withdraw-each and --id")
    require(args.values_for is None or (args.upstream and args.case is not None),
            "use --values-for RECORD with --upstream and --case ID")
    observations = {} if args.cross or sweep else None

    def checked(side):
        path = getattr(args, side + "_file")
        name = None if path else next(names)
        a = argparse.Namespace(file=path, name=name, pin=getattr(args, side + "_pin"),
                               inventory=getattr(args, side + "_inventory"))
        if path:
            require(a.pin and a.inventory, f"use --{side}-file ANSWER with --{side}-pin SHA256 and --{side}-inventory FILE")
        else:
            require("/" not in name and "." not in name, f"for a received answer use --{side}-file ANSWER "
                    f"with --{side}-pin SHA256 and --{side}-inventory FILE")
        packet, verification, history = replay(ws, a, modules, observations=observations)
        row, info = saved_study(packet, verification, a)
        if sweep:
            require(info["definition"]["operation"] == "support" and "legacy" not in verification,
                    "testing withdrawals needs two current support answers")
            trials = replayed_impact(history, info, row, observations)
            info.update(impact_sha256=pin(encode(trials)), saved_impact="impact" in row)
            row = dict(row, impact=trials)
        if not args.cross:
            _add_sources(info, history, row, args.case)
        return row, info, history if args.cross or args.upstream else None

    left, first, original = checked("left")
    right, second, alternative = checked("right")
    if "journal_first" in left or "journal_first" in right:
        require(left.get("journal_first") == right.get("journal_first"),
                "different journal origins · invocation IDs are scoped to one history")
    require(first["project"] == second["project"], "different projects · align case identities in Python first")
    op = first["definition"]["operation"]
    require(op == second["definition"]["operation"], "choose answers to the same kind of question")
    if args.cross:
        require("legacy" not in first["verified"] and "legacy" not in second["verified"],
                "cannot cross legacy support · save both answers with the current reader first")
        return dict(answers=[first, second],
                    crossed=_crossed((original, first["definition"], left["arguments"]),
                                     (alternative, second["definition"], right["arguments"]),
                                     case=args.case, replayed=(left, right),
                                     observations=observations))
    result = _compare(left, right, first["definition"], second["definition"])
    if sweep:
        # Keep the requested comparison ahead of potentially long case and evidence lists.
        result = {"impact": result["impact"], **result}
    result["settings"] = setting_changes((first["definition"], left["arguments"]),
                                          (second["definition"], right["arguments"]))
    result["same"]["implementation"] = first["implementation"] == second["implementation"]
    result["same"]["input"] = first["input"] == second["input"]
    report = compared(args, left, right, first, second, result)
    if args.upstream:
        for info, row in ((first, left), (second, right)):
            if "view" in row:
                info.update(view_sha256=row["view_sha256"], withheld_count=len(row["view"]["without"]))
            else:
                info["arguments"] = row["arguments"]
        inputs = compare_inputs(original, left, alternative, right, case=args.case, values_for=args.values_for)
        if args.case is None:
            return dict(upstream=inputs, **report)
        report["case"]["upstream"] = inputs
    return report


def check_case_id(case, message, *answers):
    if any(case in r["cases"] for r in answers):
        return
    candidates = (k for r in answers for k in r["roster"] if case in k)
    hints = list(dict.fromkeys(islice(candidates, 3)))
    if hints:
        message += " · try " + " or ".join("--case=" + shlex.quote(k) for k in hints)
    raise ValueError(message)


def wants_roster(args):
    return args.roster or args.members is not None


def roster_report(args, *sides):
    table = case_groups(*(row for row, _ in sides))
    groups = table["groups"]
    table["total_groups"] = len(groups)
    if args.members is not None:
        require(1 <= args.members <= len(groups),
                f"choose a group from --roster · {len(groups)} groups in this result")
        table["groups"] = [groups[args.members - 1]]
        table["selected"] = args.members
    answers = []
    for row, info in sides:
        summary = {k: info[k] for k in ("name", "project", "question", "input", "received", "verified", "journal_head")
                   if k in info}
        arguments = row["arguments"] if "arguments" in row else info["arguments"]
        summary.update(size=len(row["roster"]), population=row.get("population", "planned"),
                       settings=_case_settings(info["definition"], arguments),
                       revision=row["revision"], question_sha256=row["question_sha256"], result_sha256=row["result_sha256"])
        if "default_measure" in row:
            summary["default_measure"] = row["default_measure"]
        if "verified" not in info:
            summary["proposed_input"] = info["definition"].get("input", "default")
        if "view" in row:
            summary.update(view_sha256=row["view_sha256"], withheld_count=len(row["view"]["without"]),
                           sweep="impact" in row)
        else:
            summary.update(excluded_records=len(row["excluded"]), unknown_records=len(row["unknown"]),
                           outside_cases=len(row.get("outside", {})))
        answers.append(summary)
    return dict(roster=table, answers=answers)


def compared(args, left, right, first, second, result):
    if wants_roster(args):
        return dict(same=result["same"], **roster_report(args, (left, first), (right, second)))
    # Put the requested reading before the full case lists in JSON. Large
    # studies can exceed a recipient's display window.
    report = {}
    if args.case is not None:
        check_case_id(args.case, "case outside both rosters", left, right)
        report["case"] = dict(id=args.case, before=left["cases"].get(args.case), after=right["cases"].get(args.case))
    if args.id is not None:
        require(first["definition"]["operation"] == "support", "--id inspects a withdrawal in two support answers")
        joint = result.get("impact", {})
        require("trials" in joint or "by_view" in joint, joint.get("unavailable", "run both questions with --withdraw-each"))
        report["trial"] = inspect_trial(left, right, args.id, first["question"], second["question"])
    return dict(report, answers=[first, second], comparison=result)


def inspect_trial(left, right, item, first, second):
    """Show both readings for the union of cases touched by this record."""
    def affected(row):
        for trial in row["impact"]["trials"]:
            if trial["without"] == item:
                return {c["case"]: c for c in trial["cases"]}
        return {}

    x, y = affected(left), affected(right)
    require(x or y, "no trial for this record · select a visible input used by either question")
    cases = []
    fixed_view = left["view"] == right["view"]
    for key in dict.fromkeys([*x, *y]):
        readings = []
        for answer, changes, name in ((left, x, first), (right, y, second)):
            before = answer["cases"][key]
            # A fixed-view comparison also shows the other policy's
            # unchanged reading. Across views a missing trial is unpaired.
            after = changes.get(key, before if fixed_view else None)
            readings.append(dict(question=name, before=before, after=after, tested=key in changes))
        cases.append(dict(case=key, readings=readings))
    source = (left["citations"].get(item) or right["citations"][item])["source"]
    return dict(without=item, source=source, cases=cases)


def settings(ws):
    try:
        return manifest(read(ws.itl / "project.toml"))
    except FileNotFoundError:
        raise ValueError("no .itl/project.toml in this Git worktree · run itl init to create one") from None
    except ERRORS as exc:
        raise ValueError(f".itl/project.toml · {diagnostic(exc)}") from None


def listing(ws, projects, entries, errors, args, modules):
    inputs = {}
    for name, project in projects.items():
        if args.project and args.project != name:
            continue
        # Advertise the command by filename alone. Read expectations only on check.
        for scope in (name, "global"):
            folder = check_folder(scope, name)
            try:
                with directory(ws.root / folder) as fd:
                    for file in os.listdir(fd):
                        key = scope + "/" + file[:-5]
                        if file.endswith(".json") and key in entries:
                            entries[key][0].setdefault("example_projects", []).append(name)
            except FileNotFoundError:
                pass
            except ERRORS as exc:
                errors.append(f"{folder} · {diagnostic(exc)}")
        for slot in ["default", *sorted(project.get("inputs", {}))]:
            key = name if slot == "default" else f"{name}/{slot}"
            try:
                config = source_settings(name, project, slot)
                item = inputs[key] = dict(project=name, input=slot, **input_summary(name, config))
                check_source(config)
            except ERRORS as exc:
                errors.append(f".itl/project.toml · {key} · {diagnostic(exc)}")
                continue
            if args.command != "inspect":
                continue
            # Current descriptions are useful even without access to the input.
            for field, reader in (("group_notes", group_notes), ("field_notes", field_notes)):
                try:
                    if field in config:
                        item[field] = reader(projects, item)
                except ERRORS as exc:
                    errors.append(f".itl/project.toml · {key} · {diagnostic(exc)}")
            if "fixture" not in config:
                try:
                    ws.source(name, config, slot)
                    item["binding"] = "bound"
                except ERRORS as exc:
                    item.update(binding="unbound", reason=diagnostic(exc))
    guide = ws.itl / "README.md"
    report = dict(projects=list(projects), filter=args.project, inputs=inputs,
                  guide=".itl/README.md" if not guide.is_symlink() and guide.is_file() else None,
                  catalog=[e for e, _ in entries.values()], errors=errors)
    if args.command == "inspect":
        paths = dict(root=str(ws.root), journal=str(ws.journal) if ws.journal else None)
        for key in ("answers", "work", "bindings", "inventories"):
            try:
                paths[key] = str(ws.private(key))
            except ValueError:
                paths[key] = None
        report.update(paths=paths, implementation=modules, python=sys.version.split()[0])
    return report


def private_listing(ws, recent=None):
    """Show local leads only. No catalog, inventory, bindings or journal required."""
    require(recent is None or recent > 0, "choose a positive number of recent answers")
    drafts, answers, errors = [], [], []
    current = {}
    for path, base in ws.private_files("work", errors):
        name, trial = path.parent.name + "/" + path.stem, path.parents[1].name
        try:
            raw = read(path, base)
            spec = declaration(raw)
            current[name, trial] = pin(raw)
            drafts.append(dict(question=name, draft=trial, title=spec["title"], operation=spec["operation"],
                               input=spec.get("input", "default"), definition_sha256=current[name, trial],
                               file=str(path)))
        except ERRORS as exc:
            errors.append(f"draft {name} {trial} · {diagnostic(exc)} · {path}")
    files = ws.private_files("answers", errors)
    report = dict(drafts=drafts, answers=answers, errors=errors, replayed=False)
    if recent is not None:
        # A modification time is a browsing hint only. It never selects an evidence cutoff.
        times = []
        for path, base in files:
            try:
                with opened(path, private_from=base) as stream:
                    times.append((-os.fstat(stream.fileno()).st_mtime_ns, path, base))
            except ERRORS as exc:
                errors.append(f"answer {path.stem} · {diagnostic(exc)}")
        files = ((path, base) for _, path, base in sorted(times)[:recent])
        report["omitted"] = max(0, len(times) - recent)
    for path, base in files:
        try:
            answers.append(answer_heading(decode(read(path, base, ANSWER_LIMIT)), path.stem, current))
        except ERRORS as exc:
            errors.append(f"answer {path.stem} · {diagnostic(exc)}")
    return report


def answer_heading(packet, name, drafts):
    """Extract labels, never results. A match refers only to the declaration bytes."""
    require(isinstance(packet, dict) and packet.get("schema") == "itl-question-answer/v1",
            "expected a saved answer")
    report, spec = packet["report"], packet["resolved"]
    row, = report["results"]
    require(isinstance(report["question"], str), "expected a question ID")
    scope, key = report["question"].split("/")
    question = slug(scope) + "/" + slug(key)
    validate(spec)
    arguments = row["arguments"]
    require(isinstance(arguments, dict), "missing saved arguments")
    heading = dict(name=name, question=question, operation=spec["operation"], title=spec["title"],
                   project=slug(row["project"]), input=slug(row.get("input", "default")),
                   revision=digest(row["expected"]), definition_sha256=digest(report["definition_sha256"]))
    if row["binding"] == "journal":
        heading["journal_head"] = digest(row["source_id"])
    if "inventory_answer_sha256" in row["origins"]:
        heading["inventory_answer_sha256"] = digest(row["origins"]["inventory_answer_sha256"])
    if report["origin"] == "draft":
        trial = heading["draft"] = slug(report["draft"])
        if "challenge_sha256" in report:
            heading["challenge_sha256"] = digest(report["challenge_sha256"])
        actual = drafts.get((question, trial))
        heading["draft_status"] = ("unavailable" if actual is None else
                                   "same bytes" if actual == heading["definition_sha256"] else "changed")
    if spec["operation"] in ("patterns", "frequency"):
        heading["measure"] = arguments.get("measure", spec["question"]["measure"])
        require(isinstance(heading["measure"], str), "invalid saved measure")
        if "same_as" in spec["question"]:
            heading["same_as"] = spec["question"]["same_as"]
    if spec["operation"] == "support":
        heading["rule"] = spec["rule"]["type"]
    # Keep large withdrawals out of the listing, but distinguish one view from another.
    options = {}
    for key in ("id", "against", "group_by", "source", "via", "without", "without_origin", "withdraw_each"):
        values = arguments.get(key)
        if values is None:
            continue
        if isinstance(values, list):
            require(values and isinstance(values[0], str), "invalid saved option")
            options[key] = dict(first=values[0], count=len(values))
        else:
            require(isinstance(values, (str, bool)), "invalid saved option")
            options[key] = values
    heading["options"] = options
    return heading


def resume(ws, projects, entries, args, modules):
    """Replay first, then write only the effective declaration to a fresh private file."""
    require(not args.file or args.target, "choose a destination with --as SCOPE/NAME for a received answer")
    packet, verification, _ = replay(ws, args, modules)
    row, original = saved_study(packet, verification, args)
    require("legacy" not in verification, "cannot resume legacy support under the same reader")
    name = args.target or original["question"]
    entry = entries.get(name)
    if entry:
        require(entry[0]["operation"] == original["definition"]["operation"],
                "different maintained operation · choose a new question with --as SCOPE/NAME")
    else:
        new_target(ws, projects, name)
    # Keep field order and formatting when possible for a small review diff.
    raw = packet["definition"].encode()
    definition = decode(raw)
    declared = encode(definition)
    if definition["operation"] == "patterns":
        definition["question"].setdefault("measure", original["definition"]["question"]["measure"])
    effective = template(definition, row["arguments"])
    if encode(effective) != declared:
        raw = (json.dumps(effective, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= LIMIT, "draft too large · inspect questions challenge --template")
    path = ws.draft(name, args.draft)
    try:
        write(path, raw, ws.private("work").parents[1])
    except FileExistsError:
        raise ValueError("draft already exists · choose a fresh --draft name") from None
    return dict(resumed=verification, question=name, draft=args.draft, created=str(path),
                definition_sha256=pin(raw), input=effective.get("input", "default"),
                previous_input=original["input"], previous_view=list(row["arguments"]) if "rule" in effective else [],
                supplied_inventory=args.inventory is not None,
                journal="journal_head" in original, received=bool(args.file), name=args.name)


def check_folder(scope, project):
    folder = Path(".itl/projects") / project / "checks"
    return folder / "global" if scope == "global" else folder


def check_target(name, project):
    scope, key = name.split("/")
    if scope == "global":
        require(project, "choose --project for a shared question's examples")
    else:
        require(project in (None, scope), "target conflicts with project question")
        project = scope
    return project, check_folder(scope, project) / (key + ".json")


def sample(ws, config, defaults, project, slot, spec):
    # A proposed or adopted example may never select a private binding or journal.
    require("fixture" in source_settings(project, config, slot),
            "examples require a pinned fixture · choose --input NAME when proposing checks")
    if spec["operation"] == "patterns":
        spec, _ = pattern_default(spec, defaults, config, "definition")
    return project_inventory(ws, project, config, slot, {}), spec


def check_proposal(ws, projects, defaults, name, spec, args):
    project, target = check_target(name, args.project)
    slot = slug(args.input if args.input is not None else spec.get("input", "default"))
    h, spec = sample(ws, projects[project], defaults, project, slot, spec)
    view = {k: v for k, v in vars(args).items() if k in ("without", "without_origin") and v}
    examples = case_examples(h, spec, args.check, view=view)
    proposal = dict(question=name, project=project, input=slot, examples=examples)
    new = (json.dumps(proposal, indent=2, allow_nan=False) + "\n").encode()
    require(len(new) <= LIMIT, "examples too large · choose fewer cases")
    try:
        raw = read(ws.root / target)
    except FileNotFoundError:
        raw = None
    else:
        raw.decode()
        print(f"Review the proposed replacement of {target}. Include every case you want to keep.", file=sys.stderr)
    return target, raw, new


def check_question(ws, projects, defaults, entries, errors, args, modules):
    if args.name not in entries and args.draft is not None:
        new_target(ws, projects, args.name)
        raise ValueError("no adopted checks yet · propose examples with itl questions diff "
                         f"{args.name} {slug(args.draft)} --check CASE")
    entry, raw = select(entries, errors, args.name)
    project, target = check_target(args.name, args.project)
    try:
        data = read(ws.root / target)
    except FileNotFoundError:
        raise ValueError(f"no examples at {target} · propose them with questions diff {args.name} TRIAL --check CASE") from None
    check = decode(data.decode())
    require(isinstance(check, dict) and set(check) == {"question", "project", "input", "examples"}
            and check["question"] == args.name and check["project"] == project,
            f"expected example checks for {args.name} on {project} at {target}")
    if args.draft is not None:
        raw = read(ws.draft(args.name, args.draft), ws.private("work").parents[1])
    spec = declaration(raw)
    require(entry["operation"] == spec["operation"], "private copy changed operation")
    slot = slug(check["input"])
    h, spec = sample(ws, projects[project], defaults, project, slot, spec)
    results = check_examples(h, spec, check["examples"])
    return dict(example_file=str(target), examples_sha256=pin(data), question=args.name, draft=args.draft,
                definition_sha256=pin(raw), implementation=modules, project=project, input=slot,
                default_input=spec.get("input", "default"), inventory_sha256=h.revision,
                view=check["examples"]["view"], results=results, checks=checks())


def edit(ws, projects, defaults, entries, errors, args):
    if args.command == "diff" and args.name not in entries:
        entry = dict(file=new_target(ws, projects, args.name))
        raw = None
    else:
        entry, raw = select(entries, errors, args.name)
    path = ws.draft(args.name, args.experiment)
    base = ws.private("work").parents[1]
    if args.command == "copy":
        write(path, raw, base)
        print(path)
        return
    new = read(path, base)
    spec = declaration(new)
    operation = spec["operation"]
    require(operation == entry.get("operation", operation), "private copy changed operation")
    target = Path(entry["file"])
    if args.new_name:
        target = target.with_name(slug(args.new_name) + ".json")
        require(not (ws.root / target).exists(), "question already exists")
        raw = None
    patches = [(target, raw, new)]
    if args.check:
        name = args.name.split("/")[0] + "/" + target.stem
        patches.append(check_proposal(ws, projects, defaults, name, spec, args))
        hint = f" --project {args.project}" if args.project else ""
        print(f"Review the expected readings against the source. After adoption run itl questions check {name}{hint}",
              file=sys.stderr)
    else:
        require(all(v is None for v in (args.project, args.input, args.without, args.without_origin)),
                "choose --check CASE to select an example fixture or view")
    if any(raw != new for _, raw, new in patches):
        print('Patch paths start at the Git root. After review, check with '
              'git -C "$(git rev-parse --show-toplevel)" apply --check /absolute/path/to/question.patch',
              file=sys.stderr)
    for target, raw, new in patches:
        before = "a/" + str(target) if raw is not None else "/dev/null"
        for line in difflib.unified_diff((raw or b"").decode().splitlines(True), new.decode().splitlines(True),
                                         fromfile=before, tofile="b/" + str(target)):
            print(line, end="" if line.endswith("\n") else "\n\\ No newline at end of file\n")


def describe(row):
    if not row:
        return "outside roster"
    label = row["state"]
    if "value" in row:
        label += " " + str(row["value"])
    if row.get("reason"):
        label += " · " + row["reason"]
    gaps = [f"{k} {v}" for k, v in row.get("gaps", {}).items() if row.get("reason") != f"{k} · {v}"]
    if gaps:
        label += " · " + ", ".join(gaps)
    return label


def show_impact(baseline, focus, *, saved=False):
    impact = baseline["impact"]
    summary = baseline["summary"] if saved else impact_summary(impact, include_leaders=not focus)
    trials = impact["trials"]
    restricted = bool(baseline["view"]["without"])
    print("Further single hypothetical withdrawals" if restricted else "Single hypothetical withdrawals",
          len(trials), "· case and record pairs", impact["memberships"])
    print("Records costing at least one answer", summary["with_loss"], "· producing at least one gain", summary["with_gain"])
    print("Across those pairs", impact["counts"])
    for change, top in (baseline if saved else summary).get("leaders", {}).items():
        ids = top["records"]
        if ids:
            label = "Most losses" if change == "lost" else "Most gains"
            ties = f" · {len(ids)} records tied" if len(ids) > 1 else ""
            print(label, "from one record", str(top["maximum"]) + ties,
                  "·", json.dumps(ids[:8], ensure_ascii=False) + (" …" if len(ids) > 8 else ""))
            if saved:
                print("  Inspect with itl questions impact", saved_target(baseline["answer"]),
                      "--id=" + shlex.quote(ids[0]))
    examples = {}
    for trial in trials:
        for case in trial["cases"]:
            if focus and case["case"] != focus:
                continue
            # Show one example per transition, or the first five trials of a chosen case.
            key = trial["without"] if focus else case["change"]
            examples.setdefault(key, (trial["without"], case))
            if len(examples) == 5:
                break
        if len(examples) == 5:
            break
    for item, case in examples.values():
        print("  Without", item, "·", case["case"], "·", case["change"], "·", describe(case))
        print("   ", baseline["citations"][item]["source"])
    if summary["with_gain"]:
        print("A gain can mean a conflict was hidden.")
    if saved:
        print("Add --id ID to see a single record and its cases. Use --json for every trial.")
        print("Use --by-origin to test whole sources or --case ID to focus on one case.")
        if not restricted and "breakdown" not in baseline:
            print("Group single withdrawals by case with --group-by FIELD or by citation label with --by-link RELATION.")
        print("With two saved answers use itl questions compare LEFT RIGHT --withdraw-each or --id ID.")
    else:
        print("Save with --save NAME, then inspect one trial with itl questions impact NAME --id ID.")
        print("To compare two questions, save each with --save NAME, then run itl questions compare LEFT RIGHT.")


def show_impact_groups(table, focused):
    fields = table["fields"].copy()
    if table["by_link"]:
        fields.append(table["by_link"] + " labels")
    print("Single withdrawals by", ", ".join(fields), "· one pair per case and usable record")
    if table["by_link"]:
        print("Labels follow direct link order · [] means no matching link. A record can have different roles across cases.")
    if table["gaps"]:
        print("Missing group values appear as null · cases", len(table["gaps"]))
    if table["untested"]:
        print("Cases without a usable record to test", len(table["untested"]))
    for group in table["groups"][:20]:
        counts = group["counts"]
        changes = ("lost", "retained", "gained", "unsupported", "revised")
        totals = [f"{change} {counts.get(change, 0)}" for change in changes if change == "lost" or change in counts]
        print(" ", group_label(fields, group["key"]), "· records", group["records"], "· pairs", sum(counts.values()),
              "·", " · ".join(totals))
        if "lost_threshold" in group and counts.get("lost"):
            lost = group["lost_threshold"]
            print("    Lost answers that met the minimum", lost["met"], "· below it", lost["below"])
        if focused:
            for change, pairs in group["pairs"].items():
                print("   ", change, "·", ", ".join(item for _, item in pairs))
        else:
            for change in ("lost", "gained"):
                if change in counts:
                    key, item = group["pairs"][change][0]
                    print("   ", change, "·", key, "· try --id=" + shlex.quote(item), "without grouping")
    if len(table["groups"]) > 20:
        print("Showing 20 groups · see --json for every pair in breakdown.groups")


def show_origin_impact(report):
    table = report["origin_impact"]
    summary, trials = table["summary"], table["trials"]
    print("Hypothetical loss of one whole origin at a time · origins", len(trials),
          "· case and origin pairs", summary["memberships"])
    if summary["unidentified"]:
        print("Usable records without a named origin stay visible ·", summary["unidentified"])
    if not trials:
        print("No remaining named origins in these requirements. Omit --by-origin to test individual records.")
        if not report.get("withheld_count") and not report.get("view", {}).get("without"):
            print("Looking for roles? Check case links with itl questions fields",
                  saved_target(report["answer"], named=True))
            print("Try --by-link RELATION instead of --by-origin to group single withdrawals by those labels.")
        return
    if "case" in report:
        for trial in trials:
            hit, = trial["cases"]
            print("  Without origin", trial["origin"], "·", hit["change"], "·", describe(hit["after"]))
            print("    Withheld in this case ·", ", ".join(hit["withdrawn"]))
            if "alone" in hit:
                print("    Same change alone ·", ", ".join(hit["alone"]) or "none")
    else:
        def rank(trial):
            return -trial["counts"].get("lost", 0), -trial["counts"].get("gained", 0)

        print("  Lost  Gained  Only together (lost / gained)  Records  Origin")
        for t in sorted(trials, key=rank)[:20]:
            counts, together = t["counts"], t["only_together"]
            print(f'  {counts.get("lost", 0):4}  {counts.get("gained", 0):6}'
                  f'  {together.get("lost", 0):19} / {together.get("gained", 0):6}  {t["records"]:7}  {t["origin"]}')
        if len(trials) > 20:
            print("Showing 20 origins by losses. Use --json for all origins and cases.")
        print("Records include attributed gaps and other groups. Only together means no single record"
              " from that origin caused the same loss or gain for that case.")
        for field, title in (("lost", "Most losses"), ("gained", "Most gains")):
            top = summary[field]
            if top["maximum"]:
                names = ", ".join(top["origins"][:8])
                print(title, top["maximum"], "·", names + (" …" if len(top["origins"]) > 8 else ""))
                leaders = set(top["origins"])
                hits = (r for t in trials if t["origin"] in leaders for r in t["cases"] if r["change"] == field)
                hit = min(hits, key=lambda r: (bool(r["alone"]), len(r["withdrawn"])))
                key = hit["case"]
                print("  Try --case=" + shlex.quote(key), "·", report["cases"][key]["source"])
        print("Add --case ID for the cited inputs and each result. Omit --by-origin to test records separately.")
    if summary["gained"]["maximum"]:
        print("A gain can mean a conflict was hidden.")


def show_saved_impact(report):
    answer = report["answer"]
    show(answer["verified"])
    show_question("Saved", answer["definition"], {})
    print(report["total"], "planned cases ·", report["counts"], "· baseline view", report["view_sha256"])
    if report.get("withheld_count"):
        print("Still withheld", report["withheld_count"], "records", *report["withheld_origins"])
    if report.get("view", {}).get("without"):
        print("Still withheld in every trial ·", withdrawal_label(report["view"]))
    if "case" in report:
        key = report["case"]
        print(key, "· saved reading · trials for this case only")
        show_reading(answer, report["cases"][key], None)
        show_citations(report, report["cases"][key])
    if "origin_impact" in report:
        show_origin_impact(report)
        return
    if "impact" in report:
        if "breakdown" in report:
            show_impact_groups(report["breakdown"], "case" in report)
        if "case" in report:
            print("Single hypothetical withdrawals", report["summary"]["records"], report["impact"]["counts"])
            for trial in report["impact"]["trials"]:
                hit, = trial["cases"]
                print("  Without", trial["without"], "·", hit["change"], "·", describe(hit))
            if report["summary"]["with_gain"]:
                print("A gain can mean a conflict was hidden.")
            print("Add --by-origin to test losing each named origin as a whole.")
        else:
            show_impact(report, None, saved=True)
        return
    print(report["record"], "· matching cases", len(report["matches"]))
    if not report["matches"]:
        print("This record has no requirement in the saved group. No withdrawal tested.")
    for hit in report["matches"]:
        print(hit["case"], "· saved reading")
        case = report["cases"][hit["case"]]
        show_reading(answer, case, None)
        show_citations(report, case)
        if "without" in hit:
            print("  Without", report["record"], "·", hit["change"], "·", describe(hit["without"]))
            if hit["change"] == "gained":
                print("  Withholding this record hides a disagreement.")
        else:
            print("  No further withdrawal ·", hit.get("gap", "case record"))


def show_joint(impact):
    if "by_view" in impact:
        table = impact["by_view"]
        print("Different starting views · each record tested separately · no joint loss counts")
        for side in ("left", "right"):
            counts = table[side]
            print(" ", side, "· records tested", counts["records"], "· costing an answer", counts["with_loss"],
                  "· producing a gain", counts["with_gain"])
        print("Matched record and case pairs", table["paired"], "· same transition", table["unchanged"],
              "· changed transition", len(table["changed"]), "· unpaired", len(table["unpaired"]))
        for section in ("changed", "unpaired"):
            for row in table[section][:8]:
                print(" ", row["record"], "·", row["case"], "·", row["left"] or "untested", "→", row["right"] or "untested")
        print("Unsupported means no answer before or after. Untested means no trial for this pair.")
        print("Use --id ID for one record or --json for all differences. A gain can hide a conflict.")
        return
    if "unavailable" in impact:
        print("Cannot align withdrawals ·", impact["unavailable"])
        return
    trials = impact["trials"]
    print(len(trials), "single withdrawals · cases losing an answer · showing", min(20, len(trials)))
    print("  Left  Right  Lost ≥1 answer  Lost last answer  Gained ≥1  |  Withheld ID")
    for trial in sorted(trials, key=lambda t: (-len(t["lost_all"]), -len(t["lost_either"]),
                                               -len(t["gained_either"])))[:20]:
        print(f'  {len(trial["lost_left"]):4}  {len(trial["lost_right"]):5}  {len(trial["lost_either"]):14}'
              f'  {len(trial["lost_all"]):16}  {len(trial["gained_either"]):9}  | ', trial["without"])
    print("A case loses its last answer when it had at least one and now has none.")
    print("Questions can ask different things. Use --id ID to inspect one record or --json for all case IDs.")


def withdrawal_label(view):
    ids = view["without"]
    if "without_origin" in view:
        return f'origin {", ".join(view["without_origin"])} · {len(ids)} evidence records'
    if len(ids) > 8:
        return f'{len(ids)} evidence records · {", ".join(ids[:3])} …'
    return ", ".join(ids)


def origin_label(item):
    name = item.get("origin")
    return name if isinstance(name, str) and name.strip() else None


def show_origin_hint(row, target):
    if "view" in row and any(origin_label(item) for item in row["citations"].values()):
        print("Test whole sources under this rule with itl questions impact", target, "--by-origin")


def show_bounds(test):
    if test is None:
        return
    low, high = test["lower"], test["upper"]
    span = str(low) if low == high else f"{low} to {high}"
    status = {True: "met", False: "below", None: "unresolved"}[test["met"]]
    print("  Possible count of", json.dumps(test["choice"], ensure_ascii=False), span,
          "· minimum", test["minimum"], "·", status)


def show_agreement(evidence):
    if not evidence:
        return
    print("  Named origins with visible values", evidence["origins"], "· minimum", evidence["minimum"])
    for origin, pair in evidence["within"].items():
        print("  Conflict within", json.dumps(origin, ensure_ascii=False), "·", *pair)
    if evidence["between"]:
        print("  Conflict between origins ·", *evidence["between"])
    if evidence["unidentified"]:
        print("  Conflict involving an unidentified origin ·", *evidence["unidentified"])


def show_uncertainty(delta):
    labels = {"within": "within an origin", "between": "between origins",
              "unidentified": "involving an unidentified origin"}

    def kinds(names):
        return " and ".join(labels[k] for k in names) or "none"

    for state, group in delta.get("uncertainty", {}).items():
        print("Still", state, group["both"], "· counts below can overlap")
        for field, title in (("reason_changed", "Reason changed"), ("gaps_changed", "Gap IDs or reasons changed")):
            ids = group[field]
            hint = " · try --case=" + shlex.quote(ids[0]) if ids else ""
            print(" ", title, str(len(ids)) + hint)
        for change in group.get("conflicts", []):
            ids = change["ids"]
            print("  Conflicts", kinds(change["before"]), "→", kinds(change["after"]),
                  "·", len(ids), "· try --case=" + shlex.quote(ids[0]))


def show_thresholds(summary, label="", focus=None):
    if "unavailable" in summary:
        print("Threshold comparison unavailable ·", summary["unavailable"])
        return
    left, right = summary["minimum"]
    changed = len(summary["met_only_left"]) + len(summary["met_only_right"])
    print("Thresholds" + label, "· count", json.dumps(summary["choice"], ensure_ascii=False),
          "· left minimum", left, "· right minimum", right)
    if summary["groups"][0] != summary["groups"][1]:
        print("  Evidence groups", " → ".join(map(json.dumps, summary["groups"])))
    print("  Different test result", changed, "of", summary["determined"], "determined under both")
    for key, title in (("met_only_left", "Met only the left minimum"),
                       ("met_only_right", "Met only the right minimum"),
                       ("same_result_new_label", "Same test result, different label"),
                       ("same_label_new_result", "Same label, different test result"),
                       ("determined_only_left", "Determined only on the left"),
                       ("determined_only_right", "Determined only on the right")):
        ids = summary[key]
        if ids:
            hint = " · try --case=" + shlex.quote(ids[0]) if focus is None else (
                " · includes this case" if focus in ids else "")
            print(" ", title, str(len(ids)) + hint)


def show_support(row, focus):
    print(len(row["roster"]), "planned cases ·", row["counts"])
    print("Group", json.dumps(row["group"]), "· rule", json.dumps(row["rule"]))
    if row["rule"]["type"] == "threshold":
        counts = dict.fromkeys(row["rule"]["outcomes"], 0)
        examples = {v: [] for v in counts}
        for key in row["roster"]:
            value = row["cases"][key].get("value")
            if value in counts:
                counts[value] += 1
                if not focus and len(examples[value]) < 6:
                    examples[value].append(key)
        for value, count in counts.items():
            sample = " · " + json.dumps(examples[value]) if examples[value] else ""
            print(" ", json.dumps(value), "·", str(count) + sample + (" …" if not focus and count > 6 else ""))
    print(row["assumptions"])
    hidden = set(row["view"]["without"])
    affected = []
    if hidden:
        affected = [k for k in row["roster"] if not hidden.isdisjoint(row["cases"][k]["inputs"])]
        print("Hypothetical withdrawal", withdrawal_label(row["view"]), "· cases using those IDs", len(affected))
        print("Save with --save NAME, then try itl questions recovery NAME to check against the intact records.")
        print("Add --restore-each to test the return of each withheld record separately.")
        if row["rule"]["type"] == "agreement":
            print("Withholding a conflicting reading can make a case look settled.")
    origins = dict.fromkeys(name for item in row["citations"].values() if (name := origin_label(item)))
    if origins:
        print("Visible origins ·", ", ".join(islice(origins, 8)) + (" …" if len(origins) > 8 else ""),
              "· try --without-origin NAME")
    gaps = [k for k in row["roster"] if any(i not in hidden for i in row["cases"][k]["gaps"])]
    if gaps:
        first = gaps[0]
        item = next(i for i in row["cases"][first]["inputs"] if i not in hidden and i in row["cases"][first]["gaps"])
        print("Cases with gaps apart from withdrawals", len(gaps), "·", first, "·", item,
              "·", row["cases"][first]["gaps"][item])
    examples = row["example_order"] or row["roster"][:1]
    keys = [focus] if focus else list(dict.fromkeys(affected + examples))[:5]
    for key in keys:
        case = row["cases"].get(key)
        print(key, "·", describe(case))
        if case:
            if row["rule"]["type"] == "threshold":
                show_bounds(threshold_bounds(row, key))
            elif row["rule"]["type"] == "agreement":
                show_agreement(agreement_evidence(row, key))
            print("  Case record", case["source"])
            for item in case["visible"]:
                citation = row["citations"][item]
                name = origin_label(citation)
                if not name and row["rule"]["type"] == "agreement":
                    name = "unidentified"
                print(" ", item, citation["value"], "·", citation["source"] + (" · origin " + name if name else ""))
            for item in case["gaps"]:
                if item in row.get("gap_sources", {}):
                    print(" ", item, "·", row["gap_sources"][item])
    if "impact" in row:
        show_impact(row, focus)
    elif hidden:
        print("Try one further loss at a time with --withdraw-each or itl questions impact NAME after saving.")
    print("Use --case ID for one case or --json for the roster, evidence and gaps.")
    print("To try another rule, save with --save NAME. Start another draft with questions fields --support GROUP.")
    print("Run itl questions challenge NAME --with FILE or --draft SCOPE/NAME TRIAL to keep the same view.")
    print("Original sources unchecked · interpretation unassessed")


def show_context(record, fields, journal):
    for k in fields:
        if k not in record["context"]:
            print("   ", k, "·", record["context_gaps"][k])
            continue
        value = record["context"][k]
        if journal and k in ("pick", "alternative") and isinstance(value, dict) and "decision" in value:
            print("   ", "Recorded" if k == "pick" else "Hypothetical", value.get("order"),
                  "·", "winner " + value["winner"] if "winner" in value else value["decision"])
            if k == "pick":
                print("     Candidates in list order before", value.get("before"))
                for c in value.get("candidates", []):
                    finished = c["finished"]
                    status = "pending" if finished is None else f'group {finished} · {json.dumps(c["outcome"])}'
                    print("     ", c["invocation"], "·", status + (" · gap" if c["gap"] else ""))
        else:
            print("   ", k, json.dumps(value, ensure_ascii=False))


def trace_options(row):
    if row["binding"] == "journal":
        return "--local --at " + row["source_id"]
    return "--project " + row["project"] + " --input " + row.get("input", "default")


def route_summary(routes):
    source, via = routes["source"], routes["via"]
    print("Recorded dependencies from", source, "·", routes["nodes"][source]["source"])
    root = routes["nodes"][source]
    if root["mode"] in ("gap", "opaque"):
        print("Source boundary", root["mode"], root.get("gaps", {}), "· links can name unavailable evidence")
    if via:
        print("Through or bypassing", via)
    if routes["exclude_labels"]:
        print("Ignoring labels at every step", routes["exclude_labels"])
    print(len(routes["targets"]), "distinct target records")
    for state, count in sorted(routes["counts"].items()):
        matches = (key for key, value in routes["targets"].items() if value == state)
        print(" ", count, state.replace("_", " "), "·", ", ".join(islice(matches, 8)) + (" …" if count > 8 else ""))
    print("Gap and opaque targets are blocked. A missing path means no visible route under these rules.")
    print("Context and citations alone do not count. Delivery and influence remain unknown.")
    print("Save each reading with --save NAME, then run itl questions compare LEFT RIGHT --case ID.")


def show_routes(detail):
    if detail["omitted"]:
        print("  Additional target records omitted from preview", detail["omitted"])
    for row in detail["records"]:
        print(" ", row["id"], "·", row["state"].replace("_", " "))
        if row["state"] == "blocked":
            print("   ", row["gaps"] or "opaque target")
        for label, path in row["paths"].items():
            if not path:
                continue
            print("   ", label, "·", " → ".join([path[0]["link"][1], *(h.get("id", "…") for h in path)]))
            for hop in path:
                if "omitted" in hop:
                    print("     ", hop["omitted"], "intermediate steps omitted · use --json for the full path data")
                    continue
                print("     ", hop["id"], f'link[{hop["position"]}]', *hop["link"], "·",
                      hop["capture"] or hop["mode"], "·", hop["source"])


def route_comparison(delta):
    if "unavailable" in delta:
        print(delta["unavailable"])
        return
    for title, query in zip(("Left", "Right"), delta["queries"]):
        print(title, "routes from", query["source"], "· via", query["via"] or "(any path)",
              "· ignoring", query["exclude_labels"])
    print("Targets added", len(delta["added"]), "· removed", len(delta["removed"]),
          "· route class changed", len(delta["reclassified"]),
          "· different shortest witness in same class", len(delta["witness_changed"]))
    if delta["cases"]:
        print("Inspect with --case", ", ".join(delta["cases"][:8]) + (" …" if len(delta["cases"]) > 8 else ""))


def group_label(fields, key):
    if key is None:
        return "Unassigned"
    return " · ".join(f"{f}={json.dumps(v, ensure_ascii=False)}" for f, v in zip(fields, key))


def group_counts(counts):
    if counts is None:
        return "absent"
    known = counts["expected"] + counts["unexpected"]
    label = f'{counts["unexpected"]}/{known} unexpected' if known else "none resolved"
    return f'{label}, {counts["unresolved"]} unresolved'


def show_groups(table, focus=None, cases=None):
    fields, groups = table["fields"], table["groups"]
    print("Grouped by", ", ".join(fields), "· denominators include resolved cases only")
    if focus:
        shown = [group for group in groups if focus in group["ids"]]
    else:
        # Surface groups with review flags and gaps before the routine ones.
        shown = sorted(groups, key=lambda g: (g["key"] is not None, not g["counts"]["unexpected"],
                                              not g["counts"]["unresolved"]))[:12]
    for group in shown:
        print(" ", group_label(fields, group["key"]), "·", group_counts(group["counts"]))
        values = group["distribution"]
        if values:
            print("   ", ", ".join(f'{b["count"]} × {json.dumps(b["value"], ensure_ascii=False)}'
                                   + (" (expected)" if b["expected"] else " (unexpected)")
                                   for b in values[:5]) + (" …" if len(values) > 5 else ""))
        if cases and not focus:
            # For field comparisons, show a way into each outcome even
            # when the group contains both matches and differences.
            examples = {}
            for key in group["ids"]:
                examples.setdefault(cases[key].get("value"), key)
                if len(examples) == len(values) + bool(group["counts"]["unresolved"]):
                    break
            labels = {True: "match", False: "different", None: "unresolved"}
            print("    Try --case", " · ".join(f"{shlex.quote(key)} ({labels[value]})"
                                              for value, key in examples.items()))
        if group["key"] is None:
            key = focus or group["ids"][0]
            print("   ", key, "·", table["unassigned"][key])
    if not focus and len(groups) > len(shown):
        print("Showing", len(shown), "of", len(groups), "groups · add --json for all groups in results[].breakdown.")


def show_group_changes(table):
    if "unavailable" in table:
        print("Cannot align groups ·", table["unavailable"])
        for side, summary in zip(("Left", "Right"), table.get("summaries", [])):
            if summary:
                print(side)
                show_groups(summary)
        return
    print("Grouped by", ", ".join(table["fields"][0]), "·", len(table["moved"]), "cases moved between groups")
    changes = [g for g in table["groups"] if g["entered"] or g["exited"] or g["reclassified"]]
    changes.sort(key=lambda g: not any(c and c["unexpected"] for c in (g["before"], g["after"])))
    for group in changes[:12]:
        print(" ", group_label(table["fields"][0], group["key"]), "·",
              group_counts(group["before"]), "→", group_counts(group["after"]))
        for field in ("entered", "exited", "reclassified"):
            ids = group[field]
            if ids:
                print("   ", len(ids), field, "·", ", ".join(ids[:2]) + (" …" if len(ids) > 2 else ""))
    if len(changes) > 12:
        print("Showing 12 of", len(changes), "changed groups.")
    if not changes:
        print("  No changes in group membership or classification.")


def measure_label(selection):
    field = selection["measure"]
    if "same_as" in selection:
        return f'{field} matches {selection["same_as"]} on the same record'
    if "repeats" in selection:
        return "agreement across repeats of " + field
    if "matches" not in selection:
        return field
    rule = selection["matches"]
    return f'{field} matches {rule["field"]} via {rule["relation"]} / {rule["label"]}'


def show_match(record, linked):
    if "values" in record:
        for key, value in record["values"].items():
            print("   ", key, "·", json.dumps(value, ensure_ascii=False))
        return
    if "observed" not in record:
        return
    observed = record["observed"]
    print("    Observed", "unavailable" if observed is None else json.dumps(observed, ensure_ascii=False))
    for link in record["links"][:5]:
        key = link["id"]
        print("    Link", link["position"], "·", key, end="")
        if key == record.get("compared_to"):
            item = linked[key]
            print(" ·", item["field"], item.get("gap", json.dumps(item.get("value"), ensure_ascii=False)),
                  "·", item["source"])
        else:
            print(" · no comparison")
    if len(record["links"]) > 5:
        print("    Showing 5 of", len(record["links"]), "matching links")


def show_repeats(detail):
    pairs = detail["pairs"]
    print("  Unordered pairs ·", pairs["same"], "agree ·", pairs["changed"], "disagree ·",
          pairs["unresolved"], "unresolved")
    if detail.get("first_change"):
        print("  First disagreement ·", " / ".join(detail["first_change"]))


def sample_records(reading, focus):
    records = reading["records"]
    if "repeats" not in reading:
        return records
    detail = reading["repeats"]
    show_repeats(detail)
    if focus or len(records) <= 5:
        return records
    # A disagreement or the only missing value might come after thousands of identical runs.
    keys = set(detail["first_change"] or ())
    gap = next((r for r in records if "gap" in r), None)
    if gap:
        keys.add(gap["id"])
    keys.update(r["id"] for r in records[:2])
    print("  Showing", len(keys), "of", len(records), "records · use --case for all")
    return [r for r in records if r["id"] in keys]


def show_field_gaps(row):
    # One count per case. Two unavailable fields can describe different omissions.
    reasons = {}
    for key in row["unresolved_ids"]:
        case = row["cases"][key]
        records = case["records"]
        reason = tuple(records[0]["gaps"].items()) if len(records) == 1 else case["reason"]
        reasons.setdefault(reason, [0, key])[0] += 1
    print("Unresolved cases by reason")
    for count, key in sorted(reasons.values(), key=lambda item: -item[0])[:8]:
        print(" ", count, "·", row["cases"][key]["reason"], "· try --case", shlex.quote(key))
    if len(reasons) > 8:
        print("  Showing 8 of", len(reasons), "reasons · use --json for every case")


def suggest_examples(report, row):
    cases = row["unexpected_ids"][:1] + row["unresolved_ids"][:1]
    if not cases or any(not key.isprintable() or len(key) > 160 for key in cases):
        return
    args = ["itl", "questions", "diff", report["question"], report["draft"]]
    if report["question"].startswith("global/"):
        args.extend(["--project", row["project"]])
    args.extend(["--input", row["input"]])
    print("Review a separate fixture check alongside the draft. Choose public cases and verify their values.")
    print(" ", shlex.join(args + ["--check=" + key for key in cases]))


def show_frequency(row, focus, *, replayed=False, target=None):
    selection = row["selection"]
    print(len(row["roster"]), row["population"], "cases ·", measure_label(selection),
          "where", selection["where"] or "(all)")
    if selection["by"] != "observation":
        print("Case fields in order", json.dumps(selection["by"]))
    else:
        print("Cases use record IDs. If IDs differ across inputs, draft with --by for each shared case field.")
    if "matches" in selection:
        print("True means equal recorded values. Link positions start at 0. Equality does not establish influence.")
        if (selection["matches"]["field"] != selection["measure"] and row["linked"]
                and all("gap" in item for item in row["linked"].values())):
            print("No linked value available. If both fields are on this record, try --same-as FIELD in a new draft.")
    if "same_as" in selection:
        print("True means the fields agree. False means they differ. The expectation only sets which result to flag.")
    print(row["assumptions"])
    counts = row["counts"]
    known = counts["expected"] + counts["unexpected"]
    print(counts["unexpected"], "unexpected among", known, "resolved ·", counts["unresolved"], "unresolved")
    for bucket in row["distribution"][:12]:
        print(" ", bucket["count"], json.dumps(bucket["value"], ensure_ascii=False),
              "·", "expected" if bucket["expected"] else "unexpected")
    if len(row["distribution"]) > 12:
        print("Showing 12 of", len(row["distribution"]), "distinct outcomes including expectations.")
    print("Outside roster", len(row["outside"]), "cases · excluded observations", len(row["excluded"]),
          "· unknown membership", len(row["unknown"]))
    if "repeats" in row:
        totals = row["repeats"]
        print("Across the roster ·", totals["singletons"], "cases with only one record ·",
              totals["measured"], "values ·", totals["gaps"], "gaps")
        show_repeats(totals)
    else:
        duplicates = sum(len(row["cases"][k]["records"]) > 1 for k in row["unresolved_ids"])
        if duplicates:
            print(duplicates, "cases with multiple records. Check for another --by key or --where filter.")
            if selection["by"] != "observation" and "same_as" not in selection and "matches" not in selection:
                print("To test agreement across all records per case, draft with --repeats.")
    if not focus and row["unresolved_ids"] and "same_as" in selection:
        show_field_gaps(row)
    if "breakdown" in row:
        compare = "matches" in selection or "same_as" in selection
        show_groups(row["breakdown"], focus, row["cases"] if compare else None)
    if row["context"]:
        print("Use --group-by FIELD once or repeat to combine fields · choose from", ", ".join(row["context"]))
    samples = row["unexpected_ids"][:1] + row["example_order"] + row["unresolved_ids"][:1] + row["roster"][:1]
    if "repeats" in row:
        gap = next((k for k in row["unresolved_ids"] if row["cases"][k]["repeats"]["gaps"]
                    and len(row["cases"][k]["records"]) > 1), None)
        if gap:
            samples.insert(1, gap)
    cases = [focus] if focus else list(dict.fromkeys(samples))[:5]
    for case in cases:
        reading = row["cases"].get(case)
        print(case, "·", frequency_label(reading))
        if reading:
            for record in sample_records(reading, focus):
                print(" ", record["id"], "·", record["source"])
                if len(reading["records"]) > 1 or "repeats" in reading:
                    print("   ", record.get("gap", json.dumps(record["value"], ensure_ascii=False)))
                show_match(record, row.get("linked"))
                if row["context"]:
                    show_context(record, row["context"], row["binding"] == "journal")
    if not focus and selection["by"] != "observation" and len(selection["by"]) > 1:
        key = next((case for case in cases if case in row["cases"]), row["roster"][0])
        print("Use --case=" + shlex.quote(key) + " for one case or --json for all memberships.")
    else:
        print("Use --case ID for one case or --json for all memberships.")
    if not replayed:
        print("With global/trace installed, run itl ask global/trace", target or trace_options(row), "--id ID")
    print("Unexpected means outside the declared expectations. Source truth and interpretation unchecked.")


def frequency_label(row):
    if row and "value" in row:
        return row["state"] + " " + json.dumps(row["value"], ensure_ascii=False)
    return describe(row)


def show_frequency_comparison(delta):
    for label, counts, totals in zip(("Left", "Right"), delta["counts"], delta.get("repeats", (None, None))):
        print(label, "· unexpected", counts["unexpected"], "of", counts["expected"] + counts["unexpected"],
              "resolved · unresolved", counts["unresolved"])
        if totals:
            show_repeats(totals)
    print("Roster added", len(delta["added"]), "· removed", len(delta["removed"]),
          "· newly resolved", len(delta["gained"]), "· newly unresolved", len(delta["lost"]))
    print("Expected in both answers", delta["both_expected"])
    label = "case results" if "repeats" in delta or "same_as" in delta["same"] else "raw values"
    print("Among cases resolved in both ·", label, "differ", len(delta["changed"]),
          "· became unexpected", len(delta["flagged"]), "· became expected", len(delta["cleared"]))
    if "breakdown" in delta:
        show_group_changes(delta["breakdown"])
    if not all(delta["same"].get(k, True) for k in ("measure", "matches", "repeats", "same_as")):
        print("Different measures · a difference in raw values alone does not mean the decision changed.")
    if "linked" in delta:
        print("Linked readings added, removed or changed", len(delta["linked"]))
    if delta["scope"]:
        print("Outside the counts · changed groups", ", ".join(delta["scope"]))
    cited = set(delta["citation_only"])
    if cited:
        print("Case readings with only a citation change", len(cited), "· counted separately from upstream inputs")
    priority = dict.fromkeys(delta["flagged"] + delta["cleared"] + delta["gained"] + delta["lost"]
                             + delta["changed"] + delta["added"] + delta["removed"]
                             + [k for k in delta["details"] if k not in cited])
    for key in list(priority)[:10]:
        pair = delta["details"][key]
        print(key, "·", frequency_label(pair["before"]), "→", frequency_label(pair["after"]))
        for side in ("before", "after"):
            if pair[side]:
                records = pair[side]["records"]
                shown = records[:5] if "repeats" in pair[side] else records
                suffix = f" … ({len(records)} records)" if len(shown) < len(records) else ""
                print(" ", side, "·", ", ".join(r["id"] for r in shown) + suffix or "no record")
                if "repeats" in pair[side]:
                    show_repeats(pair[side]["repeats"])
    print("Use --json for all changes. Source truth and interpretation unchecked.")


def show_eligibility(counts):
    print("Cases ·", counts["eligible"], "eligible ·", counts["excluded"], "excluded ·",
          counts["unknown"], "eligibility unknown")


def show_conditions(spec):
    if "when" in spec:
        print("  Case conditions by arm", json.dumps(spec["when"], ensure_ascii=False))


def show_slots(arms, slots, sources=None, eligibility=None):
    if eligibility:
        print("  Case eligibility ·", eligibility)
    for arm in arms:
        records = slots[arm]
        if not records:
            print(" ", arm, "· missing")
        elif len(records) > 1:
            print(" ", arm, "· duplicate readings")
        for item in records:
            value = item["gap"] if "gap" in item else json.dumps(item["value"], ensure_ascii=False)
            print(" ", arm, item["id"], "·", value)
            if "context" in item:
                print("    For eligibility", json.dumps(item["context"], ensure_ascii=False))
                if item["context_gaps"]:
                    print("    Missing", json.dumps(item["context_gaps"], ensure_ascii=False))
            if sources:
                print("   ", sources[item["id"]])


def show_reading(answer, row, sources, linked=None, eligibility=None):
    spec = answer["definition"]
    if row is None:
        print("  outside roster")
    elif spec["operation"] == "patterns":
        show_slots(spec["question"]["arms"], row, sources, eligibility)
    elif spec["operation"] == "frequency":
        print(" ", frequency_label(row))
        if "repeats" in row:
            show_repeats(row["repeats"])
        for item in row["records"]:
            print(" ", item["id"], "·", item["source"], "·", item.get("gap", item["value"]))
            show_match(item, linked)
            if spec.get("context"):
                show_context(item, spec["context"], "journal_head" in answer)
    else:
        print(" ", describe(row), "·", row["source"])
        print("  Visible", ", ".join(row["visible"]) or "none")


def show_cited(answer, row):
    show_reading(answer, row, answer.get("sources"), answer.get("linked"), answer.get("eligibility"))
    show_bounds(answer.get("threshold"))
    show_agreement(answer.get("agreement"))
    if row and "citations" in answer:
        show_citations(answer, row)
    if "paths" in answer:
        show_routes(answer["paths"])


def show_citations(answer, row):
    for key in row["visible"]:
        item = answer["citations"][key]
        name = origin_label(item)
        print("   ", key, "·", json.dumps(item["value"], ensure_ascii=False), "·",
              item["source"] + (" · origin " + name if name else ""))
    for key in row["gaps"]:
        if key in answer["gap_sources"]:
            print("   ", key, "·", answer["gap_sources"][key])


def show_case(report, case):
    print(case["id"])
    for side, answer in zip(("before", "after"), report["answers"]):
        row = case[side]
        group = " · group " + json.dumps(answer["definition"]["group"]) if "threshold" in answer or "agreement" in answer else ""
        print(" ", side, "·", answer["question"], "· input", answer["input"] + group)
        if "linked" in answer or "same_as" in answer["definition"].get("question", {}):
            print(" ", measure_label(answer["definition"]["question"]))
        show_cited(answer, row)
    if "upstream" in case:
        show_upstream(case["upstream"])


def show_scan(scan):
    changed = scan["changed"]
    starts = scan.get("target_changes", {})
    direct = sum(hit["distance"] == 0 for hit in changed.values())
    print("Cases with the same starting IDs in order · changed inputs", len(changed),
          "· at a starting record", direct, "· only further upstream", len(changed) - direct)
    print("  Citations alone", len(scan["citation_only"]), "· unchanged", len(scan["unchanged"]),
          "· no visible starting records in either view", len(scan["no_targets"]))
    for case, hit in islice(changed.items(), 6):
        print(" ", case, "· nearest changed record", hit["record"], "· links back", hit["distance"])
    changes = {k: v["changed"] for k, v in starts.items() if "changed" in v}
    if starts:
        print("Cases with edits to the starting list", len(starts), "· counts can overlap")
        for field, label in (("added", "Added starting records"), ("removed", "Removed starting records"),
                             ("reordered", "Shared starting IDs reordered")):
            cases = [k for k, v in starts.items() if v[field]]
            hint = " · try --case=" + shlex.quote(cases[0]) if cases else ""
            print(" ", label, "· case count", str(len(cases)) + hint)
        shared = sum(v["shared"] > 0 for v in starts.values())
        citations = sum(v.get("citation_only", False) for v in starts.values())
        print("  Cases retaining at least one starting ID", shared, "· changes on those paths", len(changes),
              "· citations alone", citations, "· no shared starting IDs", len(starts) - shared)
        for case, hit in islice(changes.items(), 6):
            print(" ", case, "· nearest changed record", hit["record"], "· links back", hit["distance"])
        print("  Use --case to check paths from added and removed records too.")
    if changed or starts:
        key = next(iter(changed)) if changed else next(iter(changes or starts))
        print("For sources and all changes in one case, keep --upstream and add --case=" + shlex.quote(key))
    print("Use --json for every case ID. Omit --upstream for full readings. Dependencies alone cannot establish influence.")


def show_upstream(delta):
    print("Recorded dependencies · paths run from input to reading")
    if "target_changes" in delta:
        diff = delta["target_changes"]
        print("  Shared starting IDs", diff["shared"], "· retained order", not diff["reordered"])
        for field, label in (("added", "Added starting records"), ("removed", "Removed starting records")):
            ids = diff[field]
            if ids:
                print(" ", label, len(ids), "·", ", ".join(ids[:6]) + (" …" if len(ids) > 6 else ""))
    sides = ("before", "after")
    for name in sides:
        side = delta[name]
        print(" ", name, "· starting records", len(side["targets"]), "· total reached", len(side["nodes"]))
        for key, stop in islice(side["stops"].items(), 6):
            print("   Stop at", key, "·", stop)

    def witness(name, key):
        side = delta[name]
        chain = [key] + [hop["id"] for hop in upstream_path(side, key)]
        if len(chain) > 12:
            chain = chain[:6] + ["…"] + chain[-6:]
        print("   ", name, "source for", key, "·", side["nodes"][key]["source"])
        if len(chain) > 1:
            print("      ", " → ".join(chain))

    print("Shared IDs with changed records", len(delta["changed"]), "· citation alone", len(delta["citation_only"]))
    selected = delta.get("values", {}).get("record")
    changes = delta["changed"]
    if selected is not None:
        changes = {selected: changes[selected], **changes}
    for key, edits in islice(changes.items(), 8):
        print("  Changed record", key)
        for field in ("kind", "mode", "facts", "gaps"):
            if field in edits:
                print("    Changed", field, "·", ", ".join(edits[field]))
        if "links" in edits:
            print("    Changed link interval · positions start at 0")
        for i, name in enumerate(sides):
            witness(name, key)
            if key == selected:
                for field, values in delta["values"][name].items():
                    if field in edits:
                        print("      ", field, json.dumps(values, allow_nan=False))
            if "links" in edits:
                links = edits["links"][i]
                for item in links[:6]:
                    print("      link", item["position"], "·", json.dumps(item["link"], ensure_ascii=False))
                if len(links) > 6:
                    print("      …", len(links)-6, "more in this interval")
    for group, name, other, label in (("entered", "after", "earlier", "Newly reached"),
                                      ("left", "before", "later", "No longer reached")):
        print(label, len(delta[group]))
        reason = {"elsewhere": f"present elsewhere in the {other} inventory",
                  "absent": f"absent from the {other} inventory", "withheld": f"withheld in the {other} view"}
        for key, state in islice(delta[group].items(), 8):
            print(" ", key, "·", reason[state])
            witness(name, key)
    if selected is None:
        example = next((k for k, e in changes.items() if "facts" in e or "gaps" in e), None)
        if example is not None:
            print("To see changed facts and gaps for one record, add --values-for=" + shlex.quote(example)
                  + " (may show private data).")
    print("Use --json for all IDs, paths and link intervals. Dependencies alone cannot establish influence.")


def show_question(label, spec, arguments, *, default_measure=None):
    if spec["operation"] == "support":
        setting = spec["group"] + " " + json.dumps(spec["rule"], ensure_ascii=False)
    else:
        setting = arguments.get("measure", measure_label(spec["question"]))
        if "expected" in spec:
            setting += " · expected " + json.dumps(spec["expected"], ensure_ascii=False)
    if default_measure is not None:
        print(label, "measure ·", setting, "· overrides", default_measure)
    else:
        print(label, "question ·", setting, "·", spec["title"])
    if spec.get("question", {}).get("where"):
        print("  Filter", json.dumps(spec["question"]["where"], ensure_ascii=False))
    show_conditions(spec)
    if "assumptions" in spec:
        print(" ", spec["assumptions"])
    if spec["operation"] == "frequency" and ("group_by" in arguments or "group_by" in spec):
        print("  Grouped by", ", ".join(arguments.get("group_by", spec.get("group_by"))))


def show_verified_case(report):
    (key, reading), = report["readings"].items()
    settings = report["settings"]
    unit = "case" if report["size"] == 1 else "cases"
    print(key, "·", report["size"], report["population"], unit, "· input", report["input"])
    show_question("Saved", settings, {}, default_measure=reading.get("default", {}).get("measure"))
    if report.get("withheld_count"):
        unit = "record" if report["withheld_count"] == 1 else "records"
        print("Hypothetical withdrawal ·", report["withheld_count"], unit, "across the inventory")
    if report.get("sweep"):
        print("Starting view before the additional single withdrawals.")
    answer = dict(reading, definition=settings)
    if "journal_head" in report:
        answer["journal_head"] = report["journal_head"]
    show_cited(answer, reading["case"])

    def comparisons(cell):
        for pair in cell.get("pairs", ()):
            print(" ", pair["left"], "vs", pair["right"], "·", pair["state"])

    comparisons(reading)
    if "default" in reading:
        default = reading["default"]
        print("Default measure of the saved question ·", default["measure"], "· same inventory")
        show_reading(answer, default["case"], default.get("sources"), eligibility=default.get("eligibility"))
        comparisons(default)


def roster_label(reading):
    if reading is None:
        return "outside roster"
    if "eligibility" in reading:
        return "eligibility " + reading["eligibility"]
    if "pairs" in reading:
        parts = [" / ".join(state for _, _, state in reading["pairs"])]
        for arm, problem in reading["problems"].items():
            reason = " " + json.dumps(problem["reason"]) if "reason" in problem else ""
            parts.append(json.dumps(arm) + " " + problem["state"] + reason)
        return ", ".join(parts)
    return " ".join([reading["state"], *(json.dumps(reading[k], sort_keys=True)
                                        for k in ("value", "reason") if k in reading)])


def saved_comparison(report):
    """Continue on the saved pair even if the draft changes. Never print private paths."""
    first, saved = report["answers"][0], report["saved"]
    left = "--left-file ANSWER" if first["received"] else first["name"]
    command = f'itl questions compare {left} {saved["name"]}'
    if first["verified"]["pinned"]:
        command += " --left-pin SHA256"
    if saved["supplied_inventory"]:
        command += " --left-inventory FILE --right-inventory FILE"
    return command


def show_roster(report):
    table = report["roster"]
    answers = report["answers"]
    labels = ("Saved",) if len(answers) == 1 else ("Left", "Right")
    for label, side in zip(labels, answers):
        if "verified" in side:
            show(side["verified"])
        else:
            print("Proposed result", side["result_sha256"], "· same input and installed reader")
        unit = "case" if side["size"] == 1 else "cases"
        print(label, side["name"], "· input", side["input"], "·", side["size"], side["population"], unit)
        show_question(label, side["settings"], {}, default_measure=side.get("default_measure"))
        if side.get("proposed_input", side["input"]) != side["input"]:
            print("  Ignoring proposed catalog input", side["proposed_input"])
        if "compare" in side["settings"]:
            print("  Pair order", " / ".join(f"{json.dumps(a)} vs {json.dumps(b)}"
                                            for a, b in side["settings"]["compare"]))
        if side.get("withheld_count"):
            print("  Hypothetical withdrawal · records withheld", side["withheld_count"])
        if side.get("sweep"):
            print("  Starting view before the additional single withdrawals.")
        if "excluded_records" in side:
            print("  Cases outside roster", side["outside_cases"], "· excluded observations", side["excluded_records"],
                  "· unknown membership", side["unknown_records"])
    if "edits" in report:
        show_edits(report["edits"])
    if "same" in report:
        changed = [k for k, same in report["same"].items() if not same]
        print("Changed", ", ".join(changed) or "no inputs or settings")
        if not report["same"]["question"] or not report["same"].get("measure", True):
            print("Check what each result means under its own question.")
    print("Distinct cases", table["size"], "· groups", table["total_groups"], "· each case counted once")
    selected = "selected" in table
    for group in table["groups"]:
        ids = group["ids"]
        print("Group", group["number"], "·", len(ids), "·", " → ".join(map(roster_label, group["readings"])))
        if selected:
            for key in ids:
                print("  --case=" + shlex.quote(key) if key.isprintable() else "  " + json.dumps(key))
        else:
            print(" ", json.dumps(ids[:3]) + (" …" if len(ids) > 3 else ""))
    if "saved" in report:
        saved = report["saved"]
        print("Saved", saved["name"], "· full answer · keep this pin separately", saved["sha256"])
        print("Continue with the two saved readings. Group numbers apply only to this result.")
        print(saved_comparison(report), "--case ID" if selected else "--members N")
    else:
        if not selected:
            print("Replace --roster with --members N for every ID in group N. Numbers apply only to this result.")
        print("Use --case ID instead to check one reading and its sources.")


def show_edits(edits):
    if "reminder" in edits:
        print(edits["reminder"])
    if "notice" in edits:
        print(edits["notice"])
        if "unrecognized" in edits:
            item = edits["unrecognized"]
            print("  Example", item["case"], item["id"], json.dumps(item["value"], ensure_ascii=False), "·", item["source"])
    else:
        print("Edited calculation fields", ", ".join(edits["calculation_fields"]))


def show_challenge(report):
    first, second = report["answers"]
    reading = report["proposal"]
    print("Replayed", first["name"], "· tested", second["name"], "with the same installed reader")
    print("Fixed input", first["input"], "·", reading["revision"])
    show_edits(report["edits"])
    if second["definition"].get("input", "default") != first["input"]:
        print("  Ignoring proposed catalog input", second["definition"].get("input", "default"))
    if reading.get("view", {}).get("without"):
        print("  Hypothetical · withheld from both", withdrawal_label(reading["view"]))
    if "impact" in reading:
        print("  Single withdrawals from the same inventory, each rule tries its own visible records.")
    for label, side, size in zip(("Left", "Right"), (first, second), report["comparison"]["sizes"]):
        show_question(label, side["definition"], side["arguments"])
        print(" ", size, "cases")
    if "unresolved_ids" in reading and reading["unresolved_ids"]:
        gaps = reading["unresolved_ids"]
        print("Unresolved under proposal", len(gaps), "·", ", ".join(gaps[:8]) + (" …" if len(gaps) > 8 else ""))
    print("Proposal result", reading["result_sha256"], "· no question installed")
    if "saved" in report:
        saved = report["saved"]
        print("Saved", saved["name"], "· full answer for", second["question"], "· keep this pin separately", saved["sha256"])
        option = " --inventory FILE" if saved["supplied_inventory"] else ""
        print("Replay with itl questions verify", saved["name"] + option)
        print(saved_comparison(report), "--roster")
        show_origin_hint(reading, saved["name"] + option)
        if reading.get("view", {}).get("without"):
            print("Test a return with itl questions recovery", saved["name"] + option, "--restore-each")


def show_crossed(report):
    study = report["crossed"]
    print("Both questions on both evidence views · calculated here with the installed reader")
    for label, answer, cell in zip(("Left", "Right"), report["answers"], study["cells"][::3]):
        show_question(label, answer["definition"], cell["arguments"])
        print(label, "evidence ·", answer["input"], "·", cell["revision"])
        if cell.get("view", {}).get("without"):
            print("  Hypothetical · withheld", withdrawal_label(cell["view"]))
    print(dict(frequency="Comparing outcome classes. Raw values can differ within a class.",
               support="Comparing support states and determined values.",
               patterns="Comparing agreement on shared ordered pairs. Raw readings can differ within a class.")[study["operation"]])
    for side, pairs in zip(("Left", "Right"), study["unpaired"]):
        for pair in pairs:
            print(side, "question only ·", " vs ".join(pair), "· no shared comparison")

    def state_label(value):
        if value is None:
            return "outside roster"
        if isinstance(value, dict):
            return value["state"] + " " + json.dumps(value["value"], ensure_ascii=False)
        return value

    focus = study["case"]
    if "expected_on_both" in study and study["cells"][0]["revision"] != study["cells"][2]["revision"]:
        summary = study["expected_on_both"]
        print("Expected on both inputs · left question", summary["left"], "· right question", summary["right"])
        if summary["left"]:
            print("Of the", summary["left"], "that met the left expectation twice, how many met the right one?")
            labels = dict(neither="unexpected twice", one="expected once and unexpected once", both="expected twice",
                          unresolved="unresolved on at least one input", outside="outside at least one roster")
            for key, label in labels.items():
                n = summary["among_left"][key]
                if n:
                    hint = " · try --case=" + shlex.quote(summary["examples"][key]) if focus is None else ""
                    print(" ", n, label + hint)

    def members(what, ids):
        note = ""
        if focus is not None:
            note = " · includes this case" if focus in ids else ""
        elif ids:
            note = " · " + ids[0] + (" …" if len(ids) > 1 else "")
        print(" ", what, str(len(ids)) + note)

    if focus is not None:
        print("Focused case", focus, "· counts cover the entire study")
    thresholds = study.get("thresholds")
    if thresholds:
        if "unavailable" in thresholds:
            show_thresholds(thresholds)
        else:
            for side, summary in zip(("left", "right"), thresholds["by_question"]):
                show_thresholds(summary, " on " + side + " evidence", focus)
            members("Saved tests agree but another combination differs", thresholds["masked"])
            print("Raw states and outcome labels")
    for table in study["tables"]:
        if table["pair"]:
            print(" vs ".join(table["pair"]))
        for cell, counts in zip(study["cells"], table["counts"]):
            population = cell.get("population", "registered")
            print(" ", cell["evidence"], "evidence ·", cell["question"], "question ·", cell["size"], population,
                  "·", ", ".join(f"{v} {k}" for k, v in counts.items()))
            if "repeats" in cell:
                show_repeats(cell["repeats"])
            if any(cell.get(k) for k in ("outside", "excluded", "unknown")):
                print("   Outside roster", cell["outside"], "cases · excluded observations", cell["excluded"],
                      "· unknown membership", cell["unknown"])
        members("Saved classifications match but another combination differs", table["masked"])
        members("Outside at least one roster", table["partial"])
        print("Changes among shared cases")
        for side, q in zip(("left", "right"), table["by_question"]):
            members("Switch question on " + side + " evidence", q)
        for side, e in zip(("left", "right"), table["by_evidence"]):
            members("Switch evidence under " + side + " question", e)
        patterns = table["patterns"]
        if focus is not None:
            patterns = [p for p in patterns if focus in p["ids"]]
        print("Left evidence [left, right question] | right evidence [left, right question]")
        for p in patterns[:8]:
            a, b, c, d = map(state_label, p["states"])
            suffix = ""
            if focus is None:
                n = len(p["ids"])
                suffix = f" · {n} including {p['ids'][0]}" if n > 1 else " · " + p["ids"][0]
            print(f"  {a}, {b} | {c}, {d}{suffix}")
        if len(patterns) > 8:
            print("  Showing 8 of", len(patterns), "patterns")
    for side, ids, cell in zip(("left", "right"), study.get("value_changes", []), study["cells"]):
        label = "agreement results" if "repeats" in cell else "measured values"
        members("Different " + label + " across evidence under " + side + " question", ids)
    if "breakdown" in study:
        for dim, fixed in (("by_question", "evidence"), ("by_evidence", "question")):
            for side, changes in zip(("left", "right"), study["breakdown"][dim]):
                if changes:
                    print("With", side, fixed, "fixed")
                    show_group_changes(changes)
    if "routes" in study:
        for dim, fixed in (("by_question", "evidence"), ("by_evidence", "question")):
            for side, delta in zip(("left", "right"), study["routes"][dim]):
                if delta is not None:
                    label = "Route changes with " + side + " " + fixed + " fixed"
                    if "unavailable" in delta:
                        print(" ", label, "·", delta["unavailable"])
                    else:
                        members(label, delta["cases"])
    if focus is not None:
        for cell, j in zip(study["cells"], (0, 1, 0, 1)):
            print(" ", cell["evidence"], "evidence ·", cell["question"], "question")
            show_reading(report["answers"][j], cell["case"], cell.get("sources"), cell.get("linked"),
                         cell.get("eligibility"))
            show_bounds(cell.get("threshold"))
            show_agreement(cell.get("agreement"))
            if "paths" in cell:
                show_routes(cell["paths"])
            for key, item in cell.get("citations", {}).items():
                print("   ", key, "·", item["source"], "·", json.dumps(item["value"], ensure_ascii=False))
            for key, source in cell.get("gap_sources", {}).items():
                print("   ", key, "·", source)
    else:
        print("Use --case ID for all four readings and their sources.")
    print("Use --json for all memberships and pins. Source truth and interpretation unchecked.")


def show_patterns(report):
    delta = report["comparison"]
    print("Measures", " → ".join(delta["measures"]))
    if "filters" in delta["same"]:
        for answer in report["answers"]:
            q = answer["definition"]["question"]
            print(" ", answer["name"], "· by", ", ".join(q["by"]), "· filters", json.dumps(q.get("where", {})))
            show_conditions(answer["definition"])
    if not delta["same"]["measure"]:
        print("Different measures · compare agreement within each reading. Raw values can mean different things.")

    def members(label, ids):
        if ids:
            print(" ", label, len(ids), "·", ", ".join(ids[:8]) + (" …" if len(ids) > 8 else ""))

    members("Roster added", delta["added"])
    members("Roster removed", delta["removed"])
    if "eligibility" in delta:
        for label, counts in zip(("Before", "After"), delta["eligibility"]["counts"]):
            print(label, end=" · ")
            show_eligibility(counts)
        for change in delta["eligibility"]["transitions"]:
            members("Eligibility " + change["before"] + " → " + change["after"], change["ids"])
        print("Agreement and resolution transitions cover cases eligible under both rules.")
    if delta["scope"]:
        print("Outside the counts · changed groups", ", ".join(delta["scope"]))
    for pair in delta["pairs"]:
        before, after = pair["before"], pair["after"]
        print(pair["left"], "vs", pair["right"], end=" · ")
        if before is None or after is None:
            p = before or after
            print("added pair" if before is None else "removed pair", "·", p["changed"], "differ ·",
                  p["same"], "agree ·", p["unresolved"], "unresolved")
            members("Disagreement", p["changed_ids"])
            continue
        print("disagree", before["changed"], "→", after["changed"], "· agree", before["same"], "→", after["same"],
              "· unresolved", before["unresolved"], "→", after["unresolved"])
        if not delta["same"]["measure"]:
            print("  Disagree under both measures", len(pair["both_different"]))
        for key, label in (("entered", "Newly eligible"), ("left_eligible", "No longer eligible")):
            for state, ids in pair.get(key, {}).items():
                members(label + " · " + state, ids)
        for key, label in (("became_different", "Agreement → disagreement"), ("became_equal", "Disagreement → agreement"),
                           ("gained", "Newly resolved"), ("lost", "Newly unresolved")):
            members(label, pair[key])
    if "case" in report:
        show_case(report, report["case"])
    else:
        label = "Cases with different readings or membership"
        if "eligibility" in delta:
            label = "Cases with different readings, eligibility fields or membership"
        members(label, list(delta["details"]))
        print("Use --case ID for both readings, including unchanged cases.")
    print("Use --json for all memberships. Source truth and interpretation unchecked.")


def show_lookup(report):
    data, scope = report["lookup"], report["scope"]
    item = data["observation"]
    local = scope["binding"] == "journal"
    saved = report.get("answer")
    if saved:
        print("Received answer" if saved["received"] else "Saved answer", saved["name"])
        show(saved["verified"])
    print(scope["project"], "· input", scope["input"], "· inventory", data["revision"])
    if local:
        print("Journal head", scope["source_id"])
    print(item, "·", data.get("source", "absent from inventory · named in a requirement"))
    if data["present"]:
        root = data["routes"]["nodes"][item]
        if root["mode"] in ("gap", "opaque"):
            print("Source boundary", root["mode"], root.get("gaps", {}))
    if "evidence" in data:
        print("Recorded evidence", json.dumps(data["evidence"], ensure_ascii=False))
    print("Direct links", data["occurrences"], "· referring records", len(data["references"]), "· positions start at 0")
    for ref in data["references"][:6]:
        for hit in ref["matches"][:4]:
            print(" ", ref["id"], f'link[{hit["position"]}]', *hit["link"])
    if len(data["references"]) > 6 or any(len(r["matches"]) > 4 for r in data["references"][:6]):
        print("  Showing up to six records and four links each. Use --json for all direct references.")

    paths = {}
    for name, study in data["studies"].items():
        matches = study["matches"]
        print(name, "·", study.get("measure", study.get("group")), "·", study["title"])
        if saved:
            for field, label in (("rule", "Rule"), ("where", "Filter"), ("expected", "Expected")):
                if study.get(field):
                    print(" ", label, json.dumps(study[field], ensure_ascii=False))
            if "assumptions" in study:
                print(" ", study["assumptions"])
        if study.get("withheld_count"):
            print("  Hypothetical view ·", study["withheld_count"], "withheld ·", study["view_sha256"])
            print("  Links and paths describe the intact inventory. The rule uses only visible evidence.")
            if study["withheld_origins"]:
                print("  Withheld origins", ", ".join(study["withheld_origins"]))
            if study["withheld"]:
                print("  This record is withheld.")
        if "group_by" in study:
            print("  Grouped by", ", ".join(study["group_by"]))
        if "matches_rule" in study:
            print(" ", measure_label(dict(measure=study["measure"], matches=study["matches_rule"])))
            users = study.get("consulted_by", [])
            print("  Cases consulting this linked field", len(users), "·", ", ".join(users[:8]) or "none",
                  "…" if len(users) > 8 else "")
        if "repeats" in study or "same_as" in study:
            print(" ", measure_label(study))
        unit = "direct case or requirement matches" if study["operation"] == "support" else "matching records"
        print("  Roster size", study["roster_size"], "·", unit, str(len(matches)) + (" (first 8 shown)" if len(matches) > 8 else ""))
        if study.get("dependencies"):
            direct = {hit["case"] for hit in matches}
            links = [link for link in study["dependencies"] if link["id"] not in direct]
            if links:
                print("  Other records reached by a dependency path ·", len(links), "· no withdrawal inferred")
            for link in links[:4]:
                paths[link["id"]] = None
                print("   ", link["role"], link["id"] + (" · withheld" if link.get("withheld") else ""))
        if "declared_routes" in study:
            print("  Lookup follows all dependencies. The question separately checks", study["declared_routes"])
        if "counts" in study:
            print("  Whole roster ·", study["counts"])
        if "eligibility" in study:
            show_conditions(study)
            show_eligibility(study["eligibility"])
        for hit in matches[:8]:
            if "before" in hit:
                print(" ", hit["case"], "·", describe(hit["before"]))
                if "gap" not in hit:
                    print("    Case record itself ·", hit["source"])
                elif hit["gap"] is not None:
                    print("    Requirement already unresolved ·", hit["gap"])
                else:
                    print("    Without this input (hypothetical) ·", hit["change"], "·", describe(hit["without"]))
                    if hit["change"] == "gained":
                        print("    Losing evidence can hide a disagreement.")
                continue
            row = hit["record"]
            label = {"source": "record itself", "reached": "dependency", "unreached": "direct reference only",
                     "blocked": "direct link, path blocked"}[hit["path"]]
            value = row["gap"] if "gap" in row else json.dumps(row["value"], ensure_ascii=False)
            print(" ", hit["case"], "·", label, "·", row["id"], "·", value)
            if hit["path"] != "reached" or len(paths) >= 6:
                print("   ", data["routes"]["nodes"][row["id"]]["source"])
            show_match(row, study.get("linked"))
            if "declared_path" in hit:
                print("    Declared route ·", hit["declared_path"])
            if hit["path"] == "reached":
                paths[row["id"]] = None
            if "arm" in hit:
                print("   ", hit["arm"], "·", hit["occurrences"], "in slot ·",
                      ", ".join(f'{p["left"]}/{p["right"]} {p["state"]}' for p in hit["pairs"]))
                if hit["arm"] in study.get("when", {}):
                    show_context(row, study["when"][hit["arm"]], False)
            else:
                print("   ", describe(hit))
                if "repeats" in hit:
                    show_repeats(hit["repeats"])
                if "group" in hit:
                    print("    Group", hit.get("unassigned") or json.dumps(hit["group"], ensure_ascii=False))
                if local and "context" in row:
                    show_context(row, [k for k in ("pick", "alternative") if k in row["context"]], True)
        if matches or study.get("dependencies"):
            if study.get("consulted_by"):
                case = study["consulted_by"][0]
            elif matches:
                case = next((hit["case"] for hit in matches if hit.get("state") == "unexpected"), matches[0]["case"])
            else:
                case = study["dependencies"][0]["cases"][0]
            focus = "--case=" + shlex.quote(case)
            if not saved:
                target = " " + trace_options(scope) if local or name.startswith("global/") else " --input " + scope["input"]
                print("  Inspect with itl ask", name + target, focus)
            elif "legacy" not in saved["verified"]:
                print("  Inspect with itl questions challenge", saved_target(saved), "--template", focus)
                if not saved["received"]:
                    options = " --right-pin SHA256" if saved["verified"]["pinned"] else ""
                    if saved["supplied_inventory"]:
                        options += " --right-inventory FILE"
                    print("  To check for changed inputs, run itl questions compare EARLIER",
                          saved["name"] + options, focus, "--upstream")
    if paths:
        show_routes(route_detail(data["routes"], paths))
    if not data["studies"]:
        print("No maintained case studies on this input. Use --question SCOPE/NAME for a catalog definition.")
    if not saved:
        print("For an earlier reading use itl questions where", shlex.quote(item), "--answer NAME")
        print("Find saved names with itl questions private.")
    for name, reason in report["skipped"].items():
        print("Skipped", name, "·", reason)
    for error in report["errors"]:
        print(error, file=sys.stderr)
    print("Use --json for every match and link. A reference alone establishes neither delivery nor influence.")


def show_restorations(result):
    trials = result["trials"]
    print("Return one withheld record at a time. All other withdrawals stay in place.")
    print(len(trials), "records ·", sum(len(t["cases"]) for t in trials), "case and record pairs ·",
          len(result["roster"]), "of", result["total"], "cases use these records")
    print("Restored answers match the intact reading. Provisional gains lack that support.")
    if result["record"] is not None:
        trial, = trials
        key = trial["restore"]
        if not trial["cases"]:
            print(key, "· unused by the saved group")
            return
        if "gap" in trial:
            print(key, "· still a gap ·", trial["gap"], "·", result["gap_sources"].get(key, "no source"))
        else:
            print(key, "·", result["citations"][key]["source"], "·", trial["counts"])
        for hit in trial["cases"]:
            row = result["cases"][hit["case"]]
            print(hit["case"], "·", hit["change"], "·", row["current"]["source"])
            print("  Saved ·", describe(row["current"]))
            print("  After returning", key, "·", describe(hit["after"]))
            print("  Intact ·", describe(row["intact"]))
            show_citations(result, row["intact"])
        return

    unused = sum(not t["cases"] for t in trials)
    gaps = sum("gap" in t for t in trials)
    if unused or gaps:
        print(unused, "unused by this group ·", gaps, "still gaps on return")
    summary = result["summary"]
    print("Distinct cases across trials ·", summary["distinct_cases"])
    print("Most intact answers restored by one record", summary["most_restored"],
          "· records reaching it", len(summary["leaders"]))
    print("Records costing an answer", len(summary["with_loss"]), "· also restoring one", len(summary["mixed"]),
          "· records producing provisional gains", len(summary["with_provisional"]))
    examples = dict.fromkeys(summary["leaders"][:4] + summary["mixed"][:2] +
                             summary["with_loss"][:1] + summary["with_provisional"][:2])
    by_id = {t["restore"]: t for t in trials if t["restore"] in examples}
    for key in examples:
        print(" ", key, "·", result["citations"][key]["source"])
        for change in ("restored", "lost", "provisional"):
            keys = [hit["case"] for hit in by_id[key]["cases"] if hit["change"] == change]
            if keys:
                print("   ", change, len(keys), "·", ", ".join(keys[:8]) + (" …" if len(keys) > 8 else ""))
    print("Use --id ID for one return with reasons and sources, or --restore-each --json for every trial.")


def show_recovery(report):
    answer, result = report["answer"], report["recovery"]
    show(answer["verified"])
    show_question("Saved", answer["definition"], {})
    print("Hypothetical withdrawal", withdrawal_label(result["view"]), "· view", result["view_sha256"])
    print("Using the intact inventory, including withheld values. No records changed.")
    if answer["definition"]["rule"]["type"] != "all":
        print("In an initialized worktree, test completeness with the same withdrawal and a fresh private draft.")
        print("  itl questions fields", saved_target(answer, named=True),
              support_flag(answer["definition"]["group"]), "--complete --draft global/complete trial")
        print("  itl questions challenge", saved_target(answer), "--draft global/complete trial --save lists")
    if "trials" in result:
        show_restorations(result)
        return
    print(len(result["roster"]), "of", report["total"], "cases ·",
          " · ".join(f"{k.replace('_', ' ')} {v}" for k, v in result["counts"].items()))
    print("Minimum additional records per case, with all other withdrawals still in place.")
    keys = result["roster"]
    if len(keys) > 8:
        examples = {}
        for key in keys:
            examples.setdefault(result["cases"][key]["status"], key)
        keys = list(dict.fromkeys([*examples.values(), *keys[:8]]))[:8]
    for key in keys:
        row = result["cases"][key]
        intact, current = row["intact"], row["current"]
        print(key, "·", row["status"].replace("_", " "), "· minimum",
              row["minimum"] if row["minimum"] is not None else "unavailable")
        print("  Saved ·", describe({k: v for k, v in current.items() if k != "gaps"}))
        print("  Intact ·", describe(intact))
        if row["minimum"] is not None:
            print(" ", row["unit"], "· required", row["target"], "· already visible", row["have"])
            if row["restore"]:
                print("  One minimum set ·", ", ".join(row["restore"]))
                print("  Checked after restoring just this set ·", describe(row["after"]))
                options = row["options"]
                if len(options) > row["minimum"] or any(len(group) > 1 for group in options):
                    if row["minimum"] == 1 and sum(map(len, options)) <= 8:
                        others = [k for group in options for k in group if k != row["restore"][0]]
                        print("  Equally sufficient alone ·", ", ".join(others))
                    else:
                        print("  Alternatives in --json · take one ID per chosen group · groups needed", row["minimum"])
        elif row["status"] == "masked_conflict":
            print("  The withdrawal hid a conflict. The intact evidence does not support the saved conclusion.")
        if len(keys) == 1:
            print("  Case record", intact["source"])
            for item in intact["inputs"]:
                if item in intact["gaps"]:
                    print("  Gap", item, "·", intact["gaps"][item], "·", result["gap_sources"].get(item, "no source"))
                    continue
                ref = result["citations"][item]
                origin = origin_label(ref)
                print("  Withheld" if item in current["gaps"] else "  Visible", item, "·", ref["value"],
                      "·", ref["source"] + (" · origin " + origin if origin else ""))
    print("Use --case ID for one case with sources, or --json for the complete calculation.")
    print("Use --restore-each for the most answers restored by one record and any losses, or --id ID for one return.")


def show_preview(data):
    print(data["cases"], "observed cases · missing per arm", json.dumps(data["missing"]),
          "· excluded observations", data["excluded"], "· unknown keys or filters", data["unknown"])
    if "eligibility" in data:
        show_eligibility(data["eligibility"])
        print("Among eligible cases · missing per arm", json.dumps(data["eligible_missing"]))
    for key, note in data.get("project_notes", {}).items():
        print("Project note for", json.dumps(key), "·", note)
    if data["duplicates"]:
        print(data["duplicates"], "cases with duplicate readings. Check for another --by key or --where filter.")
        for field in data.get("distinct_fields", [])[:3]:
            print(" ", json.dumps(field), "distinguishes records in one duplicate case with a match on both arms.")
            if field.isprintable() and data["kind"].isprintable():
                key = shlex.quote(field)
                print("  Inspect --values", shlex.quote(data["kind"]), key, "then consider --where", key,
                      "JSON to keep one value or --by", key, "to keep separate cases.")
    if data["cases"] in data["missing"].values():
        print("One arm is absent throughout. Check the labels with --values KIND ARM_FIELD.")
        print("If a filter applies to one arm only, use --when ARM FIELD JSON in place of --where FIELD JSON.")


def fields_target(scope):
    if "answer" in scope:
        return saved_target(scope["answer"], named=True)
    return "--project " + scope["project"] + " --input " + scope["input"]


def draft_flag(scope):
    return "--draft SCOPE/NAME TRIAL" if "answer" in scope else "--draft NAME TRIAL"


def show_exploration(scope):
    if "answer" not in scope:
        return
    answer = scope["answer"]
    show(answer["verified"])
    if scope["binding"] == "journal":
        print("Saved journal head", scope["source_id"])
    else:
        print("For current field and group notes in the project checkout, run itl questions inspect --project",
              scope["project"])
        print("  Compare the configured pin for", scope["input"], "with", scope["expected"],
              "· notes are outside the saved answer")
    if scope.get("sweep"):
        print("Using the starting view before individual trials.")
    if scope.get("withheld"):
        print("Hypothetical view ·", scope["withheld"], "withheld ·", scope["view_sha256"])
        print("Only support groups are available. Value counts exclude withheld records.")
    else:
        print("Exploring the entire checked inventory, before question filters.")
    if "key" in answer:
        print("For a challenge keep the", answer["operation"], "case key", json.dumps(answer["key"]))
    if answer["operation"] in ("trace", "references", "overview"):
        print("See the original reading with itl questions verify", saved_target(answer), "--show")


def show_record(detail, scope):
    row = detail["record"]
    print(scope["project"], "· input", scope["input"], "· checked inventory", detail["revision"])
    print(json.dumps(row["id"]), "·", json.dumps(row["kind"]), "·", row["mode"], "·", json.dumps(row["source"]))
    for key, value in islice(row["facts"].items(), 32):
        text = encode(value).decode()
        print(" ", json.dumps(key), "·", text if len(text) <= 160 else "[long value · see --json]")
    for key, gap in islice(row["gaps"].items(), 12):
        print(" ", json.dumps(key), "· gap ·", json.dumps(gap))
    print(len(row["links"]), "direct links · positions start at 0")
    for i, link in enumerate(row["links"][:12]):
        parent = detail["sources"][link[1]]
        print(f"  link[{i}]", json.dumps(link), "·", parent["mode"], "·", json.dumps(parent["source"]))
    if len(row["facts"]) > 32 or len(row["gaps"]) > 12 or len(row["links"]) > 12:
        print("Showing at most 32 facts, 12 gaps and 12 links. Use --json for the full record.")
    print("Use --id with a linked record to inspect it. A citation alone does not establish source contents.")
    print("Use --values KIND FIELD for counts or --template KIND FIELD --expect JSON for a new question.")
    print("Add --where FIELD JSON to filter, --group-by FIELD to group and", draft_flag(scope), "to keep it.")


def show_values(report):
    scope, table = report["scope"], report["discovery"]
    print(scope["project"], "· input", scope["input"], "· checked inventory", table["revision"])
    print(json.dumps(table["kind"]), "·", table["records"], "observations · filters", json.dumps(table["where"]))
    print("Selected", table["selected"], "· excluded", table["excluded"], "· unknown filters", table["unknown"])
    values = table["values"]
    print(json.dumps(table["field"]), "·", len(values), "distinct values ·", table["gaps"], "selected without a value")
    if "project_note" in table:
        print("Project note ·", table["project_note"])
    for item in values[:12]:
        value = encode(item["value"]).decode()
        print(" ", value if len(value) <= 120 else "[long value · see --json]",
              "·", item["count"], "· first ID", json.dumps(item["first"]))
    if len(values) > 12:
        print("Showing the first 12 distinct values. Use --json for all values.")
    if table["first_gap"]:
        print("First gap", json.dumps(table["first_gap"]))
    print("""Use --where FIELD JSON to filter, e.g. --where stage '"test"'. For --pair use plain arm names.""")
    print("To select a whole case by one arm and keep its partner, use --when ARM FIELD JSON with --pair.")
    print("These are observation counts. Check the case key before comparing pairs.")


def support_flag(group):
    if not group.isprintable():
        return "[see --json]"
    return ("--support=" if group.startswith("-") else "--support ") + shlex.quote(group)


def show_plan(plan, scope):
    print("Support group", json.dumps(plan["group"]), "· checked inventory", plan["revision"])
    if "project_note" in plan:
        print("Project note ·", plan["project_note"])
    print(plan["cases"], "planned cases ·", plan["excluded"], "excluded ·", plan["empty"], "empty")
    widths = plan["widths"]
    if widths:
        print("IDs per case → case count ·", ", ".join(f'{r["inputs"]} → {r["cases"]}' for r in widths[:12]),
              "…" if len(widths) > 12 else "")
    print(plan["slots"], "slots ·", plan["distinct"], "distinct required IDs ·", plan["gaps"], "without values")
    if "withheld" in plan:
        print("Counted separately ·", plan["withheld"], "distinct required IDs withheld in this group")
    if gap := plan["first_gap"]:
        print("  First gap", json.dumps(gap["id"]), "in", json.dumps(gap["case"]), "·", json.dumps(gap["reason"]),
              "·", json.dumps(gap["source"]) if gap["source"] else "no record")
    print(plan["origins"], "distinct named origins among values ·", plan["unidentified"], "values without an origin")
    print("Values across all cases, counting each required ID once. No rule applied.")
    for item in plan["values"][:8]:
        value = encode(item["value"]).decode()
        print(" ", value if len(value) <= 100 else "[long value]", "·", item["count"], "IDs across the group")
    print("Use --json for all", len(plan["values"]), "distinct values with example IDs and cases.")
    print("Add --complete for every record, --agreement N for N origins with no conflict,")
    print("or --threshold N YES NO to count at least N votes for YES. Use exact string labels.")
    print("Name the two results with --outcomes MET BELOW to compare with an existing rule.")
    if len(plan["values"]) == 2 and plan["group"].isprintable():
        choices = [v["value"] for v in plan["values"]]
        if all(isinstance(v, str) and v.isprintable() and v.strip()
               and not v.startswith("-") and len(v) <= 50 for v in choices):
            print("To count", json.dumps(choices[0]), "per case, replace N with a positive integer in")
            print("  itl questions fields", fields_target(scope), support_flag(plan["group"]),
                  "--threshold N", shlex.join(choices), draft_flag(scope))
    print("Add", draft_flag(scope), "to save the question privately.")
    print("Choose a new question name." +
          (" Include its scope." if "answer" in scope else " Omit the project prefix."))
    print("To edit an existing question, use itl questions copy SCOPE/NAME TRIAL.")


def show_support_rule(review):
    rule = review["rule"]
    print("Question only · no cases evaluated yet.")
    print("Group", json.dumps(review["group"]), "· rule", json.dumps(rule))
    if "project_note" in review:
        print("Project note ·", review["project_note"])
    if rule["type"] == "threshold":
        if review["unseen"]:
            print("Check spelling · choices never observed", json.dumps(review["unseen"]))
        if review["unrecognized"]:
            print("Check the two choice labels.", review["unrecognized"], "values will count as gaps.")
            for example in review["examples"]:
                value = encode(example).decode()
                print("  Unrecognized", value if len(value) <= 100 else "[long value · inspect --support GROUP]")
    if rule["type"] == "agreement" and rule["minimum"] > review["origins"]:
        print("Too few named origins in this group for agreement anywhere. Check origin attribution.")
    elif review["maximum"] and rule.get("minimum", 0) > review["maximum"]:
        print("The minimum exceeds every case size. Check the group and rule before interpreting this result.")
    print("Review the group and assumptions. Add public examples before adoption.")


def show_fields(report):
    scope = report["scope"]
    print(scope["project"], "· input", scope["input"], "· checked inventory", scope["expected"])
    if "other_inputs" in scope:
        print("Other --input names ·", ", ".join(scope["other_inputs"]))
        print("If two inputs cover the same kinds of records, repeat --by for the fields that identify one case.")
        print("Save one answer per input. Use itl questions compare LEFT RIGHT --cross to test both questions on both inputs.")
    print("Field counts cover non-null values and recorded gaps, before applying any question.")
    cases = report["fields"].get("case", {}) if scope["binding"] != "journal" else {}
    if cases.get("support_groups"):
        print("Inspect planned evidence with --support GROUP (can reveal private values and IDs).")
        for group, stats in cases["support_groups"].items():
            if stats["records"] != cases["records"]:
                print(" ", json.dumps(group), "· unavailable · named on", stats["records"], "of", cases["records"], "cases")
            else:
                print(" ", support_flag(group), "· named on all", cases["records"], "cases")
            if "project_note" in stats:
                print("    Project note ·", stats["project_note"])
        print("Inspect --support GROUP first. Choose ONE rule for a draft.")
        print("Use --complete for every ID or --agreement N for N origins with no conflicting value.")
        print("For a count per case, add --threshold N YES NO", draft_flag(scope))
        print("YES and NO are the two exact values, e.g. --threshold 2 accept reject. Count the first value.")
        if scope.get("withheld"):
            return
        if "answer" in scope and scope["answer"]["operation"] == "support" and "legacy" not in scope["answer"]["verified"]:
            print("Group single withdrawals with itl questions impact", saved_target(scope["answer"]),
                  "--group-by FIELD or --by-link RELATION. Choose from the case fields and links below.")
        print("Use --matches only for a single link per observation.")
    print("Inspect one observation and its direct sources with --id RECORD (can reveal private fields).")
    for kind, data in report["fields"].items():
        print(json.dumps(kind), "·", data["records"], "record" if data["records"] == 1 else "records")
        for key, stats in data["fields"].items():
            print(" ", json.dumps(key), "·", stats["present"], "present ·", stats["gaps"], "gaps")
            if "project_note" in stats:
                print("    Project note ·", stats["project_note"])
        for group in data["links"]:
            label = group["label"]
            print("  --matches", group["relation"], shlex.quote(label) if label.isprintable() else "[see --json]",
                  "FIELD ·", group["occurrences"],
                  "occurrences in", group["records"], "records ·", group["multiple"], "with multiple matches")
    print("Compare two fields on the same record with --template KIND FIELD --same-as OTHER_FIELD.")
    if cases.get("support_groups"):
        print("For other observations use --template KIND FIELD or --values KIND FIELD.")
        print("Add", draft_flag(scope), "to start privately.")
        return
    print("Inspect one field with --values KIND FIELD (can reveal private values and IDs).")
    print("Compare two arms with --template KIND FIELD --by KEY --pair ARM_FIELD LEFT RIGHT [--also FIELD].")
    print("FIELD is the outcome to compare. Check exact arm names with --values KIND ARM_FIELD.")
    print("Example · --template job passed --by task --pair trial before after --when before cached true")
    print("Repeat --by for a combined case key. Use plain arm names and JSON filters, e.g. --where stage '\"test\"'.")
    print("Keep the partner with --when ARM FIELD JSON. To select by a measured outcome, put that arm first.")
    print("Count outcomes with --template KIND FIELD --expect JSON. Add --by KEY for each field identifying a case.")
    print("Test agreement across all records per case with --template KIND FIELD --by KEY --repeats.")
    print("To compare values, use --template KIND FIELD with a --matches line above. Replace its FIELD with"
          " the field on the earlier record.")
    print("Filter with --where FIELD JSON and group with --group-by FIELD. Repeat for multiple fields.")
    print("Add", draft_flag(scope), "to start privately, even with an empty catalog.")
    print("Keep private labels and values out of shared declarations. No source truth or influence checked.")


def show_private(report):
    print("Private to this worktree · saved labels only · no answers replayed")
    if "omitted" in report:
        print("By file modification time · omitted", report["omitted"], "older answers")
    for row in report["drafts"]:
        print("Draft", row["question"], "--draft", row["draft"], "·", json.dumps(row["title"]))
        print(" ", row["file"])
    taken = {r["draft"] for r in report["drafts"]}
    trial = "revisit"
    for i in range(2, len(taken) + 2):
        if trial not in taken:
            break
        trial = f"revisit-{i}"
    for row in report["answers"]:
        source = ("journal " + row["journal_head"][:12] if "journal_head" in row
                  else row["project"] + " --input " + row["input"])
        labels = [source, row["question"], row["operation"]]
        if "measure" in row:
            labels.insert(0, "measure " + json.dumps(row["measure"]))
        if "same_as" in row:
            labels.insert(1, "same as " + json.dumps(row["same_as"]))
        if "rule" in row:
            labels.append(row["rule"])
        for key, option in row["options"].items():
            label = "--" + key.replace("_", "-")
            if isinstance(option, dict):
                label += " " + json.dumps(option["first"])
                if option["count"] > 1:
                    label += f' (+{option["count"] - 1})'
            elif option is not True:
                label += " " + json.dumps(option)
            labels.append(label)
        if "draft" in row:
            labels.append("draft " + row["draft"] + " (" + row["draft_status"] + ")")
        if "challenge_sha256" in row:
            labels.append("challenge of " + row["challenge_sha256"][:12])
        if "inventory_answer_sha256" in row:
            labels.append("input from answer " + row["inventory_answer_sha256"][:12])
        print("Answer", row["name"], "·", " · ".join(labels))
        print(" ", json.dumps(row["title"]), "· inventory", row["revision"][:12])
        if row["operation"] in ("patterns", "frequency", "support"):
            print("  itl questions resume", row["name"], "--draft", trial)
        if row["operation"] == "support":
            print("  itl questions impact", row["name"], "[--id ID | [--by-origin] [--case ID]]")
            if "without" in row["options"] or "without_origin" in row["options"]:
                print("  itl questions recovery", row["name"], "--restore-each")
    for error in report["errors"]:
        print(error, file=sys.stderr)
    if not report["answers"] and not report["drafts"]:
        print("No readable private work here. Use itl ask SCOPE/NAME --save NAME to save an answer.")
    if report["answers"]:
        print("Recheck with itl questions verify NAME --show. Keep an independent answer pin for --pin.")
        print("To copy just the saved answer for review use itl questions verify NAME --export FILE.")
        if len(report["answers"]) > 1:
            print("Find cases with changed inputs using itl questions compare LEFT RIGHT --upstream.")
        print("Find references in a saved study with itl questions where ID --answer NAME.")
        print("Explore the original input with itl questions fields --answer NAME.")
        print("Ask a separate question with itl ask SCOPE/NAME --answer NAME.")
        if sum(a["operation"] == "support" for a in report["answers"]) >= 2:
            print("Compare further losses with itl questions compare LEFT RIGHT --withdraw-each or --id ID.")
        print("Resume creates a new private draft. Choose a fresh lowercase name after --draft.")
        if report["drafts"]:
            print("Test a draft on the saved view with itl questions challenge NAME --draft SCOPE/NAME TRIAL --save NEW.")
            print("If the input moved, add --inventory FILE for the original evidence.")


def show_resumed(report):
    check = report["resumed"]
    show(check)
    print("New private draft", report["created"])
    print("Review the title, assumptions and examples. Calculation overrides are now in the declaration.")
    question, trial = report["question"], report["draft"]
    if report["received"] or question != check["question"]:
        print("Check the input name, roster, fields and any comparison pairs against the destination project.")
    if report["previous_view"]:
        print("No hypothetical view carried over. Previous options",
              ", ".join("--" + k.replace("_", "-") for k in report["previous_view"]))
    if report["previous_input"] != report["input"]:
        print("Earlier input", report["previous_input"], "· draft selects", report["input"])
    target = []
    if question.startswith("global/"):
        if report["received"]:
            target = ["--project", "PROJECT"]
        else:
            target = ["--local"] if report["journal"] else ["--project", check["project"]]
    print("Try on current evidence with a fresh save name")
    print("  itl ask", question, "--draft", trial, *target, "--save next")
    if question.split("/")[0] in ("global", check["project"]):
        base = replay_options(report["name"], received=report["received"], pinned=check["pinned"],
                              inventory=report["supplied_inventory"])
        print("Keep the old view with itl questions challenge", base, "--draft", question, trial, "--save alternative")
    if report["name"] and question == check["question"]:
        option = " --left-pin SHA256" if check["pinned"] else ""
        if report["supplied_inventory"]:
            option += " --left-inventory FILE"
        print("  itl questions compare", report["name"], "next" + option)
    print("Review the proposed change with itl questions diff", question, trial)


def show_notes(item):
    groups, fields = item.get("group_notes"), item.get("field_notes")
    if not groups and not fields:
        return
    print("  Current manifest notes · configured inventory pin", item["expected"] or "none")
    for group, text in (groups or {}).items():
        print("   Group", json.dumps(group), "·", text)
    for kind, notes in (fields or {}).items():
        for field, text in notes.items():
            print("   Field", json.dumps(kind), json.dumps(field), "·", text)


def show(report, *, root=None, replayed=False):
    if "roster" in report:
        show_roster(report)
        return
    if "example_file" in report:
        name = report["question"]
        print(name, "·", "private draft " + report["draft"] if report["draft"] else "maintained question",
              "·", report["example_file"])
        print("Fixture", report["project"], report["input"], report["inventory_sha256"])
        if report["default_input"] != report["input"]:
            print("The question normally uses", report["default_input"])
        if report["view"]:
            print("Hypothetical withdrawal", json.dumps(report["view"]))
        for item in report["results"]:
            print(item["case"], "·", item["status"])
            if item["status"] != "ok":
                print("  expected", json.dumps(item["expected"]))
                print("  actual", json.dumps(item["actual"]) if item["actual"] is not None else "outside roster")
            else:
                case = item["actual"]
                if "pairs" in case:
                    print(" ", case["eligibility"], *(" · " + a + " → " + b + " " + state
                                                       for a, b, state in case["pairs"]))
                else:
                    print(" ", describe(case))
        print("Only these examples checked · original sources and interpretation unchecked")
        return
    if "drafts" in report:
        show_private(report)
        return
    if "resumed" in report:
        show_resumed(report)
        return
    if "scope" in report:
        show_exploration(report["scope"])
    if "detail" in report:
        show_record(report["detail"], report["scope"])
        return
    if "created" in report:
        scope = report["scope"]
        source = " --local --at " + scope["source_id"] if scope["binding"] == "journal" else ""
        print("Private draft", report["created"])
        if "support" in report:
            show_support_rule(report["support"])
        elif "preview" in report:
            show_preview(report["preview"])
            print("Review question.by, arms and filters. Use --also FIELD when creating a pair to enable --measure FIELD.")
        else:
            print("Use question.where for filters. Set context and group_by to lists of fields for a breakdown.")
        if "answer" in scope:
            if scope["answer"]["comparable"]:
                print("Try itl questions challenge", saved_target(scope["answer"]),
                      "--draft", report["question"], report["trial"], "--save alternative")
            else:
                print("This is a separate question. A challenge needs a compatible operation and case key.")
            print("Ask on the original input with itl ask", report["question"], "--draft", report["trial"],
                  fields_target(scope), "--save fresh")
        else:
            print("Try itl ask", report["question"] + source, "--draft", report["trial"], "--save first")
        if "other_inputs" in scope:
            print("Check for matching cases with itl questions fields --project", scope["project"],
                  "--input", scope["other_inputs"][0])
            print("Ask with --input NAME --save second, then try itl questions compare first second.")
        print("Review a new declaration with itl questions diff", report["question"], report["trial"])
        if scope["binding"] == "fixture" and "answer" not in scope:
            print("Add --check CASE for each public example. This proposes separate checks even if examples is empty.")
        else:
            print("Review assumptions and add approved case IDs to examples in the draft before sharing.")
        return
    if "discovery" in report:
        show_values(report)
        return
    if "support" in report:
        show_plan(report["support"], report["scope"])
        return
    if "fields" in report:
        show_fields(report)
        return
    if "recovery" in report:
        show_recovery(report)
        return
    if "answer" in report and ("impact" in report or "origin_impact" in report or "matches" in report):
        show_saved_impact(report)
        return
    if "lookup" in report:
        show_lookup(report)
        return
    if "verification" in report:
        show(report["verification"])
        if "readings" in report:
            show_verified_case(report)
            return
        print(report["definition"])
        show(report["report"], replayed=True)
        if report["report"]["operation"] in ("frequency", "patterns", "support") and "legacy" not in report["verification"]:
            print("Try itl questions challenge with the same answer and --template, then --with QUESTION.json.")
            print("In a worktree, use --draft SCOPE/NAME TRIAL --save NEW to keep the alternative.")
            if report["report"]["operation"] == "support":
                print("Use itl questions impact with the same answer to test one further loss at a time.")
        return
    if "comparison" in report or "crossed" in report:
        delta = report.get("comparison")
        if delta and not any(k in report for k in ("case", "trial", "upstream", "saved")):
            print("Use --roster for cases grouped by both readings, including reasons.")
        if "proposal" in report:
            show_challenge(report)
        else:
            sizes = ["· roster sizes", *delta["sizes"]] if delta else []
            print("Replayed", *(a["name"] for a in report["answers"]), *sizes)
            print("Left", report["answers"][0]["question"], "· right", report["answers"][1]["question"])
        for i, answer in enumerate(report["answers"]):
            if "verified" not in answer:
                continue
            if "journal_head" in answer:
                print(answer["name"], "· journal head", answer["journal_head"])
            if answer["verified"]["pinned"]:
                print(answer["name"], "· answer pin matched")
            reference = answer["verified"].get("challenge_sha256")
            if reference:
                other = report["answers"][1 - i]
                if other.get("verified", {}).get("sha256") == reference:
                    print(answer["name"], "· challenge reference matches", other["name"])
                else:
                    print(answer["name"], "· challenged answer reference", reference)
            if not answer["verified"]["same_implementation"]:
                print(answer["name"], "· replayed with a different implementation")
            if "legacy" in answer["verified"]:
                print(answer["name"], "·", answer["verified"]["legacy"])
        first, second = report["answers"]
        if first["definition"].get("group") != second["definition"].get("group"):
            print("For current group notes in the project checkout, run itl questions inspect --project",
                  first["project"])
        if "crossed" in report:
            show_crossed(report)
            return
        if "views" in delta and "proposal" not in report:
            left, right = delta["views"]
            if left != right:
                for label, view in zip(("Left", "Right"), delta["views"]):
                    print(label, "· withheld", withdrawal_label(view) if view["without"] else "none")
            elif left["without"]:
                print("Still withheld in both ·", withdrawal_label(left))
        if "trial" in report:
            trial = report["trial"]
            print("Hypothetical withdrawal", trial["without"], "·", trial["source"])
            for item in trial["cases"]:
                print(item["case"])
                for side, reading in zip(("Left", "Right"), item["readings"]):
                    after = reading["after"]
                    print(" ", side, reading["question"], "·", describe(reading["before"]), "→",
                          describe(after) if after else "untested in this view")
            print("Each reading starts at its own baseline. Source truth and interpretation unchecked.")
            return
        fixed = delta["same"]
        if "without_origin" in fixed and "proposal" not in report:
            if fixed["without_origin"] and not fixed["withdrawal"]:
                print("Same origins, different ordered list of evidence IDs.")
        labels = {"withdrawal": "withheld IDs", "without_origin": "selected origins"}
        if "proposal" in report or "settings" in delta:
            labels["question"] = "declaration"
        changed = [labels.get(k, k) for k, v in fixed.items() if not v]
        print("Changed", ", ".join(changed) or "no inputs or settings")
        settings = delta.get("settings")
        if settings and not settings["calculation_fields"] and not fixed["question"]:
            print("Same settings for case readings after applying overrides. The declarations differ.")
        if (settings and settings["calculation_fields"] and "impact" not in delta
                and all("legacy" not in a["verified"] for a in report["answers"])
                and (not fixed["inventory"] or not fixed.get("withdrawal", True))):
            print("Try --cross to run each question on both evidence views.")
        if "routes" in delta:
            route_comparison(delta["routes"])
        if "upstream" in report:
            show_scan(report["upstream"])
        elif (not fixed["inventory"] or not fixed.get("withdrawal", True)) and "proposal" not in report:
            if "case" not in report:
                print("Try --upstream to find cases with changed inputs, even when readings agree.")
            elif "upstream" not in report["case"]:
                print("Try --upstream to check the recorded inputs behind both readings.")
        if "pairs" in delta:
            show_patterns(report)
            return
        tests = delta.get("thresholds")
        if tests:
            if "case" not in report:
                show_thresholds(tests)
                print("Raw states and outcome labels")
            elif "unavailable" in tests:
                show_thresholds(tests)
        if "case" in report:
            show_case(report, report["case"])
            print("Source truth and interpretation unchecked.")
            return
        if "flagged" in delta:
            show_frequency_comparison(delta)
            return
        print("Answerable under both", len(delta["both"]), "· neither", len(delta["neither"]),
              "· gained", len(delta["gained"]), "· lost", len(delta["lost"]))
        if (delta["gained"] and fixed["question"] and fixed["inventory"]
                and not delta["views"][0]["without"] and delta["views"][1]["without"]
                and report["answers"][1]["definition"]["rule"]["type"] == "agreement"):
            print("A gain after withdrawal can mean a conflict was hidden. Try --case", delta["gained"][0])
        if delta["different_values"]:
            print("Different values among cases answerable under both", len(delta["different_values"]),
                  "· try --case", delta["different_values"][0])
        print("Roster added", len(delta["added"]), "· removed", len(delta["removed"]),
              "· state or value changed", len(delta["changed"]), "· unchanged", len(delta["unchanged"]))
        show_uncertainty(delta)
        if "impact" in delta:
            show_joint(delta["impact"])
            if "trials" in delta["impact"] or "by_view" in delta["impact"]:
                print("Source truth and interpretation unchecked.")
                return
        elif fixed["inventory"] and fixed["population"] and "proposal" not in report:
            print("To compare further losses, add --withdraw-each or --id ID.")
        priority = dict.fromkeys(delta["lost"] + delta["gained"] + delta["changed"] + list(delta["details"]))
        for k in list(priority)[:10]:
            pair = delta["details"][k]
            print(k, "·", describe(pair["before"]), "→", describe(pair["after"]))
        print("Use --json for every difference and both definitions. Source truth and interpretation unchecked.")
        return
    if "catalog" in report:
        def here(path):
            return os.path.relpath(Path(root) / path) if root else path

        print("Find your drafts and saved answers with itl questions private.")
        if report["guide"]:
            print("Start at", here(report["guide"]))
        elif report["catalog"]:
            print("Run itl ask SCOPE/NAME. For a shared question add --project PROJECT or --local.")
        for key, value in report.get("paths", {}).items():
            print(key, value or "unavailable")
        for key, value in report.get("implementation", {}).items():
            print(key, value)
        for project, item in report["inputs"].items():
            source = here(item["file"]) if "file" in item else item["source_id"]
            print(project, "· --input", item["input"], "·", item["binding"], item.get("reason", source))
            show_notes(item)
        for q in report["catalog"]:
            print(f"{q['id']} · {q['operation']} · input {q['input']} · {q['title']}\n  {here(q['file'])}")
            for project in q.get("example_projects", ()):
                target = " --project " + project if q["scope"] == "global" else ""
                print("  Test examples with itl questions check", q["id"] + target)
        if not report["catalog"]:
            print("No questions here yet.", f'Follow {here(report["guide"])} to add one.' if report["guide"]
                  else "Run itl init to add a guide.")
            print("For your recorded runs try itl init --history.")
        elif any(q["id"] == "global/outcomes" for q in report["catalog"]):
            print("For your recorded runs try itl ask global/outcomes --local.")
            print("Have an invocation ID? Run itl questions where ID --local from here.")
        if report["projects"]:
            name = report["filter"] or report["projects"][0]
            print("Explore a checked input with itl questions fields --project", name)
            print("For another inventory add --input NAME. Choose --template or --support and add --draft to start privately.")
            print("Find a record across studies with itl questions where ID --project NAME [--input NAME].")
        print("Received an answer? Try itl questions fields --file ANSWER --pin SHA256 --inventory FILE.")
        for error in report["errors"]:
            print(error, file=sys.stderr)
        return
    if "checks" in report:
        print(report["question"], report["project"], "replayed", report["result_sha256"])
        if "legacy" in report:
            print(report["legacy"])
        print("Answer pin", "matched" if report["pinned"] else "not supplied",
              "· same implementation", report["same_implementation"])
        if "challenge_sha256" in report:
            print("Challenged answer", report["challenge_sha256"], "· reference only, replay it separately")
        if "inventory_answer_sha256" in report:
            print("Input from answer", report["inventory_answer_sha256"], "· reference only, replay it separately")
        if "journal_head" in report:
            print("Local journal projection matched at", report["journal_head"], "· interpretation unassessed")
        else:
            print("Original sources unchecked · interpretation unassessed")
        if "exported" in report:
            print("Copied the full saved answer ·", report["exported"]["bytes"], "bytes · review for private data")
            print("Keep the answer pin separately", report["sha256"])
            print("Replay needs separate access to the intact inventory", report["revision"])
            if report["exported"]["withdrawal"]:
                print("The withdrawal is hypothetical. A reader with the inventory can inspect withheld values.")
            print("itl questions verify --file ANSWER --pin", report["sha256"], "--inventory FILE --show")
        return
    target = None
    earlier = report.get("input_answer")
    if earlier:
        target = saved_target(earlier, named=True)
        show(earlier["verified"])
        print("New question on the original input before filters · separate from the earlier result")
    if report["origin"] == "draft":
        print(report["question"], "· private draft", report["draft"], report["definition_sha256"])
        if "maintained_sha256" in report:
            print("Maintained definition", report["file"], report["maintained_sha256"])
        else:
            print("Proposed path", report["file"], "· no maintained definition cited")
    else:
        print(report["question"], "· definition", report["file"], report["definition_sha256"])
    for r in report["results"]:
        if r.get("binding") == "journal":
            print("Journal head", r["source_id"], "· inventory", r["expected"])
        elif r["expected"] is not None:
            print(r["project"], "· input", r.get("input", "default"), "·", r["status"], "·", r["expected"])
        else:
            print(r["project"], "· input", r.get("input", "default"), "·", r["status"])
        if r["status"] != "ok":
            print(r["error"])
        elif "distribution" in r:
            show_frequency(r, report.get("focus"), replayed=replayed, target=target)
            if (not replayed and not earlier and report["origin"] == "draft" and r["binding"] == "fixture"
                    and not report.get("focus") and not r["arguments"]):
                suggest_examples(report, r)
        elif "view" in r:
            show_support(r, report.get("focus"))
        elif "records" in r:
            print(r["records"], "observations", r["kinds"], "· rows with gaps", len(r["gaps"]))
        elif "references" in r:
            print(r["observation"], "·", r["source"])
            print(r["occurrences"], "links from", len(r["references"]), "records · positions start at 0")
            for record in r["references"]:
                print(record["id"], "·", record["source"])
                for match in record["matches"]:
                    print(" ", match["position"], *match["link"])
            print("A recorded reference alone does not establish use or delivery.")
            if target:
                print("Inspect a record with itl questions fields", target, "--id ID")
            elif not replayed:
                print("Find matching questions with itl questions where ID", trace_options(r))
        elif "path" in r:
            print(r["observation"], "·", r["source"])
            print("Recorded ancestry including target", ", ".join(r["path"]))
            print("Direct links", r["links"])
            if "added_links" in r:
                print("Added vs", r["against"], r["added_links"], "· removed", r["removed_links"])
            print("Capture", r["capture"] or "unknown", "·", r["preview"]["reason"])
            print("Gaps", r["gaps"] or "none recorded", "· delivery and influence unknown")
        else:
            print(len(r["roster"]), r["population"], "cases · measure", r["measure"], "from", r["origins"]["measure"])
            if "selection" in r:
                q = r["selection"]
                print("By", ", ".join(q["by"]), "· arms from", q["arm"], "· filters", json.dumps(q["where"]))
                print(r["assumptions"])
            if "eligibility" in r:
                show_conditions(r)
                show_eligibility(r["eligibility"]["counts"])
                for state in ("unknown", "excluded"):
                    key = next((k for k in r["roster"] if r["eligibility"]["states"][k] == state), None)
                    if key is not None:
                        print("  Eligibility", state, "· try --case", shlex.quote(key))
            if "default_measure" in r:
                print("Comparing measures on this inventory · default", r["default_measure"], "· chosen", r["measure"])
            for pair in r["pairs"]:
                print(pair["left"], "vs", pair["right"], "·", pair["changed"], "changed ·",
                      pair["same"], "same ·", pair["unresolved"], "unresolved")
                for field, label in (("changed_ids", "Changed"), ("unresolved_ids", "Unresolved"),
                                     ("gained_changed_ids", "Disagree only with chosen measure"),
                                     ("lost_changed_ids", "Disagree only with default measure")):
                    if pair.get(field):
                        ids = pair[field]
                        suffix = f" (showing 8 of {len(ids)})" if len(ids) > 8 else ""
                        print(" ", label, ", ".join(ids[:8]) + suffix)
            if "citation" in report:
                key = report["citation"]["case"]
                if "selection" in r:
                    print(key, "· use --case", shlex.quote(key), "to focus on this case")
                else:
                    print(key, "· trace a record with itl ask global/trace", target or trace_options(r), "--id ID")
                show_slots(r["arms"], r["cases"][key], report["citation"]["sources"],
                           r["eligibility"]["states"][key] if "eligibility" in r else None)
            if r["example_order"]:
                print("Examples in order", " | ".join(r["arms"]))
            for case in r["example_order"]:
                if case in r["examples"]:
                    label = " · " + r["eligibility"]["states"][case] if "eligibility" in r else ""
                    print(case + label, " | ".join("unresolved" if v is None else json.dumps(v, ensure_ascii=False)
                                           for v in r["examples"][case]))
            print("Excluded observations", len(r["excluded"]), "· unknown keys", len(r["unknown"]))
            print("Use --json for every case and gap. No causal conclusion follows.")
            print("Available measures", ", ".join(report["measures"]), "· try --measure NAME" if len(report["measures"]) > 1
                  else "· add a field to measures in a private draft to compare another outcome")
            if "routes" not in r:
                print("Save with --save NAME and compare two readings with itl questions compare LEFT RIGHT.")
        if "routes" in r:
            routes = r["routes"]
            route_summary(routes)
            focus = report.get("focus")
            if focus is None:
                samples = r.get("unexpected_ids", [])[:1] + r["example_order"] + r["roster"]
                focus = next((key for key in samples if key in r["cases"]), None)
            if focus:
                print("Witnesses for", focus, "· use --case ID for another case")
                show_routes(route_detail(routes, (item["id"] for item in case_records(r, focus))))
    if "saved" in report:
        inventory = " --inventory FILE" if earlier and earlier["supplied_inventory"] else ""
        if "roster" in report["results"][0]:
            print("Find cases by result or reason with itl questions verify", report["saved"]["name"] + inventory, "--roster")
        if target:
            print("Replay with itl questions verify", report["saved"]["name"] + inventory, "--show")
        show_origin_hint(report["results"][0], report["saved"]["name"] + inventory)
        if "linked" in report["results"][0]:
            print("Try itl questions challenge", report["saved"]["name"] + inventory, "--template to edit this comparison.")
        print("Saved", report["saved"]["name"], "· keep this pin separately", report["saved"]["sha256"])


def parser():
    cli = argparse.ArgumentParser(prog="itl", allow_abbrev=False)
    commands = cli.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init", help="create the guide and manifest", allow_abbrev=False)
    init.add_argument("--history", action="store_true",
                      help="also add shared outcomes, picks, trace and references questions for itl run")
    catalog = commands.add_parser("questions", help="discover and customize project questions",
                                  description="Received an answer? Start with itl questions verify --file ANSWER "
                                              "--pin SHA256 --inventory FILE --show. Use the same files with "
                                              "itl questions fields to draft a question, then itl ask to run it.")
    actions = catalog.add_subparsers(dest="command", required=True)
    for key, help_text in (("list", "list inert declarations"),
                           ("inspect", "show field and group notes, private locations and loaded modules")):
        action = actions.add_parser(key, help=help_text, allow_abbrev=False)
        action.add_argument("--project")
        action.add_argument("--json", action="store_true")
    private = actions.add_parser("private", help="find private drafts and saved answers in this worktree",
                                 description="Read local drafts and answer labels. No inventory or journal is read. "
                                             "Use verify to check an answer.", allow_abbrev=False)
    private.add_argument("--json", action="store_true")
    private.add_argument("--recent", type=int, metavar="N",
                         help="read only the N most recently modified answer files, still list all drafts")
    lookup = actions.add_parser("where", help="find references in maintained questions or a saved answer",
                                description="Look up one observation or planned evidence ID in a single inventory. "
                                            "Check maintained studies or replay one saved study, keeping its settings.",
                                epilog="Try itl questions where ID --answer NAME or, outside Git, "
                                       "itl questions where ID --file ANSWER --pin SHA256 --inventory FILE.",
                                allow_abbrev=False)
    lookup.add_argument("id", metavar="ID")
    names = actions.add_parser("fields", help="inspect recorded fields, links and support groups or print a first question",
                               description="Read one checked inventory explicitly. No project code runs. "
                                           "Private field names and labels may appear in the output. With --answer "
                                           "or --file, replay first and use the original input before question filters. "
                                           "A view with withdrawals offers only support groups and visible values.",
                               epilog="For grouped evidence inspect --support GROUP, then add a rule and "
                                      "--draft NAME TRIAL. Example · --support votes --threshold 2 yes no "
                                      "--draft majority trial. Count the first label. Gaps may be either label.",
                               allow_abbrev=False)
    for action in (lookup, names):
        target = action.add_mutually_exclusive_group(required=True)
        target.add_argument("--project", help="project whose inventory to read")
        target.add_argument("--local", action="store_true", help="read this worktree's journal")
        target.add_argument("--answer", dest="name", metavar="NAME", help="replay this private saved answer")
        target.add_argument("--file", type=Path, help="received answer, requires --pin and --inventory")
        action.add_argument("--pin", metavar="SHA256", help="independent answer pin")
        action.add_argument("--inventory", type=Path, help="original inventory for answer replay")
        action.add_argument("--at", metavar="HEAD", help="use an earlier journal head with --local")
        action.add_argument("--input", help="search this named inventory instead of the project's default")
        action.add_argument("--json", action="store_true")
    mode = names.add_mutually_exclusive_group()
    mode.add_argument("--id", metavar="RECORD", help="inspect one record's values, gaps and direct sources "
                                                     "(may reveal private data)")
    mode.add_argument("--values", nargs=2, metavar=("KIND", "FIELD"),
                      help="show counts and example IDs for one field (may reveal private values)")
    mode.add_argument("--template", nargs=2, metavar=("KIND", "FIELD"),
                      help="choose the record kind and outcome field to count or compare, e.g. --template job passed")
    mode.add_argument("--support", metavar="GROUP",
                      help="inspect a case group's required IDs, gaps and values. Add a rule for a template")
    rule = names.add_mutually_exclusive_group()
    rule.add_argument("--complete", action="store_true", help="require a value for every ID in --support GROUP")
    rule.add_argument("--agreement", type=int, metavar="N",
                      help="require N distinct named origins and no conflicting value in --support GROUP")
    rule.add_argument("--threshold", nargs=3, metavar=("N", "YES", "NO"),
                      help="count at least N exact YES strings per case in --support GROUP. Gaps could be YES or NO")
    names.add_argument("--outcomes", nargs=2, metavar=("MET", "BELOW"),
                       help="name the --threshold outcomes in order, e.g. --outcomes critic defender")
    names.add_argument("--by", action="append", metavar="KEY",
                       help="repeat to identify one case by several fields. Required with --pair. "
                            "Omit to count individual records with --expect, --same-as or --matches")
    names.add_argument("--pair", nargs=3, metavar=("ARM_FIELD", "LEFT", "RIGHT"),
                       help="compare two named arms per case, e.g. --by task --pair trial before after")
    names.add_argument("--also", action="append", metavar="FIELD",
                       help="offer another measure with --pair, repeatable")
    names.add_argument("--expect", action="append", metavar="JSON",
                       help="an expected JSON value, repeatable. Required unless comparing fields, repeats or arms")
    names.add_argument("--same-as", metavar="FIELD",
                       help="compare with another field on the same record. Expect equality unless overridden")
    names.add_argument("--repeats", action="store_true",
                       help="compare every record per --by case, expecting agreement. A disagreement settles "
                            "the case. Agreement needs at least two records and no gaps")
    names.add_argument("--matches", nargs=3, metavar=("RELATION", "LABEL", "FIELD"),
                       help="compare with one direct linked field, expecting true unless overridden")
    names.add_argument("--where", nargs=2, action="append", metavar=("FIELD", "JSON"),
                       help="""filter individual observations on both sides, e.g. --where stage '"test"'. Repeatable""")
    names.add_argument("--when", nargs=3, action="append", metavar=("ARM", "FIELD", "JSON"),
                       help="""select whole cases by one side of --pair, e.g. --when before stage '"test"'.
                               A measured condition must use the first arm, e.g. --when before passed false.
                               Keep the partner. Repeat to require all conditions""")
    names.add_argument("--group-by", action="append", metavar="FIELD",
                       help="include this context field and group by it in the template, repeatable")
    names.add_argument("--draft", nargs=2, metavar=("NAME", "TRIAL"),
                       help="choose a new question name. With --project or --local omit the prefix. "
                            "With --answer or --file use --draft SCOPE/NAME TRIAL in the original project scope "
                            "or global. To edit an existing question use questions copy")
    lookup.add_argument("--question", action="append", metavar="SCOPE/NAME",
                        help="run only these studies on the selected inventory, even if normally on another input")
    bind = actions.add_parser("bind", help="bind a checked private inventory", allow_abbrev=False)
    bind.add_argument("project")
    bind.add_argument("file", type=Path)
    bind.add_argument("--input", default="default", help="named input from the project's inputs table")
    bind.add_argument("--replace", action="store_true", help="switch an existing binding after verification")
    for key, help_text in (("copy", "copy a question privately"), ("diff", "show a proposed change without writing")):
        action = actions.add_parser(key, help=help_text, allow_abbrev=False)
        action.add_argument("name", metavar="SCOPE/NAME")
        action.add_argument("experiment")
        if key == "diff":
            action.epilog = ("Review the patch before applying it from the destination Git root, "
                             "even when you created it in a service directory.")
            action.add_argument("--as", dest="new_name", help="propose a new name in this scope")
            action.add_argument("--check", action="append", metavar="CASE",
                                help="also propose exact case checks on a pinned fixture, repeat for each public case")
            action.add_argument("--project", help="project fixture for a shared question's checks")
            action.add_argument("--input", help="fixture to use for checks, defaults to the question's input")
            view = action.add_mutually_exclusive_group()
            view.add_argument("--without", action="append", metavar="ID", help="withhold in the example only, repeatable")
            view.add_argument("--without-origin", action="append", metavar="NAME",
                              help="withhold an origin in the example only, repeatable")
    check = actions.add_parser("check", help="test one question against its reviewed fixture examples",
                               description="Recalculate the named cases on the pinned sample. No project code runs.",
                               epilog="Propose examples with itl questions diff SCOPE/NAME TRIAL --check CASE.",
                               allow_abbrev=False)
    check.add_argument("name", metavar="SCOPE/NAME")
    check.add_argument("--project", help="required for shared questions")
    check.add_argument("--draft", help="check a private draft against the same expectations")
    check.add_argument("--json", action="store_true")
    diff = actions.add_parser("compare", help="replay two answers and inspect changes to readings and their inputs",
                              description="Compare LEFT RIGHT. Replace either name with its file, pin and inventory.",
                              epilog="Try itl questions compare --left-file prior.json --left-pin SHA256 "
                                     "--left-inventory history.jsonl current", allow_abbrev=False)
    # Keep local names separate so --left-inventory FILE can appear between them.
    diff.add_argument("first", metavar="FIRST", nargs="?", help="first local name, omitting received sides")
    diff.add_argument("second", metavar="SECOND", nargs="?", help="second local name when both sides are local")
    for side in ("left", "right"):
        diff.add_argument(f"--{side}-file", type=Path, metavar="ANSWER", help=f"received {side} answer")
        diff.add_argument(f"--{side}-pin", metavar="SHA256", help=f"expected {side} answer pin, required with a file")
        diff.add_argument(f"--{side}-inventory", type=Path, metavar="FILE", help=f"{side} evidence, required with a file")
    compare_focus = diff.add_mutually_exclusive_group()
    compare_focus.add_argument("--id", help="test losing one record in two support answers")
    diff.add_argument("--withdraw-each", action="store_true",
                      help="compare further single withdrawals from both saved support views")
    compare_focus.add_argument("--case", help="inspect a case in either roster, including unchanged cases")
    diff.add_argument("--upstream", action="store_true",
                      help="find cases with changed inputs, or add --case ID for all changes, paths and sources")
    diff.add_argument("--values-for", metavar="RECORD",
                      help="with --case ID --upstream, show only this record's changed facts and gaps (may be private)")
    diff.add_argument("--cross", action="store_true",
                      help="run each question on both checked evidence views. For frequency, see which cases "
                           "meet each expectation on both inputs")
    diff.add_argument("--json", action="store_true")
    trial = actions.add_parser("challenge", help="try a new rule on one saved or received answer",
                               description="Replay one answer using the entire checked inventory. Any withheld "
                                           "records stay hidden from both support rules. This is not redaction.",
                               epilog="Try itl questions challenge baseline --draft SCOPE/NAME TRIAL --save alternative. "
                                      "Find names with itl questions private. Outside Git use --file, --pin and "
                                      "--inventory with --template or --with QUESTION.json.", allow_abbrev=False)
    replay = actions.add_parser("verify", help="recompute a saved answer or export a copy for review",
                                description="Replay a named or received answer. Only --export FILE writes a copy. "
                                            "The recipient needs the original intact inventory separately.",
                                allow_abbrev=False)
    losses = actions.add_parser("impact", help="test losing a record or a whole origin in a saved support answer",
                                description="Replay a support answer. Keep any withdrawals in place and test "
                                            "each remaining usable input separately or group losses by origin.",
                                epilog="Try itl questions impact NAME --id ID or, outside Git, "
                                       "itl questions impact --file ANSWER --pin SHA256 --inventory FILE.",
                                allow_abbrev=False)
    unit = losses.add_mutually_exclusive_group()
    unit.add_argument("--id", help="inspect one record and all cases requiring it, including gaps")
    unit.add_argument("--by-origin", action="store_true",
                      help="test all records from one named origin at a time. Show losses and gains missed by single records")
    losses.add_argument("--group-by", action="append", metavar="FIELD",
                        help="group single withdrawals by a case field on intact evidence, repeatable")
    losses.add_argument("--by-link", metavar="RELATION",
                        help="group single withdrawals by direct link labels from case to record, e.g. uses. "
                             "Combines with --group-by on intact evidence")
    losses.add_argument("--case", metavar="ID", help="test individual records or whole origins for one case only")
    losses.add_argument("--inventory", type=Path, help="original intact evidence file")
    recover = actions.add_parser("recovery", help="find minimum sets per case or test returning one withheld record",
                                 description="Replay a saved support withdrawal and inspect the intact values, "
                                             "including those withheld. This calculation never changes the inventory.",
                                 epilog="Save a support reading with --without ID or --without-origin NAME and --save "
                                        "limited. Then try itl questions recovery limited --case ID.", allow_abbrev=False)
    mode = recover.add_mutually_exclusive_group()
    mode.add_argument("--case", help="focus text and JSON on one case with sources")
    mode.add_argument("--restore-each", action="store_true", help="test each withheld record alone across cases")
    mode.add_argument("--id", help="show the effect of returning one withheld record, with sources")
    recover.add_argument("--inventory", type=Path, help="original intact evidence file")
    resume = actions.add_parser("resume", help="recover a support, frequency or patterns study as a private draft",
                                description="Resume a saved support, frequency or patterns study. Reuse the effective "
                                            "calculation. Leave input overrides and withdrawals with the old answer.",
                                epilog="Run itl questions private to find your answer name. For example, "
                                       "itl questions resume baseline --draft revisit creates a new draft called "
                                       "revisit. You do not need the old draft.",
                                allow_abbrev=False)
    resume.add_argument("--draft", required=True, metavar="TRIAL", help="new private draft name")
    resume.add_argument("--as", dest="target", metavar="SCOPE/NAME",
                        help="destination question in this checkout, required with --file")
    resume.add_argument("--inventory", type=Path, help="original evidence file")
    for action in (replay, trial, recover, losses, resume):
        action.add_argument("name", nargs="?", help="private saved answer name")
        action.add_argument("--file", type=Path, help="received answer, requires --pin and --inventory")
        action.add_argument("--pin", metavar="SHA256", help="independent answer pin")
        action.add_argument("--json", action="store_true")
    trial.add_argument("--inventory", type=Path, help="original evidence file")
    choice = trial.add_mutually_exclusive_group(required=True)
    choice.add_argument("--template", action="store_true", help="print just the editable question JSON after replay")
    choice.add_argument("--with", dest="proposal", type=Path, metavar="QUESTION.json",
                        help="compare with this declaration on the original evidence, ignoring its input default")
    choice.add_argument("--draft", nargs=2, metavar=("SCOPE/NAME", "TRIAL"),
                        help="test a private draft from the same project or global on the original evidence")
    trial.add_argument("--save", metavar="NEW", help="with --draft, save the full alternative as a fresh private answer")
    focus = trial.add_mutually_exclusive_group()
    focus.add_argument("--case", help="focus text and JSON on one case. With --template print its cited reading to stderr")
    focus.add_argument("--id", help="focus text and JSON on one record in a --withdraw-each study")
    evidence = replay.add_mutually_exclusive_group()
    evidence.add_argument("--inventory", type=Path)
    evidence.add_argument("--local", action="store_true",
                          help="rebuild a named journal answer's inventory from the recorded head instead of a file")
    replay.add_argument("--show", action="store_true", help="also display the original answer and definition")
    output = replay.add_mutually_exclusive_group()
    output.add_argument("--case", metavar="ID",
                        help="show one cited case after replay, including the default for a measure override. "
                             "Limits --show and --json to that case")
    output.add_argument("--export", type=Path, metavar="FILE",
                        help="after replay, copy a named answer to a new owner-only file outside this worktree. "
                             "Includes all cases and private details. Excludes the inventory")
    for group in (output, compare_focus, focus):
        group.add_argument("--roster", action="store_true",
                           help="group cases by result or reason after replay. Add --json for every ID")
        group.add_argument("--members", type=int, metavar="N",
                           help="list all case IDs in group N from --roster on this same reading")
    query = commands.add_parser("ask", help="answer a qualified question", allow_abbrev=False)
    query.add_argument("question", metavar="SCOPE/NAME")
    targets = query.add_mutually_exclusive_group()
    targets.add_argument("--project")
    targets.add_argument("--all", action="store_true", help="shared overview, frequency or support, per project")
    targets.add_argument("--local", action="store_true",
                         help="read this worktree's itl run journal for a shared question. --save keeps a private inventory too")
    targets.add_argument("--answer", dest="name", metavar="NAME",
                         help="replay a saved answer and ask on its input before filters, retaining any withdrawal")
    targets.add_argument("--file", type=Path, metavar="ANSWER",
                         help="use a received answer's input, requires --pin and --inventory")
    query.add_argument("--pin", metavar="SHA256", help="independent pin for the earlier answer")
    query.add_argument("--inventory", type=Path, help="original inventory for answer replay")
    query.add_argument("--at", metavar="HEAD", help="use an earlier committed journal head with --local")
    query.add_argument("--input", help="select a named project input instead of the question's usual input")
    query.add_argument("--id", help="observation to trace")
    query.add_argument("--source", metavar="ID", help="follow dependencies from this observation to frequency or patterns records")
    query.add_argument("--via", metavar="ID", help="separate paths through this observation from paths bypassing it")
    query.add_argument("--group-by", action="append", metavar="FIELD",
                       help="break down a frequency question by declared context, repeat for combined groups")
    query.add_argument("--against", help="compare direct links with this observation")
    query.add_argument("--measure", help="override the comparison measure once")
    views = query.add_mutually_exclusive_group()
    views.add_argument("--without", action="append", metavar="ID", help="withhold this evidence ID in a support view, repeatable")
    views.add_argument("--without-origin", action="append", metavar="NAME",
                       help="withhold all evidence attributed to this exact origin in a support view, repeatable")
    query.add_argument("--withdraw-each", action="store_true",
                       help="try each visible input separately, keeping --without or --without-origin in place")
    query.add_argument("--case", help="focus text on one case, saving the full roster")
    query.add_argument("--draft", help="load an explicitly named private copy")
    query.add_argument("--save", help="save a new private answer by name")
    query.add_argument("--json", action="store_true")
    return cli


def run(ws, args, modules):
    if args.action == "init":
        return initialize(ws, args.history)
    if args.action == "questions" and args.command == "private":
        return private_listing(ws, args.recent)
    if args.action == "questions" and args.command == "verify":
        observations = {} if args.case is not None else None
        packet, verification, history = replay(ws, args, modules, observations=observations, export=args.export)
        if wants_roster(args):
            return roster_report(args, saved_study(packet, verification, args))
        if not args.json:
            # Tailor text hints without adding display metadata to verification JSON.
            verification["operation"] = packet["report"]["operation"]
            if verification["operation"] == "support":
                row, = packet["report"]["results"]
                ids = (row["cases"].get(args.case, {}).get("visible", ()) if args.case is not None
                       else row["citations"])
                verification["attributed"] = any(origin_label(row["citations"][key]) for key in ids)
        if args.case is not None:
            row, info = saved_study(packet, verification, args)
            check_case_id(args.case, "case outside the saved roster · for a record ID try "
                          + lookup_hint(args, args.case), row)
            detail = _case_readings(history, info["definition"], row["arguments"], [args.case], row, observations)
            if "journal_head" in info:
                detail["journal_head"] = info["journal_head"]
            return dict(verification=verification, input=info["input"], question_sha256=row["question_sha256"], **detail)
        if args.show:
            return dict(verification=verification, **packet)
        return verification
    if args.action == "questions" and args.command == "challenge":
        return challenge(ws, args, modules)
    if args.action == "questions" and args.command == "recovery":
        return recovery(ws, args, modules)
    if args.action == "questions" and args.command == "impact":
        return impact(ws, args, modules)
    if args.action == "questions" and args.command == "compare":
        return comparison(ws, args, modules)
    if args.action == "questions" and args.command in ("where", "fields"):
        if args.name is not None or args.file is not None:
            if args.command == "fields":
                return explore(ws, None, args, modules)
            return saved_lookup(ws, args, modules)
        require(args.pin is None and args.inventory is None, "use --pin or --inventory with --answer or --file")
    projects, defaults = settings(ws)
    project = getattr(args, "project", None)
    if project is not None:
        require(project in projects, "unknown project · choose " + ", ".join(projects))
    if args.action == "questions" and args.command == "fields":
        return explore(ws, projects, args, modules)
    if args.action == "questions" and args.command == "bind":
        config = source_settings(project, projects[project], args.input)
        check_source(config)
        ws.bind(project, config, args.file, slot=args.input, replace=args.replace)
        print("Bound", project, args.input, config["sha256"])
        return
    selected = project if args.action == "questions" else None
    if args.action == "questions" and args.command == "where" and args.local:
        selected = "global"
    entries, errors = discover(ws, projects, selected)
    if args.action == "ask":
        return ask(ws, entries, errors, projects, defaults, args, modules)
    if args.command == "resume":
        return resume(ws, projects, entries, args, modules)
    if args.command in ("list", "inspect"):
        return listing(ws, projects, entries, errors, args, modules)
    if args.command == "where":
        return where(ws, entries, errors, projects, defaults, args, modules)
    if args.command == "check":
        return check_question(ws, projects, defaults, entries, errors, args, modules)
    return edit(ws, projects, defaults, entries, errors, args)


def show_replay_options(args, report):
    if args.export:
        return  # The export already printed the recipient's replay command.
    verification = report.get("verification", report)
    operation = verification["operation"]
    if operation == "support" and "legacy" not in verification:
        target = replay_options(args.name, received=args.file, pinned=args.pin, inventory=args.inventory)
        focus = " --case=" + shlex.quote(args.case) if args.case is not None else ""
        if verification["attributed"]:
            print("Test losing a whole source with itl questions impact", target, "--by-origin" + focus)
        else:
            print("Test losing one record at a time with itl questions impact", target + focus)
    if args.case is not None:
        print("Follow a record with", lookup_hint(args))
        return
    if not args.show:
        print("Add --show for the original question and its answer.")
    if operation in ("frequency", "patterns", "support"):
        print("Use --roster to find cases by result or reason, then --members N to list a whole group.")
        print("Use --case ID for one cited reading." +
              (" A measure override also shows the default." if operation == "patterns" else ""))
        print("Follow a record with", lookup_hint(args))
    if args.name:
        print("Add --export FILE to copy the full answer for review. The inventory stays separate.")
    print("Explore the checked input with itl questions fields", answer_target(args))
    print("Add --id RECORD for values and direct sources." +
          (" With withdrawals, use --support GROUP instead." if operation == "support" else ""))
    print("In a worktree, ask another question with itl ask SCOPE/NAME", answer_target(args),
          "[--draft TRIAL] --save NEW")


def main(root, journal, modules, argv, *, binary=None):
    args = parser().parse_args(argv)
    try:
        report = run(Workspace(root, journal, binary=binary), args, modules)
        if report is None:
            return 0
        if args.json:
            if "proposal" in report and ("case" in report or "trial" in report):
                report = focused_challenge(report)
            if "upstream" in report or "upstream" in report.get("case", {}):
                report = focused_upstream(report)
            print(json.dumps(report, indent=2, allow_nan=False))
        else:
            show(report, root=root)
            if args.action == "questions" and args.command == "verify" and not wants_roster(args):
                show_replay_options(args, report)
        return int(bool(report.get("errors")) or any(r["status"] != "ok" for r in report.get("results", [])))
    except ERRORS as exc:
        print("itl:", diagnostic(exc), file=sys.stderr)
        return 2
