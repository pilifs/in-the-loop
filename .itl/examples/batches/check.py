"""Rebuild the two batch selections in memory from a trusted source checkout."""
from pathlib import Path
import sys
import tomllib

BASE = Path(__file__).resolve().parent
BATCH = Path("verification/batches/proof-follow-ups.json")
MAP_PIN = "50832351148c3644870bfe41163c05ecb91ca95842afa4ddda5f7227ef6cccf5"
INPUT_PIN = "7d250bf3e2669bb43da40c054a34006c1307d59f44fa724199cc9439740aa997"


def rebuild(root, modules):
    sys.path[:0] = [str(modules), str(root / "jobs")]
    from itl_inference import Ledger, decode, encode, pin, require
    import batch
    import records

    raw = (root / BATCH).read_bytes()
    require(pin(raw) == MAP_PIN, "batch map changed")
    data = decode(raw)
    spec = decode((BASE / "projects/setup/questions/outcomes.json").read_bytes())
    require(spec["roster"] == list(data["rows"]), "different planned rows")
    inputs = {}
    views = {"first": Ledger(), "current": Ledger()}
    for key, row in data["rows"].items():
        require(row["current"] == row["history"][-1]["job"], f"unexpected current job at {key}")
        for name, i in (("first", 0), ("current", len(row["history"]) - 1)):
            h = views[name]
            entry = row["history"][i]
            job, work = entry["job"], entry["work"]
            raw = records.layout.find_job(root, job).read_bytes()
            definition = decode(raw)
            require(definition["id"] == job and batch.work_identity(definition) == work
                    and definition["batch"] == dict(id=data["batch"], row=key, work=work),
                    f"job and batch disagree at {job}")
            promised, = definition["steps"]
            minimum = promised["promises"]["tests"]["min"]
            h.add(work, "work", f"{BATCH}#/rows/{key}/history/{i}", facts=dict(job=job))
            folder = records.layout.find_result(root, job)
            links = [("from", work, "selected job specification")]
            if folder is None:
                inputs[job] = [pin(raw), None]
                gap = "no receipt in this checkout for the selected job"
                h.add(job, "result", f"{BATCH}#/rows/{key}/history/{i}", facts=dict(row=key, minimum=minimum),
                      mode="gap", gaps=dict.fromkeys(("status", "exit", "credited", "evidence"), gap), links=links)
                continue
            path = folder / "result.json"
            receipt = path.read_bytes()
            inputs[job] = [pin(raw), pin(receipt)]
            result = decode(receipt)
            require(result["id"] == job and result["job"]["spec"] == definition
                    and result["job"]["sha256"] == records.spec_digest(definition),
                    f"receipt and job disagree at {job}")
            step, = result["steps"]
            tests, = step["evidence"]
            require(tests["type"] == "tests" and tests["promised"]["min"] == minimum,
                    f"wrong test obligation for {job}")
            expected = "passed" if result["fulfillment"]["state"] == "fulfilled" else "failed"
            require(result["status"] == expected, f"check fulfillment for {job}")
            h.add(job, "result", str(path.relative_to(root)), links=links,
                  facts=dict(row=key, status=result["status"], exit=step["exitCode"], sha256=pin(receipt),
                             minimum=minimum, credited=tests["executed"], evidence=tests["source"]))
    require(pin(encode(inputs)) == INPUT_PIN, "selected job specifications or receipts changed")
    return views


def check(root, modules):
    views = rebuild(root, modules)
    from itl_inference import decode, require
    from itl_questions import compare_frequency, crossed, evaluate
    spec = decode((BASE / "projects/setup/questions/outcomes.json").read_bytes())
    exits = dict(spec, question=dict(spec["question"], measure="exit"), expected=[0],
                 title="Did the step exit successfully?", context=["status", "credited", "minimum", "evidence"],
                 assumptions="Count only the single step's exit code.")
    answers = {}
    config = tomllib.loads((BASE / "project.toml").read_text())["projects"]["setup"]
    for name, source in (("first", config["inputs"]["first"]), ("current", config)):
        h = views[name]
        fixture = BASE / "projects/setup/fixtures" / source["fixture"]
        if h.export() != fixture.read_bytes() or h.revision != source["sha256"]:
            raise ValueError(f"{name} projection or pin changed")
        print(name, h.revision)
        status, code = answers[name] = evaluate(h, spec, {}), evaluate(h, exits, {})
        for key in h.ids("result"):
            facts = h[key]["facts"]
            case = facts["row"]
            print(case, facts.get("status", "missing"), "exit", facts.get("exit"))
            for answer, field, expected in ((status, "status", "passed"), (code, "exit", 0)):
                state = "unresolved" if field not in facts else "expected" if facts[field] == expected else "unexpected"
                row = answer["cases"][case]
                require(row["state"] == state and row["records"][0]["id"] == key, f"wrong reading at {case}")
    (first, first_code), (current, current_code) = answers["first"], answers["current"]
    codec, releases = "codec-xxh32-codec-xxh32", "jackson-2x-jackson-releases"
    require(compare_frequency(first, first_code)["cleared"] == [codec]
            and not compare_frequency(current, current_code)["cleared"], "wrong effect of changing the question")
    # Codec changes status within the same exit group. Jackson and LZ4
    # enter the zero-exit group from exit one and no recorded exit.
    grouped = [evaluate(h, spec, dict(group_by=["exit"])) for h in views.values()]
    changes = compare_frequency(*grouped)["breakdown"]
    zero, = [g for g in changes["groups"] if g["key"] == [0]]
    require(zero["reclassified"] == [codec] and zero["entered"] == changes["moved"]
            == ["lz4-pr181-lz4-pr181", releases], "wrong movement between exit groups")
    study = crossed((views["first"], exits, {}), (views["current"], spec, {}), case=codec)
    table, = study["tables"]
    require(table["masked"] == [codec] and table["by_question"] == [[codec], []], "wrong hidden change")
    require(study["value_changes"] == [[releases], [codec, releases]], "wrong comparable values")
    for cell, answer in zip(study["cells"], (first_code, first, current_code, current), strict=True):
        require(cell["case"] == answer["cases"][codec], "wrong Codec citation")
    states = {key: p["states"] for p in table["patterns"] for key in p["ids"]}
    for key in spec["roster"]:
        require(states[key] == [a["cases"][key]["state"] for a in (first_code, first, current_code, current)],
                f"wrong mixed policy and evidence result for {key}")
    context = first["cases"][codec]["records"][0]["context"]
    require((context["exit"], context["credited"], context["minimum"]) == (0, 8, 40), "wrong Codec evidence")
    for before, after, changed in ((first, current, [codec, releases]), (first_code, current_code, [releases])):
        delta = compare_frequency(before, after)
        require(delta["changed"] == delta["cleared"] == changed and delta["gained"] == ["lz4-pr181-lz4-pr181"]
                and delta["same"]["question"], "wrong effect of changing the input")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
