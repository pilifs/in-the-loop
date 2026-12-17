"""Compare the product graph with the pinned December factory reader.

From the checkout root, put the installed itl on PATH and run this script.
Only the adapter knows the factory rules or the selected historical edits.
"""
from argparse import ArgumentParser
import json
from collections import defaultdict
from pathlib import Path
from statistics import median
from time import perf_counter
import sys

from itl import Claim, History, Node
import session_review

TOOLS = Path(__file__).resolve().parents[2] / "llm-dlc/tools"
sys.path.insert(0, str(TOOLS))
from loop_review import bundle, digest, encode, files, impact, native, paths, proof_fork, question_scope

import factory_page

GENERATION = "054ff9ae17c3234823e6c684a12eda01537fc6c8a6c97462ff0d5ba0ea73c9f1"


def inventory(report):
    """Use the checked path reader's effective worker and context inputs."""
    def claim(q):
        jobs = [key for key in q["needs"] if key.startswith("job/")]
        context = [key for key in q["needs"] if not key.startswith("job/")]
        return Claim(q["case"] + "#" + q["id"], jobs, context, q["verdict"])

    nodes = [Node(key, row["needs"], row["kind"],
                  "reconstructed" if row["kind"] != "job" else "receipt and reconstructed dependencies",
                  row["gap"] or None, row.get("receiptSha256"))
             for key, row in report["nodes"].items()]
    return History(nodes, map(claim, report["questions"]), revision=digest(encode(report)),
                   omitted=report["questionsTotal"] - len(report["questions"]))


def capture(pin):
    history, inputs = paths.reference_inputs(pin, recorded=True)
    facts, sha = files.load(history, impact.HISTORY)
    return facts, sha, files.read(inputs, pin)[0], pin


def compare(history, report):
    selected = report["choices"][report["selected"]]
    result = history.fork(selected["changed"]).verify()
    states = {"available": "supported", "unknown": "unknown", "blocked": "reopened"}
    if [result.status(k) for k in history.claims] != [states[s] for s in selected["states"]]:
        raise ValueError("claim support differs from the factory replay")
    if result.affected != set(selected["blocked"]) or result.first != selected["changed"].keys() - set(selected["shadowed"]):
        raise ValueError("first changes or downstream occurrences differ from factory replay")
    return result


def sessions(h, report, result, keys, proof):
    """Bind the chronological session, coincident inputs and all applicable effort edits."""
    from loop_review import phase_replay
    generation = {"phase/" + row["run"]: "phase/" + previous
                  for row, previous in phase_replay.chains(proof["launches"]) if previous}
    turns, keep = [], []
    for pos, marker in enumerate(proof["session"], 1):
        run, leg = marker["run"], marker["leg"]
        key = "phase/" + run if leg == 1 else f"leg/{run}/{leg}"
        node = report["nodes"][key]
        if turns and generation.get(key) == turns[-1]["id"]:
            keep.append(key)
        row = {k: node[k] for k in ("position", "case", "generation", "commit", "run")}
        if row["position"] != pos or row["commit"] != marker["commit"]:
            raise ValueError("out of order session")
        row.update(id=key, repository="/".join(node["case"].split("/")[2:4]))
        if leg == 1:
            replay = proof_fork.review(proof, stage="domain", generation=node["generation"], effort="medium")
            if ["phase/" + r["run"] for r in replay["rows"] if r["outcome"] == "fresh"] != [key]:
                raise ValueError("expected exactly one effort change")
            row.update(branch=replay["branch"], effort=node["effort"])
        else:
            row["returned"] = node["returned"]
        turns.append(row)
    citations = {q["case"] + "#" + q["id"]: q["publication"] for q in report["questions"]
                 if q["case"] + "#" + q["id"] in keys}
    jobs = {"job/" + stamp[k] for stamp in citations.values() for k in ("job", "previousJob")}
    attempts = {k: report["nodes"][k]["boundary"] for k in jobs}
    edit, = result.changed
    session = dict(schema="itl-session/v1", history=h.pin, turns=turns, keep=keep, edit=edit,
                   citations=citations, attempts=attempts, comparison=json.loads(result.receipt()))
    study = session_review.compare(h, session)
    return session, study


def handoff(session, h):
    """Read the earlier Git snapshot, worker return and held-out answer separately."""
    import citation_handoff as cit
    from loop_review.pinned import LocalTree

    root = TOOLS.parents[1]
    case, = {key.split("#")[0] for key in session["citations"]}
    stamp = next(iter(session["citations"].values()))
    if not all(s == stamp for s in session["citations"].values()):
        raise ValueError("expected one shared return")
    first, retry = stamp["previousJob"], stamp["job"]
    a, b = (session["attempts"]["job/" + k] for k in (first, retry))
    # A request position identifies the next session marker. Take its
    # parent, before the subsequent session turns, as the handoff source.
    turn = session["turns"][b["position"] - 1]
    early = LocalTree(root, turn["commit"] + "^")
    later = LocalTree(root, stamp["before"])
    final = LocalTree(root, stamp["finish"])
    def result(key):
        return f"verification/results/{key[:4]}/{key[4:6]}/{key[6:8]}/{key}/result.json"
    def observations(key):
        return f"{case}/runs/{key}/observations.json"
    review = case + "/review.json"
    plans = [case + f"/plan-revisions/{i}.plan.json" for i in (1, 2)]
    start = early.read_many([review, *plans, a["locator"], b["locator"],
                             result(first), observations(first), result(retry), observations(retry)])
    if (result(retry) in start or observations(retry) in start
            or digest(start[review]) != stamp["beforeSha256"]
            or digest(start[result(first)]) != h.nodes["job/" + first].sha256):
        raise ValueError("unexpected evidence before return")
    before = encode(dict(schema="itl-before-return/v1", case=case, review=start[review].decode(),
                         plan=start[plans[0]].decode(), nextPlan=start[plans[1]].decode(),
                         firstRequest=start[a["locator"]].decode(), request=start[b["locator"]].decode(),
                         receipt=start[result(first)].decode(), observations=start[observations(first)].decode()))
    ticket = cit.prepare(before)
    arrived = later.read_many([result(retry), observations(retry), review])
    if (arrived[review] != start[review] or digest(arrived[result(retry)]) != h.nodes["job/" + retry].sha256):
        raise ValueError("different worker or earlier review")
    returned = encode(dict(schema="itl-worker-return/v1", receipt=arrived[result(retry)].decode(),
                           observations=arrived[observations(retry)].decode()))
    draft = cit.resume(ticket, returned)
    held = final.read_many([review])[review]
    if digest(held) != stamp["finishSha256"]:
        raise ValueError("different final review")
    summary = cit.check(before, returned, held, draft)
    if set(session["citations"]) != {case + "#" + q for q in summary["matched"]}:
        raise ValueError("draft outside selected claims")
    evidence = {"before.json": before, "return.json": returned, "final.json": held}
    pins = dict(schema="itl-citation-check/v1", session=digest(encode(session)), snapshot=early.sha,
                files={name: digest(data) for name, data in evidence.items()}, summary=summary)
    evidence["citations.json"] = encode(pins)
    return evidence, pins, len(ticket)


def publication(*, page=False, include_handoff=False):
    start = perf_counter()
    facts, sha, data, pin = capture(paths.ROUND_REFERENCE)
    branch = proof_fork.review(data["proof"], stage="domain", generation=GENERATION, effort="medium")["branch"]
    report = paths.compare(facts, sha, data, pin, branch, None, "original")
    ready = perf_counter()
    with inventory(report) as history:
        opened = perf_counter()
        preview = history.fork(report["choices"]["original"]["changed"])
        if preview.first != report["choices"]["original"]["changed"].keys() - set(report["choices"]["original"]["shadowed"]):
            raise ValueError("first divergence differs from factory replay")
        first = perf_counter()
        result = compare(history, report)
        verified = perf_counter()
        print("Publication", result.summary())
        keys = [k for k, c in history.claims.items() if result.status(k) == "reopened"
                and c.evidence and result.reusable(k) == c.evidence]
        key = keys[0]
        print(key, "can retain", *result.reusable(key))
        for route in result.explain(key):
            print(route["role"], " -> ".join(route["path"]))
        missing = result.reusable(key)[0]
        omission = history.fork(withhold=[missing]).verify()
        if omission.status(key) != "unknown":
            raise ValueError("omitted worker observation still supports a conclusion")
        print("Withhold one measurement", omission.summary())
        restored = History.restore(history.export(), expected=history.pin)
        with restored:
            restored.check(result.receipt())
        print("History", history.pin, "comparison", digest(result.receipt()))
        print("Milliseconds · factory import + historical replay %.2f · projection + open %.2f · "
              "first checked divergence %.2f · separate full comparison %.2f"
              % ((ready - start)*1000, (opened - ready)*1000, (first - opened)*1000, (verified - first)*1000))
        if page:
            counts = {len(result.reusable(k)) for k in keys}
            if len(counts) != 1 or not all("/apache/pulsar/25988/" in k for k in keys):
                raise ValueError("reference citation example no longer applies")
            session, study = sessions(history, report, result, keys, data["proof"])
            print("Session inventory SHA-256", study["parent"])
            view = factory_page.section(history, [factory_page.snapshot("Shared conversation", result)],
                                        report, retained=counts.pop())
            view["sessions"] = factory_page.sessions(session, study)
            starts = session_review.fresh(history, session)
            view["fresh"] = factory_page.starts(starts)
            evidence = {"publication.json": history.export(), "session.json": encode(session),
                        "partitions.json": encode(study), "starts.json": encode(starts)}
            if include_handoff:
                extra, pins, size = handoff(session, history)
                evidence.update(extra)
                view["handoff"] = dict(pins["summary"], pin=digest(extra["citations.json"]), size=size)
                print("Citation inventory SHA-256", view["handoff"]["pin"])
                print("Before SHA-256", pins["files"]["before.json"])
                print("Return SHA-256", pins["files"]["return.json"])
            return view, evidence


def prices(pin):
    intent = bundle.read(TOOLS / "loop_review/examples/earlier-stall-checks.json")
    study = paths.Scope(*capture(pin), intent, None)
    options = question_scope.tradeoffs(study, "rule")
    report, _ = question_scope.open_choice(study, options, 2)
    return study, report


def check_rule(study, plan, *, avoid_crossings):
    """Replay a purpose-and-estimate guard over every recorded worker plan."""
    if plan.unresolved:
        raise ValueError("a protected claim lacks evidence")
    answer = plan.candidate.verify()
    estimates = defaultdict(list)
    for purpose, estimate in sorted(plan.allowed):
        estimates[purpose].append(estimate)
    rule = question_scope.ExactRule(dict(study.original["policy"], keepJobs=[]), dict(estimates))
    replay = rule.project(study.history, study.sha, study.original)
    actual = {"job/" + r["id"] for r in replay["rows"] if r["open"]}
    if (actual != set(answer.changed) or replay["summary"]["violations"]
            or avoid_crossings and replay["summary"]["crossingPasses"]):
        raise ValueError("no matching rule on the full cohort")
    _, oracle = study.ordered.projection.trial(actual)
    codes = {"supported": "A", "unknown": "U", "reopened": "B"}
    if "".join(codes[answer.status(k)] for k in answer.history.claims) != oracle["states"]:
        raise ValueError("narrower rule differs from full factory projection")
    return rule, replay["summary"]["crossingPasses"]


def limits(study, h, changed, groups, refuted, passed):
    """Check one deployable guard at every attainable improvement."""
    def solve(cap):
        return h.plan(changed, preserve=refuted, eligible=groups, keep=passed,
                      group_by=lambda n: groups[n.id], max_reopened=cap)

    curve = solve(len(h.claims)).curve
    rules = []
    views = []
    for i, (cost, value) in enumerate(curve):
        plan = solve(cost)
        if plan.curve != curve[:i + 1] or len(plan.candidate.changed) != value:
            raise ValueError("inconsistent result at a tighter limit")
        rule, crossings = check_rule(study, plan, avoid_crossings=True)
        view = factory_page.snapshot(str(cost), plan.candidate, crossings)
        view.update(bands=rule.bands, rule=digest(rule.source()), plan=digest(plan.receipt()))
        views.append(view)
        rules.append(dict(limit=cost, source=rule.source().decode(), plan=json.loads(plan.receipt())))
    print(f"Verified {len(views)} policy choices · {len(refuted)} protected refutations · "
          f"{curve[0][1]} to {curve[-1][1]} changed requests")
    return factory_page.pack_limits(h, views, len(refuted)), encode(dict(
        schema="factory-limits/v1", parent=h.pin, proposed=sorted(changed),
        eligible=[[k, *groups[k]] for k in sorted(groups)], preserve=refuted, keep=sorted(passed), rules=rules))


def narrower(save=None, publication_view=None):
    _, original = prices(paths.FINITE_REFERENCE)
    study, expanded = prices(paths.FINITE_ROUNDS)
    with inventory(original) as before, inventory(expanded) as after:
        old = compare(before, original)
        compare(after, expanded)
        if tuple(before.claims) != tuple(after.claims):
            raise ValueError("different question inventories")
        changed = old.changed
        same = after.fork(changed).verify()
        protect = [k for k in after.claims if old.status(k) == "supported" and same.status(k) == "reopened"]
        print("Same", len(changed), "edits · additional losses from shared context", len(protect))
        groups = {k: (g["purpose"], g["estimate"]) for g in expanded["scope"]["groups"] for k in g["jobs"]}
        refuted = [k for k, c in after.claims.items() if c.verdict == "refuted"]
        passed = {"job/" + row["id"] for row in study.original["rows"]
                  if row["evidence"].get("status") == "passed" and any(s["crossed"] for s in row["steps"])}
        print("Linked refutations", len(refuted), "· historical passes newly crossing", len(passed.intersection(changed)))
        if save is not None:
            views = [factory_page.snapshot("Original edits", same, len(passed.intersection(changed)))]
        for name, promised, keep in [(f"Protect the extra {len(protect)}", protect, ()),
                                      ("Also keep refutations", protect + refuted, ()),
                                      ("Avoid pass crossings", protect + refuted, passed),
                                      ("Keep all linked claims", after.claims, passed)]:
            plan = after.plan(changed, preserve=promised, group_by=lambda n: groups[n.id], keep=keep)
            answer = plan.candidate
            rule, crossings = check_rule(study, plan, avoid_crossings=bool(keep))
            print(name, "· individually necessary exceptions", sum(map(len, plan.exceptions.values())),
                  "· grouped exceptions", len(plan.exceptions), "· remaining edits", len(answer.changed),
                  "· historical pass crossings", crossings, answer.summary())
            print("Rule", digest(rule.source()), "comparison", digest(answer.receipt()))
            if save is not None:
                views.append(factory_page.snapshot(name, answer, crossings))
            if plan.conflicts:
                label, pair = next(iter(plan.conflicts.items()))
                print("One inseparable pair", label, *pair)
        if save is not None:
            # The final proposal is the most protective one. The parent
            # inventory and the answers are separable for offline replay.
            if answer.summary()["supported"] != len(after.claims):
                raise ValueError("not all linked claims retained support")
            counts = study.original["summary"]
            budgets = factory_page.section(after, views, expanded, total=counts["total"],
                                           plans=counts["plans"], extra=len(protect))
            budgets["limits"], drafts = limits(study, after, changed, groups, refuted, passed)
            view, publication_files = publication_view
            page = factory_page.render(view, budgets)
            save.mkdir(mode=0o700)
            for name, raw in publication_files.items():
                files.put(save / name, raw)
            files.put(save / "history.json", after.export())
            files.put(save / "proposal.json", answer.receipt())
            files.put(save / "original.json", same.receipt())
            files.put(save / "runner_time.py", rule.source())
            files.put(save / "limits.json", drafts)
            files.put(save / "review.html", page)
            print("Open", save / "review.html")
            print("Policy inventory SHA-256", digest(drafts))
            print("Private comparison · history SHA-256", after.pin)
        first, full = [], []
        for _ in range(11):
            t = perf_counter()
            trial = after.fork(changed)
            mid = perf_counter()
            trial.verify()
            if trial.receipt() != same.receipt():
                raise ValueError("comparison changed on repeat")
            first.append((mid - t)*1000)
            full.append((perf_counter() - t)*1000)
        print("Median of 11 · %d nodes · incremental %.2f ms · including full replay and receipt check %.2f ms"
              % (len(after.nodes), median(first), median(full)))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, help="save a private offline review, protective rule and comparisons in a new directory")
    parser.add_argument("--handoff", action="store_true",
                        help="also check a Pulsar citation draft using historical Git snapshots")
    options = parser.parse_args()
    if options.handoff and not options.save:
        parser.error("--handoff needs a new directory selected with --save")
    print("Factory reader", "Rust" if native.library() else "Python", "· product reader Rust + Python replay")
    publication_view = publication(page=options.save is not None, include_handoff=options.handoff)
    narrower(options.save, publication_view)
