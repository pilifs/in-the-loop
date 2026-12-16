"""Check a separately witnessed publisher edit on historical and generated calls."""
from collections import defaultdict
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

from . import controls, digest, encode, files, finite_calls, finite_v1, proposal, review_reference, witness

FRAME = "factory-finite-exchange/v1"
SCHEMA = "factory-finite-source-review/v1"
BASE = proposal._source(finite_v1)
BRANCHES = {
    "hop-test.loop": review_reference.EXAMPLES["hop"][2],
    "tika-detector-test.loop": "99f59037470886618c2dd95b51ae7a919f78cc075617d09085f12e8a385b8eec",
}


def draft(require):
    """Generate from trusted baseline bytes alone. The caller supplies no program text."""
    checks = {
        "stable": ('prediction = control["expected"]\n'
                   '    if json.dumps(prediction["parent"], sort_keys=True) != json.dumps(prediction["fix"], sort_keys=True):\n'
                   '        return Decision("open", {}, "The control predicts different outcomes")'),
        "subject": ('if claim.get("subjectId") != control.get("subjectId"):\n'
                    '        return Decision("open", {}, "The control has a different subject")'),
        # An implicit name is admissible only with a unique deployment.
        "deployment": ('if ("deployment" in claim and "deployment" in control\n'
                       '            and claim["deployment"] != control["deployment"]):\n'
                       '        return Decision("open", {}, "The control names a different deployment")'),
        "anchor": ('if control.get("control") != control["id"]:\n'
                   '        return Decision("open", {}, "The control depends on another question")'),
    }
    if "cascade" in require:
        raise ValueError("following control dependencies needs the whole assessment outside qualify()")
    source = BASE.decode()
    if "stable" in require:
        source = source.replace("from typing", "import json\nfrom typing")
    mark = "    if _both(claim):"
    return source.replace(mark, "".join("    " + checks[k] + "\n" for k in require) + mark).encode()


def _branches(data, rows):
    """These two previously verified worker packets are fixed regression inputs, never new graph claims."""
    from . import jvm_comparison, jvm_replay

    index = {(r["case"], r["id"]): i for i, r in enumerate(rows) if not r["gap"]}
    for name, pin in BRANCHES.items():
        packet, _ = files.unpack(review_reference._example(name), pin)
        case = packet["directory"]
        if data["reviews"].get(case + "/review.json") != packet["published"]:
            continue
        path = case + "/runs/" + packet["original"] + "/observations.json"
        if data["observations"].get(path) != packet["before"]["files"]["observations.json"]:
            raise ValueError("branch measurements belong to another original observation")
        doc = json.loads(packet["published"])
        questions = [(None, q) for q in doc["qualifiedQuestions"]]
        fresh = jvm_comparison._execution(packet["after"], packet["fact"], doc)
        claims = jvm_replay._registration(doc, questions, fresh.meta["deployment"])
        graded = jvm_replay._grade(claims, fresh, doc["environmentAdmission"], baseline=False)
        for key, decision in jvm_replay._decide(graded).items():
            i = index[case, key]
            claim = graded[key]
            yield (claim, graded[claim["control"]]), dict(index=i, job=packet["fact"]["id"],
                packetSha256=pin, receiptSha256=packet["receiptSha256"], before=decision.verdict,
                beforeSides=decision.sides)


def _examples(indexed):
    """Distinguish a changed prediction from a changed measurement even if history cannot."""
    for i, (claim, control) in indexed:
        if (claim["role"].lower() != "intent" or claim["id"] == control["id"]
                or control.get("control") != control["id"] or claim.get("subjectId") != control.get("subjectId")
                or claim.get("deployment") != control.get("deployment")
                or any(r["conclusion"] != "matched" for r in claim["sides"].values())
                or any(set(r["observation"]) != {"return"} for r in control["sides"].values())):
            continue
        for name, fix, prediction in (
                ("Same fragment prediction, different matching returns", "ok B", ["ok"]),
                ("Same return, different matching fragments", "ok A", ["ok", "A"])):
            sides = {s: dict(control["sides"][s], observation={"return": value})
                     for s, value in (("parent", "ok A"), ("fix", fix))}
            expected = {"parent": {"contains": ["ok"]}, "fix": {"contains": prediction}}
            probe = dict(control, sides=sides, expected=expected)
            observations = {s: r["observation"] for s, r in sides.items()}
            if (not all(controls._agrees(expected[s], obs) for s, obs in observations.items())
                    or finite_v1.qualify(claim, probe, controls._agrees).verdict != "established"):
                raise ValueError("cannot establish the generated fragment example")
            yield (claim, probe), dict(index=i, test=name, unstable=expected["parent"] != expected["fix"],
                                       expectedPredictions=expected, observations=observations)
        break


def _questions(data, rows, calls):
    indexed = [(i, calls[r["case"], r["id"]]) for i, r in enumerate(rows) if not r["gap"]]
    groups, labels = [], []
    for i, pair in indexed:
        groups.append((pair, True))
        labels.append(("history", i))
        labels.extend(("invariant", dict(index=i, test=name))
                      for name, _ in finite_calls.omissions(pair[0]["id"] == pair[1]["id"]))
    for kind, examples in (("branch", _branches(data, rows)), ("simulation", _examples(indexed))):
        for pair, detail in examples:
            groups.append((pair, False))
            labels.append((kind, detail))
    return finite_calls.inputs(groups), labels


def _program(source):
    out = io.BytesIO()
    with ZipFile(out, "w") as archive:
        for name, raw in (("__main__.py", proposal._source(finite_calls)), ("finite_review.py", source.encode())):
            info = ZipInfo(name)
            info.create_system = 3
            archive.writestr(info, raw)
    return out.getvalue()


def _answers(result, sha, size):
    if (set(result) == {"inputsSha256", "stopped", "error"} and result["inputsSha256"] == sha
            and type(result["stopped"]) is int and 0 <= result["stopped"] < size
            and isinstance(result["error"], str) and result["error"].isidentifier()):
        return None
    if (set(result) != {"inputsSha256", "decisions", "order"} or result["inputsSha256"] != sha
            or not isinstance(result["decisions"], list) or not isinstance(result["order"], list)):
        raise ValueError("finite answers belong to another request")
    decisions, order = result["decisions"], result["order"]
    if (len(order) != size or any(type(n) is not int for n in order)
            or list(dict.fromkeys(order)) != list(range(len(decisions)))
            or len(set(map(encode, decisions))) != len(decisions)):
        raise ValueError("missing, repeated or out-of-order finite answers")
    for d in decisions:
        if (set(d) != {"verdict", "sides", "reason"} or d["verdict"] not in ("open", "established", "refuted")
                or d["reason"] is not None and not isinstance(d["reason"], str)
                or not isinstance(d["sides"], dict) or set(d["sides"]) - set(controls.SIDES)
                or any(v not in ("established", "refuted") for v in d["sides"].values())):
            raise ValueError("invalid finite decision")
    return [decisions[n] for n in order]


def _record(path, source, report, inputs, sha, size):
    from . import exchange

    program = _program(source)
    with exchange.journal(path, FRAME) as (pin, publish):
        publish(dict(selection=report["selected"], choiceSha256=report["choices"][report["selected"]]["sha256"],
                     source=source, programSha256=digest(program), inputsSha256=sha))
        print("Finite review witness ·", pin, file=sys.stderr, flush=True)
        status, code, raw = exchange.observe(program, inputs)
        answers = None
        if raw is not None:
            try:
                value = json.loads(raw)
                _answers(value, sha, size)
                if encode(value) + b"\n" != raw:
                    raise ValueError("noncanonical reply")
                answers = value
            except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
                status = "invalid"
        publish(dict(status=status, exit=code, answers=answers))
    return path, pin


def _verify(report, raw, pin, sha, labels):
    frames = list(witness._verify(raw, pin, FRAME))
    if len(frames) != 2:
        raise ValueError("expected the finite registration and one signed completion")
    (_, plan), (_, reply) = frames
    registered, source = plan["selection"], plan["source"]
    if (type(registered) is not int or not 0 <= registered < len(report["choices"]) or not isinstance(source, str)
            or plan != dict(selection=registered, choiceSha256=report["choices"][registered]["sha256"],
                            source=source, programSha256=digest(_program(source)), inputsSha256=sha)):
        raise ValueError("finite witness belongs to another rule, review or set of calls")
    if (set(reply) != {"status", "exit", "answers"} or reply["status"] != "returned"
            or type(reply["exit"]) is not int or reply["exit"] != 0):
        raise ValueError(f"finite candidate did not return valid answers ({reply.get('status')})")
    result = reply["answers"]
    decisions = _answers(result, sha, len(labels))
    if decisions is None:
        kind, detail = labels[result["stopped"]]
        row = report["rows"][detail if kind == "history" else detail["index"]]
        call = detail["test"] if kind in ("invariant", "simulation") else kind
        raise ValueError(f"candidate stopped at {row['case']} · {row['id']} · {call} · {result['error']}")
    diff = "".join(proposal.diff("llm-dlc/tools/finite_review.py", BASE, source.encode()))
    implementation = dict(registered=registered, witness=pin, journalSha256=digest(raw), inputsSha256=sha,
                          programSha256=plan["programSha256"], answersSha256=digest(encode(reply["answers"])),
                          sourceSha256=digest(source.encode()), diff=diff, readerSha256=files.source_digest(sys.modules[__name__]))
    return implementation, decisions


def _outcome(verdicts):
    # assessment_evidence.primary_outcome with covered="covered", restricted to complete Intent sets.
    if verdicts == {"established"}:
        return "covered"
    if verdicts == {"refuted"}:
        return "refuted"
    return "partial" if "established" in verdicts else "open"


def _primary(data, rows):
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        if r["role"].lower() == "intent":
            groups[r["case"]].append(i)
    for case, indices in groups.items():
        if any(rows[i]["gap"] for i in indices):
            continue
        before = _outcome({rows[i]["verdict"] for i in indices})
        if before != json.loads(data["reviews"][case + "/review.json"])["primaryOutcome"]:
            raise ValueError(f"{case} · primary outcome differs from replay")
        yield indices, before


def _score(report, primaries, implementation, answers, labels):
    decisions, branches, simulations, violations = {}, [], [], []
    n = 0
    for (kind, detail), answer in zip(labels, answers, strict=True):
        if kind == "history":
            decisions[str(detail)] = answer
        elif kind == "branch":
            branches.append(dict(detail, **answer))
        elif kind == "simulation":
            simulations.append(dict(detail, **answer))
        else:
            n += 1
            if answer["verdict"] != "open" or answer["sides"]:
                violations.append(dict(detail, **answer))
    implementation.update(decisions=decisions, branches=branches, generated=n+len(simulations),
                          invariants=n, violations=violations, simulations=simulations)
    rows = report["rows"]
    primary = [(indices, before, _outcome({decisions[str(i)]["verdict"] for i in indices}))
               for indices, before in primaries]
    baseline = {i: (r["verdict"], {s: v["finiteVerdict"] for s, v in r["sides"].items() if "finiteVerdict" in v})
                for i, r in enumerate(rows) if not r["gap"]}
    for choice in report["choices"]:
        opened = choice["reopened"]

        def proposed(i, prior):
            return ("open", {}) if str(i) in opened else prior

        choice["mismatches"] = [i for i, prior in baseline.items()
                                if proposed(i, prior) != (decisions[str(i)]["verdict"], decisions[str(i)]["sides"])]
        choice["branchMismatches"] = [j for j, b in enumerate(branches)
                                       if proposed(b["index"], (b["before"], b["beforeSides"])) != (b["verdict"], b["sides"])]
        choice["simulated"] = []
        for sim in simulations:
            expected = "open" if sim["unstable"] and "stable" in choice["require"] else "established"
            if sim["verdict"] != expected or sim["sides"]:
                choice["simulated"].append(dict(sim, expected=expected))
        changed = []
        for indices, before, actual in primary:
            target = _outcome({proposed(i, baseline[i])[0] for i in indices})
            if target != before or actual != before:
                changed.append(dict(index=indices[0], before=before, proposed=target, actual=actual))
        choice["primary"] = dict(assessed=len(primary), outside=report["withQuestions"]-len(primary), changed=changed)
        del choice["sha256"]
    report["proposalSha256"] = report.pop("comparisonSha256")
    report.update(schema=SCHEMA, implementation=implementation)
    controls.seal(report)
    selected = report["choices"][report["selected"]]
    return bool(violations or selected["mismatches"] or selected["branchMismatches"] or selected["simulated"])


def review(report, data, calls, source, record, supplied, offline):
    primary = list(_primary(data, report["rows"]))
    inputs, labels = _questions(data, report["rows"], calls)
    sha = digest(inputs)
    if source:
        supplied = _record(record, source.read_bytes().decode(), report, inputs, sha, len(labels))
        sys.addaudithook(offline)
    path, pin = supplied
    implementation, answers = _verify(report, Path(path).read_bytes(), pin, sha, labels)
    return _score(report, primary, implementation, answers, labels)


def describe(report, choice):
    impl, rows = report["implementation"], report["rows"]
    primary = choice["primary"]
    print("Candidate SHA-256", impl["sourceSha256"])
    print("Local exchange witness", impl["witness"], "· registered",
          ", ".join(report["choices"][impl["registered"]]["require"]) or "none")
    print(f"Against this proposal · {len(choice['mismatches'])}/{len(impl['decisions'])} historical differences · "
          f"{len(choice['branchMismatches'])}/{len(impl['branches'])} separate worker differences")
    print(f"Generated · {len(impl['violations'])}/{impl['invariants']} violations on missing evidence · "
          f"{len(choice['simulated'])}/{len(impl['simulations'])} fragment examples differ")
    print(f"Primary outcomes · {primary['assessed']} with complete intent evidence · {primary['outside']} outside scope")
    for item in primary["changed"]:
        print(" ", rows[item["index"]]["case"], "· published", item["before"], "· proposed", item["proposed"],
              "· candidate", item["actual"])
    if choice["mismatches"]:
        i = choice["mismatches"][0]
        r, decision = rows[i], impl["decisions"][str(i)]
        expected = "open" if str(i) in choice["reopened"] else r["verdict"]
        print("First mismatch ·", r["case"], "·", r["id"], "→", r["control"],
              "· proposed", expected, "· candidate", decision["verdict"])
        if expected == decision["verdict"]:
            sides = {s: v["finiteVerdict"] for s, v in r["sides"].items() if "finiteVerdict" in v}
            print("  Side verdicts · proposed", {} if expected == "open" else sides, "· candidate", decision["sides"])
    for row in impl["violations"][:1] + choice["simulated"][:1]:
        print("First failed simulation ·", rows[row["index"]]["case"], "·", rows[row["index"]]["id"],
              "·", row["test"], "· candidate", row["verdict"])
    for j in choice["branchMismatches"][:1]:
        b = impl["branches"][j]
        print("First separate worker mismatch ·", b["job"], "·", rows[b["index"]]["id"], "· candidate", b["verdict"])
