"""Prepare a release review from the ordinary project collector. No Lean or JVM runs here."""
import json
from pathlib import Path
import sys

from project_evidence import JobOutput, digest, load
from project_pr import Problem, folder
from assessment_evidence import original_bytes

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/python"))
import lean_kernel as kernel
import immutable


def require(value, why):
    if not value:
        raise Problem(why)


def validate_qualification(app, side, recipe, model):
    """An original wrapper can be verified while its Java correspondence is still open."""
    ev = app.get("evidence") or {}
    require(model["run"] == "completed" and model["control"]["status"] == "false proposition rejected"
            and all(r["status"] == "checked" for r in model["declarations"])
            and side["required"] == [r["name"] for r in model["declarations"]]
            and side["algorithm"] == recipe["algorithm"] and app["correspondence"] == recipe.get("application")
            and not ev.get("correspondenceBlocker") and app["firstBlocker"] is None
            and ev.get("jarSha256") == side["jarSha256"] and ev.get("member") == side["member"]
            and ev.get("domain") == side["domain"], "Java qualification lost a premise")


def validate_attempt(root, pair, plan, reader):
    """Validate the collector, registration, normalized theorem facts and both application identities."""
    rec = reader.receipt
    reg = plan["route"]["lean"]
    case = folder(pair)
    job = rec["id"]
    attempt = rec["attempt"]["id"]
    source = rec["sourceCommit"]
    prefix = str(case / "runs" / job) + "/"
    schema, data = {}, {}
    def take(name):
        if name not in data:
            data[name] = reader.output(prefix + name)
        return data[name]
    def obj(name):
        return json.loads(take(name))
    def original(path):
        if path not in schema:
            schema[path] = source_blob(root, source, path)
        return schema[path]
    require(rec["status"] == "passed" and rec["fulfillment"]["state"] == "fulfilled"
            and rec["job"]["spec"]["case"] == pair["entry"]
            and all(s["network"]["enforced"] for s in rec["steps"]), "collector needs a fulfilled offline attempt")
    require(original(str(case / "plan.json")) == (root / case / "plan.json").read_bytes(), "collector is for another plan")
    recipe_bytes = original(reg["recipe"])
    require(digest(recipe_bytes) == reg["recipeSha256"], "collector recipe differs from registration")
    recipe = json.loads(recipe_bytes)
    pin = json.loads(original("lib/lean/toolchain.json"))
    locked = original(pin["lock"])
    require(digest(locked) == pin["lockSha256"], "original tool lock differs")
    tool, = [e for e in json.loads(locked)["entries"] if e["id"] == pin["id"]]
    policy = json.loads(original("lib/lean/foundational-v1.json"))
    model, both = obj("model.json"), obj("applications.json")
    work_files = ["jobs/lean.py","lib/python/lean_kernel.py","lib/python/lean_application.py","lib/lean/Inspect.lean",
                  "lib/lean/toolchain.json","lib/lean/foundational-v1.json"]
    if reg.get("reuseModel"):
        work_files.extend(["lib/python/lean_reuse.py","llm-dlc/tools/project_lean.py"])
    expected_work = kernel.key([digest(original(str(case/"plan.json"))), *[digest(original(p)) for p in work_files]])
    require(model["job"] == both["job"] == job and model["attempt"] == both["attempt"] == attempt
            and both["planSha256"] == digest(original(str(case / "plan.json")))
            and both["work"] == expected_work and both["modelSha256"] == digest(take("model.json"))
            and model["registrationSha256"] == kernel.key(recipe), "collected attempt identity differs")
    require(model["recipe"] == recipe["id"] == reg["recipeId"] and set(both["sides"]) == set(reg["sides"]),
            "missing model or Java deployment")
    if "reuseModel" in reg:
        prior = reg["reuseModel"]
        if prior.get("stage"):
            from commit_writer import Authority
            from review_preparation import git_root
            import writer_staging
            pins = rec["job"]["spec"].get("resultInputs", [])
            require(any(p.get("review") == prior and p["job"] == prior["job"]
                        and p["receiptSha256"] == prior["collectorSha256"]
                        and p["canonicalCommit"] == prior["stage"]["canonicalCommit"] for p in pins),
                    "collector did not bind the staged model")
            previous, prior_bytes = writer_staging.requalify(Authority(git_root(root)), source, prior)
        else:
            raw = original(str(Path(prior["case"]) / "review.json"))
            require(digest(raw) == prior["reviewSha256"], "prior review changed")
            previous = json.loads(raw)
        match, = [v for v in previous["attempts"] if v["job"] == prior["job"] and v["collectorSha256"] == prior["collectorSha256"]]
        ref = match["receipts"]["model"]
        if not prior.get("stage"):
            prior_bytes = original(str(Path(prior["case"]) / ref["path"]))
        require(ref["sha256"] == digest(prior_bytes) == prior["modelReceiptSha256"]
                and model["reusedFrom"] == {**prior,"attempt":match["attempt"]} and model["kernelExecutions"] == 0
                and model["modelId"] == json.loads(prior_bytes)["modelId"]
                and model["declarations"] == json.loads(prior_bytes)["declarations"], "retained model differs from its original collection")
    for module in recipe["modules"]:
        name = module["name"]
        # A failed control still ran against the compiled sources. An earlier stop may have none.
        if prefix + name + ".lean" in reader.outputs or "compile-" + name in model["logs"]:
            require(digest(take(name + ".lean")) == module["sha256"], f"{name}: compiled source differs")
        query = "query-" + name + ".lean"
        if prefix + query in reader.outputs:
            take(query)
    for log in model["logs"].values():
        for stream in ("stdout", "stderr"):
            ref = log[stream]
            require(Path(ref["file"]).name == ref["file"] and digest(take(ref["file"])) == ref["sha256"],
                    "kernel output differs from its collector")
    inp = model.get("inputs")
    control_status = model["control"]["status"]
    checked = model["run"] == "completed" and control_status == "false proposition rejected"
    if inp:
        expected = kernel.ident_inputs(recipe, {"id":pin["id"], "version":pin["version"], "tree":tool["tree"],
                                               "executableSha256":pin["executableSha256"]})
        expected.update(validatorSha256=digest(original("lib/python/lean_kernel.py")),
                        inspectorSha256=digest(original("lib/lean/Inspect.lean")), policy=policy)
        require(inp == expected and model["modelId"] == kernel.key(expected), "model identity differs from the pinned inputs")
    else:
        require(not checked, "completed kernel result lacks an installation identity")
    require([{k:r[k] for k in ("name","type","module")} for r in model["declarations"]] == recipe["declarations"],
            "actual declarations differ from the registered names and propositions")
    if checked or control_status == "missing import":
        require(model["control"] == {**recipe["control"], "status":control_status}, "registered control changed")
        require("control" in model["logs"], "control diagnostic missing")
        control = model["logs"]["control"]
        diagnostic = (take(control["stdout"]["file"]) + take(control["stderr"]["file"])).decode()
        missing_import = "unknown module" in diagnostic.lower() or "object file" in diagnostic.lower()
        if checked:
            require(control["exit"] == 1 and not missing_import
                    and len([line for line in diagnostic.splitlines() if ": error" in line]) == 1
                    and kernel.FALSE.search(diagnostic), "expected control diagnostic missing")
        else:
            require(control["exit"] != 0 and missing_import, "missing import diagnostic differs")
    if checked:
        require(model["logs"]["inspector"]["exit"] == 0, "trusted inspector did not compile")
        for module in recipe["modules"]:
            name = module["name"]
            require(model["logs"]["compile-" + name]["exit"] == 0, f"{name}: compilation failed")
            expected_rows = [r for r in model["declarations"] if r["module"] == name]
            if not expected_rows:
                continue
            inspection = model["logs"]["inspect-" + name]
            facts = [json.loads(line[len("ITL_THEOREM "):]) for line in take(inspection["stdout"]["file"]).decode().splitlines()
                     if line.startswith("ITL_THEOREM ")]
            require(inspection["exit"] == 0 and [f["name"] for f in facts] == [r["name"] for r in expected_rows],
                    f"{name}: missing or repeated theorem fact")
            for row, fact in zip(expected_rows, facts):
                deps, status = None, fact["statement"]
                if status == "matched":
                    deps = {a: kernel.dependency(a, policy) for a in sorted(set(fact["axioms"]))}
                    status = "checked" if set(deps.values()) <= {"foundational"} else "additional dependency"
                require(row["dependencies"] == deps and row["status"] == status, "declaration grade differs from transitive dependencies")
    else:
        require(all(r["status"] != "checked" for r in model["declarations"]), "an incomplete check claims a theorem")
    for name, side in reg["sides"].items():
        app = both["sides"][name]
        from lean_application import application_key
        require(app["schema"] in {"lean-java-application/v1","lean-java-application/v2"}, "unknown Java application receipt")
        identity = (application_key(app) if app["schema"] == "lean-java-application/v2" else
                    kernel.key({k:v for k,v in app.items() if k != "applicationId"}))
        require(app["applicationId"] == identity
                and app["side"] == name and app["revision"] == plan["revisions"][name] == side["revision"]
                and app["binderSha256"] == digest(original("lib/python/lean_application.py"))
                and app["binding"] == {k:v for k,v in side.items() if k != "prepared"} and app["domain"] == side["domain"]
                and app["modelId"] == model.get("modelId") and app["claim"] == side["claim"], "Java application identity differs")
        if app["status"] == "qualified":
            validate_qualification(app, side, recipe, model)
        else:
            require(app["status"] in ("open", "inapplicable") and app["firstBlocker"], "Java open result lacks a first blocker")
    record = {"schema":"validated-lean-model/v1", "modelId": model.get("modelId"), "run":model["run"],
              "inputs":inp, "control":model["control"], "declarations":model["declarations"], "firstBlocker":model["firstBlocker"]}
    return record, both, data


def source_blob(root, revision, path):
    p = Path(path)
    require(not p.is_absolute() and ".." not in p.parts, "invalid evidence source path")
    return original_bytes(root, revision, p)


def retain_collector(directory, reader, data):
    """Keep the actual collector beside the handoff for an offline reader or a later binding."""
    immutable.publish(directory / "collector.json", reader.raw)
    for name, raw in data.items():
        immutable.publish(directory / name, raw)


def stopped_run(result):
    stopped = result.get("execution", {}).get("stopped") or {}
    reason = stopped.get("reason")
    status = result.get("execution", {}).get("status", result.get("status"))
    if reason in {"timeout", "ceiling", "stalled"} or status == "timeout":
        return "timeout"
    if status in {"out-of-memory", "cancelled", "error"} or reason in {"signal", "memory-limit", "machine-memory", "cancelled", "not-run", "preparation"}:
        return "interrupted"
    return "completed"


def incomplete_view(review, registration, recipe, latest):
    """A new attempt may use an old model only through an explicit, validated reuse receipt."""
    reason = latest.get("firstBlocker") or "awaiting a collected model and Java bindings"
    review.pop("model", None)
    review.update(run=latest["run"], control={"status":"unreached"},
                  declarations=[{**d, "status":"unresolved proof", "dependencies":None, "diagnosis":reason}
                                for d in recipe["declarations"]],
                  sides={name:{"revision":row["revision"], "domain":row["domain"], "status":"open", "firstBlocker":reason}
                         for name,row in registration["sides"].items()})
    return reason


def review_metrics(review):
    return {"attempts":len(review["attempts"]), "declarations":len(review.get("declarations",[])),
            "checked":sum(r["status"] == "checked" for r in review.get("declarations",[])),
            "qualifiedSides":sum(s["status"] == "qualified" for s in review.get("sides",{}).values())}


def prepare(root, pair, plan, view):
    case = folder(pair)
    directory = root / case
    reg = plan["route"]["lean"]
    selection = plan.get("verificationBatch", {"name":pair["entry"]+"-proof","row":"review"})
    path = root / "verification/batches" / (selection["name"] + ".json")
    history = load(path)["rows"][selection["row"]]["history"] if path.is_file() else []
    states = {r["id"]: r for r in view["jobs"]}
    review = {"schema":"project-pr-review/v1", "evidenceKind":"lean-kernel/v1", "kind":pair["kind"], "workflow":"Proof Workflow","url":pair["url"],
              "assessment":pair["assessment"],"revisions":plan["revisions"],"recipe":reg["recipeId"],
              "attempts":[],"state":"waiting for jobs","metrics":{}}
    if reg.get("previous"):
        review["previous"] = reg["previous"]
    for generation in history:
        job = generation["job"]
        location = states.get(job, {}).get("result")
        if location and location.get("where") in {"staged","staged-elsewhere"}:
            location = None
        try:
            reader = JobOutput(root, job, location)
        except Problem:
            if location:
                raise
            state = states.get(job, {})
            entry = {"job":job, "run":"awaiting collection", "queueState":state.get("state")}
            if state.get("state") in {"held", "waiting", "blocked", "unschedulable", "invalid"}:
                entry["firstBlocker"] = state.get("why") or "waiting on the registered inputs"
                if any(word in entry["firstBlocker"].lower() for word in ("readiness", "missing", "input", "toolchain")):
                    entry["run"] = "missing inputs"
            review["attempts"].append(entry)
            continue
        rec = reader.receipt
        entry = {"job":job,"attempt":rec["attempt"]["id"],"source":rec["sourceCommit"],"collectorSha256":digest(reader.raw),
                 "collector":str(reader.directory/"result.json"),"startedAt":rec["startedAt"],"finishedAt":rec["finishedAt"]}
        if rec["status"] != "passed":
            entry.update(run=stopped_run(rec), firstBlocker=rec["summary"])
            review["attempts"].append(entry)
            continue
        model, both, data = validate_attempt(root, pair, plan, reader)
        # Freeze the exact collected bytes, even when collection landed on a sibling head.
        run = Path("runs") / job
        retain_collector(directory / run, reader, data)
        documents = [("model",model), *both["sides"].items()]
        refs = {}
        for name, doc in documents:
            raw = immutable.encoded(doc)
            ident = digest(raw)
            dest = Path("proofs") / ("models" if name == "model" else "applications") / (ident + ".json")
            immutable.publish(directory / dest, raw)
            refs[name] = {"path":str(dest),"sha256":ident}
        entry.update(run=model["run"], firstBlocker=model["firstBlocker"], receipts=refs, raw=str(run/"model.json"))
        if reg.get("reuseModel"):
            entry.update(reusedModel=reg["reuseModel"], kernelExecutions=0)
        review["attempts"].append(entry)
        review.update(run=model["run"], model={**refs["model"],"id":model["modelId"]},
                      declarations=model["declarations"], control=model["control"],
                      sides={s:{**refs[s], **{k:a[k] for k in ("applicationId","revision","domain","status","firstBlocker")}}
                             for s,a in both["sides"].items()})
    latest = review["attempts"][-1] if review["attempts"] else {"run":"awaiting collection"}
    if "raw" not in latest:
        registered = kernel.load(kernel.checked(root / reg["recipe"], reg["recipeSha256"]))
        incomplete_view(review, reg, registered, latest)
    if history and latest.get("attempt"):
        review["state"] = "reported"
    review["metrics"] = review_metrics(review)
    review["firstBlocker"] = next((s["firstBlocker"] for s in review.get("sides",{}).values() if s["firstBlocker"]),
                                  latest.get("firstBlocker"))
    review["claims"], review["qualifiedQuestions"] = [], []
    for claim in plan["claims"]:
        sides = {name:s for name,s in review.get("sides",{}).items() if reg["sides"][name]["claim"] == claim["id"]}
        review["claims"].append({**claim, "sides":sides})
        verdict = "established" if sides and all(s["status"] == "qualified" for s in sides.values()) else "open"
        review["qualifiedQuestions"].append({"id":claim["id"],"role":claim["role"],"statement":claim["statement"],
                                             "domain":claim["domain"],"sides":sides,"verdict":verdict,
                                             "firstOperation":next((s["firstBlocker"] for s in sides.values() if s["firstBlocker"]),None)})
    review["primaryOutcome"] = "covered" if review["metrics"]["qualifiedSides"] == 2 else "open"
    review["findings"] = []
    return review


def summary(review):
    metrics = review["metrics"]
    latest = review["attempts"][-1] if review["attempts"] else {}
    lines = [f"Model        {review['recipe']} · {metrics['checked']}/{metrics['declarations']} checked · " +
             review.get("model",{}).get("path",review["state"])]
    for name, side in review.get("sides",{}).items():
        lines.append(f"Application  {name} {side['revision'][:12]} · {side['status']} · {side.get('path') or 'awaiting qualified evidence'}")
    lines.append("Next         " + (review["firstBlocker"] or "No unmet premise in the registered domain") +
                 (" · " + latest["raw"] if latest.get("raw") else ""))
    return "\n".join(lines)


def render(review):
    lines = ["# " + review["recipe"], "", "```text", summary(review), "```", ""]
    for name, s in review.get("sides", {}).items():
        readback = f"[{s['status']} application]({s['path']})" if s.get("path") else s["firstBlocker"]
        lines.extend([f"**{name.capitalize()}**. {s['domain']} {readback}", ""])
    if review.get("declarations"):
        lines.extend(["| Declaration | Qualification | Transitive dependencies |","|---|---|---|"])
        for r in review["declarations"]:
            deps = r["dependencies"]
            inventory = "unresolved" if deps is None else ", ".join(f"{n} ({k})" for n,k in deps.items()) or "empty set"
            lines.append(f"| `{r['name']}` | {r['status']} | {inventory} |")
    for a in review["attempts"]:
        if a.get("raw"):
            lines.extend(["",f"[Attempt {a['attempt']} and diagnostic files]({a['raw']})"])
    lines.extend(["","[Machine-readable review](review.json)"])
    return "\n".join(lines) + "\n"


def reopen(root, path):
    directory = path if path.is_dir() else path.parent
    pair = load(directory/"comparison.json")
    require(directory.resolve() == (root/folder(pair)).resolve(), "review belongs to a different project")
    review = load(directory/"review.json")
    require(review["assessment"] == pair["assessment"] and review["url"] == pair["url"]
            and review["revisions"] == {"parent":pair["before"],"fix":pair["after"]}, "review binding changed")
    latest = None
    for a in review["attempts"]:
        documents = {}
        for name, ref in a.get("receipts", {}).items():
            doc = kernel.checked(kernel.inside(directory, ref["path"]), ref["sha256"])
            require(doc.stem == ref["sha256"], "receipt lookup does not name its content")
            documents[name] = load(doc)
        if "raw" in a:
            raw = kernel.inside(directory,a["raw"])
            model = load(raw)
            collected = load(kernel.checked(raw.parent / "collector.json", a["collectorSha256"]))
            require(collected["id"] == a["job"] and collected["attempt"]["id"] == a["attempt"], "wrong collected attempt")
            for item in collected["outputs"]:
                p = Path(item["path"])
                if p.parent == folder(pair) / "runs" / a["job"]:
                    kernel.checked(kernel.inside(raw.parent,p.name),item["sha256"])
            require(model["job"] == a["job"] and model["attempt"] == a["attempt"]
                    and all(model.get(k) == documents["model"][k] for k in
                            ("run","declarations","control","modelId","firstBlocker")), "reopened model attempt differs")
            for log in model["logs"].values():
                for stream in ("stdout","stderr"):
                    kernel.checked(kernel.inside(raw.parent,log[stream]["file"]),log[stream]["sha256"])
            both = load(raw.with_name("applications.json"))
            require(both["modelSha256"] == kernel.sha(raw) and both["sides"] == {n:documents[n] for n in ("parent","fix")},
                    "reopened Java receipts differ from the collected applications")
            latest = documents, a["receipts"], model["recipe"]
    if latest and "raw" in review["attempts"][-1]:
        documents, references, recipe = latest
        require(review["recipe"] == recipe
                and all(review.get(k) == documents["model"][k] for k in ("run","declarations","control"))
                and review["model"] == {**references["model"], "id":documents["model"]["modelId"]},
                "visible model differs from validated receipt")
        require(set(review["sides"]) == {"parent","fix"}, "visible review must include both Java sides")
        for name, side in review["sides"].items():
            require(all(side.get(k) == v for k,v in references[name].items()) and
                    all(side[k] == documents[name][k] for k in ("applicationId","revision","domain","status","firstBlocker")),
                    "visible application differs from its immutable receipt")
    else:
        require(not review.get("model") and all(s["status"] == "open" for s in review.get("sides",{}).values()),
                "an unfinished attempt cannot publish a qualified model or application")
    require(review["metrics"] == review_metrics(review)
            and review["primaryOutcome"] == ("covered" if review["metrics"]["qualifiedSides"] == 2 else "open"),
            "visible grades differ from the validated results")
    return review
