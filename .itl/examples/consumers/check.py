"""Check both snapshots at source, then exercise the installed binary in two clean Git projects."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib

HERE = Path(__file__).resolve().parent
REVISIONS = {"early": "588bc28914149e97cb13e89d46bba83a05becac1", "late": "9f3dff734819ec18d111acd393f806d32ff30f70"}
KEYS = ["itl-engine", "serde", "serde_json"]


def check_sources():
    pins = json.loads((HERE / "source-pins.json").read_bytes())
    config = tomllib.loads((HERE / "project.toml").read_text())["projects"]["clients"]
    for cutoff, rev in REVISIONS.items():
        slot = config["inputs"]["early"] if cutoff == "early" else config
        raw = (HERE / "projects/clients/fixtures" / slot["fixture"]).read_bytes()
        assert sha256(raw).hexdigest() == slot["sha256"]
        header, *rows = map(json.loads, raw.splitlines())
        assert header == {"schema": "itl-inference/v1"}
        records = {row["id"]: row for row in rows}
        assert len(records) == len(rows) == 6
        for arm in ("local", "cli"):
            source = f"{rev}:engine/{arm}/Cargo.toml"
            blob = subprocess.check_output(["git", "cat-file", "blob", source], cwd=HERE)
            assert sha256(blob).hexdigest() == pins[source]
            manifest = tomllib.loads(blob.decode())
            table = manifest["dependencies"]
            if arm == "cli" and cutoff == "early":
                assert manifest["dev-dependencies"]["serde_json"] == "1" and "serde_json" not in table
            for key in KEYS:
                row = records[f"{arm}/{key}"]
                assert row["source"] == source and row["kind"] == "cargo-declaration"
                assert not row["gaps"] and not row["links"] and row["mode"] == "external"
                facts = row["facts"]
                assert (facts["dependency"], facts["manifest"]) == (key, arm)
                if key not in table:
                    assert facts["features"] == facts["requirement"] == "not-declared"
                    continue
                dep = table[key]
                opts = dep if isinstance(dep, dict) else {}
                assert not opts.get("optional") and facts["requirement"] == "required"
                assert facts["features"] == {"default-features": opts.get("default-features", True),
                                              "features": sorted(opts.get("features", []))}
        print(cutoff, rev, slot["sha256"])


def transfer(binary, home):
    env = dict(PATH="/usr/bin:/bin", HOME=str(home), TMPDIR=str(home),
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    def call(cwd, *args, data=None):
        return subprocess.check_output(args, input=data, env=env, cwd=cwd)

    def run(cwd, *args):
        return json.loads(call(cwd, binary, *args, "--json"))

    def project(name, source):
        repo = home / name
        call(home, "git", "init", "-q", repo)
        shutil.copytree(source, repo / ".itl")
        (repo / "service").mkdir()
        return repo

    sender = project("sender", HERE.parent / "manifests")
    prior = run(sender, "ask", "crates/dependencies", "--measure", "features", "--input", "early", "--save", "launch")
    packet = Path(run(sender, "questions", "inspect")["paths"]["answers"]) / "launch.json"
    inventory = sender / ".itl/projects/crates/fixtures/early.jsonl"
    receiver = project("receiver", HERE)
    service = receiver / "service"
    target = "clients/dependencies"
    draft = run(service, "questions", "resume", "--file", packet, "--pin", prior["saved"]["sha256"],
                "--inventory", inventory, "--as", target, "--draft", "imported")
    assert draft["resumed"]["pinned"] and draft["previous_input"] == "early" and draft["input"] == "default"
    assert not run(service, "questions", "private")["answers"]
    query = ("ask", target, "--draft", "imported")
    missing = run(service, *query)["results"][0]
    assert missing["pairs"][0]["unresolved_ids"] == KEYS and len(missing["excluded"]) == 6
    file = Path(draft["created"])
    spec = json.loads(file.read_bytes())
    assert spec["question"]["measure"] == "features"
    spec["title"] = "Which direct dependency feature requests differ across clients?"
    spec["question"]["arms"] = ["local", "cli"]
    spec["compare"] = [["local", "cli"]]
    file.write_text(json.dumps(spec, indent=2) + "\n")
    early = run(service, *query, "--input", "early", "--save", "before")
    late = run(service, *query, "--save", "after")
    assert early["results"][0]["pairs"][0]["changed_ids"] == ["serde", "serde_json"]
    assert late["results"][0]["pairs"][0]["changed_ids"] == ["itl-engine"]
    pair, = run(service, "questions", "compare", "before", "after")["comparison"]["pairs"]
    assert pair["became_equal"] == ["serde", "serde_json"] and pair["became_different"] == ["itl-engine"]
    patch = call(service, binary, "questions", "diff", target, "imported")
    assert patch == (HERE / "clients.patch").read_bytes()
    call(receiver, "git", "apply", "-", data=patch)
    file.unlink()
    for slot, saved in (("early", early), ("default", late)):
        assert run(service, "ask", target, "--input", slot)["results"][0]["result_sha256"] == saved["results"][0]["result_sha256"]
    requirement = run(service, "ask", target, "--measure", "requirement")["results"][0]
    assert requirement["pairs"][0]["same_ids"] == KEYS
    assert run(sender, "questions", "verify", "launch", "--pin", prior["saved"]["sha256"])["pinned"]
    print("Three unresolved before adaptation · all three switch agreement · exact private patch and adopted results match")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    check_sources()
    with TemporaryDirectory() as directory:
        transfer(Path(sys.argv[1]).resolve(), Path(directory))
