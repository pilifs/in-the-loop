"""Check both inventories against the registries. Run with Python -I -S -B."""
from collections import defaultdict
import json
import mimetypes
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def check_cases(answer, lines, extended, trial):
    # Look up each suffix independently, including suffixes with no entries.
    roster = sorted(mimetypes.types_map.keys() | mimetypes.common_types.keys())
    assert answer["roster"] == trial["roster"] == roster
    citations = {}
    for key in roster:
        references = {}
        offered = defaultdict(set)
        for number, fields in lines:
            if key[1:] in fields[1:]:
                references[f"media/{number}/{key}"] = dict(
                    value=fields[0], source=f"mime.types#L{number}", origin="media-types")
                offered[fields[0]].add("registry")
        for table in ["types_map", "common_types"] if extended else ["types_map"]:
            if key in getattr(mimetypes, table):
                value = getattr(mimetypes, table)[key]
                references[table + "/" + key] = dict(value=value, source=f"mimetypes.{table}#{key}", origin="Python")
                offered[value].add("python")
        citations.update(references)
        row = answer["cases"][key]
        assert row["visible"] == row["inputs"] == list(references) and not row["gaps"]
        shared = [value for value, sources in offered.items() if len(sources) == 2]
        if not offered:
            assert row["state"] == "incomplete" and row["reason"] == "no observations"
        elif len(offered) > 1:
            assert row["state"] == "unresolved" and row["reason"] == "conflicting observations"
        elif shared:
            assert row["state"] == "determined" and row["value"] == shared[0]
        else:
            assert row["state"] == "unresolved" and row["reason"] == "1 independent source, need 2"
        other = trial["cases"][key]
        assert (other["state"] == "determined") == (len(shared) == 1)
        if len(shared) == 1:
            assert other["value"] == shared[0]
    assert answer["citations"] == citations


def check(binary, source, work):
    env = dict(HOME=str(work), TMPDIR=str(work), PATH="/usr/bin:/bin",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    repo, modules = work / "project", work / "modules"
    modules.mkdir()

    def call(*args):
        return subprocess.check_output(args, cwd=work, env=env)

    def ask(*args):
        return json.loads(subprocess.check_output([binary, *args, "--json"], cwd=repo, env=env))

    call("git", "init", "-q", repo)
    root = repo / ".itl"
    fixtures = Path("projects/labels/fixtures")
    shutil.copytree(HERE / fixtures, root / fixtures)
    shutil.copyfile(HERE / "project.toml", root / "project.toml")
    call("git", "-C", repo, "apply", HERE / "consensus.patch")
    call(binary, "python", "--inference", modules)
    call(binary, "python", "--support", modules)
    call(sys.executable, "-I", "-S", "-B", HERE / "project.py", modules, source, work)
    ask("questions", "check", "labels/consensus")
    sys.path.insert(0, str(HERE))
    from shared import compare_labels
    assert not mimetypes.inited
    lines = [(i, line.split("#")[0].split()) for i, line in enumerate(source.read_text().splitlines(), 1)]
    for name, slot in (("standard", "full-standard"), ("extended", "full")):
        fixture = "sample-" + name + ".jsonl"
        assert (work / fixture).read_bytes() == (root / "projects/labels/fixtures" / fixture).read_bytes()
        inventory = work / (name + ".jsonl")
        subprocess.check_call([binary, "questions", "bind", "labels", inventory, "--input", slot], cwd=repo, env=env)
        answer, = ask("ask", "labels/consensus", "--input", slot, "--save", name)["results"]
        trial = compare_labels(root, modules, slot, inventory)
        check_cases(answer, lines, name == "extended", trial)
        assert answer["counts"]["determined"] == 135
    result = ask("questions", "compare", "standard", "extended", "--upstream")
    scan = result["upstream"]
    assert set(scan["different_targets"]) == set(mimetypes.common_types) and len(scan["unchanged"]) == 196
    assert all(row["added"] == 1 and not row["removed"] and not row["reordered"]
               and not row.get("changed") for row in scan["target_changes"].values())
    delta = result["comparison"]
    assert delta["gained"] == [".apk"] and delta["lost"] == [".jpg"]
    unresolved = delta["uncertainty"]["unresolved"]
    assert unresolved["reason_changed"] == [".mid", ".xul"]
    assert unresolved["conflicts"] == [dict(before=[], after=["between"], ids=[".mid", ".xul"]),
                                       dict(before=["between"], after=["within", "between"], ids=[".rtf"])]
    case = ask("questions", "compare", "standard", "extended", "--case", ".rtf")
    assert case["answers"][1]["agreement"]["within"] == {"Python": ["types_map/.rtf", "common_types/.rtf"]}
    ask("questions", "verify", "standard")
    print("All 205 suffixes, source declarations, sample pins and changed conflicts checked")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(tmp))
