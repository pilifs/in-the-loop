"""Challenge a pinned answer outside Git, then adopt its question in a new project."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ITL = Path(__file__).resolve().parents[1]


def check(binary, base):
    exe = shutil.copyfile(binary, base / "itl")
    exe.chmod(0o700)
    home = base / "home"
    home.mkdir()
    env = dict(PATH="/usr/bin:/bin", HOME=str(home), XDG_DATA_HOME=str(home / "data"),
               XDG_STATE_HOME=str(home / "state"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")

    def run(cwd, *args, ok=True):
        p = subprocess.run(args, cwd=cwd, env=env, capture_output=True)
        if (p.returncode == 0) != ok:
            raise ValueError(f'{args}: exit {p.returncode}: {p.stderr.decode()}')
        return p.stdout

    def ask(cwd, *args):
        return json.loads(run(cwd, exe, *args, "--json"))

    repo = base / "original"
    run(base, "git", "init", "-q", repo)
    shutil.copytree(ITL / "examples/batches", repo / ".itl")
    draft = Path(run(repo, exe, "questions", "copy", "setup/outcomes", "exits").decode().strip())
    spec = json.loads(draft.read_bytes())
    spec.update(title="Did the setup step exit successfully?", assumptions="Count one step exit per selected job.")
    spec["question"]["measure"] = "exit"
    spec["expected"] = [0]
    spec["context"] = ["status", "credited", "minimum", "evidence"]
    draft.write_text(json.dumps(spec, indent=2) + "\n")
    saved = ask(repo, "ask", "setup/outcomes", "--input", "first", "--draft", "exits", "--save", "first")
    row = saved["results"][0]
    paths = ask(repo, "questions", "inspect")["paths"]
    packet = base / "answer.json"
    inventory = base / "inventory.jsonl"
    shutil.copyfile(Path(paths["answers"]) / "first.json", packet)
    shutil.copyfile(repo / row["file"], inventory)
    pin = saved["saved"]["sha256"]
    shutil.rmtree(repo)
    shutil.rmtree(home)
    home.mkdir()
    before = {p.name: p.read_bytes() for p in (packet, inventory)}
    flags = ["questions", "challenge", "--file", packet, "--pin", pin, "--inventory", inventory]
    template = json.loads(run(base, exe, *flags, "--template"))
    template.update(title="Did the setup job meet its promise?", assumptions="Count one recorded job status per selected row.")
    template["question"]["measure"] = "status"
    template["expected"] = ["passed"]
    template["context"] = ["exit", "credited", "minimum", "evidence"]
    question = base / "question.json"
    question.write_text(json.dumps(template, indent=2) + "\n")
    result = ask(base, *flags, "--with", question)
    assert result["comparison"]["flagged"] == ["codec-xxh32-codec-xxh32"]
    focus = ask(base, *flags, "--with", question, "--case", "codec-xxh32-codec-xxh32")
    assert focus["case"]["before"]["value"] == 0 and focus["case"]["after"]["value"] == "failed"
    proposal = result["proposal"]
    assert focus["proposal"]["result_sha256"] == proposal["result_sha256"] and "cases" not in focus["proposal"]
    assert set(proposal["roster"]) == set(row["roster"])
    assert proposal["unresolved_ids"] == row["unresolved_ids"] == ["lz4-pr181-lz4-pr181"]
    assert set(proposal["unexpected_ids"]) == {"codec-xxh32-codec-xxh32", "jackson-2x-jackson-releases"}
    codec = proposal["cases"]["codec-xxh32-codec-xxh32"]
    assert codec["value"] == "failed"
    context = codec["records"][0]["context"]
    assert context["exit"] == 0 and context["credited"] == 8 and context["minimum"] == 40
    run(base, exe, "questions", "challenge", "--file", packet, "--pin", "0" * 64,
        "--inventory", inventory, "--template", ok=False)
    assert before == {p.name: p.read_bytes() for p in (packet, inventory)}
    assert {p.name for p in base.iterdir()} == {"itl", "home", "answer.json", "inventory.jsonl", "question.json"}

    new = base / "new"
    run(base, "git", "init", "-q", new)
    root = shutil.copytree(ITL / "examples/batches", new / ".itl")
    shutil.copyfile(question, root / "projects/setup/questions/challenged.json")
    first = ask(new, "ask", "setup/challenged", "--input", "first", "--save", "first")
    assert first["results"][0]["result_sha256"] == proposal["result_sha256"]
    assert first["results"][0]["question_sha256"] == proposal["question_sha256"]
    current = ask(new, "ask", "setup/challenged", "--save", "current")
    assert not current["results"][0]["unexpected_ids"]
    later = ask(new, "questions", "compare", "first", "current")["comparison"]
    assert later["cleared"] == proposal["unexpected_ids"] and later["gained"] == proposal["unresolved_ids"]
    replay = ask(base, "questions", "verify", "--file", packet, "--pin", pin, "--inventory", inventory)
    assert replay["result_sha256"] == row["result_sha256"]
    print("Detached challenge · pinned first evidence · adopted question · current evidence")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    with TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).resolve(), Path(tmp))
