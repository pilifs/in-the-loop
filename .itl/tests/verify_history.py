"""Exercise installed questions in disposable projects. Only synthetic local commands run."""
from itertools import permutations
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


def check(binary, home):
    exe = shutil.copyfile(binary, home / "itl")
    exe.chmod(0o700)
    repo = home / "garden"
    env = dict(PATH="/usr/bin:/bin", HOME=str(home), XDG_DATA_HOME=str(home / "data"),
               XDG_STATE_HOME=str(home / "state"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")

    def run(*args, cwd=repo, code=0, data=None):
        proc = subprocess.run(args, cwd=cwd, input=data, env=env, capture_output=True)
        if proc.returncode != code:
            raise ValueError(f"unexpected exit {proc.returncode} from {args}: {proc.stderr.decode()}")
        return proc.stdout

    def ask(*args, **options):
        return json.loads(run(exe, *args, "--json", **options))

    def freeze(parent=b""):
        run("git", "add", ".itl")
        tree = run("git", "write-tree").strip()
        run("git", "fast-import", "--quiet",
            data=b"commit refs/heads/main\ncommitter Fixture <fixture@example.invalid> 1 +0000\ndata 4\nbase\n"
                 + parent + b'M 040000 ' + tree + b' ""\n\ndone\n')

    run("git", "init", "-q", "-b", "main", repo, cwd=home)
    run(exe, "init", "--history")
    freeze()
    # No itl on PATH. The Python reader must use its own installed launcher.
    successful, other, rejected = [run(exe, "id").strip().decode() for _ in range(3)]
    for key, code in ((successful, 0), (other, 0), (rejected, 3)):
        run(exe, "run", "--once", key, "--", "sh", "-c", f"exit {code}", code=code)
    first = ask("ask", "global/outcomes", "--local", "--save", "original")
    assert first["results"][0]["unexpected_ids"] == [rejected]
    prior = first["results"][0]["source_id"]
    grouped = ask("ask", "global/outcomes", "--local", "--group-by", "session", "--save", "sessions")
    sessions = grouped["results"][0]["breakdown"]
    assert not sessions["unassigned"] and len(sessions["groups"]) == 3
    assert {tuple(g["ids"]) for g in sessions["groups"]} == {(successful,), (other,), (rejected,)}
    assert ask("questions", "verify", "sessions", "--local")["journal_head"] == prior

    # Independently predict winners from our sequential commands and their exits.
    # Neither the reported pick nor the ledger supplies eligibility or finish order.
    expected = {}
    for order in ("earliest", "listed"):
        for ids in permutations((successful, other, rejected)):
            listed = next(i for i in ids if i != rejected)
            a, b = (successful, listed) if order == "earliest" else (listed, successful)
            receipt = ask("pick", "--order", order, *ids)
            assert receipt["winner"] == a
            expected[receipt["pick"]["id"]] = a, b, receipt["pick"]
    empty = ask("pick", rejected, code=1)["pick"]["id"]
    head = run(exe, "impact", "--head").strip().decode()
    start = perf_counter()
    choices = ask("ask", "global/picks", "--local", "--save", "review")
    elapsed = perf_counter() - start
    row, = choices["results"]
    assert row["source_id"] == head and row["unresolved_ids"] == [empty]
    assert set(row["roster"]) == {*expected, empty}
    assert "empty" in row["cases"][empty]["reason"]
    assert set(row["unexpected_ids"]) == {key for key, (a, b, _) in expected.items() if a != b}
    for key, (a, b, receipt) in expected.items():
        case = row["cases"][key]
        assert case["value"] == (a != b)
        observed = case["records"][0]["context"]
        assert observed["pick"] == dict(receipt, winner=a)
        assert observed["alternative"]["winner"] == b
        assert observed["alternative"]["order"] != receipt["order"]
    assert ask("ask", "global/references", "--local", "--id", rejected)["results"][0]["occurrences"] == 13
    lookup = ask("questions", "where", rejected, "--local", "--at", head)["lookup"]
    assert lookup["revision"] == row["revision"] and lookup["occurrences"] == 13
    hits = lookup["studies"]["global/picks"]["matches"]
    assert [hit["case"] for hit in hits] == [*expected, empty]
    for hit in hits:
        assert hit["direct"] and hit["path"] == "unreached"
        assert hit["state"] == row["cases"][hit["case"]]["state"]
        assert hit["record"]["context"] == row["cases"][hit["case"]]["records"][0]["context"]
    assert lookup["studies"]["global/outcomes"]["matches"][0]["state"] == "unexpected"
    assert run(exe, "impact", "--head").strip().decode() == head
    paths = ask("questions", "inspect")["paths"]
    packet = home / "choice.json"
    ask("questions", "verify", "review", "--pin", choices["saved"]["sha256"], "--export", packet)
    assert packet.read_bytes() == (Path(paths["answers"]) / "review.json").read_bytes()
    inventory = Path(paths["inventories"]) / (row["expected"] + ".jsonl")
    start = perf_counter()
    verified = ask("questions", "verify", "--file", packet, "--pin", choices["saved"]["sha256"],
                   "--inventory", inventory, cwd=home)
    replay = perf_counter() - start
    assert verified["result_sha256"] == row["result_sha256"] and verified["checks"]["original_source"] == "unchecked"
    received = ask("questions", "where", rejected, "--file", packet, "--pin", choices["saved"]["sha256"],
                   "--inventory", inventory, cwd=home)
    assert received["scope"]["source_id"] == head
    assert received["lookup"]["studies"]["global/picks"]["matches"] == hits
    assert ask("questions", "verify", "review", "--local")["journal_head"] == head
    print(f"Selections · {row['counts']} · {inventory.stat().st_size} inventory bytes · "
          f"{packet.stat().st_size} answer bytes · {elapsed:.3f}s save · {replay:.3f}s replay")

    # Adopt a broader expectation, leaving the original and all evidence private.
    draft = Path(run(exe, "questions", "copy", "global/outcomes", "trial").decode().strip())
    spec = json.loads(draft.read_bytes())
    spec.update(expected=[{"Exit": 0}, {"Exit": 3}], assumptions="Both selected exit codes are intentional here.")
    draft.write_text(json.dumps(spec, indent=2) + "\n")
    ask("ask", "global/outcomes", "--local", "--at", prior, "--draft", "trial", "--save", "accepted")
    delta = ask("questions", "compare", "original", "accepted")["comparison"]
    assert delta["same"]["inventory"] and delta["cleared"] == [rejected] and not delta["changed"]
    patch = run(exe, "questions", "diff", "global/outcomes", "trial", "--as", "accepted")
    run("git", "apply", "-", data=patch)
    freeze(b"from " + run("git", "rev-parse", "HEAD"))
    assert ask("questions", "verify", "original", "--local")["journal_head"] == prior
    later = run(exe, "id").strip().decode()
    session, = next(g["key"] for g in sessions["groups"] if g["ids"] == [successful])
    run(exe, "run", "--once", later, "--session", session, "--uses", successful, "--", "sh", "-c", "exit 3", code=3)
    latest = ask("ask", "global/outcomes", "--local", "--group-by", "session", "--save", "more")
    pair, = [g for g in latest["results"][0]["breakdown"]["groups"] if g["key"] == [session]]
    assert set(pair["ids"]) == {successful, later} and pair["counts"] == dict(expected=1, unexpected=1, unresolved=0)
    groups = ask("questions", "compare", "sessions", "more")["comparison"]["breakdown"]
    assert not groups["moved"] and [k for g in groups["groups"] for k in g["entered"]] == [later]
    ask("ask", "global/accepted", "--local", "--save", "broader")
    grid = ask("questions", "compare", "original", "broader", "--cross", "--case", later)["crossed"]
    table, = grid["tables"]
    assert table["partial"] == [later] and not table["masked"] and table["by_evidence"] == [[], []]
    assert table["by_question"][0] == [rejected] and set(table["by_question"][1]) == {later, rejected}
    assert [r["case"] and r["case"]["state"] for r in grid["cells"]] == [None, None, "unexpected", "expected"]
    assert grid["cells"][1]["result_sha256"] == ask("questions", "verify", "accepted")["result_sha256"]

    # Start with a journal link and an empty slot in the catalog. Use process
    # exits from the commands above as the control, independently of the projection.
    fields = ("questions", "fields", "--local")
    shape = ask(*fields, "--at", head)
    assert shape["scope"]["source_id"] == head and not shape["fields"]["attempt"]["links"]
    trial = ask(*fields, "--template", "attempt", "outcome", "--matches", "uses", "declared context",
                "outcome", "--draft", "same", "context")
    args = ("ask", "global/same", "--local", "--draft", "context")
    check, = ask(*args, "--at", trial["scope"]["source_id"], "--save", "linked")["results"]
    assert check["unexpected_ids"] == [later] and set(check["unresolved_ids"]) == {successful, other, rejected}
    assert check["linked"][successful]["value"] == {"Exit": 0}
    assert check["cases"][later]["records"][0]["observed"] == {"Exit": 3}
    repeat = run(exe, "id").decode().strip()
    run(exe, "run", "--once", repeat, "--uses", later, "--", "sh", "-c", "exit 3", code=3)
    fresh, = ask(*args, "--save", "again")["results"]
    assert fresh["cases"][repeat]["value"] is True and fresh["unexpected_ids"] == [later]
    delta = ask("questions", "compare", "linked", "again")["comparison"]
    assert delta["added"] == [repeat] and not delta["changed"] and later in delta["citation_only"]
    for name, users in (("linked", []), ("again", [repeat])):
        result = ask("questions", "where", later, "--answer", name)["lookup"]
        assert result["studies"]["global/same"]["consulted_by"] == users
        assert result["occurrences"] == len(users)
    assert ask("questions", "verify", "linked", "--local")["result_sha256"] == check["result_sha256"]
    assert not (repo / trial["target"]).exists()
    print("Linked outcomes · exit 3 after exit 0 differs · exit 3 after exit 3 agrees · earlier head restored")

    fork, second = home / "fork", home / "second"
    run("git", "clone", "-q", "--local", repo, fork, cwd=home)
    run("git", "worktree", "add", "-q", "--detach", second, "HEAD")
    origin = home / "original.json"
    ask("questions", "verify", "original", "--local", "--pin", first["saved"]["sha256"], "--export", origin)
    source = Path(paths["inventories"]) / (first["results"][0]["expected"] + ".jsonl")
    for cwd in (fork, second):
        assert ask("ask", "global/accepted", "--local", cwd=cwd, code=1)["results"][0]["status"] == "error"
        copy = home / ("unavailable-" + cwd.name)
        run(exe, "questions", "verify", "original", "--export", copy, cwd=cwd, code=2)
        assert not copy.exists()
        run(exe, "run", "--once", rejected, "--", "sh", "-c", "exit 3", cwd=cwd, code=3)
        reading = ask("ask", "global/accepted", "--local", "--save", "mine", cwd=cwd)
        assert reading["results"][0]["distribution"][1]["ids"] == [rejected]
        run(exe, "questions", "where", rejected, "--answer", "original", cwd=cwd, code=2)
        old = ask("questions", "where", rejected, "--file", origin, "--pin", first["saved"]["sha256"],
                  "--inventory", source, cwd=cwd)
        assert old["scope"]["source_id"] == prior
        one = ask("questions", "verify", "--file", origin, "--pin", first["saved"]["sha256"],
                  "--inventory", source, "--case", rejected, cwd=cwd)
        assert one["journal_head"] == prior and one["readings"][rejected]["case"]["state"] == "unexpected"
        local = ask("questions", "verify", "mine", "--case", rejected, cwd=cwd)
        assert local["journal_head"] != prior and local["readings"][rejected]["case"]["state"] == "expected"
        assert old["lookup"]["studies"]["global/outcomes"]["matches"][0]["state"] == "unexpected"
        run(exe, "questions", "compare", "--left-file", origin, "--left-pin", first["saved"]["sha256"],
            "--left-inventory", source, "mine", cwd=cwd, code=2)
    print("Adoption · changed expectation on identical evidence · unrelated invocation IDs kept separate")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    with TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).resolve(), Path(tmp))
