"""Compare the reader's independent questions with Python's named references."""
from html import unescape
from html.entities import entitydefs, html5
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def expected(measure):
    """Query Python by reference name, independently of the projected fields."""
    names = set(entitydefs) | {k[:-1] for k in html5 if k.endswith(";")}
    cases = {}
    groups = dict(same=[], changed=[], unresolved=[])
    for name in sorted(names):
        old = entitydefs.get(name)
        new = unescape("&" + name + ";") if name + ";" in html5 else None
        if old is None or new is None:
            state = "unresolved"
        else:
            same = old == new if measure == "points" else len(old) == len(new)
            state = "same" if same else "changed"
        groups[state].append(name)
        slots = cases[name] = dict(legacy=[], current=[])
        for side, value in (("legacy", old), ("current", new)):
            if value is not None:
                reading = len(value) if measure == "length" else " ".join("U+%04X" % ord(c) for c in value)
                slots[side].append(dict(id=side + "/" + name, value=reading))
    return cases, groups


def check(binary, root):
    env = dict(HOME=str(root), TMPDIR=str(root), PATH="/usr/bin:/bin",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")

    def call(cwd, *args, data=None):
        return subprocess.check_output(args, cwd=cwd, env=env, input=data)

    def run(cwd, *args):
        return json.loads(call(cwd, binary, *args, "--json"))

    def checkout(name):
        repo = root / name
        call(root, "git", "init", "-q", repo)
        (repo / ".itl").mkdir()
        (repo / ".itl/project.toml").write_bytes((HERE / "project.toml").read_bytes())
        (repo / "service").mkdir()
        return repo

    modules, path = root / "modules", root / "names.jsonl"
    modules.mkdir()
    call(root, binary, "python", "--inference", modules)
    call(root, sys.executable, "-I", "-S", "-B", HERE / "project.py", modules, path)
    publisher = checkout("publisher")
    questions = publisher / ".itl/questions"
    questions.mkdir()
    (questions / "overview.json").write_bytes((HERE.parents[1] / "questions/overview.json").read_bytes())
    call(publisher, binary, "questions", "bind", "entities", path)
    first = run(publisher, "ask", "global/overview", "--project", "entities", "--save", "counts")
    assert first["results"][0]["records"] == 2377
    packet = root / "prior.json"
    verified = run(publisher, "questions", "verify", "counts", "--pin", first["saved"]["sha256"], "--export", packet)
    assert verified["exported"]["bytes"] == packet.stat().st_size
    handoff = ["--file", packet, "--pin", first["saved"]["sha256"], "--inventory", path]
    repo = checkout("reader")
    service = repo / "service"
    name = "entities/printing"
    draft = run(service, "questions", "fields", *handoff, "--template", "entity", "points",
                "--by", "name", "--pair", "table", "legacy", "current", "--also", "length",
                "--draft", name, "trial")
    assert not draft["scope"]["answer"]["comparable"]
    assert not run(service, "questions", "list")["catalog"]
    for measure in ("points", "length"):
        flags = handoff if measure == "points" else ["--answer", "points", "--inventory", path, "--measure", measure]
        answer = run(service, "ask", name, "--draft", "trial", *flags, "--case", "lang", "--save", measure)
        row, = answer["results"]
        cases, groups = expected(measure)
        assert row["cases"] == cases and row["roster"] == list(cases)
        pair, = row["pairs"]
        for state, members in groups.items():
            assert pair[state + "_ids"] == members and pair[state] == len(members)
        assert groups["changed"] == (["lang", "rang"] if measure == "points" else [])
        assert "AMP" in groups["unresolved"] and len(groups["unresolved"]) == 1873
        assert answer["citation"]["sources"] == {
            "legacy/lang": "python:html.entities.name2codepoint#lang",
            "current/lang": "python:html.entities.html5#lang;"}
        if measure == "points":
            assert cases["acE"]["current"][0]["value"] == "U+223E U+0333"
            trial = row
        else:
            lengths, length_pin = row, answer["saved"]["sha256"]
        print(measure, len(cases), "names checked, changes", groups["changed"])
    delta = run(service, "questions", "compare", "points", "length", "--left-inventory", path,
                "--right-inventory", path)
    assert delta["comparison"]["pairs"][0]["became_equal"] == ["lang", "rang"]
    export = root / "length.json"
    run(service, "questions", "verify", "length", "--inventory", path, "--export", export)
    for key in ("lang", "rang", "AMP"):
        focus = run(root, "questions", "verify", "--file", export, "--inventory", path,
                    "--pin", length_pin, "--case", key)
        reading = focus["readings"][key]
        assert reading["case"] == lengths["cases"][key] and reading["default"]["case"] == trial["cases"][key]
        assert reading["pairs"][0]["state"] == ("unresolved" if key == "AMP" else "same")
        assert reading["default"]["pairs"][0]["state"] == ("unresolved" if key == "AMP" else "changed")
    call(repo, "git", "apply", "-", data=(HERE / "printing.patch").read_bytes())
    adopted = run(service, "ask", name, *handoff)["results"][0]
    for key in ("cases", "roster", "pairs", "selection"):
        assert adopted[key] == trial[key]
    packet.unlink()
    replay = run(service, "questions", "verify", "points", "--inventory", path, "--show")
    assert replay["verification"]["inventory_answer_sha256"] == first["saved"]["sha256"]
    assert replay["report"]["results"] == [trial]
    call(repo, binary, "questions", "bind", "entities", path)
    direct = run(service, "ask", name)["results"][0]
    assert direct["result_sha256"] == adopted["result_sha256"]
    print("Private and adopted readings agree. Replayed after removing the original overview.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    with TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(), Path(folder))
