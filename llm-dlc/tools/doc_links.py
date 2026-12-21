#!/usr/bin/env python3
"""Check local guide links and both messages of each live prompt template offline."""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import queue_settings
import retired
import run_record
import single_run

ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r'(?<!\\)\[[^\]\n]*\]\((?:<([^>]+)>|((?:\\.|[^()\s\\]|\([^()\s]*\))+))(?:\s+"[^"]*")?\)')
HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.+?)(?:\s+#+)?\s*$")
ANCHOR = re.compile(r"""<a\b[^>]*?\s(?:id|name)\s*=\s*["']([^"']+)["']""", re.I)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
CODE = re.compile(r"(`+)[^`]*?\1")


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


def anchors(text: str) -> set[str]:
    headings, explicit = set(), set()
    for _, line in prose(text):
        explicit.update(ANCHOR.findall(CODE.sub("", line)))
        if match := HEADING.match(line):
            base = name = slug(match[1])
            n = 0
            while name in headings:
                n += 1
                name = f"{base}-{n}"
            headings.add(name)
    return headings | explicit


def links(text: str):
    for number, line in prose(text):
        # Mask example links inside code without losing an inline-code link label.
        for match in LINK.finditer(CODE.sub("", line)):
            target = match[1] or match[2]
            if target.startswith("//") or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            yield number, re.sub(r"\\([()# ])", r"\1", target)


def broken(page: Path, root: Path, changed=None, cache=None) -> list[str]:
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
        if dest == root / "ARCHITECTURE.md":
            errors.append(f"{where}: use the owning guide or pin a historical revision")
        elif not dest.is_relative_to(root) or not dest.exists():
            errors.append(f"{where}: no such local target")
        elif fragment and dest.suffix.lower() == ".md" and dest.is_file():
            if dest not in cache:
                cache[dest] = anchors(retired.text_of(dest, root) or "")
            if unquote(fragment) not in cache[dest]:
                errors.append(f"{where}: no such heading or anchor in {dest.relative_to(root)}")
    return errors


def guides(root):
    pages = {p for p in retired.live_files(root) if p.suffix == ".md"}
    # These templates resolve relative to their generated destinations in traces/.
    pages -= {root / "llm-dlc/summary-template.md", root / "llm-dlc/traces-readme-template.md"}
    for glob in ("docs/*.md", "briefs/README.md", ".itl/README.md", "engine/*.md", "engine/*/README.md",
                 "loops/README.md", "loops/*/*.md", "examples/tools/targets/README.md",
                 "llm-dlc/tools/loop_review/*.md"):
        pages.update(root.glob(glob))
    return sorted(p for p in pages if p.is_file() and p.resolve().is_relative_to(root))


def prompt_errors(root: Path) -> list[str]:
    """Check future prompts only. An admission can still bind older texts and handoff bytes."""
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
    args = ["--from", base, "--to", "@"] if base else []
    names = subprocess.check_output(
        ["jj", "diff", "-T", r'source.path() ++ "\0" ++ target.path() ++ "\0"', *args],
        cwd=root, text=True,
    )
    paths = set()
    for name in names.split("\0"):
        if name:
            path = root / name
            paths.add(path.resolve())
            paths.update(p for p in path.parents if p.is_relative_to(root))
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--changed", action="store_true", help="check changed pages and links to changed targets")
    mode.add_argument("--from", dest="base", metavar="REV", help="include changes since this jj revision")
    args = parser.parse_args()
    changed = changed_paths(ROOT, args.base) if args.changed or args.base else None
    cache = {}
    pages = guides(ROOT)
    errors = [error for p in pages for error in broken(p, ROOT, changed, cache)]
    prompts = prompt_errors(ROOT)
    for error in errors + prompts:
        print(error)
    print(f"{len(pages)} guides scanned, {len(errors)} unresolved links, {len(prompts)} prompt errors")
    return int(bool(errors or prompts))


if __name__ == "__main__":
    raise SystemExit(main())
