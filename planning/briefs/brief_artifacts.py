"""Optional, digest-bound supporting files for a durable brief.

Only an enabled definition names its inputs. Never discover files beside an
admitted brief at dispatch. The writer's retained brief and a worker checkout
are different directories, so the instructions use a repository-relative path.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import stat
import tempfile

import git_objects
from factory.base import brief_paths
from factory.briefs.queue_settings import Problem
from factory.briefs.run_record import NAME

BASE = brief_paths.ARTIFACTS[0]
START = "<!-- brief-artifacts:start -->"
END = "<!-- brief-artifacts:end -->"


def _path(name):
    # Relative names only, including in a document imported from another machine.
    if not isinstance(name, str) or any(
        not re.fullmatch(r"[\w][\w .+-]*", part) or part.endswith((" ", ".", ".intake.md"))
        for part in name.split("/")
    ):
        raise Problem("unsafe brief artifact path")
    return name


def validate(metadata):
    if not isinstance(metadata, dict) or type(metadata.get("enabled")) is not bool:
        raise Problem("artifacts.enabled must be a boolean")
    if not metadata["enabled"]:
        if set(metadata) != {"enabled"}:
            raise Problem("disabled artifacts cannot include guidance, paths or hashes")
        return
    if set(metadata) != {"enabled", "router", "text", "pins"}:
        raise Problem("enabled artifacts require router, text and pins")
    router, text, pins = metadata["router"], metadata["text"], metadata["pins"]
    if not isinstance(router, str) or not any(re.fullmatch(rf"{base}/{NAME.pattern}/README\.md", router)
                                               for base in brief_paths.ARTIFACTS):
        raise Problem("invalid brief artifact router")
    if not isinstance(text, str) or any(token in text for token in ("\0", START, END, "<!-- durable-brief:")):
        raise Problem("invalid brief artifact guidance")
    if not isinstance(pins, dict) or "README.md" not in pins:
        raise Problem("the artifact router must have a digest")
    for name, digest in pins.items():
        _path(name)
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise Problem(f"invalid artifact digest for {name}")


def strip_section(body: str) -> str:
    if START not in body and END not in body:
        return body
    before, _, tail = body.partition(START)
    if body.count(START) != 1 or body.count(END) != 1 or END not in tail:
        raise Problem("malformed brief artifact section")
    return before.rstrip("\n") + "\n" + tail.partition(END)[2].lstrip("\n")


def with_section(body: str, metadata: dict | None) -> str:
    clean = strip_section(body)
    if metadata is None:
        return clean
    validate(metadata)
    if not metadata["enabled"]:
        return clean
    text = metadata["text"].strip()
    return (clean.rstrip("\n") + "\n\n" + START + "\n## Attached artifacts\n\n"
            f"Read `{metadata['router']}` from the repository root for the supporting files.\n"
            + (f"\n{text}\n" if text else "") + END + "\n")


def _source(source):
    return Path(source).with_suffix(".artifacts")


def _directory(folder):
    if folder.resolve() != folder.absolute():
        raise Problem("link or traversal in brief artifact folder")
    if not folder.is_dir():
        raise Problem(f"missing brief artifact folder {folder.name}")


def _files(folder, *, generate=False):
    _directory(folder)
    from checkpoint import MAX_BLOB

    def failed(exc):
        raise Problem(f"cannot read brief artifact folder: {exc}") from None

    names = []
    # Do not follow a link or silently skip an unreadable directory. Read at
    # most one publishable blob at a time, even if the file is growing.
    for here, dirs, files, fd in os.fwalk(folder, onerror=failed):
        prefix = Path(here).relative_to(folder)
        dirs.sort()
        for child in dirs:
            name = _path((prefix / child).as_posix())
            if name == "README.md" or not stat.S_ISDIR(os.stat(child, dir_fd=fd, follow_symlinks=False).st_mode):
                raise Problem(f"invalid directory or link in brief artifacts: {name}")
        for child in sorted(files):
            name = _path((prefix / child).as_posix())
            st = os.stat(child, dir_fd=fd, follow_symlinks=False)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                raise Problem(f"artifact must be a regular, unlinked file: {name}")
            if st.st_size > MAX_BLOB:
                raise Problem(f"brief artifact exceeds the checkpoint limit of {MAX_BLOB} bytes: {name}")
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(child, flags, dir_fd=fd), "rb") as stream:
                if not os.path.samestat(st, os.fstat(stream.fileno())):
                    raise Problem(f"artifact changed while opening {name}")
                data = stream.read(st.st_size + 1)
                if len(data) != st.st_size or st.st_ctime_ns != os.fstat(stream.fileno()).st_ctime_ns:
                    raise Problem(f"artifact changed while reading {name}")
            if name == "README.md":
                try:
                    if not data.decode("utf-8").strip():
                        raise Problem("artifact README.md cannot be empty")
                except UnicodeError:
                    raise Problem("artifact README.md must be UTF-8") from None
            names.append(name)
            yield name, data
    if generate and "README.md" not in names:
        if not names:
            raise Problem("enabled brief artifacts require files")
        listing = bytearray(b"# Supporting files\n\n")
        for name in sorted(names):
            listing.extend(f"- `{name}`\n".encode())
            if len(listing) > MAX_BLOB:
                raise Problem("generated artifact README.md exceeds the checkpoint limit")
        yield "README.md", bytes(listing)


def _digest(files):
    return {name: hashlib.sha256(data).hexdigest() for name, data in files}


def plan(source: Path, name: str, enabled: bool = False, text: str = "", *, base=BASE) -> dict:
    """Read-only admission preview. Ignore a disabled sibling directory completely."""
    if type(enabled) is not bool:
        raise Problem("artifacts.enabled must be a boolean")
    if not enabled:
        return {"enabled": False}
    if not NAME.fullmatch(name):
        raise Problem("invalid brief artifact owner")
    meta = {"enabled": True, "router": f"{base}/{name}/README.md", "text": text,
            "pins": _digest(_files(_source(source), generate=True))}
    validate(meta)
    return meta


def _git_files(root, revision, folder):
    from checkpoint import MAX_BLOB
    if not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", revision):
        raise Problem("brief artifact verification needs the pinned commit")
    listing = git_objects.git(root, "--no-replace-objects", "ls-tree", "-rzl", revision, "--", folder)
    if listing.returncode:
        raise Problem("cannot list brief artifacts at selected revision")
    prefix = folder + "/"
    names, objects = [], []
    for line in filter(None, listing.stdout.split(b"\0")):
        attr, path = line.split(b"\t", 1)
        mode, kind, oid, size = attr.split()
        if mode not in (b"100644", b"100755") or kind != b"blob":
            raise Problem("brief artifact tree contains a link or non-file")
        if int(size) > MAX_BLOB:
            raise Problem("brief artifact exceeds the checkpoint limit")
        rel = path.decode()
        if not rel.startswith(prefix):
            raise Problem("brief artifact tree path escapes its folder")
        names.append(_path(rel.removeprefix(prefix)))
        objects.append((oid.decode(), int(size)))
    if objects:
        for name, (_, _, data) in zip(names, git_objects.blobs(root, objects), strict=True):
            yield name, data


def check(root: Path, metadata: dict | None, *, revision: str | None = None) -> None:
    """Check either a worker's exact file set or the immutable admission tree."""
    if metadata is None:
        return
    validate(metadata)
    if not metadata["enabled"]:
        return
    folder = metadata["router"].rsplit("/", 1)[0]
    try:
        actual = _digest(_git_files(root, revision, folder) if revision is not None else _files(root / folder))
    except (RuntimeError, UnicodeError) as exc:
        raise Problem(f"cannot verify artifacts under {folder}: {exc}") from None
    if actual != metadata["pins"]:
        raise Problem(f"brief artifacts differ from the admitted inventory in {folder}")


def _install_files(files, root: Path, metadata: dict) -> list[str]:
    folder = Path(metadata["router"]).parent
    target = root / folder
    if target.resolve() != target.absolute():
        raise Problem("link or traversal in artifact destination")
    if not target.exists():
        # The workspace can be on a different filesystem from the inbox
        # or cache. Rename only a complete, verified directory into place.
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".pending-", dir=target.parent) as tmp:
            prepared = Path(tmp) / "files"
            for name, data in files:
                dest = prepared / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            if _digest(_files(prepared)) != metadata["pins"]:
                raise Problem("brief artifacts changed since preview")
            try:
                prepared.rename(target)
            except OSError:
                if not target.is_dir():
                    raise
                # A concurrent retry won. Check the winner's exact inventory.
    check(root, metadata)
    return [(folder / name).as_posix() for name in sorted(metadata["pins"])]


def stage(root: Path, source: Path, metadata: dict) -> list[str]:
    """Install the reviewed files once. Retrying cannot overwrite an existing folder."""
    validate(metadata)
    if not metadata["enabled"]:
        return []
    return _install_files(_files(_source(source), generate=True), root, metadata)


def install(staged: Path, root: Path, metadata: dict) -> list[str]:
    """Install previously staged, verified artifacts into ROOT, even across filesystems."""
    validate(metadata)
    if not metadata["enabled"]:
        return []
    folder = Path(metadata["router"]).parent
    check(staged, metadata)
    return _install_files(_files(staged / folder), root, metadata)


def reuse_existing(root: Path, name: str, text: str = "", *, base=BASE) -> dict:
    """Re-pin an already-committed artifact directory at its recorded location."""
    if base not in brief_paths.ARTIFACTS or not NAME.fullmatch(name):
        raise Problem("invalid brief artifact owner")
    folder = root / base / name
    meta = {"enabled": True, "router": f"{base}/{name}/README.md", "text": text,
            "pins": _digest(_files(folder, generate=False))}
    validate(meta)
    return meta
