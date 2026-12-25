"""What only a person decides. `factory` shows the line to type and never runs it, whoever asks. The tools behind these
lines check for a person themselves."""
from ..run import PERSON, command

SYNC, JOBS, RUNS = "python3 llm-dlc/tools/sync.py", "python3 jobs/pipeline.py", "python3 llm-dlc/tools/single_run.py"
HELD = "python3 llm-dlc/tools/held_results.py"


@command("source allow", PERSON, person=f"{JOBS} sources allow URL --reason TEXT")
def source_allow(url):
    """Let this machine fetch from an outside source."""


@command("source replace", PERSON, person=f"{JOBS} sources replace GONE STAND_IN --reason TEXT")
def source_replace(gone, stand_in):
    """Ask a stand-in where a repository is gone."""


@command("run message", PERSON, person=f"{RUNS} message NAME TEXT")
def run_message(name, text):
    """Change what a run is told when it continues."""


@command("result clear", PERSON, person=f"{HELD} clear ID --why TEXT")
def result_clear(id):
    """Say that a held case is no security problem."""


@command("result keep", PERSON, person=f"{HELD} keep ID --why TEXT")
def result_keep(id):
    """Keep a held case and its sessions' logs on this machine."""


@command("redaction approve", PERSON, person=f"{SYNC} allow approve ID")
def redaction_approve(id):
    """Let a value stay readable in the logs."""


@command("redaction accept", PERSON, person=f"{SYNC} review accept ID --reason TEXT")
def redaction_accept(id):
    """Settle a finding as a false alarm."""


@command("log withdraw", PERSON, person=f"{SYNC} unpublish SESSION SHA256 --reason TEXT")
def log_withdraw(session, sha256):
    """Take a published log down."""


@command("dark hand-over", PERSON, person=f"{SYNC} writer hand-over [uploads|numbers ...] --to itl|older")
def dark_hand_over(work):
    """Let itl carry out follow-up work after landings, or give it back to the older side."""


@command("release promote", PERSON, person=f"{SYNC} release --rev REVISION --queue")
def release_promote(revision):
    """Move main forward to a revision of develop."""


DISPATCH = "python3 -m factory.services.dispatch_terminal"


@command("dispatch rehearse", PERSON, person=f"{DISPATCH} rehearse")
def rehearse_dispatch():
    """Review, edit and confirm an example with a temporary signer in your terminal."""


@command("dispatch cancel", PERSON, person=f"{DISPATCH} cancel BATCH")
def cancel_dispatch(batch):
    """Revoke outstanding deliveries of an approved rehearsal batch."""


@command("dispatch stop", PERSON, person=f"{DISPATCH} stop")
def stop_dispatch():
    """Pause only the message dispatcher in the current rehearsal."""


@command("dispatch restart", PERSON, person=f"{DISPATCH} restart")
def restart_dispatch():
    """Reopen the dispatcher without retrying notices."""
