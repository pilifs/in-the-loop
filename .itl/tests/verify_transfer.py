"""Exercise a copied installation and a disposable Git project. No provider or remote."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ITL = Path(__file__).resolve().parents[1]


def check(binary, home):
    env = dict(PATH="/usr/bin:/bin", HOME=str(home), XDG_DATA_HOME=str(home / "data"),
               XDG_STATE_HOME=str(home / "state"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")

    def call(cwd, *args, data=None, ok=True):
        proc = subprocess.run(args, input=data, cwd=cwd, env=env, capture_output=True)
        if (proc.returncode == 0) != ok:
            raise ValueError(f"unexpected exit {proc.returncode} from {args}: {proc.stderr.decode()}")
        return proc.stdout

    def ask(cwd, *args, ok=True):
        raw = call(cwd, exe, *args, "--json", ok=ok)
        return json.loads(raw) if raw else None

    exe = shutil.copyfile(binary, home / "itl")
    exe.chmod(0o700)
    repo = home / "collection"
    call(home, "git", "init", "-q", "-b", "main", repo)
    root = shutil.copytree(ITL / "examples/exhibition", repo / ".itl")
    service = repo / "service"
    service.mkdir()
    # Run from the service folder with import traps in the checkout.
    (root / "itl_support.py").write_text("raise SystemExit(42)")
    (service / "sitecustomize.py").write_text("raise SystemExit(42)")
    (service / "itl_support.py").write_text("raise SystemExit(42)")
    env["PYTHONPATH"] = str(service)
    print_spec = root / "projects/museum/questions/print.json"
    fixture = root / "projects/museum/fixtures/event-5.jsonl"
    original = ask(service, "ask", "museum/print", "--input", "five", "--save", "first")
    before = original["results"][0]
    assert before["cases"]["bell"]["reason"] == "conflicting observations"
    assert before["cases"]["atlas"]["visible"] == ["a1"]
    assert before["cases"]["coda"]["gaps"] == {"c1": "year illegible"}
    assert before["cases"]["drift"]["state"] == "incomplete"
    refs = ["ask", "global/references", "--project", "museum", "--id"]
    for key, work in (("a1", "atlas"), ("b3", "bell"), ("c1", "coda")):
        result = ask(service, *refs, key)["results"][0]
        assert result["occurrences"] == 1 and result["references"][0]["id"] == work
        assert result["references"][0]["matches"][0]["link"] == ["cites", key, "year"]
    assert ask(service, *refs, "b2", "--input", "five")["results"][0]["occurrences"] == 1
    assert ask(service, *refs, "b2", ok=False)["results"][0]["status"] == "error"
    where = ["questions", "where", "--project", "museum"]
    readers = ["--question", "global/catalog", "--question", "museum/print"]
    early = ask(service, *where, "b2", "--input", "five", *readers)["lookup"]
    assert early["references"][0]["id"] == "bell"
    assert [s["matches"][0]["change"] for s in early["studies"].values()] == ["gained", "unsupported"]
    assert ask(service, *where, "b2", ok=False) is None
    later = ask(service, *where, "b3")["lookup"]
    assert [s["matches"][0]["change"] for s in later["studies"].values()] == ["retained", "lost"]
    for study in ask(service, *where, "c1")["lookup"]["studies"].values():
        hit, = study["matches"]
        assert hit["gap"] == "year illegible" and "without" not in hit
    text = call(service, exe, "ask", "global/trace", "--project", "museum", "--id", "atlas")
    assert b"labels.json#/works/0" in text and b"a3" in text
    # Removing one side of a dispute makes a year look knowable. Neither view is a correction.
    sweep = ask(service, "ask", "global/catalog", "--project", "museum", "--input", "five",
                "--withdraw-each", "--save", "dispute")
    impact = sweep["results"][0]["impact"]
    assert impact["counts"] == {"lost": 1, "gained": 2}
    assert {t["without"]: t["cases"][0].get("value") for t in impact["trials"]} == {
        "a1": None, "b1": "1906", "b2": "1905"}
    ask(service, "ask", "museum/print", "--input", "five", "--withdraw-each", "--save", "strict")
    joint = ask(repo, "questions", "compare", "dispute", "strict")["comparison"]["impact"]
    assert {t["without"]: t["lost_all"] for t in joint["trials"]} == {"a1": ["atlas"], "b1": [], "b2": []}
    focus = ask(repo, "questions", "compare", "dispute", "strict", "--id", "b1")["trial"]
    one, two = focus["cases"][0]["readings"]
    assert one["before"]["state"] == "unresolved" and one["after"]["value"] == "1906"
    assert two["after"]["state"] == "unresolved"
    ask(repo, "questions", "compare", "dispute", "strict", "--id", "c1", ok=False)
    for step in ("six", "default"):
        ask(repo, "ask", "museum/print", "--input", step, "--save", step)
    for a, b, gained in [("first", "six", "atlas"), ("six", "default", "bell")]:
        diff = ask(service, "questions", "compare", a, b)["comparison"]
        assert diff["gained"] == [gained] and diff["same"]["question"] and not diff["same"]["inventory"]
    for rule, flags, survivors in (("museum/print", [], 0), ("global/catalog", ["--project", "museum"], 2)):
        cmd = ["ask", rule, *flags]
        saved = ask(repo, *cmd)
        gap = ask(repo, *cmd, "--without", "a1", "--without", "b3")
        assert gap["results"][0]["counts"].get("determined", 0) == survivors
        outage = ask(repo, *cmd, "--without-origin", "museum-ledger")["results"][0]
        assert outage["view"]["without"] == ["a1", "b3"]
        assert outage["cases"] == gap["results"][0]["cases"]
        assert saved == ask(repo, *cmd)

    # Resolve the same origin again after a correction replaces b2 with b3.
    catalog = ("ask", "global/catalog", "--project", "museum", "--without-origin", "museum-ledger")
    prior = ask(repo, *catalog, "--input", "five", "--save", "prior")
    assert prior["results"][0]["view"]["without"] == ["a1", "b2"]
    ask(repo, *catalog, "--save", "later")
    restored = ask(service, "questions", "recovery", "prior")
    table = restored["recovery"]["cases"]
    assert table["bell"]["status"] == "masked_conflict" and table["bell"]["restore"] is None
    assert table["atlas"]["restore"] == ["a1"] and "a2" not in restored["recovery"]["citations"]
    assert ask(repo, "questions", "recovery", "later")["recovery"]["cases"]["bell"]["minimum"] == 0
    diff = ask(repo, "questions", "compare", "prior", "later")["comparison"]
    assert diff["same"]["without_origin"] and not diff["same"]["withdrawal"]
    assert diff["gained"] == ["atlas"] and diff["both"] == ["bell"]
    ask(repo, *catalog, "--without-origin", "typo", ok=False)
    ask(repo, "questions", "verify", "prior", "--pin", prior["saved"]["sha256"])

    # Try a stricter printing policy. Keep the original available.
    draft = Path(call(repo, exe, "questions", "copy", "museum/print", "private").decode().strip())
    spec = json.loads(draft.read_bytes())
    spec.update(title="Can we print with a third witness?", assumptions="Require three independent sources.")
    spec["rule"]["minimum"] = 3
    draft.write_text(json.dumps(spec, indent=2) + "\n")
    changed = ask(repo, "ask", "museum/print", "--draft", "private")
    assert not changed["results"][0]["counts"].get("determined")
    patch = call(repo, exe, "questions", "diff", "museum/print", "private", "--check", "atlas", "--check", "bell")
    call(repo, "git", "apply", "-", data=patch)
    assert print_spec.read_bytes() == draft.read_bytes()
    assert ask(repo, "questions", "verify", "strict")["checks"]["calculation"] == "replayed"
    assert ask(repo, "questions", "verify", "first", "--show")["resolved"]["rule"]["minimum"] == 2

    # Save a portable tree in an isolated local Git database, with no user config or hooks.
    call(repo, "git", "add", ".itl")
    tree = call(repo, "git", "write-tree").strip()
    call(repo, "git", "fast-import", "--quiet",
         data=b"commit refs/heads/main\ncommitter Fixture <fixture@example.invalid> 1 +0000\ndata 4\nbase\n"
              b"M 040000 " + tree + b" \"\"\n\ndone\n")
    fork, second = home / "fork", home / "second"
    call(home, "git", "clone", "-q", "--local", repo, fork)
    call(repo, "git", "worktree", "add", "-q", "--detach", second, "HEAD")
    paths = ask(repo, "questions", "inspect")["paths"]
    packet = Path(paths["answers"]) / "first.json"
    for cwd in (fork, second):
        examples = ask(cwd, "questions", "check", "museum/print")
        assert [(r["case"], r["status"], r["actual"]["state"]) for r in examples["results"]] == [
            ("atlas", "ok", "unresolved"), ("bell", "ok", "unresolved")]
        result = ask(cwd, *where, "b3")["lookup"]
        assert result["revision"] == later["revision"]
        assert result["studies"]["museum/print"]["matches"][0]["before"]["state"] == "unresolved"
        assert result["studies"]["global/catalog"] == later["studies"]["global/catalog"]
        assert ask(cwd, "ask", "museum/print")["results"][0]["result_sha256"] == changed["results"][0]["result_sha256"]
        assert ask(cwd, "questions", "inspect")["paths"]["work"] != paths["work"]
        private = ask(cwd, "questions", "private")
        assert not private["drafts"] and not private["answers"]
        ask(cwd, "questions", "verify", "first", ok=False)
        ask(cwd, "ask", "museum/print", "--draft", "private", ok=False)
    replay = ["questions", "verify", "--file", packet, "--pin", original["saved"]["sha256"], "--inventory", fixture]
    assert ask(home, *replay)["pinned"]
    recover = ["questions", "recovery", "--file", Path(paths["answers"]) / "prior.json",
               "--pin", prior["saved"]["sha256"], "--inventory", fixture]
    assert ask(home, *recover)["recovery_sha256"] == restored["recovery_sha256"]
    assert b"hid a conflict" in call(home, exe, *recover, "--case", "bell")
    further = ["questions", "impact", *recover[2:]]
    previous = ask(home, *further)
    assert previous["summary"] == dict(records=1, with_loss=1, with_gain=0, memberships=1, transitions={"lost": 1})
    assert previous["impact_sha256"] == ask(repo, "questions", "impact", "prior")["impact_sha256"]
    assert set(previous["citations"]) == {"b1"}
    assert ask(home, *further, "--id", "b2")["matches"][0]["gap"] == "withheld"
    assert b"lost" in call(home, exe, *further, "--id", "b1")
    assert ask(repo, "questions", "impact", "later")["summary"]["with_loss"] == 2
    assert "unavailable" in ask(repo, "questions", "compare", "prior", "later",
                                "--withdraw-each")["comparison"]["impact"]
    # A recipient can compare, without importing either a private answer or a local binding.
    left = ["--left-file", packet, "--left-pin", original["saved"]["sha256"], "--left-inventory", fixture]
    received = ask(fork, "ask", "museum/print", "--save", "current")
    # Opt into one earlier two-source rule after the fork adopted the three-source rule.
    resume = ask(fork, "questions", "resume", "--file", packet, "--pin", original["saved"]["sha256"],
                 "--inventory", fixture, "--as", "museum/print", "--draft", "earlier")
    assert resume["resumed"]["pinned"] and Path(resume["created"]).read_bytes() != draft.read_bytes()
    earlier = ask(fork, "questions", "check", "museum/print", "--draft", "earlier", ok=False)
    assert [r["status"] for r in earlier["results"]] == ["mismatch", "mismatch"]
    assert [r["actual"]["value"] for r in earlier["results"]] == ["1912", "1905"]
    assert ask(fork, "ask", "museum/print", "--draft", "earlier")["results"][0]["cases"]["bell"]["value"] == "1905"
    assert ask(fork, "ask", "museum/print") == {k: v for k, v in received.items() if k != "saved"}
    assert not ask(second, "questions", "private")["drafts"]
    mixed = ask(fork, "questions", "compare", *left, "current", "--case", "bell")
    assert mixed["case"]["before"]["reason"] == "conflicting observations"
    assert mixed["case"]["after"]["reason"] == "2 independent sources, need 3"
    answer = Path(ask(fork, "questions", "inspect")["paths"]["answers"]) / "current.json"
    right = [f"--right-file={answer}", "--right-pin", received["saved"]["sha256"],
             "--right-inventory", fork / ".itl/projects/museum/fixtures/event-7.jsonl"]
    independent = ask(home, "questions", "compare", *left, *right)
    assert independent["comparison"] == mixed["comparison"]
    assert all(a["received"] and a["verified"]["pinned"] for a in independent["answers"])
    # Both saved print readings abstain on Bell, for different reasons.
    # Holding the two-source rule fixed exposes the intervening correction.
    grid = ask(home, "questions", "compare", *left, *right, "--cross", "--case", "bell")["crossed"]
    assert grid == ask(fork, "questions", "compare", *left, "current", "--cross", "--case", "bell")["crossed"]
    table, = grid["tables"]
    assert table["masked"] == ["atlas", "bell"] and table["by_evidence"] == [["atlas", "bell"], []]
    a, b, c, d = grid["cells"]
    assert a["case"]["reason"] == b["case"]["reason"] == "conflicting observations"
    assert c["case"]["value"] == "1905" and c["case"]["visible"] == ["b1", "b3"]
    assert d["case"]["reason"] == "2 independent sources, need 3"
    assert c["result_sha256"] == ask(repo, "questions", "verify", "default")["result_sha256"]
    assert ask(home, "questions", "compare", *left, *right, "--cross", "--case", "coda")["crossed"][
        "cells"][1]["gap_sources"]["c1"].startswith("labels.json#")
    ask(home, "questions", "compare", *left, *right[:1], *right[3:], ok=False)
    fixture.write_bytes(b"corrupt")
    ask(home, *further, ok=False)
    ask(home, *recover, ok=False)
    ask(home, "questions", "compare", *left, *right, "--cross", ok=False)
    ask(home, *replay, ok=False)
    ask(home, "questions", "compare", *left, *right, ok=False)
    assert ask(repo, "ask", "museum/print", "--input", "five", ok=False)["results"][0]["status"] == "error"
    assert ask(repo, "ask", "museum/print")["results"][0]["result_sha256"] == changed["results"][0]["result_sha256"]
    print("Exhibition · cutoffs, withdrawal, restoration, private patch, fork, linked worktree, portable replay")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    with TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).resolve(), Path(tmp))
