#!/usr/bin/env python3
"""Open guide or report sections, or check local links and live prompt pairs offline."""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import retired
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


def slug(heading: str) -> str:
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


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


def broken(page: Path, root: Path, changed=None, cache=None, notes=None) -> list[str]:
    """Check unchanged callers too when a destination moves or loses a heading."""
    cache = {} if cache is None else cache
    source = page.relative_to(root).as_posix()
    text = retired.text_of(page, root)
    if text is None:
        return [f"{source}: cannot read guide"]
    errors = []
    for number, target in links(text):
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


def guides(root):
    pages = {p for p in retired.live_files(root) if p.suffix == ".md"}
    # These templates resolve relative to their generated destinations in traces/.
    pages -= {root / "llm-dlc/summary-template.md", root / "llm-dlc/traces-readme-template.md"}
    for glob in ("docs/*.md", "briefs/*.md", ".agents/agents/*.md", ".itl/README.md",
                 ".itl/examples/*/*.md", ".itl/projects/*/*.md", "engine/*.md", "engine/*/*.md",
                 "loops/README.md", "loops/*/*.md", "loops/*/runs/README.md", "briefs/templates/*.md",
                 "examples/tools/*/README.md", "examples/setup/README.md", "examples/apps/*/README.md",
                 "examples/apps/*/spec/README.md", "lib/models/**/README.md", "lib/solvers/**/README.md",
                 "verification/replay/README.md",
                 "llm-dlc/retired.md", "llm-dlc/tools/loop_review/*.md"):
        pages.update(root.glob(glob))
    return sorted(p for p in pages if p.is_file() and p.resolve().is_relative_to(root))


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


def read_guide(root: Path, target: str) -> str:
    """Open one heading's own text, showing where to continue into child sections."""
    path, _, fragment = target.partition("#")
    path, fragment = unquote(path), unquote(fragment)
    page = root / path
    # Briefs, reports and numbered examples can be opened on request. Their historical links
    # stay out of guide maintenance. Never expose a brief's delivery ledger.
    report = page.parent == root / "llm-dlc/loops" and page.name.endswith("-results.md")
    example = re.fullmatch(r"examples/[0-9]{3}-[\w.-]+/README\.md", path)
    if page.parent == root / "briefs/accepted" or page.parent.name == "run-inputs":
        _, text = verified_brief(root, path)
    else:
        if (Path(path).is_absolute() or not page.is_file() or page.resolve() != page
                or not (example or report or page in guides(root))):
            raise ValueError(f"{path}: expected a guide, numbered example or run report relative to the repository root")
        text = retired.text_of(page, root)
        if text is None:
            raise ValueError(f"{path}: cannot read guide")
    # retired.text_of preserves line positions. On damaged markers its scanner
    # deliberately sees everything. A section reader must never dump the index.
    sessions = page == root / "llm-dlc/README.md"
    if sessions and session_table.bounds(text) is None:
        raise ValueError(f"{path}: cannot isolate the generated session table. Check the index markers.")
    outline = list(headings(text))
    if not fragment:
        if not outline:
            raise ValueError(f"{path}: no Markdown headings")
        return "\n".join(f"{number:4}  #{name}" for number, _, name in outline)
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
            raise ValueError(f"{target}: ambiguous example anchor")
        if rows:
            number, row = rows[0]
            # Keep every member ID in the order displayed, including runs without a page.
            summary = re.sub(r"\[([0-9]{3})\]\(\1-[\w.-]+/(?:README\.md|example\.json)\)", r"\1", row)
            return (f"{path}:{number}\n{summary}\n"
                    "Open one with python3 examples/tools/find.py --id NNN")
    raise ValueError(f"{target}: no such Markdown heading. List headings with --read {path}")


def verified_brief(root: Path, source: str) -> tuple[dict, str]:
    """Check both custody and definition before routing by briefId."""
    try:
        import durable_brief
        import queue_settings
        import run_record
    except ImportError as exc:
        raise ValueError("brief tools unavailable. Use --read llm-dlc/loops/NAME-results.md for a known report.") from exc

    path = root / source
    accepted = root / "briefs/accepted"
    retained = path.parent.name == "run-inputs" and durable_brief.HEX64.fullmatch(path.name)
    if not retained and not (path.parent == accepted and path.suffix == ".md"):
        raise ValueError("expected briefs/accepted/NAME.md or a retained run-inputs/DIGEST brief")
    if not path.is_file() or path.resolve() != path:
        raise ValueError("expected a regular brief file without symlinks")
    try:
        raw = path.read_bytes()
        if retained and durable_brief.sha256_bytes(raw) != path.name:
            raise ValueError("retained brief differs from its filename digest")
        doc = durable_brief.parse(raw.decode("utf-8"))
        header = doc["header"]
        name = header.get("briefId", "")
        if (doc["kind"] != "durable" or header["recordKind"] != "runnable"
                or not run_record.NAME.fullmatch(name)):
            raise ValueError("expected a runnable durable brief with an ordinary queue name")
        named = accepted / f"{name}.md"
        if not retained and named != path:
            raise ValueError("accepted filename differs from briefId")
        if retained:
            if named.resolve() != named or not named.is_file():
                raise ValueError(f"no regular accepted copy at briefs/accepted/{name}.md")
            durable_brief.read_admitted(named, doc["definitionSha256"])
    except (OSError, UnicodeError, queue_settings.Problem) as exc:
        # Diagnostics from the record parser can include private settings.
        raise ValueError("cannot verify the brief against its accepted definition. Check the revision and digest.") from exc
    # Keep the authored text and source line numbers. The body returned by
    # the parser is normalized for hashing and can lose leading blank lines.
    text = doc["raw"]
    start = durable_brief.FRONTMATTER_RE.match(text).end()
    body = text[start:text.index(durable_brief.DEF_START, start)]
    return header, "\n" * text.count("\n", 0, start) + body


def read_result(root: Path, target: str) -> str:
    """Locate an ordinary product report without opening queue state or inferring a verdict."""
    source, _, fragment = target.partition("#")
    header, _ = verified_brief(root, source)
    name = header["briefId"]
    report = f"llm-dlc/loops/{name}-results.md"
    if not (root / report).is_file():
        raise ValueError(f"{report}: no report in this checkout. Check the handoff revision.")
    identity = f"{name} rev {header['revision']} · {header['definitionSha256']}"
    outline = read_guide(root, report + "#" + fragment)
    route = "" if fragment else f"{report} (check the reported revision)\n"
    return f"{identity}\n{route}{outline}"


def prompt_errors(root: Path) -> list[str]:
    """Check future prompts only. An admission can still bind older texts and handoff bytes."""
    # Opening a guide in a partial checkout must work before the phase tools do.
    import queue_settings
    import run_record
    import single_run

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

    for kind, (name, handoff) in run_record.GENERATE_KINDS.items():
        # A planner writes a brief and a record. PR generation also owes the
        # sidecars checked by the phase's landing scope.
        outputs = single_run.phase_files("generate", "brief.md") if kind == "pull-requests" else ("output", "record")
        check(name, {"input", "handoff", *outputs})
        try:
            if not (root / handoff).read_text().strip():
                errors.append(f"{name}: empty generation handoff {handoff}")
        except (OSError, ValueError) as exc:
            errors.append(f"{name}: cannot read generation handoff {handoff}: {exc}")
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


def changed_paths(root: Path, base: str | None = None) -> set[Path]:
    # --name-only reports only the destination of a rename. Directories can also
    # disappear when their last file moves, even though jj only tracks files.
    # A clean merge has an empty default diff even if one side just introduced
    # a link to a heading removed by the other. Compare with each parent.
    bases = [base] if base else subprocess.check_output(
        ["jj", "log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\\n"'],
        cwd=root, text=True,
    ).split()
    paths = set()
    for revision in bases:
        names = subprocess.check_output(
            ["jj", "diff", "--from", revision, "--to", "@", "-T", r'source.path() ++ "\0" ++ target.path() ++ "\0"'],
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
                      help="check changed pages and incoming links, including source line ranges, against each parent of @")
    mode.add_argument("--from", dest="base", metavar="REV", help="include changes since this jj revision")
    mode.add_argument("--read", metavar="PAGE[#HEADING]",
                      help="list headings or open a guide section, example tag, approach, numbered page, run report or authored brief section")
    mode.add_argument("--result", metavar="BRIEF[#HEADING]",
                      help="verify a durable brief and open its named report offline. The heading belongs to the report")
    args = parser.parse_args()
    if args.read is not None or args.result is not None:
        try:
            print(read_guide(ROOT, args.read) if args.read is not None else read_result(ROOT, args.result))
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    changed = changed_paths(ROOT, args.base) if args.changed or args.base else None
    cache = {}
    pages = guides(ROOT)
    notes = []
    errors = [error for p in pages for error in broken(p, ROOT, changed, cache, notes)]
    for note in notes:
        print(f"note: {note}")
    prompts = prompt_errors(ROOT)
    for error in errors + prompts:
        print(error)
    print(f"{len(pages)} guides scanned, {len(errors)} unresolved links, {len(prompts)} prompt errors")
    return int(bool(errors or prompts))


if __name__ == "__main__":
    raise SystemExit(main())
