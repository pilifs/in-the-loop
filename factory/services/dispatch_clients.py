"""The only calls to client programs. No destination or command line comes from a notice."""
from __future__ import annotations

from dataclasses import dataclass
from subprocess import DEVNULL, PIPE, run

from factory.rules.pair_dispatch import decode, require


@dataclass(frozen=True)
class Programs:
    scope: str
    verifier: object
    trial: frozenset | None = None

    def check(self, dispatch, name, actor):
        require(self.scope == dispatch.scope and self.verifier == dispatch.verifier,
                "client connection belongs to a different dispatcher")
        if dispatch.verifier.rehearsal:
            require(self.trial is not None and (name, actor["client"], actor["id"]) in self.trial,
                    "session outside the throwaway list")
        else:
            require(self.trial is None, "trial connections cannot send live messages")
            from .dispatch_installation import enabled
            enabled(dispatch.verifier, dispatch.scope)

    def _run(self, dispatch, name, actor, argv, *, listing=False):
        self.check(dispatch, name, actor)
        from .dispatch_installation import home
        binary = home() / ".local/bin" / argv[0]
        return run([str(binary), *argv[1:]], stdin=DEVNULL, stderr=DEVNULL,
                   stdout=PIPE if listing else DEVNULL,
                   cwd=dispatch.vault.folder, timeout=5)

    def queue(self, dispatch, actor, notice):
        from .dispatch_routes import queue_argv
        result = self._run(dispatch, notice.name, actor, queue_argv(actor, notice))
        return result.returncode == 0

    def directory(self, dispatch, name, actor):
        require(actor["client"] == "claude", "expected a Claude session")
        result = self._run(dispatch, name, actor, ["claude", "agents", "--json"], listing=True)
        require(result.returncode == 0 and len(result.stdout) <= 4 * 1024 * 1024, "Claude list unavailable")
        return decode(result.stdout)
