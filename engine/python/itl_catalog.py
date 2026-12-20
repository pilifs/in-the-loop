"""One catalog per Git worktree. Project files are declarations, never imports."""
import argparse
from contextlib import redirect_stdout
from itertools import islice
import json
import os
from pathlib import Path
import re
import shlex
import sys

# Keep existing Python imports of the presentation helpers working.
from itl_catalog_render import (
    answer_target, describe, draft_flag, fields_target, frequency_label, group_counts, group_label, lookup_hint,
    measure_label, origin_label, replay_options, roster_label, route_comparison, route_summary, sample_records,
    saved_comparison, saved_target, show, show_agreement, show_bounds, show_case, show_challenge,
    show_citations, show_cited, show_conditions, show_context, show_crossed, show_edits, show_eligibility,
    show_exploration, show_field_gaps, show_fields, show_frequency, show_frequency_comparison,
    show_group_changes, show_groups, show_impact, show_impact_groups, show_joint, show_lookup, show_match,
    show_notes, show_origin_hint, show_origin_impact, show_patterns, show_plan, show_preview, show_private,
    show_question, show_reading, show_record, show_recovery, show_repeats, show_replay_options,
    show_restorations, show_resumed, show_roster, show_routes, show_saved_impact, show_scan, show_slots,
    show_support, show_support_rule, show_thresholds, show_uncertainty, show_upstream, show_values,
    show_verified_case, suggest_examples, support_flag, trace_options, withdrawal_label,
)
from itl_inference import Ledger, decode, encode, pin, require
from itl_questions import (QuestionIndex, _add_sources, _case_readings, _case_settings, _challenge, _compare, _crossed,
                           _evaluate, case_examples, case_groups, check_examples, compare_inputs,
                           field_values, fields, preview_pair, record_fields, setting_changes, template,
                           validate)
from itl_support import Study, impact_breakdown, impact_summary, profile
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
    import tomllib  # only a command that reads the manifest loads it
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


def discover(ws, projects, selected=None, only=None):
    """Read the declarations of a scope, or just the one whose ID is `only`."""
    entries, errors = {}, []
    for scope in ["global", *projects]:
        if selected and scope not in ("global", selected):
            continue
        if only and not only.startswith(scope + "/"):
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
            if not name.endswith(".json") or (only and only != scope + "/" + name[:-5]):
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
    for key in ("without", "without_origin", "withdraw_each"):
        if getattr(args, key):
            require(op == "support", "only support questions accept --" + key.replace("_", "-"))
            values[key] = getattr(args, key)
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
    import subprocess  # as Ledger.local does: only a read of the local journal starts a process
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


def replay(ws, args, modules, *, observations=None, export=None, loaded=None):
    """Check one saved answer against its inventory.

    A command that replays two answers passes one `loaded` dict. An inventory is
    then read and checked once for each file and pin, and never by pin alone.
    """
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
    source = None
    if reproject:
        require(journal and args.name and not args.inventory, "use --local with a named local journal answer only")
        history = local_inventory(ws, digest(row["source_id"]))
        require(history.revision == row["expected"], "journal projection pin mismatch")
    elif args.inventory:
        source = args.inventory.absolute()
    elif journal:
        history = ws.projected(row["expected"])
    else:
        projects, _ = settings(ws)
        config = source_settings(project, projects[project], slot)
        check_source(config)
        require(config.get("sha256") == row["expected"], "project pin changed · supply --inventory FILE")
        source = ws.source(project, config, slot)
    if source is not None:
        cache, key = {} if loaded is None else loaded, (source, row["expected"])
        if key not in cache:
            cache[key] = inventory(*key)
        history = cache[key]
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
    loaded = {}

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
        packet, verification, history = replay(ws, a, modules, observations=observations, loaded=loaded)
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
    require(isinstance(report["question"], str) and report["question"].count("/") == 1,
            "expected a question ID · SCOPE/NAME")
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
    import difflib  # only diff loads it
    for target, raw, new in patches:
        before = "a/" + str(target) if raw is not None else "/dev/null"
        for line in difflib.unified_diff((raw or b"").decode().splitlines(True), new.decode().splitlines(True),
                                         fromfile=before, tofile="b/" + str(target)):
            print(line, end="" if line.endswith("\n") else "\n\\ No newline at end of file\n")


class _Help(argparse.HelpFormatter):
    """The standard formatter, set up when it first formats and not when it is made.

    Since Python 3.14 argparse makes one for each parser as soon as an argument
    is declared, to check the declaration, and setting it up loads colour
    support and the terminal's size: 10 ms of every command. The calls are
    kept and made in order at the first attribute they would have set, so what
    is printed is the same.
    """
    def __init__(self, *args, **settings):
        self._pending = [(super().__init__, args, settings)]

    def _set_color(self, *args, **settings):
        pending = self.__dict__.get("_pending")
        if pending is None:
            return super()._set_color(*args, **settings)
        pending.append((super()._set_color, args, settings))

    def __getattr__(self, name):
        pending = self.__dict__.pop("_pending", None)
        if pending is None:
            raise AttributeError(name)
        for call, args, settings in pending:
            call(*args, **settings)
        return getattr(self, name)


class _Unbuilt:
    """A command this invocation cannot reach. Take its declarations and keep none."""
    def __getattr__(self, name):
        return lambda *args, **settings: self


def parser(argv=None):
    """Declare every command, or with argv only the one a plain invocation names.

    A command reports a mistake with its own usage or the top-level one, and
    prints its own help. Both read the same whichever way the tree was built.
    Any other invocation, including help for a group of commands and a command
    nobody declares, builds it all.
    """
    only = None
    if argv and argv[0] in ("init", "ask"):
        only = argv[0]
    elif argv and argv[0] == "questions" and len(argv) > 1:
        only = "questions " + argv[1]
    built = []
    unbuilt = _Unbuilt()
    # Each parser names the formatter, and each group of commands its prefix: argparse
    # would otherwise format a usage line, and load colour support, to work the prefix out.
    cli = argparse.ArgumentParser(prog="itl", allow_abbrev=False, formatter_class=_Help)
    commands = cli.add_subparsers(dest="action", required=True, prog="itl")
    init = commands.add_parser("init", help="create the guide and manifest", allow_abbrev=False,
                               formatter_class=_Help)
    init.add_argument("--history", action="store_true",
                      help="also add shared outcomes, picks, trace and references questions for itl run")
    catalog = commands.add_parser("questions", help="discover and customize project questions",
                                  formatter_class=_Help,
                                  description="Received an answer? Start with itl questions verify --file ANSWER "
                                              "--pin SHA256 --inventory FILE --show. Use the same files with "
                                              "itl questions fields to draft a question, then itl ask to run it.")
    actions = catalog.add_subparsers(dest="command", required=True, prog="itl questions")

    def verb(key, **settings):
        if only in (None, "questions " + key):
            built.append(key)
            return actions.add_parser(key, allow_abbrev=False, formatter_class=_Help, **settings)
        return unbuilt

    for key, help_text in (("list", "list inert declarations"),
                           ("inspect", "show field and group notes, private locations and loaded modules")):
        action = verb(key, help=help_text)
        action.add_argument("--project")
        action.add_argument("--json", action="store_true")
    private = verb("private", help="find private drafts and saved answers in this worktree",
                   description="Read local drafts and answer labels. No inventory or journal is read. "
                               "Use verify to check an answer.")
    private.add_argument("--json", action="store_true")
    private.add_argument("--recent", type=int, metavar="N",
                         help="read only the N most recently modified answer files, still list all drafts")
    lookup = verb("where", help="find references in maintained questions or a saved answer",
                  description="Look up one observation or planned evidence ID in a single inventory. "
                              "Check maintained studies or replay one saved study, keeping its settings.",
                  epilog="Try itl questions where ID --answer NAME or, outside Git, "
                         "itl questions where ID --file ANSWER --pin SHA256 --inventory FILE.")
    lookup.add_argument("id", metavar="ID")
    names = verb("fields", help="inspect recorded fields, links and support groups or print a first question",
                 description="Read one checked inventory explicitly. No project code runs. "
                             "Private field names and labels may appear in the output. With --answer "
                             "or --file, replay first and use the original input before question filters. "
                             "A view with withdrawals offers only support groups and visible values.",
                 epilog="For grouped evidence inspect --support GROUP, then add a rule and "
                        "--draft NAME TRIAL. Example · --support votes --threshold 2 yes no "
                        "--draft majority trial. Count the first label. Gaps may be either label.")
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
    bind = verb("bind", help="bind a checked private inventory")
    bind.add_argument("project")
    bind.add_argument("file", type=Path)
    bind.add_argument("--input", default="default", help="named input from the project's inputs table")
    bind.add_argument("--replace", action="store_true", help="switch an existing binding after verification")
    for key, help_text in (("copy", "copy a question privately"), ("diff", "show a proposed change without writing")):
        action = verb(key, help=help_text)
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
    check = verb("check", help="test one question against its reviewed fixture examples",
                 description="Recalculate the named cases on the pinned sample. No project code runs.",
                 epilog="Propose examples with itl questions diff SCOPE/NAME TRIAL --check CASE.")
    check.add_argument("name", metavar="SCOPE/NAME")
    check.add_argument("--project", help="required for shared questions")
    check.add_argument("--draft", help="check a private draft against the same expectations")
    check.add_argument("--json", action="store_true")
    diff = verb("compare", help="replay two answers and inspect changes to readings and their inputs",
                description="Compare LEFT RIGHT. Replace either name with its file, pin and inventory.",
                epilog="Try itl questions compare --left-file prior.json --left-pin SHA256 "
                       "--left-inventory history.jsonl current")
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
    trial = verb("challenge", help="try a new rule on one saved or received answer",
                 description="Replay one answer using the entire checked inventory. Any withheld "
                             "records stay hidden from both support rules. This is not redaction.",
                 epilog="Try itl questions challenge baseline --draft SCOPE/NAME TRIAL --save alternative. "
                        "Find names with itl questions private. Outside Git use --file, --pin and "
                        "--inventory with --template or --with QUESTION.json.")
    replay = verb("verify", help="recompute a saved answer or export a copy for review",
                  description="Replay a named or received answer. Only --export FILE writes a copy. "
                              "The recipient needs the original intact inventory separately.")
    losses = verb("impact", help="test losing a record or a whole origin in a saved support answer",
                  description="Replay a support answer. Keep any withdrawals in place and test "
                              "each remaining usable input separately or group losses by origin.",
                  epilog="Try itl questions impact NAME --id ID or, outside Git, "
                         "itl questions impact --file ANSWER --pin SHA256 --inventory FILE.")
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
    recover = verb("recovery", help="find minimum sets per case or test returning one withheld record",
                   description="Replay a saved support withdrawal and inspect the intact values, "
                               "including those withheld. This calculation never changes the inventory.",
                   epilog="Save a support reading with --without ID or --without-origin NAME and --save "
                          "limited. Then try itl questions recovery limited --case ID.")
    mode = recover.add_mutually_exclusive_group()
    mode.add_argument("--case", help="focus text and JSON on one case with sources")
    mode.add_argument("--restore-each", action="store_true", help="test each withheld record alone across cases")
    mode.add_argument("--id", help="show the effect of returning one withheld record, with sources")
    recover.add_argument("--inventory", type=Path, help="original intact evidence file")
    resume = verb("resume", help="recover a support, frequency or patterns study as a private draft",
                  description="Resume a saved support, frequency or patterns study. Reuse the effective "
                              "calculation. Leave input overrides and withdrawals with the old answer.",
                  epilog="Run itl questions private to find your answer name. For example, "
                         "itl questions resume baseline --draft revisit creates a new draft called "
                         "revisit. You do not need the old draft.")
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
    query = commands.add_parser("ask", help="answer a qualified question", allow_abbrev=False,
                                formatter_class=_Help)
    if only not in (None, "ask"):
        query = unbuilt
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
    if only and only.startswith("questions ") and not built:
        return parser()
    return cli


def verify(ws, args, modules):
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


# Commands that replay saved answers and read no declaration or project setting first.
REPLAYS = dict(verify=verify, challenge=challenge, recovery=recovery, impact=impact, compare=comparison)


def run(ws, args, modules):
    if args.action == "init":
        return initialize(ws, args.history)
    command = getattr(args, "command", None)  # ask has none
    if command == "private":
        return private_listing(ws, args.recent)
    if command in REPLAYS:
        return REPLAYS[command](ws, args, modules)
    if command in ("where", "fields"):
        if args.name is not None or args.file is not None:
            if command == "fields":
                return explore(ws, None, args, modules)
            return saved_lookup(ws, args, modules)
        require(args.pin is None and args.inventory is None, "use --pin or --inventory with --answer or --file")
    projects, defaults = settings(ws)
    project = getattr(args, "project", None)
    if project is not None:
        require(project in projects, "unknown project · choose " + ", ".join(projects))
    if command == "fields":
        return explore(ws, projects, args, modules)
    if command == "bind":
        config = source_settings(project, projects[project], args.input)
        check_source(config)
        ws.bind(project, config, args.file, slot=args.input, replace=args.replace)
        print("Bound", project, args.input, config["sha256"])
        return
    if args.action == "ask":
        entries, errors = discover(ws, projects, only=args.question)
        if args.question not in entries and args.draft is None:
            # A wrong name is answered with every choice and unreadable declaration.
            entries, errors = discover(ws, projects)
        return ask(ws, entries, errors, projects, defaults, args, modules)
    entries, errors = discover(ws, projects, "global" if command == "where" and args.local else project)
    if command == "resume":
        return resume(ws, projects, entries, args, modules)
    if command in ("list", "inspect"):
        return listing(ws, projects, entries, errors, args, modules)
    if command == "where":
        return where(ws, entries, errors, projects, defaults, args, modules)
    if command == "check":
        return check_question(ws, projects, defaults, entries, errors, args, modules)
    return edit(ws, projects, defaults, entries, errors, args)


def main(root, journal, modules, argv, *, binary=None):
    args = parser(argv).parse_args(argv)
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
