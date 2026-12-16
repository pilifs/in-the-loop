"""Compare fresh JVM readings with the values committed by the original project review."""
import json

from . import bundle, digest, encode, engine, jvm_replay

SCHEMA = "factory-jvm-comparison/v1"
FINITE = "factory-jvm-comparison/v3"
WORKER = "factory-finite-worker/v1"
OUTPUTS = ("execution.json", "observations.json", "runtime.json")
SIDES = jvm_replay.SIDES


def _pairs(rows, field, claims):
    keys = [(r[field], r["side"]) for r in rows]
    if sorted(keys) != sorted((claim, side) for claim in claims for side in SIDES):
        raise ValueError("expected one measurement for every claim and revision")
    return dict(zip(keys, rows, strict=True))


def readings(run, obs, runtime, runtime_sha, key):
    """Check both paths to each typed measurement. Never infer it from worker success."""
    if (run["schema"] != "project-execution/v1" or run["job"] != key or run.get("blocker")
            or run.get("measurement", {}).get("reused") or run.get("freshBuilds")
            or run["observations"] != "observations.json" or obs["schema"] != "public-observations/v1"
            or obs["runtimeSha256"] != runtime_sha or len(obs["deployments"]) != 1
            or not run["rows"] or any(r["kind"] != "finite" for r in run["rows"])):
        raise ValueError("need fresh finite observations on a single deployment without substituted builds")
    deployment, = obs["deployments"]
    expected = {side: [dict(file=f, sha256=runtime["sha256"][f]) for f in paths]
                for side, paths in runtime["deployments"][deployment]["classpath"].items()}
    if set(expected) != set(SIDES) or run["classpath"] != {deployment: expected} or not all(expected.values()):
        raise ValueError("execution differs from the ordered runtime classpaths")
    measured = obs["deployments"][deployment]
    if not measured["callerClasses"] or not obs["inputs"] or not isinstance(run["jdk"], str) or not run["jdk"]:
        raise ValueError("missing caller sources or classes")
    for pin in (run["planSha256"], run["handoffSha256"], runtime["jdkReleaseSha256"], obs["comparisonSha256"],
                obs["launcherSha256"], *obs["inputs"].values(), *measured["callerClasses"].values(),
                *runtime["sha256"].values()):
        bundle._hex(pin)
    claims = {r["claim"] for r in run["rows"]}
    executed = _pairs(run["rows"], "claim", claims)
    values = _pairs(measured["observations"], "id", claims)
    if any(encode(row["outcome"]) != encode(executed[k]["outcome"]) for k, row in values.items()):
        raise ValueError("reported JVM observations differ from execution")
    return values


def _execution(evidence, fact, publication):
    raw = evidence["files"]
    if set(raw) != set(OUTPUTS):
        raise ValueError("expected exactly three JVM output files")
    execution, observations, runtime = (json.loads(raw[p]) for p in OUTPUTS)
    pins = {p: digest(raw[p].encode()) for p in OUTPUTS}
    values = readings(execution, observations, runtime, pins["runtime.json"], fact["id"])
    step, = fact["steps"]
    log = evidence["step"]
    bundle._hex(log["logSha256"])
    bundle._hex(evidence["jdkTreeSha256"])
    if (execution["revisions"] != publication["revisions"] or execution["url"] != publication["url"]
            or execution["planSha256"] != publication["planSha256"] or fact["status"] != "passed"
            or type(step["index"]) is not int or step["index"] != 1 or step["explicit"] is not None or not engine.number(step["wall"])
            or log["network"] != "none" or log["door"] != "closed" or log["status"] != "passed"
            or type(log["exit"]) is not int or log["exit"] or log["stoppedFor"] is not None
            or type(log["overran"]) is not bool or log["overran"] != step.get("overranTimeout", log["overran"])
            or step.get("stoppedFor")):
        raise ValueError("different registration or incomplete JVM comparison")
    name, = observations["deployments"]
    meta = dict(executionSha256=pins["execution.json"], observationsSha256=pins["observations.json"],
                runtimeSha256=pins["runtime.json"], handoffSha256=execution["handoffSha256"],
                jdk=execution["jdk"], jdkTreeSha256=evidence["jdkTreeSha256"], logSha256=log["logSha256"],
                classpath={s: len(paths) for s, paths in execution["classpath"][name].items()},
                deployment=name, callerClasses=observations["deployments"][name]["callerClasses"],
                launcherSha256=observations["launcherSha256"], comparisonSha256=observations["comparisonSha256"],
                inputs=observations["inputs"])
    return jvm_replay.Execution(values, meta, execution, observations)


def claims(text, graph, directory, job):
    """Anchor the entire publication to a linked observation. Keep unlinked resource checks distinct."""
    published = json.loads(text)
    pin = digest(text.encode())
    linked = [(i, q) for i, q in enumerate(graph["questions"])
              if any(w["job"] == job and w["role"] == "measurement" for w in q["workers"])]
    if (not linked or published["schema"] != "project-pr-review/v1"
            or any(q["reviewSha256"] != pin or q["case"] != directory for _, q in linked)):
        raise ValueError("original measurement differs from the signed project reference")
    qualified = {q["id"]: q for q in published["qualifiedQuestions"]}
    registered = {q["id"]: q for q in published["claims"]}
    if (len(qualified) != len(published["qualifiedQuestions"]) or len(registered) != len(published["claims"])
            or registered.keys() != qualified.keys() or len({q["id"] for _, q in linked}) != len(linked)):
        raise ValueError("missing or repeated question in the original publication")

    complete = graph.get("schema") == WORKER
    if complete and len(linked) != len(qualified):
        raise ValueError("all questions and controls must have paths on the complete inventory")
    questions = []
    for index, question in linked:
        claim = qualified.pop(question["id"], None)
        if (not claim or claim["statement"] != question["statement"] or claim["verdict"] != question["verdict"]
                or claim["evidenceClass"] != (question["evidenceClass"] if complete else "finite original JVM")):
            raise ValueError("different published question")
        if complete and (question["gap"] or question["job"] != job or question["reused"] or question["retained"]
                         or claim["evidenceClass"] not in ("finite original JVM", "packaged resource check",
                                                           "optional contract audit")):
            raise ValueError("need direct finite observations for the complete registration")
        questions.append((index, claim))

    # Packaged resource checks run on the same caller but have no question index in the finite JVM graph.
    for claim in qualified.values():
        record = registered[claim["id"]]
        if (claim["evidenceClass"] != "packaged resource check" or claim["subject"] != "shipped-resource"
                or claim["verdict"] not in ("established", "refuted") or record["method"] != "original resource"
                or any(encode(record.get(k)) != encode(claim.get(k)) for k in ("role", "statement", "control", "expected"))
                or set(claim["sides"]) != set(SIDES) or set(record["sides"]) != set(SIDES)):
            raise ValueError("expected a registered packaged resource check alongside the linked questions")
        for side in SIDES:
            reported, measured = claim["sides"][side], record["sides"][side]
            if (reported["receipt"] != f"runs/{job}/observations.json" or measured["receipt"] != reported["receipt"]
                    or measured["claim"] != claim["id"] or measured["side"] != side
                    or encode(measured["observation"]) != encode(reported["observed"])):
                raise ValueError("resource check differs from the original measurement")
        questions.append((None, claim))
    return published, questions


def compare(packet, graph, row):
    complete = graph.get("schema") == WORKER
    if complete != (packet.get("schema") == FINITE):
        raise ValueError("worker evidence belongs to a different question inventory")
    job = row["id"]
    prior = row["evidence"]
    change, = row["steps"]
    current, = packet["fact"]["steps"]
    if (not engine.number(current["timeout"]) or change["after"] != current["timeout"] or change["before"] == change["after"]
            or packet["fulfillment"] != "fulfilled"):
        raise ValueError("JVM comparison did not run with the proposed step budget")
    published, questions = claims(packet["published"], graph, packet["directory"], job)
    attempt, = [a for a in published["attempts"] if a["job"] == job]
    if (attempt["sourceCommit"] != prior["sourceCommit"] or attempt["status"] != "passed"
            or attempt["receiptSha256"] != graph["nodes"]["job/" + job]["receiptSha256"]
            or attempt.get("reusedObservations") or attempt.get("retainedFrom")):
        raise ValueError("original measurement differs from the signed project reference")

    original = _execution(packet["before"], prior, published)
    fresh = _execution(packet["after"], packet["fact"], published)
    before, after = original.meta, fresh.meta
    if before["jdkTreeSha256"] != published["setup"]["jdk"]["treeSha256"]:
        raise ValueError("original JDK differs from the registered setup")
    if complete and any(graph["questions"][i]["observationsSha256"] != before["observationsSha256"]
                        for i, _ in questions):
        raise ValueError("original observation differs from the publisher inventory")
    expected = {(q["id"], s) for _, q in questions for s in SIDES}
    if original.values.keys() != expected or fresh.values.keys() != expected:
        raise ValueError("incomplete or unrelated set of measurements")
    context = [k for k in ("handoffSha256", "comparisonSha256", "launcherSha256", "inputs", "deployment",
                           "jdk", "jdkTreeSha256", "runtimeSha256", "callerClasses")
               if encode(before[k]) != encode(after[k])]
    rows = []
    for index, claim in questions:
        for side in SIDES:
            key = claim["id"], side
            old, new = original.values[key]["outcome"], fresh.values[key]["outcome"]
            report = claim["sides"][side]
            if (report["receipt"] != f"runs/{job}/observations.json"
                    or encode(report["observed"]) != encode(old)):
                raise ValueError("original JVM response differs from the published observation")
            rows.append(dict(index=index, id=claim["id"], role=claim["role"], side=side,
                             beforeText=encode(old).decode(), afterText=encode(new).decode(),
                             same=None if context else encode(old) == encode(new)))
            if index is None:
                rows[-1]["evidenceClass"] = claim["evidenceClass"]
    adapter = jvm_replay
    if complete and any(q["evidenceClass"] == "optional contract audit" for _, q in questions):
        from . import optional_audit as adapter
    replay = adapter.replay(packet, graph, row, published, questions, original, fresh, context)
    return dict(before=before, after=after, context=context, rows=rows,
                matched=not context and all(r["same"] for r in rows),
                replay=replay, replaySha256=digest(encode(replay)))


def describe(result):
    if result["context"]:
        print("  Cannot compare measurements · different inputs ·", ", ".join(result["context"]))
    else:
        print("  JVM outcomes matching the original ·", sum(r["same"] for r in result["rows"]), "of", len(result["rows"]))
    for row in result["rows"]:
        extra = " · additional packaged resource check" if row["index"] is None else ""
        print(f"  {row['role']} · {row['id']}{extra} · {row['side']} · {row['beforeText']} → {row['afterText']}")
    replay = result["replay"]
    print("  Finite replay ·", replay["status"], "· SHA-256", result["replaySha256"])
    if replay["reason"]:
        print("  Stopped ·", replay["reason"])
    for q in replay["questions"]:
        reason = " · " + q["reason"] if q["reason"] else ""
        control = f" · depends on {q['control']}" if q["id"] != q["control"] else ""
        print(f"  {q['id']}{control} · {q['before']} → {q['verdict']}{reason}")
    print(f"  Blocked questions answered separately · {len(replay['linked'])} · "
          f"{replay['remainingBlocked']} still unanswered · {replay['unknown']} unknown · "
          f"other changed jobs {replay['otherChangedJobs']}")
    print("  Finite calls only. The historical requests and published verdicts remain separate.")
