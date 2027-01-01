"""Open guide or report sections, or check local links and live prompt pairs offline."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from itertools import chain
from pathlib import Path
from urllib.parse import unquote

from factory.base import brief_paths, layout
from factory.base.headings import slug
from factory.older import retired
import session_table

ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r'(?<!\\)\[[^\]\n]*\]\((?:<([^>]+)>|((?:\\.|[^()\s\\]|\([^()\s]*\))+))(?:\s+"[^"]*")?\)')
LINE_RANGE = re.compile(r"L([0-9]+)(?:-L([0-9]+))?")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)(?:\s+#+)?\s*$")
ANCHOR = re.compile(r"""<a\b[^>]*?\s(?:id|name)\s*=\s*["']([^"']+)["']""", re.I)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
CODE = re.compile(r"(`+)[^`]*?\1")

# This worked example is part of the input digest of Crosscut and Deliveries
# claims. Its account of how the model was written predates the plugin removal.
MODEL_HISTORY = ("examples/apps/crosscut/spec/README.md",
                 "../../../../plugins/jvmcontract/README.md#add-tla-model-check-your-own-invariants-with-a-tla-model")
MODEL_ROUTE = "Historical plugin citation in a proof input. See examples/README.md#subject-systems."
FINDINGS = "verification/findings.md"


def prose(text: str):
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            end = line.strip()
            if len(end) >= len(fence) and not end.strip(fence[0]):
                fence = ""
        elif match := FENCE.match(line):
            fence = match[1]
        else:
            yield number, line


def headings(text: str):
    """Give readers and link checks the same line numbers and duplicate suffixes."""
    seen = set()
    for number, line in prose(text):
        if match := HEADING.match(line):
            base = name = slug(match[2])
            n = 0
            while name in seen:
                n += 1
                name = f"{base}-{n}"
            seen.add(name)
            yield number, len(match[1]), name


def anchors(text: str) -> set[str]:
    explicit = {name for _, line in prose(text) for name in ANCHOR.findall(CODE.sub("", line))}
    return explicit | {name for _, _, name in headings(text)}


def links(text: str):
    for number, line in prose(text):
        # Mask example links inside code without losing an inline-code link label.
        for match in LINK.finditer(CODE.sub("", line)):
            target = match[1] or match[2]
            if target.startswith("//") or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            yield number, re.sub(r"\\([()# ])", r"\1", target)


def broken(page: Path, root: Path, changed=None, cache=None, notes=None, known=()) -> list[str]:
    """Check unchanged callers too when a destination moves or loses a heading. Links that are KNOWN are left alone."""
    cache = {} if cache is None else cache
    source = page.relative_to(root).as_posix()
    text = retired.text_of(page, root)
    if text is None:
        return [f"{source}: cannot read guide"]
    errors = []
    for number, target in links(text):
        if target in known:
            continue
        if "{" in target or "}" in target:
            continue  # Template arguments need the renderer's bindings.
        path, _, fragment = target.partition("#")
        path = unquote(path.partition("?")[0])
        try:
            dest = (page.parent / path).resolve() if path else page
        except (OSError, ValueError, RuntimeError):
            errors.append(f"{source}:{number}: {target}: cannot resolve local path")
            continue
        if changed is not None and page not in changed and dest not in changed:
            continue
        where = f"{source}:{number}: {target}"
        if (source, target) == MODEL_HISTORY:
            if notes is not None:
                notes.append(f"{source}:{number}: {MODEL_ROUTE}")
            continue
        if dest == root / "ARCHITECTURE.md":
            errors.append(f"{where}: use the owning guide or pin a historical revision")
        elif not dest.is_relative_to(root) or not dest.exists():
            errors.append(f"{where}: no such local target")
        elif fragment and dest.suffix.lower() == ".md" and dest.is_file():
            if dest not in cache:
                cache[dest] = anchors(retired.text_of(dest, root) or "")
            if unquote(fragment) not in cache[dest]:
                errors.append(f"{where}: no such heading or anchor in {dest.relative_to(root)}")
        elif (fragment and dest.suffix.lower() in {".rs", ".py", ".csv", ".tab", ".json"}
              and dest.is_file() and (span := LINE_RANGE.fullmatch(unquote(fragment)))):
            # GitHub lines are one-based and inclusive. A range in bounds can
            # still point to different code after an edit. Leave that to review.
            try:
                first, last = int(span[1]), int(span[2] or span[1])
                if dest not in cache:
                    with dest.open("rb") as data:
                        cache[dest] = sum(1 for _ in data)
            except (OSError, ValueError):
                errors.append(f"{where}: cannot check line numbers in {dest.relative_to(root)}")
                continue
            if not 1 <= first <= last <= cache[dest]:
                errors.append(f"{where}: expected ordered lines within 1..{cache[dest]} in {dest.relative_to(root)}")
    return errors


def root_manual(root: Path) -> list[str]:
    """The root manual was split among the owning guides. A line that still edits it can bring the file back."""
    name = "ARCHITECTURE.md"
    return [f"{name}: this manual was split up. Move its new text to the guide that owns it and remove the file."
            ] if (root / name).exists() else []


def guides(root):
    # The retirement scan already covers the engine guides in both layouts.
    pages = {p for p in retired.live_files(root) if p.suffix == ".md"}
    # These templates resolve relative to their generated destinations in traces/.
    pages -= {root / "llm-dlc/summary-template.md", root / "llm-dlc/traces-readme-template.md"}
    # Only direct operational guides. A linked file or folder must not bring
    # a frozen contract or a delivery record into the guide scan.
    for operational in map(root.joinpath, layout.places("factory/operational")):
        if not operational.parent.is_symlink() and not operational.is_symlink():
            pages.update(p for p in operational.glob("*.md") if not p.is_symlink())
    for glob in ("docs/*.md", "briefs/*.md", "planning/*.md", ".agents/agents/*.md", ".itl/README.md",
                 ".itl/examples/*/*.md", ".itl/projects/*/*.md",
                 "loops/README.md", "loops/*/*.md", "loops/*/runs/README.md", "briefs/templates/*.md", "planning/templates/*.md",
                 *layout.places("factory/base/README.md"), *layout.places("factory/clients/README.md"), "projects/*/README.md", "projects/*/runs/README.md",
                 "examples/tools/*/README.md", "examples/setup/README.md", "examples/apps/*/README.md",
                 "examples/apps/*/spec/README.md", "lib/models/**/README.md", "lib/solvers/**/README.md",
                 "verification/replay/README.md",
                 "llm-dlc/retired.md"):
        pages.update(root.glob(glob))
    return sorted(p for p in pages if p.is_file() and p.resolve().is_relative_to(root))


def is_report(root: Path, page: Path) -> bool:
    return page.parent == root / "llm-dlc/loops" and page.name.endswith("-results.md")


def example_section(lines: list[str], start: int) -> list[str]:
    """Keep the surrounding instructions. Offer a lookup instead of hundreds of result links."""
    output = []
    table = False
    for number, line in enumerate(lines, start):
        if line.startswith("<!-- examples:begin ") and "<!-- examples:end -->" in lines:
            table = True
            output.append("Open one numbered row with python3 examples/tools/find.py --id NNN")
        elif table:
            if line == "<!-- examples:end -->":
                table = False
        elif match := re.match(r'^- <a id="((?:tag|approach)-[a-z0-9-]+)"></a>', line):
            output.append(f"{number:4}  #{match[1]}")
        else:
            output.append(line)
    return output


def read_guide(root: Path, target: str, *, at: str | None = None) -> str:
    """Open one heading's own text, showing where to continue into child sections."""
    path, _, fragment = target.partition("#")
    path, fragment = unquote(path), unquote(fragment)
    page = root / path
    # Briefs, reports, findings and numbered examples can be opened on request. Their historical
    # links stay out of guide maintenance. Never expose a brief's delivery ledger.
    report = is_report(root, page)
    example = re.fullmatch(r"examples/[0-9]{3}-[\w.-]+/README\.md", path)
    if (at is not None or page.parent in (root / folder for folder in brief_paths.ACCEPTED) or page.parent.name == "run-inputs"
            or path.startswith("itl/changes/")):
        return read_brief(root, target, result=False, at=at)
    if (Path(path).is_absolute() or not page.is_file() or page.resolve() != page
            or not (example or report or path == FINDINGS or page in guides(root))):
        raise ValueError(f"{path}: expected a guide, numbered example or run report relative to the repository root")
    text = retired.text_of(page, root)
    if text is None:
        raise ValueError(f"{path}: cannot read guide")
    return format_section(root, path, fragment, text)


def format_section(root: Path, path: str, fragment: str, text: str) -> str:
    page = root / path
    # retired.text_of preserves line positions. On damaged markers its scanner
    # deliberately sees everything. A section reader must never dump the index.
    sessions = page == root / "llm-dlc/README.md"
    if sessions and session_table.bounds(text) is None:
        raise ValueError(f"{path}: cannot isolate the generated session table. Check the index markers.")
    outline = list(headings(text))
    if not fragment:
        # A page without headings has no parts to choose from.
        return "\n".join(f"{number:4}  #{name}" for number, _, name in outline) or f"{path}:1\n{text.rstrip()}"
    if path == FINDINGS and re.fullmatch(r"vf-[0-9]+", fragment, re.I):
        # The command passes a number, but the register pads it (92 is
        # VF-092). Match the whole number before the title, never a prefix.
        digits = fragment[3:].lstrip("0") or "0"
        entry = re.compile(rf"vf-0*{digits}(?:-|$)")
        fragment = next((name for _, _, name in outline if entry.match(name)), fragment)
    for i, (start, level, name) in enumerate(outline):
        if name != fragment:
            continue
        lines = text.splitlines()
        end = outline[i + 1][0] - 1 if i + 1 < len(outline) else len(lines)
        body = lines[start - 1:end]
        if page == root / "examples/README.md":
            body = example_section(body, start)
        output = [f"{path}:{start}", *body]
        if path == MODEL_HISTORY[0] and any(MODEL_HISTORY[1] in line for line in output):
            output.insert(1, MODEL_ROUTE)
        children = []
        for number, depth, child in outline[i + 1:]:
            if depth <= level:
                break
            children.append(f"{number:4}  #{child}")
        if children:
            output.extend(["Subsections (open separately)", *children])
        section = "\n".join(output).rstrip()
        return session_table.outside_table(section) if sessions else section
    if page == root / "examples/README.md":
        rows = [(n, line) for n, line in prose(text) if fragment in ANCHOR.findall(CODE.sub("", line))]
        if len(rows) > 1:
            raise ValueError(f"{path}#{fragment}: ambiguous example anchor")
        if rows:
            number, row = rows[0]
            # Keep every member ID in the order displayed, including runs without a page.
            summary = re.sub(r"\[([0-9]{3})\]\(\1-[\w.-]+/(?:README\.md|example\.json)\)", r"\1", row)
            return (f"{path}:{number}\n{summary}\n"
                    "Open one with python3 examples/tools/find.py --id NNN")
    raise ValueError(f"{path}#{fragment}: no such Markdown heading. Omit the fragment to list headings.")


def read_brief(root: Path, target: str, *, result: bool, at: str | None) -> str:
    # A partial checkout still supports ordinary guide and report reading.
    try:
        from factory.briefs import brief_read
    except ImportError as exc:
        raise ValueError("brief tools unavailable. Use --read llm-dlc/loops/NAME-results.md for a known report.") from exc
    source, _, fragment = target.partition("#")
    path, text, identity = brief_read.open_page(root, unquote(source), result=result, at=at)
    if result and not fragment:
        identity += path + "\n"
    return identity + format_section(root, path, unquote(fragment), text)


def read_result(root: Path, target: str, *, at: str | None = None) -> str:
    return read_brief(root, target, result=True, at=at)


def prompt_errors(root: Path) -> list[str]:
    """Check future prompts only. An admission can still bind older texts and handoff bytes."""
    # Opening a guide in a partial checkout must work before the phase tools do.
    from factory.briefs import queue_settings
    from factory.briefs import run_record

    errors = []

    def check(name, required, optional=()):
        try:
            raw = (root / name).read_text()
            texts = run_record.template_texts(raw, {}, name)
        except (OSError, ValueError, run_record.Problem) as exc:
            errors.append(f"{name}: cannot read prompt pair: {exc}")
            return
        for title, text in zip(("First text", "Continue message"), texts):
            fields = set(re.findall(r"\{([A-Za-z_]\w*)\}", text))
            line = raw[:raw.index("## " + title)].count("\n") + 1
            for issue, keys in (("missing", set(required) - fields),
                                ("unknown", fields - set(required) - set(optional))):
                if keys:
                    tokens = ", ".join("{" + key + "}" for key in sorted(keys))
                    errors.append(f"{name}:{line}: {title}: {issue} prompt field(s) {tokens}")

    check(run_record.SETUP_TEMPLATE, queue_settings.TEXT_KEYS["setupFirst"])
    check(run_record.REVIEW_TEMPLATE, set(queue_settings.TEXT_KEYS["reviewFirst"]) - {"commits"}, {"commits"})
    domains = set(root.glob(queue_settings.PROMPT_TEMPLATE.format("*")))
    names = set(queue_settings.KIND_PROMPT.values())
    try:
        for kind in (queue_settings.load_kinds(root) or {}).values():
            if (prompt := kind["settings"].get("prompt")) not in (None, queue_settings.BY_KIND, "verbatim"):
                names.add(prompt)
    except queue_settings.Problem as exc:
        errors.append(str(exc))
    domains.update(root / queue_settings.PROMPT_TEMPLATE.format(p) for p in names)
    for path in sorted(domains):
        # The original promotion assignment names its fixed proposal literally.
        required = () if path.name == "domain-prompt-promotion-design.md" else queue_settings.TEXT_KEYS["first"]
        check(path.relative_to(root).as_posix(), required)
    return errors


def parents(root: Path, base: str | None = None) -> list[str]:
    return [base] if base else subprocess.check_output(
        ["jj", "log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\\n"'], cwd=root, text=True).split()


def run_pages(root: Path, changed: set[Path]) -> list[Path]:
    """The changed pages of runs: reports, and the tables and records beside them under any name. A guide there has its own
    check, and nobody edits the queue's copies of briefs."""
    pages = {p for p in changed if p.parent == root / "llm-dlc/loops" and p.suffix == ".md" and p.is_file() and p.resolve() == p}
    reports = {p for p in pages if is_report(root, p)}
    if (others := pages - reports) and (others := others - {*guides(root)}):
        from factory.briefs import queue_state  # a partial checkout can lack it, see prompt_errors
        log, days = root / queue_state.JOURNAL, root / queue_state.JOURNAL_DIR
        # In this order, and the first link ends it: no folder is listed through a link.
        if any(p.is_symlink() for p in chain((log, days), days.glob("*"), days.glob("*/*"))):
            raise SystemExit("The queue's log is reached through a link, so it can't say which pages are its copies of briefs.")
        try:
            others -= {root / name for name in retired.queue_copies(root, require_read=True)}
        except OSError:
            raise SystemExit("The queue's log can't be read, so it can't say which pages are its copies of briefs.") from None
    return sorted(reports | others)


def broken_in_reports(root: Path, changed: set[Path], base: str | None = None) -> tuple[int, list[str]]:
    """How many pages of runs changed, and the links they gained that lead nowhere. Such a page describes its own time, so an earlier link
    may be dead by now. In a merge, what either side had already isn't new."""
    pages = run_pages(root, changed)
    if not pages:
        return 0, []
    jj, known = lambda *args: subprocess.check_output(["jj", "--ignore-working-copy", "file", *args], cwd=root, text=True), {p: set() for p in pages}
    for revision in parents(root, base):
        listed = set(jj("list", "-r", revision, "-T", r'path ++ "\0"', 'root-glob:"llm-dlc/loops/*.md"').split("\0"))
        for page in pages:
            if (name := page.relative_to(root).as_posix()) in listed:
                known[page] |= {target for _, target in links(jj("show", "-r", revision, "root-file:" + json.dumps(name, ensure_ascii=False)))}
    return len(pages), [error for page in pages for error in broken(page, root, known=known[page])]


def changed_paths(root: Path, base: str | None = None) -> set[Path]:
    # --name-only reports only the destination of a rename. Directories can also
    # disappear when their last file moves, even though jj only tracks files.
    # A clean merge has an empty default diff even if one side just introduced
    # a link to a heading removed by the other. Compare with each parent.
    bases = parents(root, base)
    seen = [] if base else ["--ignore-working-copy"]  # the log has just recorded the files on disk
    paths = set()
    for revision in bases:
        names = subprocess.check_output(
            ["jj", *seen, "diff", "--from", revision, "--to", "@", "-T", r'source.path() ++ "\0" ++ target.path() ++ "\0"'],
            cwd=root, text=True,
        )
        for name in filter(None, names.split("\0")):
            path = root / name
            paths.add(path.resolve())
            paths.update(p for p in path.parents if p.is_relative_to(root))
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--changed", action="store_true",
                      help="check changed pages and incoming links, including source line ranges, against each parent of @. "
                           "In a page of a run in llm-dlc/loops, check the links that it gained")
    mode.add_argument("--from", dest="base", metavar="REV", help="include changes since this jj revision")
    mode.add_argument("--read", metavar="PAGE[#HEADING]",
                      help="list headings or open a guide section, a finding by number (verification/findings.md#vf-137), example tag, approach, "
                           "numbered page, run report or authored brief section. "
                           "A change note opens the brief accepted at its introduction")
    mode.add_argument("--result", metavar="BRIEF_OR_NOTE[#HEADING]",
                      help="open the named report for a durable brief or the pinned edition cited in a change note")
    parser.add_argument("--at", metavar="COMMIT",
                        help="select the accepted brief and report at a full Git commit ID. Retained inputs are read locally")
    args = parser.parse_args()
    if args.read is not None or args.result is not None:
        try:
            print(read_guide(ROOT, args.read, at=args.at) if args.read is not None
                  else read_result(ROOT, args.result, at=args.at))
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    if args.at is not None:
        parser.error("--at requires --read or --result with a brief")
    changed = changed_paths(ROOT, args.base) if args.changed or args.base else None
    cache = {}
    pages = guides(ROOT)
    notes = []
    errors = [error for p in pages for error in broken(p, ROOT, changed, cache, notes)]
    reports, more = broken_in_reports(ROOT, changed, args.base) if changed else (0, [])
    errors += more
    for note in notes:
        print(f"note: {note}")
    prompts, manual = prompt_errors(ROOT), root_manual(ROOT)
    for error in manual + errors + prompts:
        print(error)
    print(f"{len(pages)} guides" + (f" and {reports} changed page(s) of runs" if reports else "") + f" scanned, {len(errors)} unresolved links, {len(prompts)} prompt errors")
    return int(bool(manual or errors or prompts))
