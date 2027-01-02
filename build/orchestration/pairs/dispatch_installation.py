"""Production trust comes from an administrator-owned installation, never a checkout."""
from __future__ import annotations

import os
from pathlib import Path
import pwd
import stat
import subprocess
import sys
import zipfile

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import decode, identity, require
from factory.services.dispatch_clients import Programs
from factory.services.dispatch_files import Vault, read_file

INSTALL = Path("/usr/local/lib/itl-pairs")
COMMAND = INSTALL / "dispatch"
OFF = "live dispatch is off"
MODULE = "build/orchestration/pairs/dispatch_installation.py"


def reader_owner():
    """Some clients map only the caller. Host root then appears as the kernel overflow UID."""
    from factory.base import person
    if sys.argv[1:2] not in (["read"], ["ack"], ["wait"], ["inbox"], ["status"]) or not person.in_agent_session():
        return 0
    uid = os.getuid()
    mapping = Path("/proc/self/uid_map").read_text().split()
    if uid and len(mapping) == 3 and mapping[0] == str(uid) and mapping[2] == "1":
        owner = int(Path("/proc/sys/kernel/overflowuid").read_text())
        require(owner > 0 and owner != uid, OFF)
        return owner
    return 0


def protected(path):
    """Every directory, including the parent of the installation, must be protected."""
    try:
        owner = reader_owner()
        for node in (*reversed(path.parents), path):
            if owner and node == Path("/"):
                continue  # Synthetic sandbox root. Check /usr and every entry below it.
            meta = node.lstat()
            kind = stat.S_ISREG if node == path else stat.S_ISDIR
            require(kind(meta.st_mode) and meta.st_uid == owner and not meta.st_mode & 0o022, OFF)
            if owner:
                require(not os.access(node, os.W_OK), OFF)
        require(meta.st_nlink == 1, OFF)
    except OSError:
        raise Problem(OFF) from None
    return path


def public_pin():
    require(Path(__file__) == COMMAND / MODULE and sys.argv[0] == str(COMMAND)
            and sys.flags.isolated and sys.flags.no_site, OFF)
    protected(COMMAND)
    protected(INSTALL / "itl")
    parts = read_file(protected(INSTALL / "operator.pub"), 2048).split()
    require(len(parts) >= 2, OFF)
    return b" ".join(parts[:2]).decode("ascii")


def scope(public):
    # Removing this file blocks even approved messages. A fresh value when enabling
    # again keeps the old approvals out of the new installation.
    epoch = read_file(protected(INSTALL / "enabled"), 65).decode("ascii").removesuffix("\n")
    return key(["pairs-dispatch", public, identity(epoch)])


def enabled(verifier, expected):
    require(not verifier.rehearsal and public_pin() == verifier.public and scope(verifier.public) == expected, OFF)


def home():
    require(os.getuid() != 0, "run the dispatcher as the operator, never as root")
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def journal_reply(result):
    # Older ITL binaries and actual damage can produce the same diagnostic.
    # Do not relay paths, packet contents or the raw journal error to an agent.
    if result.returncode and b"damaged journal" in result.stderr:
        raise Problem("ITL reports a damaged journal. The protected ITL copy may be older than the journal. "
                      "Check step 2 of the switch-on guide before retrying.")
    return result.returncode, result.stdout, result.stderr.decode()


def installed():
    from factory.services.dispatch_signing import Verifier
    from factory.services.pair_dispatch import Dispatch
    verifier = Verifier(public_pin(), False)
    selected = scope(verifier.public)
    user = home()
    root = user / "code/in-the-loop"
    state = user / ".local/state"
    env = dict(HOME=str(user), PATH="/usr/bin:/bin", XDG_STATE_HOME=str(state), ITL_HOOKS="off")

    def trusted(args, text, directory, timeout):
        enabled(verifier, selected)
        result = subprocess.run(args, cwd=root, env=env, input=text, capture_output=True, timeout=timeout)
        return journal_reply(result)

    work = itl.Work(root, program=str(INSTALL / "itl"), by=itl.service("pairs-dispatch"), run=trusted, timeout=5)
    require((root / ".git/itl").is_dir(), "the Pairs repository is not visible")
    service = Dispatch(work, Vault(root / ".git/itl/dispatch"), selected, verifier)
    service.programs = Programs(selected, verifier)
    return service


def connect():
    """Only the fixed executable can use the shared journal. A trial has no live fallback."""
    if Path(__file__) == COMMAND / MODULE:
        return installed()
    from factory.services.dispatch_lab import connect as rehearsal
    from factory.services.queue_installation import ENROLLMENT, connect as queue_trial
    service = rehearsal()
    archive = service.vault.folder.parent / "dispatch"
    if Path(__file__) == archive / MODULE:
        with zipfile.ZipFile(archive) as bundle:
            if "trial.json" in bundle.namelist():
                trial = decode(bundle.read("trial.json"))
                require(trial["scope"] == service.scope and trial["public"] == service.verifier.public,
                        "wrong trial location or signer")
                if "queue" in trial:
                    return queue_trial(service, trial)
                service.programs = Programs(service.scope, service.verifier,
                                            frozenset(tuple(row) for row in trial["sessions"]))
    require(service.work.value(ENROLLMENT) == (None, 0), "missing the enrolled queue reader")
    return service
