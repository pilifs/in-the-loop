"""The only calls to client programs. No destination or command line comes from a notice."""
from __future__ import annotations

from dataclasses import dataclass
import os
from subprocess import CompletedProcess, DEVNULL, PIPE, Popen

from factory.rules.pair_dispatch import decode, require


class NotStarted(Exception):
    """Local checks or an OS refusal prevented launch. No client could have seen a notice."""


def binary(name):
    from factory.services.dispatch_installation import home
    return home() / ".local/bin" / name


def run(argv, *, stdin, stdout, stderr, cwd, timeout):
    try:
        process = Popen(argv, stdin=stdin, stdout=stdout, stderr=stderr, cwd=cwd)
    except (FileNotFoundError, PermissionError) as exc:
        raise NotStarted() from exc
    with process:
        try:
            output, _ = process.communicate(timeout=timeout)
        except BaseException:
            process.kill()
            raise
    return CompletedProcess(argv, process.returncode, output)


@dataclass(frozen=True)
class Programs:
    scope: str
    verifier: object
    trial: frozenset | None = None

    def available(self, dispatch):
        require(self.scope == dispatch.scope and self.verifier == dispatch.verifier,
                "client connection belongs to a different dispatcher")
        if dispatch.verifier.rehearsal:
            require(self.trial is not None, "trial has no session list")
        else:
            require(self.trial is None, "trial connections cannot send live messages")
            from factory.services.dispatch_installation import enabled
            enabled(dispatch.verifier, dispatch.scope)

    def check(self, dispatch, name, actor):
        self.available(dispatch)
        if self.trial is not None:
            require((name, actor["client"], actor["id"]) in self.trial, "session outside the throwaway list")

    def ready(self):
        path = binary("codex")
        return path.is_file() and os.access(path, os.X_OK)

    def _run(self, dispatch, name, actor, argv, *, listing=False):
        self.check(dispatch, name, actor)
        return run([str(binary(argv[0])), *argv[1:]], stdin=DEVNULL, stderr=DEVNULL,
                   stdout=PIPE if listing else DEVNULL,
                   cwd=dispatch.vault.folder, timeout=5)

    def queue(self, dispatch, actor, notice):
        from factory.services.dispatch_routes import queue_argv
        result = self._run(dispatch, notice.name, actor, queue_argv(actor, notice))
        return result.returncode == 0

    def directory(self, dispatch, name, actor):
        require(actor["client"] == "claude", "expected a Claude session")
        result = self._run(dispatch, name, actor, ["claude", "agents", "--json"], listing=True)
        require(result.returncode == 0 and len(result.stdout) <= 4 * 1024 * 1024, "Claude list unavailable")
        return decode(result.stdout)
