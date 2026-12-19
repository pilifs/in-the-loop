"""Time shared support on synthetic cases and the public jury. Run with Python -I -S -B."""
from io import BytesIO
from itertools import islice
from pathlib import Path
from resource import getrusage, RUSAGE_SELF, RUSAGE_CHILDREN
from statistics import median
import subprocess
import sys
from time import perf_counter
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_inference import Ledger, decode, encode, pin, require
from itl_questions import QuestionIndex, crossed, evaluate
from itl_support import Projection, Study, compare, compare_thresholds, compare_uncertainty, impact_breakdown, profile

CASES, BATCHES, SAMPLE = 8192, 128, 33
SPEC = dict(schema="itl-support/v1", operation="support", input="checks", group="required",
            rule={"type": "all"}, examples=["case-0"], title="Which checks have full evidence?",
            assumptions="Each check requires the same plan, a batch receipt and its own result.")


def project():
    h = Ledger()
    h.add("plan", "evidence", "schedule", facts={"value": True})
    for i in range(BATCHES):
        h.add(f"batch-{i}", "evidence", "register", facts={"value": True})
    for i in range(CASES):
        batch = f"batch-{i % BATCHES}"
        result = h.add(f"result-{i}", "evidence", "results", facts={"value": True})
        # Two citations of a batch receipt establish one requirement.
        h.add(f"case-{i}", "case", "schedule", mode="derived",
              facts={"groups": {"required": ["plan", batch, result]}},
              links=[("uses", "plan", "schedule"), ("cites", batch, "setup"),
                     ("cites", batch, "control"), ("uses", result, "measurement")])
    return h


def wide_case(size=2048):
    """One case with many distinct reports. Check against full inputs on selected trials."""
    p = Projection()
    inputs = [p.evidence(f"r{i}", f"log/{i}", "yes", origin=f"o{i}") for i in range(size)]
    p.case("all", "register", {"required": inputs})
    for rule in (dict(type="all"),
                 dict(type="threshold", minimum=size // 2, choices=["yes", "no"], outcomes=["pass", "fail"]),
                 dict(type="agreement", minimum=2)):
        spec = dict(SPEC, rule=rule, input="default", examples=["all"])
        study = Study(p.ledger, spec)
        start = perf_counter()
        result = study.answer(withdraw_each=True)
        elapsed = perf_counter() - start
        trials = result["impact"]["trials"]
        require([t["without"] for t in trials] == inputs, "wrong wide case order")
        for i in (0, size // 2, size - 1):
            direct = study.answer(without=[inputs[i]])
            case, = trials[i]["cases"]
            require(trials[i]["view_sha256"] == direct["view_sha256"]
                    and all(case.get(f) == direct["cases"]["all"].get(f)
                            for f in ("state", "reason", "value", "possible")), "wide case mismatch")
        print(f"{size} inputs in one case · {rule['type']} · {elapsed:.4f}s", pin(encode(result)))


def timed(label, task):
    times = []
    for _ in range(6):
        start = perf_counter()
        result = task()
        times.append(perf_counter() - start)
    print(f"{label} · median of six {1000 * median(times):.1f} ms")
    return result


def many_thresholds():
    """Change both the minimum and labels on overlapping three-record plans."""
    p = Projection()
    for i in range(512):
        p.evidence(f"x{i}", f"file#{i}", "agree" if i % 5 else "oppose")
    for i in range(CASES):
        p.case(str(i), "schedule", dict(votes=["x0", f"x{(i + 1) % 511 + 1}", f"x{(i + 2) % 511 + 1}"]))
    rule = dict(type="threshold", minimum=2, choices=["agree", "oppose"], outcomes=["A", "B"])
    spec = dict(SPEC, rule=rule, group="votes", examples=[])
    left = Study(p.ledger, spec)
    right = Study(p.ledger, dict(spec, rule=dict(rule, minimum=3, outcomes=["met", "below"])))
    a, b = left.answer(), right.answer()
    tests = timed("Thresholds on two answers", lambda: compare_thresholds(a, b))
    full = timed("Full comparison after relabeling", lambda: compare(a, b))
    replayed = left.answer()
    unchanged = timed("Full comparison of matching answers", lambda: compare(a, replayed))
    fresh = timed("Recalculate both answers and compare thresholds",
                  lambda: compare_thresholds(left.answer(), right.answer()))
    require(fresh == tests == full["thresholds"] and full["different_values"] == a["roster"]
            and list(full["details"]) == unchanged["unchanged"] == a["roster"] and not unchanged["details"]
            and len(tests["met_only_left"]) + len(tests["same_result_new_label"]) == CASES,
            "different threshold or label comparison")
    print(CASES, "cases", len(tests["met_only_left"]), "changed tests", len(encode(tests)), "summary bytes")


def many_origins():
    """Each source supplies two reports. Every report also occurs in two smaller cases."""
    p = Projection()
    ids = [p.evidence(f"r{i}", "log", "Y", origin=f"source-{i // 2}") for i in range(400)]
    p.case("all", "register", {"required": ids})
    for i, key in enumerate(ids):
        p.case(f"pair-{i}", "register", {"required": [key, ids[(i + 1) % len(ids)]]})
    study = Study(p.ledger, dict(SPEC, rule=dict(type="agreement", minimum=1)))
    names = list(study.origins())
    grouped = timed("200 origin trials including single checks", study.origin_impact)
    full = timed("200 separate full answers, no single checks", lambda: [
        study.answer(without_origin=[name])["counts"] for name in names])
    for name, counts, trial in zip(names, full, grouped["trials"], strict=True):
        require(trial["origin"] == name and trial["counts"] == dict(lost=1, retained=3)
                and trial["only_together"] == dict(lost=1) and counts == dict(determined=400, unresolved=1),
                "different losses for " + name)


def measure_jury():
    itl = Path(__file__).resolve().parents[1]
    project = itl / "projects/pelican"
    sys.path.insert(0, str(project / "python"))
    import project_jury

    spec = decode((project / "questions/condition.json").read_bytes())
    two = dict(spec, rule=dict(type="agreement", minimum=2), assumptions="Require both reader models.")
    raw = project_jury.project((itl.parent / project_jury.SOURCE).read_bytes()).export()
    expected = tomllib.loads((itl / "project.toml").read_text())["projects"]["pelican"]["inputs"]["jury"]["sha256"]
    h = timed("Check jury inventory", lambda: Ledger.read(BytesIO(raw), expected=expected))
    study = timed("Index study", lambda: Study(h, spec))
    first = Study(project_jury.project((itl.parent / project_jury.SOURCE).read_bytes(), reread=False), two)
    both = Study(h, two)
    old, new = first.answer(), both.answer()
    diff = timed("Compare unresolved jury cases", lambda: compare_uncertainty(old, new))
    full = timed("Compare both jury answers", lambda: compare(old, new))
    fresh = timed("Recalculate and compare jury answers", lambda: compare(first.answer(), both.answer()))
    require(fresh == full and full["uncertainty"] == diff and diff["unresolved"]["both"] == 526,
            "different unresolved cases")
    print("Uncertainty", len(encode(diff)), "bytes of", len(encode(full)), "comparison bytes")
    a, b = dict(without_origin=["Luna"]), dict(without_origin=["Haiku"])
    origins = timed("Whole model losses, including single mark comparisons", study.origin_impact)
    one = timed("Whole model losses at pitch-017", lambda: study.origin_impact(case="pitch-017"))
    separate = timed("Both model withdrawals plus the single mark sweep",
                     lambda: [study.answer(**a), study.answer(**b), study.answer(withdraw_each=True)])
    require(origins["summary"]["lost"] == dict(maximum=12, origins=["Luna"])
            and one["trials"][1]["cases"][0]["alone"] == []
            and separate[2]["impact"]["counts"].get("lost", 0) == 0, "wrong losses on the jury")
    result = timed("Withdraw Luna on index", lambda: study.answer(**a))
    require(result == timed("Fresh study on checked inventory", lambda: evaluate(h, spec, a)), "result differs")
    print(len(raw), "inventory bytes", len(encode(result)), "answer bytes", pin(encode(result)))
    sweep = timed("Withdraw Luna then try every remaining mark", lambda: study.answer(**a, withdraw_each=True))
    trials = sweep["impact"]["trials"]
    hidden = result["view"]["without"]
    start = perf_counter()
    for trial in trials[:SAMPLE]:
        direct = study.answer(without=[*hidden, trial["without"]])
        case, = trial["cases"]
        require(direct["view_sha256"] == trial["view_sha256"]
                and all(direct["cases"][case["case"]].get(k) == case.get(k) for k in ("state", "reason", "value")),
                "direct trial differs after source withdrawal")
    print(f"{len(hidden)} withheld · {len(trials)} trials · {SAMPLE} full answers {perf_counter()-start:.4f}s")
    direct_pins = timed("Re-encode all ordered IDs separately for trial pins", lambda: [
        pin(encode(dict(base=h.revision, kind="hypothetical", without=[*hidden, t["without"]]))) for t in trials])
    require(direct_pins == [t["view_sha256"] for t in trials], "trial pin differs from expanded ID view")
    index = QuestionIndex(h)
    start = perf_counter()
    index.add("remaining", spec, a)
    print(f"Prepare record lookup on the restricted jury · {1000*(perf_counter()-start):.1f} ms")
    matches = timed("Look up every remaining mark with references and paths", lambda: [
        index.lookup(t["without"])["studies"]["remaining"]["matches"] for t in trials])
    direct = timed("Resolve the origin for each separate Study.uses call", lambda: [
        study.uses(t["without"], **a) for t in trials])
    require(matches == direct and [m[0]["view_sha256"] for m in matches] == direct_pins,
            "a lookup changed its reading or trial pin")
    data = timed("Encode and pin restricted sweep", lambda: (buf := encode(sweep), pin(buf)))
    print(len(data[0]), "bytes", data[1], sweep["impact"]["counts"])
    pins = timed("Four independent readings through pins",
                 lambda: [pin(encode(evaluate(h, rule, view))) for view in (a, b) for rule in (spec, two)])
    grid = timed("Cross both rules and views including pins", lambda: crossed((h, spec, a), (h, two, b)))
    require(pins == [c["result_sha256"] for c in grid["cells"]], "different jury result pins")


def measure_recovery():
    h = project()
    study = Study(h, SPEC)
    hidden = list(h.ids("evidence"))
    answer = study.answer(without=hidden)
    start = perf_counter()
    table = study.recovery(without=hidden)
    read = perf_counter()
    raw = encode(table)
    digest = pin(raw)
    end = perf_counter()
    require(table["counts"] == {"recoverable": CASES} and table["view_sha256"] == answer["view_sha256"],
            "wrong common recovery view")
    for key, row in table["cases"].items():
        require(row["restore"] == answer["cases"][key]["inputs"] and row["after"]["state"] == "covered",
                f"wrong recovery at {key}")
    print(f"{len(hidden)} withheld together · {CASES} cases · recovery {read-start:.4f}s · "
          f"encode/pin {end-read:.4f}s · {len(raw)} bytes", digest)
    print("Peak RSS so far in KiB (Linux)", getrusage(RUSAGE_SELF).ru_maxrss)

    # Many alternatives in one case. An explicit list of all minimum
    # sets would have binomial(8192, 4096) entries.
    p = Projection()
    keys = [p.evidence(str(i), "registry", "yes") for i in range(CASES)]
    p.case("wide", "plan", {"required": keys})
    rule = dict(type="threshold", choices=["yes", "no"], outcomes=["pass", "fail"], minimum=CASES // 2)
    study = Study(p.ledger, dict(SPEC, rule=rule))
    start = perf_counter()
    plan = study.recovery(without=keys)
    elapsed = perf_counter() - start
    item = plan["cases"]["wide"]
    require(item["restore"] == keys[:CASES // 2] and item["options"] == [[k] for k in keys]
            and item["after"]["value"] == "pass", "wrong compact options")
    print(f"{len(keys)} votes · minimum {item['minimum']} · recovery {elapsed:.4f}s · {len(encode(plan))} bytes")


def measure():
    start = perf_counter()
    h = project()
    built = perf_counter()
    raw, revision = h.export(), h.revision
    exported = perf_counter()
    del h
    h = Ledger.read(BytesIO(raw), expected=revision)
    checked = perf_counter()
    study = Study(h, SPEC)
    indexed = perf_counter()
    answer = study.answer()
    cited = perf_counter()
    encoded = encode(answer)
    digest = pin(encoded)
    saved = perf_counter()
    require(answer["counts"] == {"covered": CASES}
            and answer["cases"]["case-0"]["visible"] == ["plan", "batch-0", "result-0"]
            and answer["citations"]["plan"]["source"] == "schedule"
            and [link[1] for link in h["case-0"]["links"]] == ["plan", "batch-0", "batch-0", "result-0"],
            "wrong initial coverage or citations")
    print(len(h), "observations", len(raw), "inventory bytes", revision)
    print(CASES, "cases", len(encoded), "result bytes", digest)
    print(f"project {built-start:.4f}s · export {exported-built:.4f}s · read/check {checked-exported:.4f}s "
          f"· index {indexed-checked:.4f}s · answer {cited-indexed:.4f}s · encode/pin {saved-cited:.4f}s")
    print(f"first cited answer from bytes {cited-exported:.4f}s · from scratch {cited-start:.4f}s")

    start = perf_counter()
    subprocess.run([sys.executable, "-I", "-S", "-B", __file__, revision, digest], input=raw, check=True)
    print(f"cold replay through result pin, including process startup and pipe {perf_counter()-start:.4f}s")

    start = perf_counter()
    plan = profile(h, "required")
    rebuilt = perf_counter()
    reused = study.profile()
    end = perf_counter()
    require(plan == reused and plan["slots"] == 3 * CASES and plan["distinct"] == CASES + BATCHES + 1
            and plan["values"] == [dict(first="plan", case="case-0", value=True, count=plan["distinct"])],
            "profile lost an ID or repeated a shared record")
    print(f"plan profile from checked ledger {rebuilt-start:.4f}s · on index {end-rebuilt:.4f}s · "
          f"{len(encode(plan))} bytes · {plan['slots']} slots · {plan['distinct']} distinct IDs")

    # Identical order and cutoff. The first item touches every case. Then alternate batch and leaf.
    start = perf_counter()
    sample = list(islice(study.trials(), SAMPLE))
    sparse = perf_counter() - start
    full = 0
    require(len(sample) == SAMPLE and [len(rows) for _, rows in sample[:3]] == [CASES, CASES // BATCHES, 1],
            "different trial design")
    for item, rows in sample:
        start = perf_counter()
        other = study.answer(without=[item])
        full += perf_counter() - start
        require(other["roster"] == answer["roster"]
                and rows == {k: v for k, v in other["cases"].items() if answer["cases"][k] != v},
                f"wrong affected membership or case detail without {item}")
    print(f"{SAMPLE} withdrawals on one index · affected rows {sparse:.4f}s · full answers {full:.4f}s")
    start = perf_counter()
    count = sum(len(rows) for _, rows in study.trials())
    require(count == 3 * CASES, "wrong shared membership count")
    print(f"all {len(answer['citations'])} withdrawals · {count} affected rows · {perf_counter()-start:.4f}s")
    start = perf_counter()
    report = study.answer(withdraw_each=True)
    swept = perf_counter()
    impact = report["impact"]
    require(impact["counts"] == {"lost": count} and len(impact["trials"]) == len(answer["citations"]),
            "wrong number of withdrawals or losses")
    encoded = encode(report)
    digest = pin(encoded)
    end = perf_counter()
    print(f"full withdrawal report {swept-start:.4f}s · encode/pin {end-swept:.4f}s · {len(encoded)} bytes", digest)
    start = perf_counter()
    subprocess.run([sys.executable, "-I", "-S", "-B", __file__, revision, digest, "--withdraw-each"],
                   input=raw, check=True)
    print(f"cold withdrawal replay through result pin {perf_counter()-start:.4f}s")
    grouped = timed("Group withdrawals by direct citation labels", lambda: impact_breakdown(h, report, by_link="cites"))
    missing, batch = grouped["groups"]
    require(missing["key"] == [[]] and missing["counts"] == {"lost": 2 * CASES}
            and batch["key"] == [["setup", "control"]] and batch["counts"] == {"lost": CASES}
            and batch["records"] == BATCHES, "counted repeated citations or dropped unlabeled pairs")
    raw = timed("Encode withdrawal groups", lambda: encode(grouped))
    print(len(raw), "bytes across", count, "pairs")
    print("peak RSS in KiB (Linux) · main", getrusage(RUSAGE_SELF).ru_maxrss,
          "· replay", getrusage(RUSAGE_CHILDREN).ru_maxrss)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        measure()
        wide_case()
        measure_jury()
        many_thresholds()
        many_origins()
        measure_recovery()
    else:
        _, inventory_pin, result_pin, *options = sys.argv
        require(options in ([], ["--withdraw-each"]), "unknown replay option")
        checked = Ledger.read(sys.stdin.buffer, expected=inventory_pin)
        result = Study(checked, SPEC).answer(withdraw_each=bool(options))
        require(pin(encode(result)) == result_pin, "cold replay differs")
