"""Detached approval. Only the foreground operator adapter ever starts a signer."""
from dataclasses import dataclass
from pathlib import Path
import os
import re
import subprocess
import tempfile

from factory.base import person
from factory.base.problem import Problem
from factory.rules.pair_dispatch import canonical, decode, require

KEYGEN = "/usr/bin/ssh-keygen"
DOMAIN = "itl-pairs-message-v1"
TRIAL = "itl-pairs-rehearsal-v1"
MAX_SIGNATURE = 4096


def terminal():
    require(person.at_terminal() and person.actor() == {"kind": "person", "known": "terminal"},
            "only a person at their own terminal can confirm")


def check_agent(public):
    """Only the operator checks whether this public key is already available unattended."""
    terminal()
    socket = os.environ.get("SSH_AUTH_SOCK")
    if not socket:
        return
    try:
        result = subprocess.run(["/usr/bin/ssh-add", "-L"], env={"SSH_AUTH_SOCK": socket, "LC_ALL": "C"},
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        raise Problem("cannot query your SSH agent, check its connection before signing") from None
    if result.returncode == 1 and b"has no identities" in result.stdout + result.stderr:
        return
    require(result.returncode == 0, "cannot query your SSH agent, check its connection before signing")
    require(all(line.split()[:2] != public.encode().split() for line in result.stdout.splitlines()),
            "remove the approval key from the SSH agent before signing")


def rehearsal_public(key_file):
    """Read only the public companion of a test key selected by the operator."""
    from factory.services.dispatch_files import read_file
    terminal()
    require(Path(key_file).is_absolute(), "use the absolute name of a dedicated test key")
    parts = read_file(str(key_file) + ".pub", 2048).split()
    require(len(parts) >= 2, "expected an OpenSSH public key")
    return b" ".join(parts[:2]).decode("ascii")


def ssh_sign(payload, key_file, verifier):
    """Signer interface: bytes in, detached signature out. OpenSSH owns the TTY prompt."""
    terminal()
    require(Path(key_file).is_absolute(), "invalid signing request")
    check_agent(verifier.public)
    # Never kill a process reading a password from the controlling terminal.
    # The release transaction checks the deadline again after it returns.
    try:
        signed = subprocess.run([KEYGEN, "-Y", "sign", "-f", str(key_file), "-n", verifier.namespace],
                                input=payload, stdout=subprocess.PIPE, env={"LC_ALL": "C"})
    except OSError:
        raise Problem("signing stopped") from None
    require(signed.returncode == 0, "no signature, nothing released")
    return signed.stdout


def protected_sign(payload, key_file, verifier):
    """Require a password prompt. Only OpenSSH accesses the private key."""
    terminal()
    # A passwordless key would make pasting the line itself an approval.
    result = subprocess.run([KEYGEN, "-y", "-P", "", "-f", str(key_file)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            env={"LC_ALL": "C"}, timeout=5)
    require(result.returncode != 0, "use a dedicated password-protected key")
    signature = ssh_sign(payload, key_file, verifier)
    try:
        verifier.verify(payload, signature)
    except Problem as exc:
        if str(exc) == "signature does not cover this message":
            raise Problem("not the installed signing key, nothing released") from None
        raise
    return signature


@dataclass(frozen=True)
class Verifier:
    public: str
    rehearsal: bool

    def __post_init__(self):
        if self.rehearsal is not True:
            from factory.services.dispatch_installation import public_pin
            require(self.rehearsal is False and self.public == public_pin(), "operator key is not installed")
        require(isinstance(self.public, str) and re.fullmatch(
            r"(ssh-ed25519|sk-ssh-ed25519@openssh\.com) [A-Za-z0-9+/]{40,1024}={0,2}", self.public),
            "expected one pinned public key without options or comment")

    @property
    def namespace(self):
        return TRIAL if self.rehearsal else DOMAIN

    @property
    def sender(self):
        return "Rehearsal operator" if self.rehearsal else "Filip"

    def verify(self, payload, signature):
        """Use the same in-memory bytes for verification and interpretation."""
        require(isinstance(signature, bytes) and 0 < len(signature) <= MAX_SIGNATURE and
                re.fullmatch(rb"-----BEGIN SSH SIGNATURE-----\n[A-Za-z0-9+/=\n]+-----END SSH SIGNATURE-----\n",
                             signature), "invalid signature envelope")
        principal = "trial" if self.rehearsal else "operator"
        line = f'{principal} namespaces="{self.namespace}" {self.public}\n'.encode("ascii")
        # The verifier opens only these anonymous files. No pathname to swap
        # between checking a key and asking OpenSSH to use it.
        with tempfile.TemporaryFile() as keys, tempfile.TemporaryFile() as proof:
            for file, raw in ((keys, line), (proof, signature)):
                file.write(raw)
                file.seek(0)
            args = [KEYGEN, "-Y", "verify", "-I", principal, "-n", self.namespace,
                    "-f", f"/proc/self/fd/{keys.fileno()}", "-s", f"/proc/self/fd/{proof.fileno()}"]
            try:
                result = subprocess.run(args, input=payload, capture_output=True, env={"LC_ALL": "C"},
                                        pass_fds=(keys.fileno(), proof.fileno()), timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                raise Problem("signature verification unavailable") from None
        require(result.returncode == 0, "signature does not cover this message")
        document = decode(payload)
        require(canonical(document) == payload, "noncanonical approval")
        return document
