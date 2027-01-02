"""Select repository sources and normalize Ruff, Clippy and TOML diagnostics."""
from __future__ import annotations

import ast
from functools import cache
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib

from factory.base import brief_paths
from build.checks.run_evidence import ENGINE_PREFIXES
from build.checks.rust_test_run import engine_workspace
from build.checks import toolchains

LANGUAGES = ("python", "toml", "rust")
# Cargo compiles targets. An experiment's Cargo.toml is data for the TOML reader,
# never an invitation to execute an arbitrary build script.
CLIPPY = "clippy-lint.toml"
RECORDS = ("llm-dlc/traces/", "llm-dlc/decisions/", "verification/jobs/", "verification/results/",
           *(folder + "/" for folder in brief_paths.INBOXES))


def listing(root, *argv):
    proc = subprocess.run(argv, cwd=root, capture_output=True, stdin=subprocess.DEVNULL)
    if proc.returncode:
        raise OSError(f"{argv[0]} cannot select files: {proc.stderr.decode(errors='replace').strip()[:300]}")
    return {os.fsdecode(p) for p in proc.stdout.split(b"\0") if p}


def tracked(root):
    if (root / ".jj").exists():
        return listing(root, "jj", "--quiet", "file", "list", "-T", r'path ++ "\0"')
    if (root / ".git").exists():
        return listing(root, "git", "ls-files", "-z", "--cached")
    raise OSError("no jj or Git checkout here. In a source export give individual files")


def changes(root, base):
    if (root / ".jj").exists():
        from build.checks import test_costs

        try:
            return set(test_costs.changed_paths(root, base))
        except SystemExit as error:
            raise OSError(str(error)) from error
    if not (root / ".git").exists():
        raise OSError("changed lint needs a jj or Git checkout")
    return listing(root, "git", "diff", "--name-only", "--no-renames", "--no-ext-diff", "-z",
                   "--end-of-options", base or "HEAD", "--")


def ruff_settings(root):
    if not os.path.lexists(root / "ruff.toml"):
        return {}
    if not regular(root, "ruff.toml"):
        raise OSError("missing regular ruff.toml at the repository root")
    try:
        return tomllib.loads((root / "ruff.toml").read_text(encoding="utf-8"))
    except ValueError as error:
        raise OSError(f"ruff.toml cannot be read: {error}") from None


def stale_paths(root):
    """A moved file or folder silently loses its exclusion, exception or Python version. Ruff doesn't say so."""
    doc = ruff_settings(root)
    named = [*doc.get("extend-exclude", []), *doc.get("per-file-target-version", {}),
             *doc.get("lint", {}).get("per-file-ignores", {})]

    def matches(name):
        # Ruff expands this alternative. A forward left in the old tree must
        # not hide the loss of the actual module in the selected workspace.
        alternative = "{engine,core/engine}/"
        if name.startswith(alternative):
            workspace = engine_workspace(root)
            return workspace and next(workspace.glob(name.removeprefix(alternative)), None)
        return next(root.glob(name), None)

    return [diagnostic("ruff.toml", None, None, "stale-path", f"nothing here matches {name}. Name its new place", "warning")
            for name in named if not matches(name)]


def clippy_settings(root):
    """The rules Clippy leaves out everywhere, and those whose findings a pinned file keeps."""
    if not os.path.lexists(root / CLIPPY):
        return [], {}
    if not regular(root, CLIPPY):
        raise OSError(f"missing regular {CLIPPY} at the repository root")
    try:
        doc = tomllib.loads((root / CLIPPY).read_text(encoding="utf-8"))
        allow, kept = doc.pop("allow", []), doc.pop("kept", {})
        if doc or not all(isinstance(rules, list) and all(isinstance(r, str) and re.fullmatch("[a-z][a-z0-9_]*", r) for r in rules)
                          for rules in (allow, *kept.values())):
            raise ValueError("expected lists of Clippy rule names under allow and kept")
    except (ValueError, AttributeError) as error:
        raise OSError(f"{CLIPPY} cannot be read: {error}") from None
    return allow, kept


def without_kept(rows, kept, folder):
    """Drop what a pinned file keeps. An entry of this workspace that matches nothing is itself a finding."""
    prefixes = ENGINE_PREFIXES if folder == "engine" else (folder + "/",)
    unused = {(path, rule) for path, rules in kept.items() if path.startswith(prefixes) for rule in rules}
    left = []
    for row in rows:
        entry = row["path"], row["rule"].removeprefix("clippy::")
        if entry[1] in kept.get(entry[0], ()):
            unused.discard(entry)
        else:
            left.append(row)
    left.extend(diagnostic(CLIPPY, None, None, "stale-entry", f"{path} no longer has a finding of {rule}. Remove the entry", "warning")
                for path, rule in sorted(unused))
    return left


def left_out(root):
    """The folders that ruff.toml excludes, so that a broad scope never counts a file Ruff did not read."""
    folders = ruff_settings(root).get("extend-exclude", [])
    if not isinstance(folders, list) or not all(isinstance(f, str) and f and not set(f) & set("*?[]{}") for f in folders):
        raise OSError("extend-exclude in ruff.toml expects folders without patterns")
    return tuple(f.rstrip("/") + "/" for f in folders)


def regular(root, name):
    path = root / name
    return path.is_file() and path.resolve() == path


def workspace_of(name):
    """The Cargo workspace that a path is an input of, as Clippy sees it. The benchmark's projects are not in one."""
    source = name.endswith(".rs") or Path(name).name in ("Cargo.toml", "Cargo.lock", "clippy.toml", ".clippy.toml")
    if source and name.startswith(ENGINE_PREFIXES):
        return "engine"
    if source and name.startswith("lib/") and not name.startswith("lib/benchmark/"):
        return "lib"
    return None


def select(root, paths, changed, base, only):
    """Keep both sides of Rust moves. A deleted Python or TOML file has no current bytes."""
    @cache
    def manifest(folder):
        # A missing workspace still selects a target. Execution must report
        # the missing manifest instead of quietly dropping deleted sources.
        if folder == "engine" and (workspace := engine_workspace(root)):
            folder = workspace.relative_to(root).as_posix()
        return folder + "/Cargo.toml"

    named = set()
    if changed or base is not None:
        names = changes(root, base)
        if "ruff.toml" in names and only in (None, "python"):
            names.update(name for name in tracked(root) if name.endswith((".py", ".pyi")))
        if CLIPPY in names and only in (None, "rust"):
            names.update((manifest("engine"), manifest("lib")))
    elif paths:
        names, folders = set(), []
        for raw in paths:
            path = Path(raw)
            if not raw or path.is_absolute() or ".." in path.parts or (root / path).resolve() != root / path:
                raise ValueError(f"expected a repository path without symlinks: {raw!r}")
            if (root / path).is_dir():
                folders.append(path)
            elif (root / path).is_file():
                names.add(path.as_posix())
                named.add(path.as_posix())
            else:
                raise ValueError(f"no such file or folder: {raw!r}")
        if folders:
            names.update(p for p in tracked(root) if any(Path(p).is_relative_to(f) for f in folders))
    else:
        names = tracked(root)

    targets = {lang: set() for lang in LANGUAGES if only in (None, lang)}
    skipped = []
    excluded = left_out(root) if "python" in targets else ()
    for name in sorted(names):
        if name.startswith(RECORDS):
            continue
        if name.endswith((".py", ".pyi")):
            if name.startswith(excluded) and name not in named:
                continue
            lang = "python"
        elif name.endswith(".toml"):
            lang = "toml"
        else:
            lang = None
        if lang in targets:
            if regular(root, name):
                targets[lang].add(name)
            else:
                skipped.append(name)
        if "rust" in targets:
            if folder := workspace_of(name):
                targets["rust"].add(manifest(folder))
            elif name.endswith(".rs"):
                skipped.append(name)
    return {k: sorted(v) for k, v in targets.items() if v}, skipped


def diagnostic(path, line, column, rule, message, level):
    return dict(path=path, line=line, column=column, rule=rule, message=message, level=level)


def relative(root, filename):
    path = Path(filename)
    return path.relative_to(root).as_posix() if path.is_absolute() and path.is_relative_to(root) else filename


def ruff_output(root, output):
    rows = json.loads(output)
    if not isinstance(rows, list):
        raise ValueError("expected an array of Ruff diagnostics")
    return [diagnostic(relative(root, row["filename"]), row["location"]["row"], row["location"]["column"],
                       row["code"] or "syntax", row["message"], "warning") for row in rows]


def command_labels(source):
    """Factory uses quoted argument annotations as help text. Ruff reads them as Python types."""
    tree = ast.parse(source)
    lines = source.splitlines()
    labels = []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef) or not any(
            isinstance(d, ast.Call) and ast.unparse(d.func) in ("command", "run.command")
            for d in fn.decorator_list
        ):
            continue
        for arg in ast.iter_child_nodes(fn.args):
            label = arg.annotation if isinstance(arg, ast.arg) else None
            if isinstance(label, ast.Constant) and isinstance(label.value, str) and label.lineno == label.end_lineno:
                # AST columns are UTF-8 byte offsets. Ruff reports Unicode character positions.
                line = lines[label.lineno - 1]
                start = len(line[:label.col_offset].decode()) + 1
                end = len(line[:label.end_col_offset].decode())
                labels.append((label.lineno, start, end))
    return labels


def without_labels(rows, read):
    spans = {}
    for row in rows:
        path = row["path"]
        if row["rule"] in ("F821", "F722") and (path.startswith(("factory/commands/", "build/commands/")) or path == "factory/test_run.py"):
            if path not in spans:
                try:
                    spans[path] = command_labels(read(path))
                except (SyntaxError, UnicodeError):
                    spans[path] = []
            if any(row["line"] == line and start <= row["column"] <= end for line, start, end in spans[path]):
                continue
        yield row


def cargo_location(root, workspace, primary, target):
    """Keep a workspace primary, otherwise prefer the outermost repository macro invocation."""
    def source(name):
        # Cargo paths are relative to its workspace. Normalize .. without consulting the filesystem.
        return Path(os.path.normpath(workspace / name))

    chosen = primary
    path = source(primary.get("file_name") or target["src_path"])
    if not path.is_relative_to(workspace):
        span = primary
        while isinstance(expansion := span.get("expansion"), dict):
            span = expansion.get("span")
            if not isinstance(span, dict):
                break
            name = span.get("file_name")
            if not isinstance(name, str) or not name or name.startswith("<"):
                continue
            caller = source(name)
            if caller.is_relative_to(root) and span.get("line_start") and span.get("column_start"):
                path, chosen = caller, span
    return relative(root, str(path)), chosen.get("line_start"), chosen.get("column_start")


def cargo_output(root, manifest, output):
    """Consume Cargo's JSON messages. A truncated stream cannot establish a clean build."""
    findings = []
    complete = False
    workspace = root / Path(manifest).parent
    for line in output.splitlines():
        row = json.loads(line)
        if row["reason"] == "build-finished":
            complete = row["success"] is True
        if row["reason"] != "compiler-message":
            continue
        message = row["message"]
        if message["level"] not in ("error", "warning"):
            continue
        span = next((s for s in message["spans"] if s["is_primary"]), {})
        path, line_no, column = cargo_location(root, workspace, span, row.get("target", {}))
        findings.append(diagnostic(path, line_no, column,
                                   (message.get("code") or {}).get("code") or "rustc",
                                   message["message"], message["level"]))
    # Building a library as both a test and an ordinary target can repeat the same warning.
    return list({tuple(d.values()): d for d in findings}.values()), complete


def toml_findings(path, data):
    try:
        tomllib.loads(data.decode("utf-8"))
    except UnicodeDecodeError as error:
        return [diagnostic(path, None, None, "TOML", f"invalid UTF-8 at byte {error.start}", "error")]
    except tomllib.TOMLDecodeError as error:
        # Python 3.11–3.13 carry the position only in the text.
        location = re.search(r" \(at line (\d+), column (\d+)\)$", str(error))
        line, col = map(int, location.groups()) if location else (getattr(error, "lineno", None), getattr(error, "colno", None))
        return [diagnostic(path, line, col, "TOML", getattr(error, "msg", str(error)), "error")]
    return []


def interpret(root, language, name, status, output, error):
    """The exit code and the diagnostics have to agree before a target counts as checked."""
    if language == "python":
        if status not in (0, 1):
            return [], f"Ruff exited {status}: {error.strip()[:500]}"
        rows = ruff_output(root, output)
        if bool(rows) != bool(status):
            return rows, "Ruff exit and diagnostic count disagree"
    else:
        rows, complete = cargo_output(root, name, output)
        if status or not complete:
            return rows, f"Clippy incomplete (exit {status}): {error.strip()[-500:]}"
    return rows, None


def invoke(root, command):
    return subprocess.run(command, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          env={**os.environ, **toolchains.OFFLINE})


def run(root, paths=(), *, changed=False, base=None, only=None, dry_run=False):
    if base is not None and not base.strip():
        raise ValueError("give a revision to --from")
    if only is not None and only not in LANGUAGES:
        raise ValueError("--only expects python, toml or rust")
    if paths and (changed or base is not None):
        raise ValueError("choose paths or --changed/--from")
    root = root.resolve()
    targets, skipped = select(root, paths, changed, base, only)
    if paths and not targets:
        raise ValueError("no supported sources in the requested scope")
    checks = []
    for language, selected in targets.items():
        # Bounded argument lists for Ruff, one workspace at a time for Cargo.
        size = {"python": 128, "toml": 1, "rust": 1}[language]
        check = dict(language=language, targets=selected, checked=0, findings=[], problems=[])
        checks.append(check)
        if dry_run:
            continue
        if language == "python":
            try:
                if not regular(root, "ruff.toml"):
                    raise OSError("missing regular ruff.toml at the repository root")
                ruff = toolchains.ruff(root)
                check["findings"].extend(stale_paths(root))
            except (OSError, ValueError) as exc:
                check["problems"].append(dict(path="ruff", reason=str(exc)))
                continue
        for first in range(0, len(selected), size):
            batch = selected[first:first + size]
            name = batch[0]
            try:
                if language == "rust":
                    allow, kept = clippy_settings(root)
                if language == "toml":
                    rows = toml_findings(name, (root / name).read_bytes())
                    if name == toolchains.MANIFEST and not rows:
                        try:
                            toolchains.read(root)
                        except ValueError as error:
                            rows.append(diagnostic(name, None, None, "toolchains", str(error), "error"))
                else:
                    if language == "python":
                        command = [ruff, "check", "--config", "ruff.toml", "--no-cache", "--no-fix",
                                   "--output-format=json", "--", *batch]
                    else:
                        if not regular(root, name):
                            raise OSError(f"missing regular manifest {name}")
                        # Collect even deny-by-default lint diagnostics across every target.
                        # Factory reports them as findings. Compilation errors still stop the check.
                        command = ["cargo", "clippy", "--manifest-path", name, "--workspace", "--all-targets",
                                   "--locked", "--offline", "--no-deps", "--message-format=json",
                                   "--", "--cap-lints=warn", *(f"-Aclippy::{rule}" for rule in allow)]
                    proc = invoke(root, command)
                    rows, problem = interpret(root, language, name, proc.returncode, proc.stdout, proc.stderr)
                    if language == "python" and not problem:
                        if any(row["path"] not in batch for row in rows):
                            raise ValueError("Ruff returned diagnostics for a file outside the selection")
                        filtered = list(without_labels(rows, lambda path: (root / path).read_bytes()))
                        check["commandLabels"] = check.get("commandLabels", 0) + len(rows) - len(filtered)
                        rows = filtered
                    if language == "rust" and not problem:
                        found = len(rows)
                        rows = without_kept(rows, kept, workspace_of(name))
                        check["kept"] = check.get("kept", 0) + found - sum(row["path"] != CLIPPY for row in rows)
                    if problem:
                        check["findings"].extend(rows)
                        raise ValueError(problem)
                check["findings"].extend(rows)
                check["checked"] += len(batch)
            except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
                check["problems"].append(dict(path=name, reason=str(exc)))
                if language == "python":
                    break
    state = ("preview" if dry_run else "incomplete" if any(c["problems"] for c in checks)
             else "findings" if any(c["findings"] for c in checks) else "clean" if checks else "empty")
    return dict(schema="factory-lint/v1", state=state, checks=checks, skipped=skipped)
