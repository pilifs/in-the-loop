"""Compare the installed catalog investigation with the original Git entries."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from project import PINS, ROOT, project


def original(commit, h):
    def read(path):
        return json.loads(subprocess.check_output(["git", "show", commit + ":" + path], cwd=ROOT))

    terms = read("examples/tags.json")["technique"]
    for key, text in terms.items():
        row = h["technique/" + key]
        assert row["facts"] == dict(description=text)
        assert row["source"] == commit + ":examples/tags.json#/technique/" + key
    folders = subprocess.check_output(["git", "ls-tree", "--name-only", commit + ":examples"], cwd=ROOT)
    listings = {}
    for folder in folders.decode().splitlines():
        number = folder.split("-")[0]
        if not number.isdigit():
            continue
        path = "examples/" + folder + "/example.json"
        metadata = read(path)
        assert metadata["id"] == number and number not in listings
        tags = [key for key in metadata["tags"] if key in terms]
        listings[number] = {key: terms[key] for key in tags}
        entry = h[number]
        assert entry["source"] == commit + ":" + path + "#/tags"
        assert entry["facts"] == dict(techniques=tags, tagged=bool(tags))
        assert entry["links"] == [["uses", "technique/" + key, "catalog definition"] for key in tags]
    assert len(h) == len(listings) + len(terms)
    return listings


def check(binary, home):
    env = dict(HOME=str(home), TMPDIR=str(home), PATH="/usr/bin:/bin",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    repo = home / "repo"
    subprocess.run(["git", "init", "-q", repo], cwd=home, env=env, check=True)
    service = repo / "service"
    service.mkdir()
    (repo / ".itl").mkdir()
    (repo / ".itl/project.toml").write_bytes((HERE / "project.toml").read_bytes())

    def run(*args, data=True):
        raw = subprocess.check_output([binary, *args, *(["--json"] if data else [])], cwd=service, env=env)
        return json.loads(raw) if data else raw

    modules = home / "modules"
    modules.mkdir()
    for kind in ("--inference", "--questions"):
        run("python", kind, modules, data=False)
    sys.path.insert(0, str(modules))
    from itl_inference import Ledger
    from itl_questions import compare_inputs, evaluate

    ledgers, listings = [], []
    for slot, (commit, pin) in PINS.items():
        h = project(Ledger, commit, pin)
        ledgers.append(h)
        listings.append(original(commit, h))
        source = home / (slot + ".jsonl")
        source.write_bytes(h.export())
        run("questions", "bind", "index", source, "--input", "default" if slot == "later" else slot, data=False)

    label = "index/findable"
    run("questions", "fields", "--project", "index", "--template", "listing", "tagged",
        "--expect", "true", "--draft", "findable", "trial")
    trial = run("ask", label, "--draft", "trial", "--save", "private")
    subprocess.run(["git", "apply", "-"], input=(HERE / "findable.patch").read_bytes(), cwd=repo, env=env, check=True)
    spec = json.loads((repo / ".itl/projects/index/questions/findable.json").read_bytes())
    answers, saved = [], {}
    for h, original_rows, name, slot in zip(ledgers, listings, ("old", "new"), ("earlier", "default"), strict=True):
        saved[name] = run("ask", label, "--input", slot, "--save", name)
        answer = saved[name]["results"][0]
        assert answer["roster"] == sorted(original_rows)
        absent = sorted(k for k, terms in original_rows.items() if not terms)
        assert len(absent) == 36 and answer["unexpected_ids"] == absent and not answer["unresolved_ids"]
        answers.append(evaluate(h, spec, {}))
        assert answers[-1]["cases"] == answer["cases"]
    assert trial["results"][0]["cases"] == answers[-1]["cases"]
    assert run("questions", "verify", "private", "--pin", trial["saved"]["sha256"])["pinned"]

    a, b = listings
    changed = {k: [t for t in a[k] if a[k][t] != b[k][t]] for k in a if a[k] != b[k]}
    assert sorted(changed) == ["124", "125", "132", "133", "135", "136", "137", "138", "139", "140", "141"]
    assert all(v == ["own-checker"] for v in changed.values())
    cmd = ("questions", "compare", "old", "new", "--upstream")
    report = run(*cmd)
    scan = report["upstream"]
    assert not report["comparison"]["changed"] and "details" not in report["comparison"]
    assert scan == compare_inputs(ledgers[0], answers[0], ledgers[1], answers[1])
    assert scan["added"] == ["142", "143"] and not scan["removed"]
    assert scan["citation_only"] == sorted(a.keys() - changed.keys())
    term = "technique/own-checker"
    assert scan["changed"] == {k: dict(record=term, distance=1) for k in changed}
    reverse = run("questions", "compare", "new", "old", "--upstream")["upstream"]
    assert reverse == dict(scan, added=[], removed=scan["added"])
    case = run(*cmd, "--case", "124", "--values-for", term)["case"]
    assert case["before"]["value"] is case["after"]["value"] is True
    for side, table in zip(("before", "after"), listings):
        fields = case["upstream"]["values"][side]
        assert fields == dict(facts=dict(description=table["124"]["own-checker"]), gaps={})
    # A catalog can accept both states even if the editor wants every listing tagged.
    proposal = json.loads(run("questions", "challenge", "old", "--template", data=False))
    proposal.update(expected=[True, False],
                    assumptions="Technique tags are optional. A missing measurement stays unresolved.")
    path = home / "optional.json"
    path.write_text(json.dumps(proposal))
    challenge = run("questions", "challenge", "old", "--with", path)
    delta = challenge["comparison"]
    assert delta["same"]["inventory"] and delta["same"]["population"] and not delta["changed"]
    assert delta["cleared"] == sorted(k for k, tags in a.items() if not tags)
    assert challenge["proposal"]["counts"] == dict(expected=141, unexpected=0, unresolved=0)
    assert challenge["proposal"]["cases"]["001"]["value"] is False
    replay = run("questions", "verify", "old", "--pin", saved["old"]["saved"]["sha256"])
    assert replay["pinned"] and replay["result_sha256"] == saved["old"]["results"][0]["result_sha256"]
    print("Accepting optional tags cleared exactly 36 flags on the original inventory")
    print("36 untagged in both · 11 affected by one edited definition · 2 additions · private answer replayed")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    with TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(), Path(folder))
