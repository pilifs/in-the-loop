"""Measure a nominated projection and retain independent raw evidence for later assessments."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from targets import change_evidence, change_inventory, entry_discovery, preservation_candidates, preservation_observer, runtime_jar

HERE = Path(__file__).resolve().parent
SIDES = ("old", "new")


def file_hash(file):
    return change_inventory.file_digest(file)


def public_view(paths, hashes, jdk, owners):
    """A declared subset for a scoped observation. Its counts never become a whole-deployment inventory."""
    from targets.runtime_jdk import identity
    feature = int(identity(jdk)["feature"])
    winners, physical = {}, {}
    for owner in owners:
        for i, path in enumerate(paths):
            if path.is_dir():
                child = path / (owner + ".class")
                data = child.read_bytes() if child.is_file() else None
            else:
                data = runtime_jar.effective_class(path, owner, feature)
            if data is None:
                continue
            definition = entry_discovery.Definition(owner + ".class", hashlib.sha256(data).hexdigest(), 0, data)
            winners.setdefault(owner,(i,definition))
            physical.setdefault(owner,[]).append((i,definition))
    return entry_discovery.View(winners,physical,{},hashes,paths)


def assess(columns, sides, specifications, identity):
    if len(set(columns)) != len(columns) or columns[0] != "input":
        raise ValueError("a projection needs distinct column names and an input identity")
    indexes = {c:i for i,c in enumerate(columns)}
    cases = {}
    for side in SIDES:
        rows = sides[side]["rows"]
        if sides[side]["replayDigest"] != change_inventory.digest(rows) or len(rows) != sides[side]["domainSize"]:
            raise ValueError("independent replay differs or the domain is incomplete")
        if not rows or any(len(r) != len(columns) for r in rows):
            raise ValueError("missing input or observation field")
        cases[side] = {change_inventory.digest(r[0]): r for r in rows}
        if len(cases[side]) != len(rows):
            raise ValueError("duplicate input identity")
    if cases["old"].keys() != cases["new"].keys():
        raise ValueError("public histories differ between revisions")
    results = []
    for spec in specifications:
        fields = spec["fields"]
        if not fields or any(f not in indexes or f == "input" for f in fields):
            raise ValueError("missing requested observation field")
        relation = spec.get("relation","equal")
        if relation not in ("equal","true-on-each") or relation == "true-on-each" and not spec.get("oracle"):
            raise ValueError("an independent property needs its own stated source")
        witnesses = []
        for k,old in cases["old"].items():
            new = cases["new"][k]
            a,b = ([r[indexes[f]] for f in fields] for r in (old,new))
            status = "equal"
            if relation == "true-on-each":
                if any(type(x) is not bool for x in a+b):
                    raise ValueError("an invariant requires a measured Boolean on each side")
                if not all(a) or not all(b):
                    status = "pre-existing issue" if not all(a) and not all(b) else "repair" if not all(a) else "regression"
            elif a != b:
                status = "observed difference pending review"
            if status != "equal":
                witnesses.append({"input":old[0],"old":a,"new":b,"classification":status})
        results.append({"id": change_inventory.digest([identity,spec]), "measurement":identity, **spec,
                        "quantifier":"all registered finite inputs", "inputs":len(cases["old"]),
                        "status":"refuted" if witnesses else "established", "differences":len(witnesses),
                        "witnesses":witnesses})
    return results


def capture(classpaths, jdks, entry, domain, cache=None, *, budget=3):
    owner,name,desc = runtime_jar.parse_target(entry)
    owner = runtime_jar.internal(owner)
    related = {owner} | {p[1:-1] for p in runtime_jar._parameter_types(desc) if p.startswith("L") and not p.startswith("Ljava/")}
    hashes = {s:[file_hash(f) for f in classpaths[s]] for s in SIDES}
    views = {s:public_view(classpaths[s],hashes[s],jdks[s],related) for s in SIDES}
    inventory = entry_discovery.discover(views, declared=[entry])
    ranked = preservation_candidates.nominate(views, inventory, [entry], budget)
    generated = preservation_observer.generate(views,entry,domain,ranked["candidates"])
    support = HERE / "PreservationHistories.java"
    basis = {"entry":entry, "domain":domain, "policy":ranked["policy"], "budget":budget,
             "columns":generated["columns"], "source":change_inventory.digest(generated["source"]),
             "support":file_hash(support), "launchFlags":["-Xmx192m","-Duser.timezone=UTC","-Duser.language=en","-Duser.country=US"],
             "jdks":{s:change_inventory.jdk_binding(jdks[s]) for s in SIDES}, "providers":hashes,
             "reader":file_hash(Path(__file__))}
    identity = change_inventory.digest(basis)
    cached = cache / (identity+".json") if cache else None
    if cached and cached.is_file():
        r = json.loads(cached.read_bytes())
        if (r.get("basis") == basis and r.get("sha256") == change_inventory.digest(r.get("measurements"))
                and all(file_hash(f)==sha for s in SIDES for f,sha in zip(classpaths[s],hashes[s]))):
            for s in SIDES:
                side = r["measurements"][s]
                if side["replayDigest"] != change_inventory.digest(side["rows"]):
                    raise ValueError("cached repeated observation differs")
            return {**r,"reuse":"exact","launches":0}
    with tempfile.TemporaryDirectory(prefix="preservation-") as tmp:
        work = Path(tmp)
        probe = work / "PreservationProbe.java"
        probe.write_text(generated["source"])
        cp = {s:os.pathsep.join(str(p.resolve()) for p in classpaths[s]) for s in SIDES}
        subprocess.run([jdks["old"]/"bin/javac","-J-Xmx192m","-proc:none","-cp",cp["old"],"-d",work,probe,support],
                       stdout=subprocess.PIPE,check=True,timeout=30)
        caller = {p.name:file_hash(p) for p in sorted(work.glob("*.class"))}
        runs = {}
        for side in SIDES:
            expected = classpaths[side][views[side].winners[owner][0]].resolve()
            trials = []
            for repeat in range(2):
                trial = work / f"{side}-{repeat}"
                trial.mkdir()
                command = [jdks[side]/"bin/java",*basis["launchFlags"],"-Duser.home="+str(trial),
                           "-cp",str(work)+os.pathsep+cp[side],"PreservationProbe"]
                output = subprocess.check_output(command,cwd=trial,text=True,timeout=30,env={"PATH":os.defpath,"TZ":"UTC","LANG":"C.UTF-8"})
                header,*rows = [json.loads(line) for line in output.splitlines()]
                if header[0] != "provider" or Path(header[1]).resolve() != expected:
                    raise ValueError("the original JVM loaded a different entry provider")
                trials.append(rows)
            if trials[0] != trials[1] or len(trials[0]) != domain["size"]:
                raise ValueError(f"{side} observations unstable or outside the registered domain")
            runs[side] = {"rows":trials[0],"replayDigest":change_inventory.digest(trials[1]),"domainSize":domain["size"],
                          "classSha256":views[side].winners[owner][1].sha,"providerSha256":file_hash(expected)}
    if any(file_hash(f)!=sha for s in SIDES for f,sha in zip(classpaths[s],hashes[s])):
        raise ValueError("an original provider changed during the comparison")
    record = {"schema":"preservation-experiment/v1", "identity":identity, "basis":basis,
              "registration":ranked,"caller":caller,"columns":generated["columns"], "measurements":runs,
              "sha256":change_inventory.digest(runs),"reuse":"executed","launches":4}
    if cached:
        change_evidence.write_json(cached,record)
    return record


def attach(plan, record, specifications, root):
    """Bind the finite comparison to the exact public deployment pair and publish its raw fields once."""
    if (record["identity"] != change_inventory.digest(record["basis"]) or
            record["sha256"] != change_inventory.digest(record["measurements"])):
        raise ValueError("preservation measurement digest differs")
    basis = record["basis"]
    for s in SIDES:
        launch = plan["launches"][s]["production"]
        if ([r["sha256"] for r in launch["classpath"]] != basis["providers"][s] or
                launch["jdk"] != basis["jdks"][s]):
            raise ValueError("preservation receipt belongs to another deployment")
    if len([r for r in specifications if r.get("cohort") == "additional"]) > preservation_candidates.BUDGET:
        raise ValueError("too many additional obligations for this change")
    scores = assess(record["columns"],record["measurements"],specifications,record["identity"])
    receipt = root / "receipts" / (change_inventory.digest(record)+".json")
    change_evidence.write_json(receipt,record)
    ref = {"path":str(receipt.relative_to(root)), "sha256":file_hash(receipt)}
    existing = {n["id"] for n in plan["claims"]}
    for score in scores:
        name = score["name"]
        if name in existing:
            raise ValueError("a preservation assessment cannot replace an existing claim")
        existing.add(name)
        first = score["witnesses"][0] if score["witnesses"] else None
        plan["claims"].append({"id":name,"claimKey":score["id"],"executionKey":record["identity"],
                               "entry":basis["entry"],"cohort":score.get("cohort","additional"),
                               "statement":", ".join(score["fields"]),"domain":basis["domain"],
                               "scope":"fresh receiver and original public JVM entry, finite admitted inputs",
                               "assumptions":["same serialized input history and isolated single-threaded JVM environment"],
                               "intent":score.get("relation","equal"),
                               "intentSource":{"kind":"independent invariant" if score.get("oracle") else
                                             "inferred default" if score.get("cohort")=="additional" else "selected claim",
                                             "record":score.get("oracle") or record["registration"]["policy"]},
                               "rule":score["quantifier"],"status":score["status"],"receipt":ref,
                               "preservationSpecification":{k:v for k,v in score.items() if k in ("name","fields","cohort","oracle","relation")},
                               "children":([{"arguments":first["input"],"old":first["old"],"new":first["new"],
                                             "status":"refuted","classification":first["classification"]}] if first else []),
                               "covered":score["inputs"], "differences":score["differences"]})
    plan["preservationCandidates"] = record["registration"]
    return scores
