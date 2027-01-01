"""Keep a person's machine-local source decisions and their public history separate.

The atomic replacement of the machine file puts both the new permissions and
their pending record on disk. Only a person command drains those records, in
order. Neither a question nor a call to the commit writer holds the file lock.
"""
from __future__ import annotations

import copy
import datetime as dt
import getpass
import importlib
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

from factory.base.places import watcher_root
from factory.base.problem import Problem
from factory.base.refs import LINE

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/


class _Tool:
    """A module of llm-dlc/tools, loaded when a person's decision first needs it: the runner also works in a checkout without them."""

    def __init__(self, name):
        self.name = name

    def __getattr__(self, attribute):
        folder = str(CHECKOUT / "llm-dlc/tools")
        if folder not in sys.path:
            sys.path.append(folder)
        return getattr(importlib.import_module(self.name), attribute)


git_objects, immutable, run_common = map(_Tool, ("git_objects", "immutable", "run_common"))


LOCAL = "itl-fetch-sources/v1"
PUBLIC = "itl-source-decisions/v1"
FOLDER = "verification/source-grants"
PERSON = "a person, at their own terminal"
MASK = "[private source]"
RETRY = "python3 jobs/pipeline.py sources allow --record-only"


def read(path):
    """Writers must distinguish a missing file from an unreadable one."""
    if path.is_symlink():
        raise ValueError("cannot replace a link to the source grants file")
    try:
        doc = json.loads(path.read_bytes())
    except FileNotFoundError:
        return {"schema": LOCAL, "allowed": []}
    if not isinstance(doc, dict) or doc.get("schema") != LOCAL or "allowed" not in doc:
        raise ValueError("unknown source grants file")
    for name, keys in (("allowed", ("url",)), ("replaced", ("dead", "standIn"))):
        rows = doc.get(name, [])
        if not isinstance(rows, list) or not all(isinstance(row, dict) and all(
                isinstance(row.get(k), str) and row[k] for k in keys) for row in rows):
            raise ValueError(f"invalid {name} in source grants file")
    if "history" in doc:
        history = doc["history"]
        if (not isinstance(history, dict) or type(history.get("sequence")) is not int or history["sequence"] < 0
                or not isinstance(history.get("pending"), list) or not isinstance(history.get("earlier"), list)
                or not all(isinstance(e, dict) and ("url" in e or "dead" in e and "standIn" in e)
                           for e in history["earlier"])):
            raise ValueError("invalid source decision history")
    return doc


def identity(event):
    """Bind a retry to the approved public bytes. No private name or URL enters the digest."""
    return immutable.digest(immutable.encoded({k: v for k, v in event.items() if k != "id"}))


def locked(path):
    return immutable.publication_lock(path.parent / (path.name + ".lock"))


def save(path, doc):
    """Replace one complete snapshot under locked(path), including its pending records."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        partial = Path(out.name)
        try:
            out.write((json.dumps(doc, indent=2) + "\n").encode())
            out.flush()
            os.fsync(out.fileno())
            os.replace(partial, path)
        finally:
            partial.unlink(missing_ok=True)
    directory = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def apply(doc, entry):
    """Apply one decision to a proposed snapshot. Repeating it is harmless."""
    if "url" in entry:
        if any(row["url"] == entry["url"] for row in doc["allowed"]):
            return False
        doc["allowed"].append(entry)
    else:
        old = doc.get("replaced", [])
        if any(all(row.get(k) == entry[k] for k in ("dead", "standIn", "reason")) for row in old):
            return False
        doc["replaced"] = [row for row in old if row["dead"] != entry["dead"]] + [entry]
    return True


def local_entry(path, entry):
    """Low-level v1 file operation for callers preparing an old grants file."""
    with locked(path):
        doc = read(path)
        if not apply(doc, entry):
            return None
        if "history" in doc:
            raise ValueError("use a person command to change recorded source grants")
        save(path, doc)
        return entry


def private_text(root):
    """Catch known identifiers. Only the person can judge arbitrary prose."""
    name = git_objects.git(root, "config", "--get", "user.name").stdout.decode(errors="replace").strip()
    host = socket.gethostname()
    names = {name, getpass.getuser(), host, host.split(".")[0], *name.split()}
    words = "|".join(re.escape(n) for n in names if n)
    return re.compile(r"(?<!\w)(?:" + words + r")(?!\w)|" + re.escape(str(Path.home())) +
                      r"|[/\\](?:home|users|root)[/\\]|~[/\\]|file:|[\w.+-]+@[\w.-]+"
                      r"|\b[\w.-]+\.(?:localhost|local|internal|lan|home|home\.arpa|localdomain|corp)\b", re.I)


def public_url(url, private, local):
    if not isinstance(url, str):
        raise ValueError("invalid source URL in an earlier decision")
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().rstrip(".")
    if (parts.scheme not in ("https", "http") or parts.username is not None or parts.query or parts.fragment
            or private.search(unquote(url)) or host in local or "." not in host):
        return MASK
    try:
        if not ipaddress.ip_address(host).is_global:
            return MASK
    except ValueError:
        if re.fullmatch(r"[\d.]+", host):
            return MASK
    return url


def check_reason(reason, private, local):
    """A citation can have an issue number in a query or a fragment. Check its destination separately."""
    text = unquote(reason)
    if match := private.search(text):
        raise ValueError(f"please reword --reason for publication. It contains a private name or path ({match[0]!r})")
    for link in re.findall(r"https?://[^\s]+", text, re.I):
        parts = urlsplit(link)
        if public_url(parts._replace(query="", fragment="").geturl(), private, local) == MASK:
            raise ValueError(f"please remove the private address of {parts.hostname!r} from --reason")
    for value in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text):
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            continue
        if not address.is_global:
            raise ValueError(f"please remove the private address {value!r} from --reason")


def public(row, private, local, *, earlier=False):
    """Select fields explicitly, including for grants made before there was a public record."""
    keys = ("url",) if "url" in row else ("dead", "standIn")
    addresses = {key: public_url(row[key], private, local) for key in keys}
    if row.get("at") is not None and not isinstance(row["at"], str):
        raise ValueError("invalid source decision date")
    when = dt.datetime.fromisoformat(row["at"]).isoformat() if row.get("at") else None
    decision = {"action": "allow" if "url" in row else "replace", **addresses, "at": when}
    if earlier:
        return dict(decision, origin="earlier machine entry", reason=None)
    reason = row.get("reason")
    if reason:
        check_reason(reason, private, local)
    return dict(decision, reason=reason)


def confirm(rows, question):
    print("For the public history on develop. Check for names, private addresses and paths.")
    for row in rows:
        print(json.dumps(row))
    return input(question + " [y/N] ").strip().lower() in ("y", "yes")


def prepare(root, path, request, local):
    """Ask outside the lock. If another command got there first, reconsider its exact snapshot."""
    private = private_text(root)
    while True:
        before = read(path)
        doc = copy.deepcopy(before)
        history = doc.setdefault("history", {"sequence": 0, "pending": [], "earlier": doc["allowed"] + doc.get("replaced", [])})
        history["earlier"] = [public(r, private, local, earlier=True) for r in history["earlier"]]
        changed = [row for row in request if apply(doc, row)]
        rows = [public(row, private, local) for row in changed]
        if rows and not confirm(rows, "Save these decisions locally and commit this public record?"):
            raise Problem("cancelled before saving any source decision")
        if history["earlier"] and confirm(history["earlier"], "Include earlier entries without their reasons?"):
            rows = history["earlier"] + rows
            history["earlier"] = []
        if rows:
            history["sequence"] += 1
            event = {"schema": PUBLIC, "by": PERSON, "scope": "machine-local", "sequence": history["sequence"],
                     "recordedAt": dt.datetime.now(dt.timezone.utc).isoformat(), "decisions": rows}
            history["pending"].append(dict(event, id=identity(event)))
        with locked(path):
            if read(path) != before:
                continue
            if rows:
                save(path, doc)
            return changed, history["pending"]


def relative(event):
    if not isinstance(event, dict) or not isinstance(event.get("id"), str) or not re.fullmatch("[0-9a-f]{64}", event["id"]):
        return "damaged source record"
    return f"{FOLDER}/{event['id']}.json"


def outstanding(path):
    """The listing runs in agent sessions too. It must never drain the queue."""
    if path is None:
        return []
    try:
        doc = read(path)
    except (OSError, ValueError):
        return [{"record": "unreadable grants file", "next": "Check the machine file before recording decisions."}]
    history = doc.get("history", {})
    due = [relative(event) for event in history.get("pending", [])]
    if history.get("earlier") or not history and (doc["allowed"] or doc.get("replaced")):
        due.append("earlier entries awaiting review")
    return [{"record": name, "next": f"A person can run `{RETRY}`."} for name in due]


def on_line(root, rev, rel, data):
    """Distinguish absence from a failed read and from different bytes at this identity."""
    result = git_objects.git(root, "--no-replace-objects", "ls-tree", "-z", rev, "--", rel)
    if result.returncode:
        raise Problem(f"cannot read {rev} for source decisions. Check that the commit writer is configured")
    if not result.stdout:
        return False
    mode, kind, oid = result.stdout.partition(b"\t")[0].decode().split()
    if mode != "100644" or kind != "blob" or oid != git_objects.git_blob_id(data, len(oid)):
        raise Problem(f"different contents already recorded at {rel}")
    return True


def commit(root, rel):
    command = [sys.executable, str(root / "llm-dlc/tools/sync.py"), "commit", "--only", rel,
               "-m", "Record machine-local source decisions",
               "-m", "Keep the person's approved history on the line. Only the machine's settings authorize fetches."]
    # An interrupt can reach both processes during admission. Wait before
    # deciding whether the checkout still contains an uncommitted file.
    with subprocess.Popen(command, cwd=root, stdin=subprocess.DEVNULL) as writer:
        try:
            return writer.wait()
        except KeyboardInterrupt:
            writer.wait()
            raise


def record(root, event):
    """Reconcile a lost acknowledgement against the canonical line, never a private candidate."""
    if not isinstance(event, dict) or event.get("schema") != PUBLIC or event.get("id") != identity(event):
        raise ValueError("damaged pending source decision")
    root = watcher_root(root)
    if not (root / ".jj").exists():
        raise Problem("this checkout has no jj workspace for the commit writer")
    rel = relative(event)
    target = root / rel
    data = (json.dumps(event, indent=2) + "\n").encode()
    if on_line(root, LINE, rel, data):
        return
    if target.resolve() != target or target.exists() and (not target.is_file() or target.read_bytes() != data):
        raise Problem(f"unrelated working copy changes at {rel}")
    created = immutable.publish(target, data)
    try:
        status = commit(root, rel)
    finally:
        admitted = on_line(root, LINE, rel, data)
        if (not admitted and created and not any(on_line(root, p, rel, data) for p in run_common.working_parents(root))
                and target.is_file() and not target.is_symlink() and target.read_bytes() == data):
            target.unlink()
    if not admitted:
        raise Problem(f"writer exited {status} without recording {rel} on the line")


def flush(root, path, pending):
    """Try each immutable record in order. A refusal belongs to that record alone."""
    failures = []
    for event in pending:
        try:
            record(root, event)
            with locked(path):
                doc = read(path)
                waiting = doc.get("history", {}).get("pending", [])
                if event in waiting:
                    waiting.remove(event)
                    save(path, doc)
            print(f"recorded {relative(event)} on the line")
        except (OSError, ValueError, Problem, subprocess.SubprocessError) as error:
            failures.append(f"{relative(event)} ({error})")
    if failures:
        raise Problem("\n".join(failures))
