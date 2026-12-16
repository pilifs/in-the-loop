"""Find the least restrictive monotone rule that reopens one selected finite question."""
from itertools import product
import json
from pathlib import Path
import sys

from . import bundle, control_source, controls, digest, encode, files, finite_calls, impact

INVENTORY = "08f1138782b4b315db06b26614f91f79c1f420516e9543f46197bc021945bd8e"
PLAN = "factory-control-focus/v1"
SCHEMA = "factory-focused-controls/v1"
DIRECT = ("stable", "subject", "deployment", "anchor")


def plan(report, index):
    rows = report["rows"]
    if type(index) is not int or not 0 <= index < len(rows):
        raise ValueError("expected a question index in this inventory")
    q = rows[index]
    if q["gap"] or not q["failures"]:
        raise ValueError("no eligible failed control check on the requested question")
    # A rule that never rewards failing more checks cannot separate the
    # target from any superset. Accepting any one of its failed checks
    # preserves every other question, attaining this lower bound.
    failed = set(q["failures"])
    additional = [i for i, r in enumerate(rows) if i != index and not r["gap"] and failed <= set(r["failures"])]
    return dict(schema=PLAN, evidenceSha256=report["evidenceSha256"], target=index, case=q["case"], id=q["id"],
                reviewSha256=q["reviewSha256"], acceptAny=q["failures"], additional=additional)


def focus(report, proposal):
    """Bind the exact target and every extra decision before recording candidate answers."""
    if report["allow"]:
        raise ValueError("a focused control proposal allows only its named question")
    bundle._check(plan(report, proposal["target"]), proposal, "control focus")
    rows = report["rows"]
    target, extra = proposal["target"], proposal["additional"]
    opened = sorted([target, *extra])
    unknown = sum(bool(r["gap"]) for r in rows)
    # This is one requirement. Only the singleton 'stable' rejects the
    # original fragment probe, whose other three checks all pass.
    choice = dict(require=["|".join(proposal["acceptAny"])], intended=1, unexpected=len(extra),
                  preserved=len(rows)-unknown-len(opened), unknown=unknown, changed=len(opened),
                  refutations=sum(rows[i]["verdict"] == "refuted" for i in opened), indirect=0,
                  assessments=len({rows[i]["case"] for i in opened}), first=opened[0],
                  firstUnexpected=extra[0] if extra else None, reopened={str(i): [i] for i in opened})
    report.update(schema=SCHEMA, focus=proposal, focusReaderSha256=files.source_digest(sys.modules[__name__]),
                  baseSha256=report.pop("comparisonSha256"), choices=[choice], selected=0)
    return controls.seal(report)


def draft(proposal):
    accept = proposal["acceptAny"]
    if len(accept) == 1:
        return control_source.draft(accept)
    tests = {
        "stable": 'json.dumps(prediction["parent"], sort_keys=True) == json.dumps(prediction["fix"], sort_keys=True)',
        "subject": '(claim.get("subjectId") and claim["subjectId"] == control.get("subjectId"))',
        "deployment": '("deployment" not in claim or "deployment" not in control\n'
                      '                or claim["deployment"] == control["deployment"])',
        "anchor": 'control.get("control") == control["id"]',
    }
    source = control_source.BASE.decode()
    check = ""
    if "stable" in accept:
        source = source.replace("from typing", "import json\nfrom typing")
        check = '    prediction = control["expected"]\n'
    check += "    if not (" + "\n            or ".join(tests[k] for k in accept) + "):\n"
    check += '        return Decision("open", {}, "The named control meets none of the required checks")\n'
    marker = "    if _both(claim):"
    return source.replace(marker, check + marker).encode()


def _probes(pair):
    """Keep the readings matched while independently varying the four comparisons."""
    claim, control = pair
    for bits in product((False, True), repeat=len(DIRECT)):
        failed = [k for k, fail in zip(DIRECT, bits, strict=True) if fail]
        prediction = {"parent": {"contains": ["ok"]}, "fix": {"contains": ["ok", "A"] if "stable" in failed else ["ok"]}}
        deployment = "other" if "deployment" in failed else "one"
        sides = {s: dict(row, deployment=deployment, observation={"return": "ok A"})
                 for s, row in control["sides"].items()}
        probe = dict(control, sides=sides, expected=prediction, deployment=deployment,
                     subjectId="other" if "subject" in failed else "same",
                     control="another" if "anchor" in failed else control["id"])
        subject = dict(claim, subjectId="same", deployment="one",
                       sides={s: dict(row, deployment="one") for s, row in claim["sides"].items()})
        yield ((subject, probe), False), failed


def questions(data, report, calls):
    inputs, labels = control_source._questions(data, report["rows"], calls)
    if "focus" not in report:
        return inputs, labels
    if [k for k, _ in labels[-2:]] != ["simulation", "simulation"]:
        raise ValueError("a focused comparison needs both original fragment probes")
    groups = json.loads(inputs)
    seed = labels[-1][1]["index"]
    for group, failed in _probes(groups[-1][0]):
        groups.append(group)
        labels.append(("probe", dict(index=seed, failed=failed)))
    return finite_calls.inputs(groups), labels


def score(report, primaries, meta, answers, labels):
    bad = False
    if "focus" in report:
        n = 1 << len(DIRECT)
        required = set(report["focus"]["acceptAny"])
        probes = meta["probes"] = []
        for (kind, detail), answer in zip(labels[-n:], answers[-n:], strict=True):
            if kind != "probe":
                raise ValueError("missing focused control probe")
            missing = detail["failed"]
            expected = "established" if required.difference(missing) else "open"
            ok = answer["verdict"] == expected and not answer["sides"]
            probes.append(dict(failed=missing, expected=expected, actual=answer["verdict"], sides=answer["sides"], ok=ok))
            bad |= not ok
        answers, labels = answers[:-n], labels[:-n]
    return control_source._score(report, primaries, meta, answers, labels) or bad


def describe(report, choice):
    p = report["focus"]
    print("Target", p["case"], "·", p["id"], "· control may pass", " or ".join(p["acceptAny"]))
    print(f"{choice['preserved']} preserved · one intended reopening · {choice['unexpected']} unavoidable other "
          f"reopenings under these checks · {choice['unknown']} outside scope")
    if p["additional"]:
        other = report["rows"][p["additional"][0]]
        print("First additional change", other["case"], "·", other["id"])
    if "implementation" in report:
        control_source.describe(report, choice)
        failed = [r for r in report["implementation"]["probes"] if not r["ok"]]
        print(f"Generated control combinations · {len(failed)}/16 differ")
        if failed:
            first = failed[0]
            print("First missed combination · failed checks", first["failed"], "· expected", first["expected"],
                  "· candidate", first["actual"], first["sides"])
    print("Evidence SHA-256", report["evidenceSha256"])
    print("Focused comparison SHA-256", choice["sha256"])


def run(args, offline):
    if args.allow or args.require:
        raise ValueError("the focus fixes both the control rule and the single intended change")
    source, record = getattr(args, "source", None), getattr(args, "record", None)
    if source and not record or record and (args.witness or args.expect):
        raise ValueError("use --record with the generated draft or --source, then verify separately with --witness")
    if args.evidence:
        bundle._hex(args.evidence[1])
        data, sha = files.read(*args.evidence)
        if getattr(args, "rev", None) and args.rev != data["revision"]:
            raise ValueError("project inventory belongs to another commit")
        if getattr(args, "against_git", False) and digest(encode(controls._capture(data["revision"]))) != sha:
            raise ValueError("project inventory differs from the pinned Git commit")
    else:
        data = controls._capture(args.rev or impact.REVISION)
        sha = digest(encode(data))
    if not record:
        sys.addaudithook(offline)
    calls = {} if record or args.witness else None
    report = focus(controls.compare(data, sha, set(), set(), calls=calls), bundle.read(args.focus))
    failed = False
    if calls is not None:
        inputs, labels = questions(data, report, calls)
        request = digest(inputs)
        if record:
            raw = source.read_bytes() if source else draft(report["focus"])
            path, pin = control_source._record(record, raw.decode(), report, inputs, request, len(labels))
            sys.addaudithook(offline)
        else:
            path, pin = args.witness
        meta, answers = control_source._verify(report, Path(path).read_bytes(), pin, request, labels)
        failed = score(report, list(control_source._primary(data, report["rows"])), meta, answers, labels)
    choice = report["choices"][0]
    if args.expect is not None and choice["sha256"] != args.expect:
        raise ValueError("focused control comparison differs from the supplied digest")
    if args.draft_rule:
        files.put(args.draft_rule, draft(report["focus"]))
    if getattr(args, "save_evidence", None):
        files.save(args.save_evidence, data)
    if args.html:
        from . import controls_page
        files.put(args.html, controls_page.render(report, choice["sha256"]).encode())
    if args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        describe(report, choice)
    return int(failed or args.check and bool(choice["unexpected"]))
