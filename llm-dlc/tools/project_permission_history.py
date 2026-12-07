"""Qualify collector-backed cyclic public slot histories and index each repaired obligation independently."""
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import re

from project_evidence import JobOutput, digest, job_setup, load, within
from frame_evidence import require, unchanged_controls
from project_pr import folder


OVERLAP = "q17"
WAVES = "q18"
IDLE = ("idle", 0, 0)
SCOPE = "cyclic original-instruction refinement"


def frame_cover(packet, certificate):
    """Read the collected single-actor factors without executing case code or launching a checker."""
    paths = (
        "l0 l1 n0 n1 n12 n13 l4 l5 l8 l9 l12 l13 l16 l17 l18",
        "l21+ l41 l42", "l21- l24 l27 l28 l29 v0 v1 v10 v11", "f0 f2 v14 l32 l37 l40",
        "r0 r3 r4 r7 r8 r11 r12", "r15 r16 r17", "r20 r21 r22 b0 b1 b2 b5", "b8 r27",
    )
    following = {a:b for path in paths for a,b in zip(path.split(), path.split()[1:])}
    frames = {tuple(key):stack for key,stack in certificate["frames"]}
    require(len(frames) == len(certificate["frames"]) == packet["localFrames"], "duplicate or missing private frame")
    moves = {(tuple(key), cell, mark):(tuple(target), newcell, event, value)
             for (key,cell,mark),(target,newcell,event,value) in certificate["moves"]}
    require(len(moves) == len(certificate["moves"]) == packet["localSteps"], "duplicate or missing local transition")
    wave = packet["claim"] == WAVES
    require(frames["l0",1] == [["l",0,["r",1],[]]] and frames["l0",2] == [["l",0,["r",2],[]]]
            and frames["r0",0] == [["r",0,["r","unassigned"],[]]], "wrong initial public frame")
    count = 0
    for key, stack in frames.items():
        site, word = key
        root, top = stack[0], stack[-1]
        expected_site = top[0] + str(top[1])
        if expected_site == "l21":
            require(len(top[3]) == 1 and type(top[3][0]) is bool, "branch needs original strong CAS result")
            expected_site += "+" if top[3][0] else "-"
        require(site == expected_site and root[0] in ("l","r") and root[2][0] == "r", "different original public PC or receiver")
        if root[0] == "l":
            require(root[2] == ["r", word] and word in (1,2), "attempted pool differs from the caller argument")
            if top[0] in ("n","v","f"):
                require(top[2] == [word], "nonnull check or formatting receives another pool")
        else:
            if root[1] <= 15:
                require(root[2] == ["r","unassigned"] and (root[3] == [word or None] if root[1] == 15 else word == 0),
                        "unassigned local or original exchanged word changed")
            else:
                require(root[2] == ["r",word or None], "saved installation changed")
            if top[0] in ("b","t"):
                require(word and all(f[2] == [word,"r"] for f in stack[1:]), "bridge or typed arguments changed")
            if site == "t0":
                require([f[:2] for f in stack] == [["r",27],["b",8],["t",0]] and top[3] == [],
                        "typed body needs its two suspended original callers")
        for cell in ((0,) if wave and site == "l18" else range(-2,3)):
            for mark in ((False,True) if site == "l18" and not cell else (False,)):
                count += 1
                target, newcell, event, payload = moves[key,cell,mark]
                require(target == ("idle",0) or target in frames, "local edge leaves the certified frame set")
                if site == "l18":
                    require((target,newcell,event,payload) == (("l21-" if cell else "l21+",word),
                            cell or (-word if mark else word), "reject" if cell else "install",word), "wrong CAS successor")
                elif site == "r12":
                    require((target,newcell,event,payload) == (("r15",cell),0,"exchange",cell), "wrong clearing exchange")
                else:
                    require(newcell == cell, "private instruction wrote the shared slot")
                    visible = {"v11":("f0","format"), "b5":("t0","entry"), "t0":("b8","leaf-return"),
                               "l42":("idle","link-exit"), "l40":("idle","exception-exit"), "r27":("idle","release-exit")}
                    if site in visible:
                        next_site, action = visible[site]
                        require((target,event,payload) == ((next_site,0 if next_site == "idle" else word),action,word),
                                "different typed entry, formatting or public exit")
                    else:
                        next_site = ("r20" if word else "r27") if site == "r17" else following[site]
                        require(event == "private" and payload == 0 and target == (next_site, word),
                                "unjustified private effect or missing original instruction")
    require(count == len(moves), "extra actor-local choices")


def witness(events):
    """Replay caller-visible events with fresh installation numbers, including repeated identical Java references."""
    actors = [IDLE, IDLE]
    cell = (0, 0)
    serial = selected = count = 0
    deliveries, returns = [], []
    for actor, kind, value, after, choice in events:
        require(type(actor) is int and actor in (0, 1) and type(value) is int, "invalid recorded caller event")
        phase, pool, occurrence = actors[actor]
        if kind == "begin-link":
            require(phase == "idle" and value in (1, 2) and choice == ("A", "B")[value-1], "link without idle actor")
            actors[actor] = "link", value, 0
        elif kind == "begin-release":
            require(phase == "idle" and value == 0 and choice == "release", "release without idle actor")
            actors[actor] = "release", 0, 0
        else:
            require(choice == "step" or (choice == "select" and kind == "install"), "selection without installation")
            if kind == "install":
                require(phase == "link" and cell == (0, 0) and value == pool, "wrong successful link")
                serial += 1
                if choice == "select":
                    require(not selected, "two distinguished installations")
                    selected = serial
                cell = pool, serial
                actors[actor] = "installed", pool, serial
            elif kind == "reject":
                require(phase == "link" and cell[0] and value == pool, "rejection did not preserve incumbent")
                actors[actor] = "rejected", pool, 0
            elif kind == "format":
                require(phase == "rejected" and value == pool, "formatting a different attempted pool")
                actors[actor] = "formatted", pool, 0
            elif kind == "link-exit":
                require(phase == "installed" and value == pool, "link exit before successful CAS")
                actors[actor] = IDLE
            elif kind == "exception-exit":
                require(phase == "formatted" and value == pool, "failure exit without attempted-pool formatting")
                actors[actor] = IDLE
            elif kind == "exchange":
                pool, occurrence = cell
                require(phase == "release" and value == (-pool if occurrence and occurrence == selected else pool),
                        "exchange returned another installation")
                actors[actor] = "pending" if occurrence else "empty", pool, occurrence
                cell = (0, 0)
            elif kind in ("entry", "leaf-return", "release-exit"):
                require(value == (-pool if occurrence and occurrence == selected else pool), "changed held installation")
                if kind == "entry":
                    require(phase == "pending" and occurrence not in [row[1] for row in deliveries],
                            "duplicate or unentitled typed callback")
                    deliveries.append((pool, occurrence, actor))
                    count += int(occurrence == selected)
                    actors[actor] = "entered", pool, occurrence
                elif kind == "leaf-return":
                    require(phase == "entered", "normal leaf exit without typed entry")
                    actors[actor] = "returned", pool, occurrence
                else:
                    require(phase in ("returned", "empty"), "public release exit before the callback returns")
                    returns.append(actor)
                    actors[actor] = IDLE
            else:
                raise ValueError("unknown public event " + kind)
        require(after == count and count <= 1, "incorrect selected-entry count")
    require(actors == [IDLE, IDLE], "witness ended before both actors returned")
    return cell, selected, deliveries, returns


def checked_walks(claim, walks):
    if claim == WAVES:
        expected = {f"{a}-{b}-select0" for a in "AB" for b in "AB"}
        require(set(walks) == expected, "four repeatable pool orders are required")
        for name, events in walks.items():
            cell, chosen, delivered, exits = witness(events)
            destinations = [1 if p == "A" else 2 for p in (name[0], name[2])]
            starts = [i for i, e in enumerate(events) if e[1] == "begin-link"]
            require(len(starts) == 2 and all([e[0] for e in part if e[1] == "release-exit"] == order
                    for part, order in ((events[:starts[1]], [0,1]), (events[starts[1]:], [1,0]))),
                    "next wave did not start after both prior exits")
            require(cell == (0, 0) and chosen == 0 and exits == [0,1,1,0] and delivered ==
                    [(destinations[0],1,0), (destinations[1],2,1)], "closed waves or occurrence order differ")
    else:
        relinks = {f"A-{p}-select{mark}" for p in "AB" for mark in (1,2)}
        require(set(walks) == relinks | {"closed-walk","peer-during-formatting"}, "overlapping occurrence witnesses")
        for name in relinks:
            cell, chosen, delivered, exits = witness(walks[name])
            require(cell == (0, 0) and chosen == int(name[-1]) and exits == [1,0] and delivered ==
                    [(1 if name[2] == "A" else 2, 2, 1), (1,1,0)], "wrong marked relink or callback identity")
        require(witness(walks["closed-walk"]) == ((0, 0),0,[(2,1,0)],[0]), "no original public return cycle")
        events = walks["peer-during-formatting"]
        require(witness(events) == ((2,2),0,[(1,1,0)],[0]) and
                [e[1] for e in events if e[1] in ("format","entry","exception-exit")] == ["format","entry","exception-exit"],
                "occupied exit did not admit its peer")


def check_counts(part):
    coverage, events = part["coverage"], part["events"]
    labels = coverage["modelStepsByAction"]
    require(coverage["concreteStates"] > 1 and coverage["terminalStates"] == 0
            and sum(events.values()) == coverage["concreteEdges"] == coverage["privateEdges"] + coverage["visibleEdges"]
            and 0 < coverage["distinctModelStates"] <= 160 and 0 < coverage["distinctModelEdges"] <= 656
            and sum(labels.values()) == coverage["visibleEdges"]
            and labels.get("exchange") == events.get("exchange") and labels.get("enter callback") == events.get("entry")
            and labels.get("return") == events.get("leaf-return") and labels.get("throw", 0) == 0
            and all(labels.get(s, 0) > 0 for s in ("link A","select link A","link B","select link B"))
            and sum(labels[s] for s in ("link A","select link A","link B","select link B")) ==
                events["install"] + events.get("reject", 0)
            and re.fullmatch("[0-9a-f]{64}", part["reachableSha256"]), "inconsistent cyclic edge accounting")
    shared = {"omitted installation selection", "omitted enabled peer at typed entry", "erased empty exchange",
              "extra typed entry", "exceptional instead of normal leaf return"}
    specific = ({"early next wave", "removed next-wave admission"} if part["claim"] == WAVES else
                {"later A substituted for selected earlier A", "occupied exception changed to normal return",
                 "occupied CAS reported success"})
    require(set(part["rejected"]) == shared | specific and all(part["rejected"].values()),
            "a registered mutation has no rejection")
    checked_walks(part["claim"], part["witnesses"])


def qualify(root, directory, question, plan, claim, attempt, collected):
    ident, job, source = claim["id"], attempt["job"], attempt["sourceCommit"]
    base = directory.relative_to(root) / "runs" / job
    def output(name):
        return collected.output(str(base / name))
    def same(path, sha):
        raw = within(root, path).read_bytes()
        require(digest(raw) == sha and raw == job_setup.shown(source, str(path)), "different registered bytes: " + str(path))
        return raw
    require(attempt["status"] == collected.receipt["status"] == "passed" and source == collected.receipt["sourceCommit"]
            and digest(collected.raw) == attempt["receiptSha256"] and collected.receipt["fulfillment"]["state"] == "fulfilled",
            "cyclic proof needs a fulfilled original execution")
    qref = plan["registration"]["historyQuestion"]
    same(qref["path"], qref["sha256"])
    rel = directory.relative_to(root)
    handoff = json.loads(same(rel / "handoff.json", question["handoffSha256"]))
    execution = json.loads(output("execution.json"))
    same(rel / "plan.json", execution["planSha256"])
    require(handoff["revisions"] == question["revisions"] == plan["revisions"] and execution["job"] == job
            and execution["revisions"] == question["revisions"] and execution["classpath"]["pins"] == question["classpaths"]
            and execution["handoffSha256"] == question["handoffSha256"], "different deployed subject or handoff")
    for ref in question["sources"]:
        same(ref["path"], ref["sha256"])
    packet = json.loads(output(ident + "-history.json"))
    spec = collected.receipt["job"]["spec"]
    command = ["python3", str(rel / "public/adapter/check_public_history.py"), packet["workKey"], qref["sha256"]]
    record = question["claims"][ident]
    require(len(spec["steps"]) == 1 and spec["steps"][0]["run"].split() == command and spec["steps"][0].get("phase") == "proof"
            and spec["case"] == load(directory / "comparison.json")["entry"]
            and packet["schema"] == "public-slot-history/v1" and packet["sourceCommit"] == source
            and packet["job"] == job and packet["claim"] == ident and packet["questionSha256"] == qref["sha256"]
            and packet["planSha256"] == execution["planSha256"] and packet["revisions"] == question["revisions"]
            and packet["implementationSides"] == claim["implementationSides"] == ["fix"]
            and packet["subject"] == claim["subjectId"] == question["subject"]
            and packet["control"] == record["control"] == claim["control"] and packet["domain"] == claim["domain"]
            and all(record[k] == claim[k] for k in ("domain","statement","basis","falsifier","requiresRoles"))
            and packet["roles"] == question["roles"] == {r:e["task"] for r,e in plan["environments"].items()},
            "different compiled subject, domain, control, job or role")
    sample = json.loads(output("typed-entries.json"))
    loaded = json.loads(output("loaded.json"))
    require(loaded["classes"] == question["loadedClasses"] and loaded["jdk"] == question["environment"] == handoff["jdk"]
            and loaded["classpath"] == question["classpaths"] and loaded["callerClasses"] == question["callerClasses"]
            and loaded["checks"] == ["coordinates=app-loader,bootstrap-array-handle,strong-CAS,clearing-exchange,73,32,guard-33",
                                     "occupied-exit=IllegalStateException|BufferRecycler already linked to pool: pool"],
            "different defining loader, frozen class, intrinsic, coordinates or occupied exit")
    for side in ("parent", "fix"):
        for control in ("q19", "q20"):
            lines = sample[side][control]
            require(lines[0] == question["observations"][control][side]["return"], "debuggee response changed")
            events = [s for s in lines[1:] if not s.startswith("format=")]
            expected = (["release-exit=0","typed=A(r)@leaf-caller","release-exit=1","typed=A(r)@leaf-caller","release-exit=2"]
                        if control == "q19" else ["release-exit=0","typed=B(s)@leaf-caller","release-exit=1",
                                                  "release-exit=1","typed=A(r)@leaf-caller","release-exit=2"])
            require(events == expected, "wrong order of actual typed entries and public exits")
    require([s for s in sample["fix"]["q19"] if s.startswith("format=")] == ["format=B"], "wrong attempted pool")
    model = json.loads(same(question["model"]["path"], question["model"]["sha256"]))
    require(packet["modelReceiptSha256"] == model["receiptSha256"], "different permission graph")
    if packet["status"] == "established":
        frame_file = ident + "-frames.json.gz"
        require(set(packet["outputs"]) == {frame_file,"loaded.json","typed-entries.json","observations.json","change-plan/result.json"}
                and all(digest(output(n)) == h for n,h in packet["outputs"].items()), "incomplete collected evidence")
        frames = json.loads(gzip.decompress(output(frame_file)))
        frame_cover(packet, frames)
        check_counts(packet)
    else:
        require(packet["status"] == "open" and packet["operation"] and packet["diagnostic"], "missing first unmatched operation")
    return packet


def attach_cover_claims(rows, registration, proof, output):
    """Attribute a second collector's reconstruction to exactly the claims it registered."""
    claims = registration["claims"]
    require(bool(claims) and claims.keys() == proof["claims"].keys() and claims.keys() <= rows.keys(),
            "independent cover differs from its registered claim set")
    for name, ref in claims.items():
        row = rows[name]
        require(row["status"] == "established"
                and row["job"] == proof["originalJob"] == registration["originalJob"]
                and row["sourceCommit"] == registration["originalSource"]
                and row["collectorSha256"] == proof["originalReceiptSha256"] == registration["originalReceiptSha256"]
                and row["receiptSha256"] == ref["result"]["sha256"]
                and proof["claims"][name] == {"coverage": row["coverage"], "reachableSha256": row["graphSha256"]},
                "independent cover differs from the first proof for " + name)
    for name in claims:
        rows[name]["independentCover"] = str(output)


def attach(root, pair, review, view):
    directory = root / folder(pair)
    plan = load(directory / "plan.json")
    qfile = within(directory, plan["route"]["permissionHistory"])
    q = load(qfile)
    require(q["schema"] == "public-slot-histories-question/v1" and set(q["claims"]) == {OVERLAP,WAVES}
            and q["assessment"] == pair["assessment"] and qfile == root / plan["registration"]["historyQuestion"]["path"]
            and review["planSha256"] == digest((directory/"plan.json").read_bytes()), "unregistered repeated-call proof")
    result = {}
    claims = {r["id"]:r for r in review["claims"]}
    questions = {r["id"]:r for r in review["qualifiedQuestions"]}
    for ident in (OVERLAP, WAVES):
        claim = claims[ident]
        fixed = claim["sides"]["fix"]
        if "historyStatus" not in fixed:
            continue
        rel = Path(fixed["receipt"])
        require(len(rel.parts) == 3 and rel.parts[0] == "runs" and rel.name == ident+"-history.json",
                "claim points outside its own collected history")
        job = rel.parts[1]
        attempt, = (a for a in review["attempts"] if a["job"] == job)
        row = next(s for s in view["jobs"] if s["id"] == job)
        require(row.get("result") and row["result"].get("where") not in ("staged","staged-elsewhere"), "collect the job first")
        collected = JobOutput(root, job, row["result"])
        require(claim["role"] == "Formal obligation" and claim["subjectId"] == q["subject"] and
                set(claim["requiresRoles"]) == {"compile","observation","checker"}, "missing proof roles or subject")
        unchanged_controls({"control":claim["control"],"independentControls":[claim["control"]]}, claim, review, job)
        packet = qualify(root,directory,q,plan,claim,attempt,collected)
        status = packet["status"]
        require(status == fixed["historyStatus"], "different execution outcome")
        question = questions[ident]
        fixed.update(kind=SCOPE, conclusion=status)
        parent = "outside the registered repaired induction"
        claim["sides"]["parent"]["conclusion"] = parent
        question.update(verdict=status, expectedRelation="preservation on the repaired implementation",
                        evidenceClass=SCOPE, firstOperation=packet.get("operation"))
        question["sides"]["parent"]["outcome"] = parent
        question["sides"]["fix"].update(outcome=status, receipt=str(rel))
        part = {"status":status, "domain":claim["domain"], "control":claim["control"], "receipt":str(rel),
                "receiptSha256":digest(collected.output(str(folder(pair)/rel))), "collectorSha256":digest(collected.raw),
                "sourceCommit":attempt["sourceCommit"], "job":job, "seconds":packet["seconds"],
                "peakProcessKiB":packet["peakProcessKiB"], "observer":str(rel.parent / "typed-entries.json")}
        if status == "established":
            part.update(coverage=packet["coverage"], graphSha256=packet["reachableSha256"],
                        localFrames=str(rel.parent / (ident+"-frames.json.gz")), rejected=len(packet["rejected"]))
        else:
            part.update(firstOperation=packet["operation"], diagnostic=packet["diagnostic"])
        result[ident] = part
    first = plan["registration"]["wholeCallerStop"]
    strict = within(root, first["path"])
    require(digest(strict.read_bytes()) == first["sha256"], "changed original driver stop")
    review["permissionHistories"] = {"claims":result, "wholeCaller":{"status":"open", "firstOperation":load(strict)["firstOperation"],
                                      "receipt":os.path.relpath(strict,directory)}, "assumptions":q["trustedOperations"]}
    attestation = directory / "readback/collector.json"
    if attestation.is_file():
        register = load(attestation)
        job = register["job"]
        location = next((s.get("result") for s in view["jobs"] if s["id"] == job), None)
        if not location or location.get("where") in ("staged", "staged-elsewhere"):
            location = {"where":"other-head", "commit":register["collectorCommit"]}
        collected = JobOutput(root, job, location)
        receipt = collected.receipt
        checker = str(folder(pair) / "readback/check_cover.py")
        question = directory / "readback/question.json"
        frozen = load(question)
        output = Path("runs", job, "certified-covers.json")
        raw = collected.output(str(folder(pair)/output))
        proof = json.loads(raw)
        require(register["receiptSha256"] == digest(collected.raw) and register["outputSha256"] == digest(raw)
                and register["sourceCommit"] == receipt["sourceCommit"]
                and register["originalReceiptSha256"] == frozen["originalReceiptSha256"]
                and receipt["status"] == "passed" and receipt["fulfillment"]["state"] == "fulfilled"
                and receipt["job"]["spec"]["case"] == pair["entry"] and len(receipt["job"]["spec"]["steps"]) == 1
                and receipt["job"]["spec"]["steps"][0]["run"].split() == ["python3",checker]
                and proof["job"] == job and proof["sourceCommit"] == receipt["sourceCommit"]
                and proof["schema"] == "public-history-cover-readback/v1"
                and job_setup.shown(receipt["sourceCommit"],str(question.relative_to(root))) == question.read_bytes()
                and proof["registrationSha256"] == digest(question.read_bytes())
                and frozen["checkerSha256"] == digest(job_setup.shown(receipt["sourceCommit"],checker))
                and frozen["revisions"] == q["revisions"], "independent cover readback belongs to another source or job")
        require((directory/output).read_bytes() == raw, "retained cover readback differs from its collector")
        attach_cover_claims(result, frozen, proof, output)
    review["evidenceClasses"] = dict(Counter(c["evidenceClass"] for c in questions.values()))
    review["metrics"]["sideConclusions"] = dict(Counter(s["kind"] for c in claims.values() for s in c["sides"].values()))
    if result:
        statements = {OVERLAP:"Every finite prefix of overlapping calls has at most one typed delivery per installation.",
                      WAVES:"Each completed wave of one link and two releases delivers the same recycler exactly once to the installed pool."}
        review["summary"] = " ".join(statements[k] if r["status"] == "established" else
                                      f"The {k.upper()} induction remains open at {r['firstOperation']}. "
                                      for k,r in result.items()) + " These inductions cover the repaired implementation with the registered returning leaf."


def render(histories):
    lines = ["## Repeated public links and releases", "",
             "| Repaired claim | Result | Reachable states | Labelled edges | Coverage evidence | Independent JVM control |",
             "|---|---|---:|---:|---|---|"]
    stops = []
    for name, row in histories["claims"].items():
        cover = row.get("coverage", {})
        states = f"{cover['concreteStates']:,}" if cover else "—"
        edges = f"{cover['concreteEdges']:,}" if cover else "—"
        evidence = [f"[{label}]({row[key]})" for key, label in
                    (("localFrames", "Private frames"), ("independentCover", "Independent reconstruction")) if row.get(key)]
        if row["status"] == "open":
            stops.extend(["", f"{name.upper()} stopped at {row['firstOperation']}. {row['diagnostic']} "
                              f"[Original attempt]({row['receipt']})"])
        lines.append(f"| [{name.upper()}]({row['receipt']}) | {row['status']} | {states} | {edges} | {' · '.join(evidence) or '—'} "
                     f"| [{row['control'].upper()}]({row['observer']}) |")
    stop = histories["wholeCaller"]
    return [*lines, *stops, "", "The proof starts with two existing actors and one safely published recycler. Both the strong CAS "
            "and clearing exchange use sequential consistency. Callbacks use the exact returning leaf. "
            f"The first unsupported operation in the full driver is the platform thread constructor. "
            f"[Original strict-checker receipt]({stop['receipt']})", ""]


from qualifier_registry import Qualifier

QUALIFIER = Qualifier("permissionHistory", attach, render)
