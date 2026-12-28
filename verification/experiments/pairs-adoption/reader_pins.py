"""Compare the B2 rehearsal inputs with an exact revision and an independently retained inventory."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "llm-dlc/tools")]
import git_objects
from factory import dispatch_bundle

ALIAS = ".agents/skills/pairs"
SKILL = ".claude/skills/pairs"
SOURCES = {
    ALIAS, *(f"{SKILL}/{page}.md" for page in ("SKILL", "pair", "desk")),
    "CLAUDE.md", "GEMINI.md", ".codex/config.toml", ".codex/hooks.json", ".claude/settings.json",
    ".agents/hooks.json", ".agents/skills.json", ".itl/events/pairs.toml", ".itl/events/pair-dispatch.toml",
    "llm-dlc/tools/agy_guard.py", ".codex/rules/llm-dlc.rules",
    "factory/clients/agent_client.py", "factory/clients/agy_client.py", "llm-dlc/tools/agent_client.py",
    "llm-dlc/operating-notes.md", "llm-dlc/loops/brief-template.md", "llm-dlc/loops/review-agent-template.md",
    "factory/README.md", "factory/clients/README.md", "factory/pairs.md", "factory/mailbox.md",
    "factory/dispatch-mailbox.md", "factory/dispatch-load.md",
    "factory/pair-receive.md", "factory/proposals/pairs-review.md", "lib/README.md", "lib/tests/costs.json",
    "verification/experiments/tokens-review-test-claims/README.md",
    "factory/dispatch_bundle.py", "factory/services/dispatch_entry.py", "factory/services/dispatch_trial_signer.py",
    *(module + ".py" for module in dispatch_bundle.MODULES),
    "factory/commands/pairs.py", "factory/commands/tests.py", "factory/commands/changes.py",
    "factory/rules/pair_inbox.py", "factory/rules/pair_mailbox.py", "factory/rules/pair_receive.py",
    "factory/rules/pairs.py", "factory/rules/desk_snapshot.py", "factory/rules/review_continuity.py",
    "factory/services/dispatch_campaign.py",
    *(f"factory/services/{name}.py" for name in ("pair_inbox", "pair_receive", "pair_finish", "pair_review",
                                                "pair_evidence", "pair_moves", "pairs", "planning_dispatch_lab")),
    *(f"lib/tools/{name}.py" for name in ("test_costs", "quick_tests", "named_tests", "handoff_evidence",
                                         "run_evidence", "failed_again", "guard_evidence", "guard_links")),
    "factory/services/pair_updates.py", "factory/contracts/pairs_mailbox_v1/examples.json",
    *(f"factory/landing/{name}.py" for name in ("commit_writer", "landing_record", "landing_relay", "writer_ledger",
                                              "landing", "held_line", "campaign_line")),
    "verification/experiments/pairs-adoption/README.md",
    "factory/test_pair_inbox.py", "factory/test_pair_mailbox.py", "factory/test_pair_receive.py",
    "factory/test_dispatch_landings.py", "factory/test_pair_updates.py", "llm-dlc/tools/git_objects.py",
    *(f"verification/experiments/pairs-adoption/{name}.py" for name in
      ("qualify", "transition", "reader_pins", "round_trip", "check_cut", "review_evidence")),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def committed(root, revision):
    """Read the fixed path list from local Git objects. An alias or a tree ID is not a revision pin."""
    if not re.fullmatch("[0-9a-f]{40}(?:[0-9a-f]{24})?", revision):
        raise ValueError("give the full Git commit ID")
    with git_objects.offline():
        resolved = git_objects.git(root, "rev-parse", "--verify", revision+"^{commit}")
        if resolved.returncode or resolved.stdout.decode().strip() != revision:
            raise ValueError("the exact local commit is unavailable")
        listing = git_objects.git(root, "ls-tree", "-z", revision, "--", *sorted(SOURCES))
    if listing.returncode:
        raise ValueError("cannot read the pinned source tree")
    entries = {}
    for line in listing.stdout.decode().split("\0"):
        if line:
            meta, name = line.split("\t")
            mode, kind, blob = meta.split()
            if kind == "blob":
                entries[name] = (mode, blob)
    return entries


def sources(root, entries):
    for name in ("AGENTS.md", "AGENTS.override.md"):
        if os.path.lexists(root / name):
            raise ValueError(f"{name} shadows the client instructions")
    if set(entries) != SOURCES:
        raise ValueError("incomplete source inventory")
    pins = {}
    for name, (mode, blob) in entries.items():
        path = root / name
        if name == ALIAS:
            if mode != "120000" or not path.is_symlink() or path.resolve(strict=True) != root / SKILL:
                raise ValueError("Pairs skill alias changed")
            raw = os.fsencode(os.readlink(path))
        else:
            if path.resolve(strict=True) != path or not path.is_file():
                raise ValueError(f"expected a regular file for {name}")
            if mode != ("100755" if path.stat().st_mode & 0o100 else "100644"):
                raise ValueError(f"source mode changed at {name}")
            raw = path.read_bytes()
        if git_objects.git_blob_id(raw, len(blob)) != blob:
            raise ValueError(f"source differs from the selected revision at {name}")
        pins[name] = hashlib.sha256(raw).hexdigest()
    return pins


def artifacts(binaries, originals):
    hashes = {name: digest(path) for name, path in binaries.items()}
    if hashes["candidate"] != hashes["recovery"]:
        raise ValueError("the recovery reader differs from the candidate")
    for name, source in originals.items():
        if not os.access(source, os.X_OK) or digest(source) != hashes[name]:
            raise ValueError(f"the {name} executable changed during qualification")
    return hashes


def inventory(revision, hashes, *, root=None):
    root = ROOT if root is None else root
    return dict(revision=revision, sources=sources(root, committed(root, revision)), artifacts=hashes)


def inventory_digest(observation):
    raw = (json.dumps(observation, sort_keys=True) + "\n").encode()
    return hashlib.sha256(raw).hexdigest()


def check(observation, expected):
    """The operator can reproduce this digest with sha256sum on the saved pins output."""
    if inventory_digest(observation) != expected:
        raise ValueError("rehearsal inputs changed, compare the pins with the retained inventory")
