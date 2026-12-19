"""Independently check npm requests against the pinned lock and a disposable project."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PIN = "73537b6b6f52108c0ba95d9bf580e5777e0d038d96e4e1cc0caf3fdaf26b9c26"
SOURCE = "llm-dlc/infra/cdn/package-lock.json"
TABLES = ("dependencies", "optionalDependencies", "peerDependencies", "devDependencies")
ORIGIN = "node_modules/@cloudflare/unenv-preset"


def source():
    raw = (ROOT / SOURCE).read_bytes()
    assert sha256(raw).hexdigest() == PIN
    requests = defaultdict(dict)
    lock = json.loads(raw)
    for path, package in lock["packages"].items():
        origin = path or "<root>"
        for table in TABLES:
            for name, value in package.get(table, {}).items():
                requests[name][f"request/{origin}/{table}/{name}"] = (origin, table, value)
    return requests, lock


def check(row, requests, lock, group, withdrawn=False):
    assert row["roster"] == list(requests)
    assert row["view"]["without"] == ([f"request/{ORIGIN}/peerDependencies/{name}"
                                       for name in ("unenv", "workerd")] if withdrawn else [])
    counts = Counter()
    for name, records in requests.items():
        selected = {k: v for k, v in records.items() if group == "declared" or v[1] in TABLES[:2]}
        visible = {k: v for k, v in selected.items() if not withdrawn or v[0] != ORIGIN}
        case = row["cases"][name]
        assert case["inputs"] == list(selected)
        assert case["visible"] == list(visible)
        assert case["gaps"] == {k: "withheld" for k in selected if k not in visible}
        for key, (origin, table, value) in visible.items():
            item = row["citations"][key]
            assert (item["origin"], item["value"]) == (origin, value)
            file, pointer = item["source"].split("#/")
            parts = [s.replace("~1", "/").replace("~0", "~") for s in pointer.split("/")]
            assert file == SOURCE and parts == ["packages", "" if origin == "<root>" else origin, table, name]
            result = lock
            for part in parts:
                result = result[part]
            assert result == value
        values = {v[2] for v in visible.values()}
        origins = {v[0] for v in visible.values()}
        if not selected:
            state, reason = "excluded", "no request in this group"
        elif len(values) > 1:
            state, reason = "unresolved", "conflicting observations"
        elif len(origins) < 2:
            state, reason = "unresolved", f"{len(origins)} independent {'source' if len(origins) == 1 else 'sources'}, need 2"
        else:
            state, reason = "determined", None
            assert case["value"] == next(iter(values))
        assert (case["state"], case["reason"]) == (state, reason), name
        counts[state] += 1
    assert row["counts"] == dict(counts)


def main(binary):
    requests, lock = source()
    with TemporaryDirectory() as directory:
        home = Path(directory)
        env = dict(PATH="/usr/bin:/bin", HOME=str(home), TMPDIR=str(home),
                   GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        repo = home / "repo"
        subprocess.check_call(["git", "init", "-q", str(repo)], env=env)
        service = repo / "service"
        service.mkdir()
        shutil.copytree(HERE, repo / ".itl")

        def run(*args):
            return json.loads(subprocess.check_output([str(binary), *args, "--json"], cwd=service, env=env))

        for group, draft in (("regular-optional", "trial"), ("declared", "all")):
            run("questions", "fields", "--project", "npm", "--support", group,
                "--agreement", "2", "--draft", "shared", draft)
            query = ("ask", "npm/shared", "--draft", draft)
            saved = run(*query, "--save", draft + "-before")
            before = saved["results"][0]
            check(before, requests, lock, group)
            after = run(*query, "--without-origin", ORIGIN, "--save", draft + "-after")["results"][0]
            check(after, requests, lock, group, True)
            assert run("questions", "verify", draft + "-before", "--pin", saved["saved"]["sha256"])["pinned"]
            restored = run(*query)["results"][0]
            assert restored["result_sha256"] == before["result_sha256"]
            print(group, before["counts"], "withheld", after["counts"])

        def comparison(left, right):
            return run("questions", "compare", left, right)["comparison"]

        change = comparison("trial-before", "all-before")
        assert change["gained"] == ["unenv"] and change["lost"] == ["workerd"]
        change = comparison("all-before", "all-after")
        assert change["gained"] == ["workerd"] and change["lost"] == ["unenv"]
        # Recompute further losses from the lock, including which pairs have no second trial.
        def effects(hidden):
            result = {}
            for name, group in requests.items():
                active = {k: v for k, v in group.items() if v[0] != hidden}

                def agrees(omit):
                    rows = [v for k, v in active.items() if k != omit]
                    return len({v[0] for v in rows}) >= 2 and len({v[2] for v in rows}) == 1

                baseline = agrees(None)
                for key in active:
                    result[key, name] = (("unsupported", "gained"), ("lost", "retained"))[baseline][agrees(key)]
            return result

        both = ("questions", "compare", "all-before", "all-after")
        table = run(*both, "--withdraw-each")["comparison"]["impact"]["by_view"]
        left, right = effects(None), effects(ORIGIN)
        for label, rows in (("left", left), ("right", right)):
            assert table[label]["transitions"] == dict(Counter(rows.values()))
            assert table[label]["records"] == len(rows)
        assert table["paired"] == len(right) == 107 and table["unchanged"] == 104
        for section, keys in (("changed", {k for k in right if left[k] != right[k]}),
                              ("unpaired", left.keys() - right.keys())):
            assert {(r["record"], r["case"]): (r["left"], r["right"]) for r in table[section]} == {
                k: (left[k], right.get(k)) for k in keys}
        record = "request/node_modules/miniflare/dependencies/workerd"
        trial = run(*both, "--id", record)["trial"]
        assert [r["after"]["change"] for r in trial["cases"][0]["readings"]] == ["unsupported", "lost"]
        for saved, effects in (("all-before", left), ("all-after", right)):
            lookup = run("questions", "where", record, "--answer", saved)["lookup"]
            assert lookup["occurrences"] == 2 and lookup["evidence"] == requests["workerd"][record][2]
            hit, = lookup["studies"]["npm/shared"]["matches"]
            assert hit["case"] == "workerd" and hit["change"] == effects[record, "workerd"]
        hidden = f"request/{ORIGIN}/peerDependencies/workerd"
        lookup = run("questions", "where", hidden, "--answer", "all-after")["lookup"]
        assert lookup["occurrences"] == 1 and "evidence" not in lookup
        hit, = lookup["studies"]["npm/shared"]["matches"]
        assert hit["gap"] == "withheld" and "change" not in hit
        subprocess.check_call(["git", "apply", ".itl/declared.patch"], cwd=repo, env=env)
        adopted = run("ask", "npm/requests")["results"][0]
        assert adopted["cases"] == before["cases"] and adopted["citations"] == before["citations"]
        examples = run("questions", "check", "npm/requests")
        assert [r["case"] for r in examples["results"]] == ["unenv", "workerd"]
        for row in examples["results"]:
            case = before["cases"][row["case"]]
            assert row["status"] == "ok" and row["actual"]["inputs"] == case["inputs"]
            assert all(case[k] == v for k, v in row["expected"].items())
        # The total alone cannot catch leaving out peers.
        draft = Path(subprocess.check_output([binary, "questions", "copy", "npm/requests", "narrow"],
                                              cwd=service, env=env, text=True).strip())
        draft.write_text(json.dumps(dict(json.loads(draft.read_bytes()), group="regular-optional")))
        narrow = run("ask", "npm/requests", "--draft", "narrow")["results"][0]
        assert narrow["counts"]["determined"] == adopted["counts"]["determined"] == 13
        result = subprocess.run([binary, "questions", "check", "npm/requests", "--draft", "narrow", "--json"],
                                cwd=service, env=env, capture_output=True)
        assert result.returncode == 1
        assert [(r["case"], r["status"], r["actual"]["state"]) for r in json.loads(result.stdout)["results"]] == [
            ("unenv", "mismatch", "unresolved"), ("workerd", "mismatch", "determined")]
        assert run("questions", "check", "npm/requests") == examples
        assert run("questions", "verify", "all-before")["result_sha256"] == before["result_sha256"]

        # Keep an alternative even after losing the catalog's route to the input.
        run("questions", "fields", "--project", "npm", "--support", "declared", "--complete",
            "--draft", "lists", "trial")
        query = ("ask", "npm/lists", "--draft", "trial", "--without-origin", ORIGIN)
        direct = run(*query)["results"][0]
        fixture = repo / ".itl/projects/npm/fixtures/requests.jsonl"
        archived = fixture.rename(home / "archive.jsonl")
        fixed = ("--inventory", archived)
        saved = run("questions", "challenge", "all-after", *fixed, "--draft", "npm/lists", "trial",
                    "--case", "workerd", "--save", "complete")
        assert saved["case"]["before"]["state"] == "determined"
        assert saved["case"]["after"]["state"] == "incomplete"
        verify = ("questions", "verify", "complete", "--pin", saved["saved"]["sha256"])
        checked = run(*verify, *fixed, "--show")
        assert checked["verification"]["challenge_sha256"] == saved["answers"][0]["verified"]["sha256"]
        row, = checked["report"]["results"]
        assert row["result_sha256"] == direct["result_sha256"] == saved["proposal"]["result_sha256"]
        assert row["view"] == after["view"] and row["roster"] == list(requests)
        for name, records in requests.items():
            case = row["cases"][name]
            assert case["inputs"] == list(records)
            missing = {k: "withheld" for k, v in records.items() if v[0] == ORIGIN}
            assert case["gaps"] == missing
            assert case["state"] == ("incomplete" if missing else "covered")
        for label in ("all-after", "complete"):
            trials = run("questions", "recovery", label, *fixed, "--restore-each")["recovery"]["trials"]
            assert [t["restore"] for t in trials] == row["view"]["without"]
            for t in trials:
                effect, = t["cases"]
                name = effect["case"]
                assert requests[name][t["restore"]][0] == ORIGIN
                agrees = len({v[2] for v in requests[name].values()}) == 1
                assert effect["change"] == ("restored" if agrees or label == "complete" else "lost")
        archived.rename(fixture)
        assert run(*verify)["result_sha256"] == direct["result_sha256"]
        assert run("questions", "verify", "all-after")["result_sha256"] == after["result_sha256"]
        print("Archived challenge", row["counts"], "on", len(row["roster"]), "names")
    print("Pinned source, both groups, withdrawal, replay, restoration and adopted patch checked")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization")
    main(Path(sys.argv[1]).resolve())
