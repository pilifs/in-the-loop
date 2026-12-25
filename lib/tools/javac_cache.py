#!/usr/bin/python3 -I
"""Reuse successful, silent Java fixture builds in the quick Rust check only.

Run as javac via a private directory on the integration binaries' PATH. A cache
miss always runs the actual command in its original directory, with its actual
destination. A damaged entry, ambiguous inputs or an unwritable cache cost time
only. No output from a failed compilation is reused.
"""
import base64
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

MAX_BYTES = 64 << 20
MAX_ENTRY = 2 << 20
OPTIONS = ("JDK_JAVAC_OPTIONS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH")
FLAGS = {"-proc:none", "-parameters", "-g", "-g:none", "-nowarn", "-implicit:none"}
VERSION = (["-version"], ["--version"])


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def compiler_id(exe):
    """Once per check. The launcher alone misses changes in the compiler modules."""
    home = exe.parent.parent
    return [str(exe), *(digest(p) for p in (exe, home / "release", home / "lib/modules", home / "lib/ct.sym"))]


def trim(folder):
    size = 0
    for path in sorted(folder.glob("*.entry"), key=lambda p: p.stat().st_mtime_ns, reverse=True):
        size += path.stat().st_size
        if size > MAX_BYTES:
            path.unlink(missing_ok=True)


@contextlib.contextmanager
def enabled(units):
    """Only the quick checker binaries see the shim. Cargo and the engine keep their original PATH."""
    if not units or os.environ.get("ITL_JAVAC_CACHE") == "0":
        yield units
        return
    env = units[0][3]
    exe = shutil.which("javac", path=env.get("PATH"))
    if not exe:
        yield units
        return
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop/javac-v1"
    with contextlib.ExitStack() as stack:
        try:
            exe = Path(exe).resolve(strict=True)
            tool = json.dumps(compiler_id(exe))
            cache.mkdir(mode=0o700, parents=True, exist_ok=True)
            folder = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=env.get("TMPDIR")))).resolve()
            (folder / "javac").symlink_to(Path(__file__).resolve())
        except OSError:
            yield units
            return
        extra = dict(ITL_JAVAC_STORE=str(cache.absolute()), ITL_JAVAC_TOOL=tool,
                     ITL_JAVAC_COUNTS=str(folder / "calls"),
                     PATH=str(folder) + os.pathsep + env.get("PATH", os.environ["PATH"]))
        # cold_factory_lookup locates the JDK itself through the javac executable.
        yield [(name, args, cwd, {**local, **extra} if name.startswith("lib/tests/")
                and name != "lib/tests/cold_factory_lookup.rs" else local) for name, args, cwd, local in units]
        with contextlib.suppress(OSError):
            trim(cache)
        with contextlib.suppress(OSError):
            counts = (folder / "calls").read_bytes()
            print(f"javac: {counts.count(b'h')} compilation hits, {counts.count(b'v')} version hits, "
                  f"{counts.count(b'c')} compiler calls")


def class_path(root, words=None):
    """With processing off, javac looks for classes and implicit sources here.

    Leave jars (including manifest Class-Path), linked directories and large trees to javac.
    With WORDS, those of the given sources, only folders they name count. javac opens a folder for a package,
    and each part of a package's name is a word in a source.
    """
    found = []

    def visit(folder):
        with os.scandir(folder) as children:
            for item in children:
                if item.is_dir():
                    if words and item.name.isascii() and item.name not in words:
                        continue
                    if item.is_symlink():
                        raise ValueError
                    visit(item.path)
                elif item.name.endswith((".class", ".java")):
                    if len(found) >= 2048 or not item.is_file():
                        raise ValueError
                    p = Path(item.path)
                    found.append((str(p.relative_to(root)), digest(p)))

    visit(root)
    return sorted(found)


def recipe(args, tool):
    """Return the key and output folder or raise ValueError to delegate unchanged."""
    if any(k in os.environ for k in OPTIONS):
        raise ValueError
    parts = [tool, [os.environ.get(k) for k in ("LANG", "LC_ALL", "LC_CTYPE", "LC_MESSAGES")]]
    dest = None
    if args in VERSION:
        parts.append(args)
    else:
        cp = None
        sources = 0
        words = {"java", "lang"}
        it = iter(args)
        for a in it:
            if a in FLAGS:
                parts.append(a)
            elif a == "-d" and dest is None:
                dest = Path(next(it))
            elif a in ("-cp", "-classpath", "--class-path") and cp is None:
                cp = next(it)
            elif a == "--release":
                release = next(it)
                if not release.isdecimal():
                    raise ValueError
                parts.append((a, release))
            elif a == "-encoding" and next(it).upper() == "UTF-8":
                parts.append(a)
            elif a.endswith(".java") and not a.startswith(("@", "-")):
                p = Path(a)
                if not p.is_file() or p.name == "module-info.java":
                    raise ValueError
                text = p.read_bytes()
                parts.append(("source", p.name, hashlib.sha256(text).hexdigest()))
                sources += 1
                # Unicode escapes and characters Java ignores inside an identifier
                # can spell a package name differently from its source bytes.
                if b"\\u" in text or re.search(rb"[^ -~\t\r\n\f]", text):
                    words = None
                elif words is not None:
                    words.update(w.decode() for w in re.findall(rb"[\w$]+", text))
            else:
                raise ValueError
        if not sources or dest is None or "-proc:none" not in parts:
            raise ValueError
        # The summaries control compares two *independent* compilations.
        if dest.parts[-3:] in (("summaries", "same-a", "classes"), ("summaries", "same-b", "classes")):
            raise ValueError
        paths = [Path.cwd()] if cp is None else [Path(p or ".") for p in cp.split(os.pathsep)]
        # Only narrow an implicit search. Once javac can read any other class
        # or source, that file can name more packages, so include the full tree.
        if cp is None and words and not class_path(paths[0], words):
            found = [[]]
        else:
            found = [class_path(p) for p in paths]
        # A source beside a class can win or lose on mtime alone, also in another entry.
        names = {name for entry in found for name, _ in entry}
        if any(name.endswith(".java") and name[:-5] + ".class" in names for name in names):
            raise ValueError
        parts.append(("classpath", found))
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest(), dest


def pack(key, dest, result):
    if dest is None:
        files = {}
    else:
        if result.stdout or result.stderr:
            return None
        files = {p.relative_to(dest).as_posix(): base64.b64encode(p.read_bytes()).decode()
                 for p in dest.rglob("*.class") if p.is_file() and not p.is_symlink()}
        if not files:
            return None
    data = json.dumps([files, result.stdout.hex(), result.stderr.hex()]).encode()
    return hashlib.sha256(key.encode() + data).digest() + data


def restore(path, key, dest):
    with path.open("rb") as f:
        record = f.read(MAX_ENTRY + 1)
    data = record[32:]
    if len(record) > MAX_ENTRY or hashlib.sha256(key.encode() + data).digest() != record[:32]:
        raise ValueError
    files, out, err = json.loads(data)
    if (dest is None) != (not files):
        raise ValueError
    for name in files:
        if Path(name).is_absolute() or ".." in Path(name).parts or not name.endswith(".class"):
            raise ValueError
    for name, payload in files.items():
        output = dest / name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(base64.b64decode(payload, validate=True))
    sys.stdout.buffer.write(bytes.fromhex(out))
    sys.stderr.buffer.write(bytes.fromhex(err))


def note(kind):
    with contextlib.suppress(OSError):
        with open(os.environ["ITL_JAVAC_COUNTS"], "ab") as calls:
            calls.write(kind)


def main(args):
    tool = json.loads(os.environ["ITL_JAVAC_TOOL"])
    command = [tool[0], *args]
    try:
        key, dest = recipe(args, tool)
        # Existing class files might have come from another compilation.
        if dest is not None and dest.exists():
            if not dest.is_dir() or any(p.is_symlink() or (not p.is_dir() and p.suffix != ".java")
                                         for p in dest.rglob("*")):
                raise ValueError
    except (ValueError, StopIteration, OSError):
        note(b"c")
        os.execv(command[0], command)
    folder = Path(os.environ["ITL_JAVAC_STORE"])
    path = folder / (key + ".entry")
    try:
        restore(path, key, dest)
        note(b"v" if dest is None else b"h")
        return 0
    except (ValueError, OSError):
        pass
    note(b"c")
    result = subprocess.run(command, capture_output=True)
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    if result.returncode == 0:
        with contextlib.suppress(OSError, ValueError, StopIteration):
            data = pack(key, dest, result)
            if data and len(data) <= MAX_ENTRY and recipe(args, tool)[0] == key:
                with tempfile.TemporaryDirectory(dir=folder) as tmp:
                    file = Path(tmp) / "new"
                    file.write_bytes(data)
                    os.replace(file, path)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
