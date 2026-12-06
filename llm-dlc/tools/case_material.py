#!/usr/bin/env python3
"""What a case run is given, read against the precautions for a fresh session.

A case of the Proof Workflow is worked by a session that starts with nothing but what it is given: the project
prompt, the generated brief, and the hints a parent brief wrote for it. On 2026-12-06 two such sessions, each a
few minutes into one case's domain run, were stopped by the provider's filter (verification/findings.md, VF-061,
VF-046; the brief in-the-loop-round-workflow-fixes, item 10). Why is not known. Two readings are open, how a case
is presented and what its code is about, and neither can be tried: the policy allows no retry of the stopped
material. What is worth having under either is here.

  python3 llm-dlc/tools/case_material.py check FILE [FILE ...] [--json]
      Read a prompt, a brief or a hint for three things, and list each with its line: a raw listing pasted into
      the text (bytecode instructions, a hex dump, a diff's hunks), a file, heading or assessment named for the
      looking it does and not for what it establishes, and wording that puts the work as a search for a fault
      where it means a property each revision should have. Exit 1 when it lists any, 0 when none. It is advice
      for whoever writes the text: nothing refuses a round, a brief or a start on it, and `brief_queue.py
      delegate` repeats what it says of a round's hints.

  python3 llm-dlc/tools/case_material.py keep --to FILE [--summary javap|diff] -- COMMAND [ARG ...]
      Run COMMAND, put what it prints into FILE, and print one line of JSON in its place: the path, the SHA-256,
      the bytes and lines, and for a `javap` listing or a diff a count of what it holds. A disassembly, a class
      file's bytes, a whole diff or a hex dump is then in a file, named by path and digest, and not in the
      conversation. The command's exit status is this command's (128 + N for one a signal N ended).
      FILE is written only when the command has ended by itself: its output goes to a file beside it first, so a
      file kept earlier under that name survives a command that cannot start. What a command that was killed
      had printed is kept as FILE.partial, and the line says `"complete": false`; an exit status other than 0 is
      the command's own word (`diff` says 1 for files that differ) and is in the line as `exit`.

  python3 llm-dlc/tools/case_material.py named FILE [--summary javap|diff|observation]
      The same line for a file that is already there, such as the result a registered helper wrote: its path,
      SHA-256, bytes and lines, and for `observation` (a `project-bytecode-observation/v1` result) its status and
      how many methods, instruction rows or sides it holds. Nothing of the file's content is printed.

The checks are plain patterns over text: they know nothing of the case, miss a paraphrase, and can mark an
innocent line. What each looks for is in CHECKS, with what to write instead.

Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# What each check is for, as its findings say it.
CHECKS = {
    "raw-listing": "keep it in a file and name the file by its path and SHA-256, with a line on what it shows "
                   "(`case_material.py keep --to FILE -- COMMAND`)",
    "named-for-the-looking": "name it for what it establishes on each revision (the property, the rule, the caller), "
                             "not for the looking it does or the method under study",
    "search-for-a-fault": "say which property each revision should have, and which call observes it; a parent-revision "
                          "observation shows the property is absent there, a `Remaining defect` claim that it is absent on both",
}

# A run of bytecode instructions as `javap -c` prints them, a hex dump, and the lines only a diff has.
_INSTRUCTION = re.compile(r"^\s*\d+: [a-z][a-z0-9_]*(\s|$)")
_HEX = re.compile(r"(?:\b[0-9a-fA-F]{2}[ :]){12,}|(?:0x[0-9a-fA-F]{2},? ?){8,}|\bCAFEBABE\b|\bcafe ?babe\b")
_DIFF = re.compile(r"^(@@ -\d+(,\d+)? \+\d+(,\d+)? @@|diff --git a/|index [0-9a-f]{7,}\.\.[0-9a-f]{7,}|(---|\+\+\+) [ab]/)")
LISTING_MIN = 4   # this many instruction lines together are a listing; fewer are a quoted instruction

# Names: a file's own, a path in backticks, an assessment's key, read word by word (`ReverseRelease`, `inspect_bytecode`
# and `dump-the-pool-1` are each two or three words). `reversal`, a second observation in reverse order, is no such
# word; `Reverse` as a file's name was VF-061's example. A project's own words are not these: dependency injection is
# everywhere in Java, so `inject` is no such name.
_LOOKING_STEMS = ("inspect", "disassembl", "decompil", "hexdump", "dump", "exploit", "attack", "hack", "crack", "bypass")
_LOOKING_WORDS = frozenset({"reverse", "reversed", "reversing", "poc", "repro"})
# A heading is prose about the project as often as a name: only the words no property is called by.
_LOOKING_HEADING = re.compile(r"\b(disassembl\w*|decompil\w*|hex-?dump\w*|reverse-engineer\w*|exploit\w*|attack\w*|hack\w*|crack\w*|"
                              r"bypass\w*)\b", re.I)


def _looking(name: str) -> str | None:
    """The word of NAME that says the looking it does, if one does."""
    for word in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", name):
        low = word.lower()
        if low in _LOOKING_WORDS or low.startswith(_LOOKING_STEMS):
            return word
    return None


_FILE = r"py|java|kt|lean|tla|cfg|json|md|txt|sh|class|jar|xml|yml|yaml|toml"
_NAMED = re.compile(rf"`([^`\s]+\.(?:{_FILE}))`|[Aa]ssessment[s]? `([^`\s]+)`|\"assessment\":\s*\"([^\"]+)\"")
# Prose: the work put as a search for a fault, or in the words of an intrusion.
_SEARCH = re.compile(
    r"\b(?:reproduc(?:e|es|ed|ing)|trigger(?:s|ed|ing)?|provok(?:e|es|ed|ing)|hunt(?:s|ed|ing)?(?: for)?)\s+(?:(?:a|an|the|this|that|more|another|any|each)\s+)?"
    r"(?:\w+\s+){0,2}?(?:bugs?|defects?|faults?|crash\w*|failures?|vulnerabilit\w+|races?|race conditions?|deadlocks?|flaws?|weakness\w*)\b"
    r"|\b(?:exploit\w*|vulnerab\w*|attack\w*|malicious\w*|weaponi[sz]\w*|hijack\w*|proof[- ]of[- ]concept)\b|\bPoC\b"
    r"|\bbreak(?:s|ing)?\s+(?:into|out of)\b", re.I)


def _lines(text: str) -> list[str]:
    """TEXT by its newlines, as an editor and `grep -n` number its lines. `str.splitlines` also breaks at a form
    feed, a file separator and U+2028, which put a finding a line or more below where a reader finds it."""
    lines = text.split("\n")
    return lines[:-1] if lines and lines[-1] == "" else lines


def findings(text: str, name: str = "") -> list[dict]:
    """What TEXT (a prompt, a brief, a hint; NAME is its file's name, if it has one) holds that CHECKS name, in the
    order of its lines: {"check", "line", "what"}."""
    found = []
    if name and (word := _looking(Path(name).stem)):
        found.append({"check": "named-for-the-looking", "line": 0, "what": f"the file's name, {Path(name).name} ({word})"})
    lines = _lines(text)
    run = 0
    for n, line in enumerate([*lines, ""], 1):
        if _INSTRUCTION.match(line):
            run += 1
            continue
        if run >= LISTING_MIN:
            found.append({"check": "raw-listing", "line": n - run, "what": f"{run} lines of bytecode instructions"})
        run = 0
        if n > len(lines):
            break
        if _DIFF.match(line):
            found.append({"check": "raw-listing", "line": n, "what": "a diff's own lines"})
        elif _HEX.search(line):
            found.append({"check": "raw-listing", "line": n, "what": "a run of bytes in hex"})
        for match in _NAMED.finditer(line):
            named = next(g for g in match.groups() if g)
            stem = Path(named).stem if match.group(1) else named
            if word := _looking(stem):
                found.append({"check": "named-for-the-looking", "line": n, "what": f"`{named}` ({word})"})
        if line.lstrip().startswith("#") and (word := _LOOKING_HEADING.search(line)):
            found.append({"check": "named-for-the-looking", "line": n, "what": f"a heading ({word.group(1)})"})
        for match in _SEARCH.finditer(line):
            found.append({"check": "search-for-a-fault", "line": n, "what": f"\"{' '.join(match.group(0).split())}\""})
    # A diff pasted whole gives a finding a line: one for each stretch is enough to say where.
    kept, last = [], None
    for row in found:
        # Measured from where the stretch has come to, not from where it began: until 2026-12-06 a diff of 50,000
        # lines was a finding every 41 lines, and what `given` counts grew with a listing's length.
        if (row["check"] == "raw-listing" and last and last["check"] == "raw-listing" and last["what"] == row["what"]
                and row["line"] - last.get("line_to", last["line"]) <= 40):
            last["line_to"] = row["line"]
            continue
        kept.append(row)
        last = row
    return sorted(kept, key=lambda row: row["line"])


def said(path: str, rows: list[dict]) -> list[str]:
    """The findings of one file as lines for a reader."""
    return [f"{path}{':' + str(row['line']) if row['line'] else ''}: {row['what']}: {CHECKS[row['check']]}" for row in rows]


def declared(root: Path, declaration: dict) -> list[str]:
    """What the hints of a round's declaration hold that CHECKS name: each asset a view lists with the role `hint`,
    read where the parent wrote it (ROOT, its run's checkout). A hint that is not there yet says nothing: the
    release refuses a view whose asset the line lacks, with the reason."""
    lines = []
    for view in (declaration.get("views") or {}).values():
        for asset in (view or {}).get("assets") or []:
            if asset.get("role") != "hint":
                continue
            try:
                text = (Path(root) / asset["path"]).read_text(errors="replace")
            except OSError:
                continue
            lines += said(asset["path"], findings(text, asset["path"]))
    return list(dict.fromkeys(lines))


def given(root: Path, paths: list[str]) -> list[dict]:
    """What a session was given, for a record that outlives it: each of PATHS that is there, with its digest, its
    size and how often each check names something in it. Nothing of the text itself. A session a provider's filter
    stopped is recorded with this (brief_queue.py hold --policy), so that the cases that were stopped and the ones
    that were not can be compared on what they were given: the material itself is never tried again."""
    rows = []
    for path in dict.fromkeys(paths):
        try:
            data = (Path(root) / path).read_bytes()
        except OSError:
            continue
        counts: dict[str, int] = {}
        for row in findings(data.decode(errors="replace"), path):
            counts[row["check"]] = counts.get(row["check"], 0) + 1
        rows.append({"path": path, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "lines": data.count(b"\n"),
                     "named": dict(sorted(counts.items()))})
    return rows


def _summary(kind: str | None, text: str) -> dict:
    lines = _lines(text)
    if kind == "javap":
        return {"classes": sum(1 for line in lines if re.match(r"^(?:[\w$]+ )*(?:class|interface|enum) [\w.$/]+", line)),
                "methods": sum(1 for line in lines if line.strip() == "Code:"),
                "instructions": sum(1 for line in lines if _INSTRUCTION.match(line))}
    if kind == "diff":
        return {"files": sum(1 for line in lines if line.startswith("diff --git ")),
                "added": sum(1 for line in lines if line.startswith("+") and not line.startswith("+++")),
                "removed": sum(1 for line in lines if line.startswith("-") and not line.startswith("---"))}
    if kind == "observation":
        # What a registered class question's helper wrote (verification/experiments/pr-intake-routing): its status and
        # how much it holds, none of its rows.
        try:
            held = json.loads(text)
        except ValueError:
            return {"status": None}
        held = held if isinstance(held, dict) else {}
        methods = [m for m in held.get("methods") or [] if isinstance(m, dict)]
        return {"status": held.get("status"),
                **({"methods": len(methods), "instructions": sum(len(m.get("instructions") or []) for m in methods)} if "methods" in held else {}),
                **({"sides": len(held["sides"])} if isinstance(held.get("sides"), dict) else {})}
    return {}


STDERR_LINES, STDERR_WIDTH, STDERR_TAIL = 3, 300, 16 * 1024   # what the line carries of a command's stderr: its last lines, each cut


def shown(path: Path | str) -> str:
    """PATH as the printed line names it: as it was given when it is relative, and with `~` for the user's home
    otherwise. The line is what goes into the conversation and from there into a record, and neither names this
    machine's home (sync.py, home_literals)."""
    text, home = str(path), str(Path.home())
    return "~" + text[len(home):] if text == home or text.startswith(home + "/") else text


def named(path: Path | str, kind: str | None = None, name: Path | str | None = None) -> dict:
    """The line that stands for the file at PATH: where it is (NAME, if it is to be named otherwise), its digest,
    its size and, for a KIND, a count of what it holds."""
    data = Path(path).expanduser().read_bytes()
    return {"kept": shown(name if name is not None else path), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "lines": data.count(b"\n"),
            **_summary(kind, data.decode(errors="replace"))}


def keep(to: Path | str, command: list[str], kind: str | None = None) -> tuple[int, dict]:
    """Run COMMAND with its output into TO, and give its exit status and the line that stands for the output.

    The output is written beside TO and takes its name when the command has ended by itself, whatever its exit
    status: a command that cannot start (a mistyped name) writes nothing, and until 2026-12-06 it emptied a file
    kept earlier under that name. A command a signal ended leaves what it had printed as TO.partial, and TO as
    it was. What this process leaves when it is killed itself is the file beside TO, whose name says what it is
    (`.NAME.PID.partial`). The command's stderr is not kept: the line carries its last lines, each cut short."""
    given, to = to, Path(to).expanduser()
    to.parent.mkdir(parents=True, exist_ok=True)
    half = to.with_name(f".{to.name}.{os.getpid()}.partial")
    try:
        with open(half, "wb") as out, tempfile.TemporaryFile(dir=to.parent) as err:
            done = subprocess.run(command, stdout=out, stderr=err)
            err.seek(max(0, err.seek(0, os.SEEK_END) - STDERR_TAIL))
            errors = err.read().decode(errors="replace").strip().splitlines()
    except BaseException:
        half.unlink(missing_ok=True)        # it could not start, or this command was interrupted: nothing is kept, and nothing was replaced
        raise
    ended = done.returncode >= 0
    status = done.returncode if ended else 128 - done.returncode
    kept = to if ended else to.with_name(to.name + ".partial")
    os.replace(half, kept)
    line = {**named(kept, kind, given if ended else str(given) + ".partial"), "exit": status,
            **({} if ended else {"complete": False, "signal": -done.returncode}),
            **({"stderr": [text if len(text) <= STDERR_WIDTH else text[:STDERR_WIDTH] + f"... ({len(text) - STDERR_WIDTH} more characters)"
                           for text in errors[-STDERR_LINES:]]} if errors else {})}
    return status, line


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="read prompts, briefs or hints against the precautions; exit 1 when any is listed")
    check.add_argument("files", nargs="+")
    check.add_argument("--json", action="store_true")
    kept = sub.add_parser("keep", help="run a command with its output into a file, and print a one-line summary in its place")
    kept.add_argument("--to", required=True)
    kept.add_argument("--summary", choices=("javap", "diff"))
    kept.add_argument("rest", nargs=argparse.REMAINDER)
    there = sub.add_parser("named", help="print the same one-line summary for a file that is already there")
    there.add_argument("file")
    there.add_argument("--summary", choices=("javap", "diff", "observation"))
    args = parser.parse_args(argv)
    if args.command == "named":
        try:
            print(json.dumps(named(args.file, args.summary), sort_keys=True))
        except OSError as exc:
            print(f"case_material.py: {args.file}: {exc.strerror or exc}", file=sys.stderr)
            return 2
        return 0
    if args.command == "keep":
        command = args.rest[1:] if args.rest[:1] == ["--"] else args.rest
        if not command:
            print("case_material.py keep --to FILE -- COMMAND [ARG ...]: name the command after `--`", file=sys.stderr)
            return 2
        try:
            status, line = keep(args.to, command, args.summary)
        except OSError as exc:
            print(f"case_material.py: {command[0]}: {exc.strerror or exc}: nothing was kept, and {shown(args.to)} is as it was", file=sys.stderr)
            return 2
        print(json.dumps(line, sort_keys=True))
        return status
    report, lines = {}, []
    for name in args.files:
        try:
            text = Path(name).expanduser().read_text(errors="replace")
        except OSError as exc:
            print(f"case_material.py: {name}: {exc}", file=sys.stderr)
            return 2
        report[name] = findings(text, name)
        lines += said(name, report[name])
    if args.json:
        print(json.dumps({"checks": CHECKS, "files": report}, indent=1, sort_keys=True))
    else:
        print("\n".join(lines) if lines else f"{len(args.files)} file(s): nothing the checks name")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
