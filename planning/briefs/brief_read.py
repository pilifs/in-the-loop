"""Read a brief and its named report from one checkout or one local commit."""
from pathlib import Path
import re
import subprocess

from factory.base import brief_paths
from factory.landing import change_log
from factory.briefs import durable_brief
from factory.briefs import queue_settings
from factory.briefs import run_record


def _history(root, source, at):
    """A change note selects only the report it pins at its unique introduction."""
    if source.startswith(change_log.ROOT):
        if at is not None:
            raise ValueError("a change note already selects its original commit. Omit --at.")
        git, head = change_log.repository(root)
        origins = list(change_log.origins(git, head, source))
        if len(origins) != 1:
            raise ValueError("expected one introduction of this change note")
        commit, = origins
        raw = change_log.blob(git, commit, source)
        local = root / source
        if local.resolve() != local or (local.exists() and raw != _local(local)):
            raise ValueError("change note differs from the committed copy")
        note = change_log.parse(source, raw)
        name = note.get("brief", "")
        report = f"llm-dlc/loops/{name}-results.md"
        if not run_record.NAME.fullmatch(name) or report not in note["evidence"]:
            raise ValueError("change note does not cite its brief’s named report")
        pins = set(brief_paths.copies(name)) & note["evidence"].keys()
        if len(pins) > 1:
            raise ValueError("change note cites competing accepted briefs")
        path = _accepted(root, git, commit, name, next(iter(pins), None))
        if pins and change_log.digest(_file(root, git, commit, path)) != note["evidence"][path]:
            raise ValueError("brief differs from the change note’s evidence digest")
        return git, commit, path, note["evidence"][report]
    if at is None:
        return None, None, source, None
    if not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", at):
        raise ValueError("--at expects a full local Git commit ID")
    git, commit = change_log.repository(root, at)
    if commit != at:
        raise ValueError("--at must name the commit itself")
    return git, commit, source, None


def _local(path):
    if not path.is_file() or path.resolve() != path:
        raise ValueError(f"expected a regular file without symlinks at {path}")
    return path.read_bytes()


def _file(root, git, commit, name):
    if commit is None:
        return _local(root / name)
    raw = change_log.blob(git, commit, name)
    if raw is None:
        raise ValueError(f"{name} missing from {commit}. Check the handoff revision.")
    return raw


def _accepted(root, git, commit, name, pinned=None):
    paths = brief_paths.copies(name)
    if commit:
        listed = git("--literal-pathspecs", "ls-tree", "-z", "--name-only", commit, "--", *paths)
        present = listed.decode().split("\0")
    else:
        present = []
        for path in paths:
            try:
                (root / path).lstat()
                present.append(path)
            except FileNotFoundError:
                pass
    return brief_paths.select(name, present, pinned=pinned)


def open_page(root: Path, source: str, *, result: bool, at: str | None) -> tuple[str, str, str]:
    """Return a checked path, readable text and provenance. Never display the delivery ledger."""
    try:
        git, commit, path, expected = _history(root, source, at)
        local = root / path
        retained = None
        if local.parent.name == "run-inputs" and durable_brief.HEX64.fullmatch(local.name):
            # The supplied input is always local. Compare its immutable definition
            # with the one at the selected revision, even if delivery has moved on.
            raw = _local(local)
            if durable_brief.sha256_bytes(raw) != local.name:
                raise ValueError("retained brief differs from its filename digest")
            retained = durable_brief.parse(raw.decode())
            name = retained["header"].get("briefId", "")
        elif local.parent in (root / folder for folder in brief_paths.ACCEPTED) and local.suffix == ".md":
            name = local.stem
        else:
            raise ValueError("expected briefs/accepted/NAME.md, planning/accepted/NAME.md, a retained run-inputs/DIGEST brief or a change note")
        if not run_record.NAME.fullmatch(name):
            raise ValueError("expected an ordinary brief name")
        named = path if expected else _accepted(root, git, commit, name, None if retained else local.relative_to(root).as_posix())
        accepted = durable_brief.parse(_file(root, git, commit, named).decode())
        header = accepted["header"]
        if accepted["kind"] != "durable" or header["briefId"] != name or header["recordKind"] != "runnable":
            raise ValueError("expected a runnable durable brief matching its accepted filename")
        if retained and retained.get("definitionSha256") != accepted["definitionSha256"]:
            raise ValueError("input differs from the accepted definition. Use --at with the handoff commit.")
        identity = f"{name} rev {header['revision']} · {header['definitionSha256']}"
        if commit:
            identity += f"\nSnapshot {commit}"
        if result or expected:
            report = f"llm-dlc/loops/{name}-results.md"
            if not commit and not (root / report).is_file():
                raise ValueError(f"{report}: no report in this checkout. Check the handoff revision.")
            raw = _file(root, git, commit, report)
            digest = change_log.digest(raw)
            if expected and digest != expected:
                raise ValueError("report differs from the change note’s evidence digest")
            if result:
                identity += f" · Report SHA-256 {digest} (check the attempt)"
                return report, raw.decode(), identity + "\n"
        # Preserve source line numbers. The body normalized for hashing may
        # have lost leading blank lines.
        text = (retained or accepted)["raw"]
        start = durable_brief.FRONTMATTER_RE.match(text).end()
        body = text[start:text.index(durable_brief.DEF_START, start)]
        aligned = "\n" * text.count("\n", 0, start) + body
        return path, aligned, identity + "\n" if commit else ""
    except (OSError, subprocess.CalledProcessError, UnicodeError, RecursionError, queue_settings.Problem) as exc:
        # Parser errors can include settings. Never echo those diagnostics.
        raise ValueError("cannot verify the brief and report. Check the local revision and digest.") from exc
