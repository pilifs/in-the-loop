"""Compare search with independent, disposable reference renders and ITL histories."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_catalog import ROOT, REPOSITORY, Trial, changed, isolated, load
import build
import catalog
import catalog_search
import find


def reference(t, name):
    root = t.tmp / name
    examples = root / "examples"
    shutil.copytree(t.examples, examples)
    with patch.multiple(build, REPO=root, EXAMPLES=examples, SOURCES={}, _TAGS={}):
        assert build.main(["--index-only"]) == 0
    reader = examples / "tools/find.py"
    shutil.copyfile(ROOT / "examples/tools/find.py", reader)
    return reader


def recover(t, name):
    record = t.pin()
    folder = t.tmp / name
    summary = subprocess.check_output([sys.executable, "-IB", ROOT / "examples/tools/catalog.py",
                                       "--repo", t.repo, "--repository", REPOSITORY, "--record", record,
                                       "--out", folder])
    assert json.loads(summary)["selection"]["revision"] == t.line
    return ["--repo", str(t.repo), "--catalog", str(folder), "--pin", catalog.sha(summary), "--"]


def invoke(options, query, cold=None):
    if cold:
        child = subprocess.run([sys.executable, "-IB", cold, *options, *query], capture_output=True, text=True)
        return child.returncode, child.stdout, child.stderr
    out, err = io.StringIO(), io.StringIO()
    with patch.dict(os.environ), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = catalog_search.main(options + query)
        except SystemExit as exc:
            code = exc.code
            if isinstance(code, str):
                print(code, file=sys.stderr)
                code = 1
    return code, out.getvalue(), err.getvalue()


def compare(ref, revision, options, query, cold=None):
    expected = invoke([], query, ref)
    status, out, err = invoke(options, query, cold)
    prefix = f"Catalog revision {revision}\n"
    assert err.startswith(prefix), (query, err)
    assert (status, out, err[len(prefix):]) == expected, (query, status, err, expected[0], expected[2])
    return out


def parity(t):
    ref = reference(t, "reference")
    options = recover(t, "catalog")
    queries = [
        ["clock", "monotonic"], ["--json", "clock"], ["--tag", "replicated-data", "--approach", "B9"],
        ["--id", "017", "--verdict", "verified"], ["--id", "338", "--claim-status", "refuted", "--json"],
        ["--id", "586"], ["junit-team/junit-framework#5839"], ["--list-tags"], ["--limit", "1"],
        ["--family", "spring-data-binding", "--role", "positive"], ["--gap", "verifier-interface"],
        ["--id", "338", "--verdict", "verified"], ["--id", "586", "--verdict", "verified", "--json"],
        ["--tag", "unknown-tag"], ["--id", "8"], ["a/b#1", "x/y#1"], ["--unknown"],
    ]
    private, sources = [], []
    read, bodies = catalog_search.read, catalog.verified_blobs

    def opened(*args):
        data = read(*args)
        private.append(len(data))
        return data

    def copied(*args):
        for path, body in bodies(*args):
            sources.append(len(body))
            yield path, body

    before = {f: f.stat().st_mtime_ns for f in (t.tmp / "catalog").iterdir()}
    with patch.object(catalog_search, "read", opened), patch.object(catalog, "verified_blobs", copied), \
            patch.object(catalog, "render", side_effect=AssertionError("rendered during search")), \
            patch.object(find, "checkout", side_effect=AssertionError("used ambient files")):
        for query in queries:
            compare(ref, t.line, options, query)
        start = time.monotonic()
        for _ in range(3):
            result = invoke(options, ["--json", "--id", "017"])
            assert result[0] == 0 and json.loads(result[1])[0]["id"] == "017"
        elapsed = (time.monotonic() - start) / 3
    n = len(queries) + 3
    assert len(private) == n * 4 and len(sources) == n * 5
    assert before == {f: f.stat().st_mtime_ns for f in (t.tmp / "catalog").iterdir()}
    print(f"{len(queries)} exact CLI comparisons, {n} queries, 0 new renders. Mean repeat {elapsed:.3f}s. "
          f"Per query {sum(private)//n} bundle bytes and {sum(sources)//n} Git blob bytes plus metadata and edition.")


def reader_copy(t):
    # A second trusted code location whose local examples disagree with the selected catalog.
    reader = t.tmp / "reader"
    for folder in ("examples/tools", "lib/python", "engine/python", "factory", "llm-dlc/tools"):
        for src in (ROOT / folder).rglob("*.py"):
            if not src.name.startswith("test_"):
                dest = reader / src.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
    ambient = reader / "examples"
    shutil.copytree(ROOT / "examples/schema", ambient / "schema")
    shutil.copyfile(t.examples / "tags.json", ambient / "tags.json")
    alternate = load(t.tmp / "first/index.json")
    alternate["examples"][0]["title"] = "Ambient title"
    (ambient / "index.json").write_text(json.dumps(alternate))
    return ambient


def switching(t):
    ref = reference(t, "reference1")
    first = recover(t, "first")
    old = (ref, t.line, first)
    tags = t.examples / "tags.json"
    changed(tags, lambda doc: doc["domain"].update({"replicated-data": "Updated wording"}))
    page = next(t.examples.glob("017-*/README.md"))
    page.rename(t.tmp / "absent")
    ref = reference(t, "reference2")
    second = recover(t, "second")
    new = (ref, t.line, second)
    assert t.git("diff", "--name-only", old[1], new[1]).splitlines() == [str(page.relative_to(t.repo)), "examples/tags.json"]
    assert (t.tmp / "first/index.json").read_bytes() == (t.tmp / "second/index.json").read_bytes()
    assert f"]({page.parent.name}/README.md)" in (t.tmp / "second/README.md").read_text()
    ambient = reader_copy(t)
    cli = ambient / "tools/catalog_search.py"
    for selection in (old, new, old):
        display = compare(*selection, ["--id", "017"], cold=cli)
        assert ("example.json" in display) == (selection == new)
        tags = compare(*selection, ["--list-tags"], cold=cli)
        assert ("Updated wording" in tags) == (selection == new)
        if (ambient / "index.json").exists():
            (ambient / "index.json").unlink()
            (ambient / "tags.json").unlink()
    print("Cold old/new/old matched. Only vocabulary and page presence changed. Wrong and absent local files ignored.")


def refusals(t):
    options = recover(t, "valid")
    folder = t.tmp / "valid"
    selected = folder / "manifest.json"
    index = folder / "index.json"
    originals = {path: path.read_bytes() for path in folder.iterdir()}
    refused = []

    def refuse(reason, args=options):
        with patch.object(find, "main", side_effect=AssertionError("searched unverified input")):
            status, text, error = invoke(args, ["--json", "--id", "338"])
        assert status == 3 and not text and "Private catalog unavailable" in error, (reason, status, text, error)
        refused.append(reason)

    for title, update in (("short index", lambda rows: rows.pop()),
                          ("substitution", lambda rows: rows[0].update(title="Different"))):
        changed(index, lambda doc: update(doc["examples"]))
        refuse(title)
        changed(selected, lambda doc: doc["outputs"].update({"index.json": catalog.sha(index.read_bytes())}))
        refuse(title + " with matching manifest")
        for path in (index, selected):
            path.write_bytes(originals[path])
    changed(selected, lambda doc: doc["selection"].update(revision="a"*40))
    refuse("different revision")
    selected.write_bytes(originals[selected])
    with patch.object(catalog, "edition", return_value="b"*64):
        refuse("different renderer")
    broken = folder / "gap-inventory.md"
    broken.rename(t.tmp / "held")
    refuse("incomplete set")
    (t.tmp / "held").rename(broken)
    (folder / "README.md").write_bytes(b"mixed")
    refuse("mixed set")
    (folder / "README.md").write_bytes(originals[folder / "README.md"])
    wrong = t.tmp / "wrong"
    wrong.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=wrong, check=True)
    refuse("wrong repository", [options[0], str(wrong), *options[2:]])
    for path in ("examples/tags.json", next(t.examples.glob("017-*/README.md")).relative_to(t.repo)):
        oid = t.git("rev-parse", f"{t.line}:{path}")
        blob = t.repo / ".git/objects" / oid[:2] / oid[2:]
        blob.rename(t.tmp / "unreadable")
        refuse(str(path))
        (t.tmp / "unreadable").rename(blob)
    assert invoke(options, ["--id", "999", "--json"])[:2] == (0, "[]\n")
    t.pin(deliver=False)
    refuse("incomplete relay")
    print(f"{len(refused)} refusals before search. Verified empty JSON query returned an empty array.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    scenarios = dict(parity=parity, switching=switching, refusals=refusals)
    parser.add_argument("scenario", choices=scenarios)
    if not __debug__:
        parser.error("run with assertions enabled")
    with isolated() as tmp:
        scenarios[parser.parse_args().scenario](Trial(tmp))
