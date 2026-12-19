"""Rebuild the five setup histories in a trusted checkout, without running any jobs."""
from pathlib import Path
import sys
import tomllib

BASE = Path(__file__).resolve().parent
BATCH = Path("verification/batches/preservation-bytecode.json")
MAP_PIN = "b7daf3281841b7fb3066e3f78fc1f96e66a44d47dbaa5ff1e1f0128c81233c52"
INPUT_PIN = "92ba82afc6a5cf312585d36467a0cdbad8d795ae4b64431ec4d9b27395990d19"


def project(root):
    from itl_inference import decode, encode, pin, require
    from itl_support import Projection
    import batch
    import records

    raw = (root / BATCH).read_bytes()
    require(pin(raw) == MAP_PIN, "setup history changed")
    data = decode(raw)
    p = Projection()
    inputs = {}
    for task, row in data["rows"].items():
        location = f"{BATCH}#/rows/{task}"
        registered, specified, submissions, jobs = {}, {}, [], {}
        for i, entry in enumerate(row["history"]):
            job, work = entry["job"], entry["work"]
            raw = records.layout.find_job(root, job).read_bytes()
            definition = decode(raw)
            require(definition["id"] == job and definition.get("supersedes") == (submissions[-1] if i else None)
                    and definition["batch"] == dict(id=data["batch"], row=task, work=work),
                    f"job registration differs at {job}")
            identity = batch.work_identity(definition)
            # follow() carries the registered work forward. Three resubmissions
            # add a source pin to the specification. Check that precise difference.
            if identity != work:
                require(work in registered and definition["source"] == {"revision": "d0822b55214c"}
                        and batch.work_identity({k: v for k, v in definition.items() if k != "source"}) == work,
                        f"unexplained work change at {job}")
            jobs[job] = dict(registered=work, specified=identity, source=definition.get("source"))
            registered.setdefault(work, job)
            specified.setdefault(identity, job)
            submissions.append(job)
            origin = "current" if job == row["current"] else "prior"
            folder = records.layout.find_result(root, job)
            if folder is None:
                inputs[job] = [pin(raw), None]
                p.evidence(job, f"{location}/history/{i}", gap="no receipt in this checkout", origin=origin)
                continue
            path = folder / "result.json"
            receipt = path.read_bytes()
            inputs[job] = [pin(raw), pin(receipt)]
            result = decode(receipt)
            require(result["id"] == job and result["job"]["spec"] == definition
                    and result["job"]["sha256"] == records.spec_digest(definition), f"wrong receipt for {job}")
            status = {"fulfilled": "passed", "unfulfilled": "failed"}[result["fulfillment"]["state"]]
            require(result["status"] == status, f"status disagrees with fulfillment at {job}")
            p.evidence(job, str(path.relative_to(root)), status, origin=origin)
        require(row["current"] == submissions[-1], f"unexpected current job at {task}")
        p.case(task, location, dict(submissions=submissions, registered=list(registered.values()),
                                   specified=list(specified.values())), jobs=jobs)
    require(pin(encode(inputs)) == INPUT_PIN, "setup definitions or receipts changed")
    return p.ledger


def check(root, modules):
    from itertools import combinations, product
    sys.path[:0] = [str(modules), str(root / "jobs")]
    from itl_inference import decode, require
    from itl_support import Study

    h = project(root)
    setup = BASE / "projects/setup"
    config = tomllib.loads((BASE / "project.toml").read_text())["projects"]["setup"]["inputs"]["history"]
    require(h.export() == (setup / "fixtures" / config["fixture"]).read_bytes()
            and h.revision == config["sha256"], "different setup inventory")
    question = decode((setup / "questions/repeated.json").read_bytes())
    require(question["input"] == "history" and question["group"] == "submissions", "unexpected default")
    patch = (BASE / "registered.patch").read_text().splitlines()
    alternative = decode("\n".join(line[1:] for line in patch[3:]).encode())
    require(alternative["group"] == "registered", "wrong alternative group")

    # Check the projection against the separate day index. Try every
    # completion of the unknown slots, including every partial restoration.
    index = decode((root / "verification/results/2026/11/29/index.json").read_bytes())
    statuses = {r["id"]: r["status"] for r in index["results"]}
    tasks = decode((root / BATCH).read_bytes())["rows"]
    prior = [e["job"] for row in tasks.values() for e in row["history"][:-1]]
    require(len(tasks) == 5 and len(prior) == 9, "different schedule")
    for spec in (question, alternative, dict(question, group="specified")):
        group = spec["group"]
        study = Study(h, spec)
        report = study.recovery(without_origin=["prior"])
        require(report["view"]["without"] == prior and report["roster"] == list(tasks), "different withdrawal")
        effects = study.origin_impact()
        trials = {t["origin"]: {r["case"]: r for r in t["cases"]} for t in effects["trials"]}
        require(list(trials) == ["prior", "current"] and all(list(r) == list(tasks) for r in trials.values()),
                "wrong outage population")
        for task, row in tasks.items():
            entries = row["history"]
            # Here every submitted job has a distinct specification by
            # work_identity. The three repeated registrations are adjacent.
            if group == "registered":
                entries = [e for i, e in enumerate(entries) if i == 0 or e["work"] != entries[i-1]["work"]]
            ids = [e["job"] for e in entries]
            result = report["cases"][task]
            require(result["intact"]["inputs"] == ids, f"wrong jobs at {task}")
            for key in ids:
                require(report["citations"].get(key, {}).get("value") == statuses.get(key), f"wrong status at {key}")

            def reading(known):
                votes = [statuses.get(job) if job in known else None for job in ids]
                possible = {"repeated" if votes.count("failed") + sum(rest) >= 2 else "below-two"
                            for rest in product((0, 1), repeat=votes.count(None))}
                return possible.pop() if len(possible) == 1 else None

            current = row["current"]
            before, intact = reading([current]), reading(ids)
            require(before == result["current"].get("value") and intact == result["intact"].get("value"),
                    f"wrong decision at {task}")
            options = [list(s) for i in range(len(ids)) for s in combinations(ids[:-1], i)
                       if intact and reading([current, *s]) == intact]
            require(result["restore"] == (options[0] if options else None), f"wrong restoration at {task}")
            for origin, hidden in (("current", [current]), ("prior", ids[:-1])):
                hit = trials[origin][task]
                after = reading(set(ids) - set(hidden))
                change = "unsupported" if not intact else "lost" if not after else "retained"
                require(hit["withdrawn"] == hidden and hit["after"].get("value") == after
                        and hit["change"] == change, f"wrong {origin} outage at {task}")
                if change == "lost":
                    alone = [job for job in hidden if reading(set(ids) - {job}) is None]
                    require(hit["alone"] == alone, f"wrong single losses at {task}")
            print(group, task, before, "to", intact, "minimum", result["minimum"])
        print(group, "most losses", effects["summary"]["lost"])


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
