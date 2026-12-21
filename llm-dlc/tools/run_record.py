"""Run identity, watch records, and the formats of recorded setup and generation phases."""
from __future__ import annotations

import os
from pathlib import Path
import re
import sys

import loop_stats
import run_common

NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
SIGN_IN_STATUS = 4
# A setup phase (`setup`): the texts' template, the agent it runs by default, and the record's last section, which
# `notes` puts into the brief for the domain agent. Opus 5.5 did the first one (2026-11-22, the Spring brief).
SETUP_TEMPLATE = "llm-dlc/loops/setup-agent-template.md"
SETUP_CLIENT, SETUP_MODEL, SETUP_EFFORT = "claude", "claude-opus-5-5", "high"
SETUP_RECORD = "## Setup record"        # what a setup run's record holds for the domain agent, written by `jobs/setup.py record`
# Its five sections, always (jobs/setup.py SECTIONS): the proof work starts from the same place whatever the setup was.
SETUP_SECTIONS = ("What was asked", "What is ready, at which level, by which receipt", "What was withheld, and why",
                  "The judgment calls, and by whom", "What a domain agent may and may not rely on")
SETUP_NOTES = "## Setup Agent Notes"    # the free-form section a setup run wrote until 2026-11-28: found in a brief, to be replaced; no longer handed over
# A generation phase (`generate`): the brief author's texts, its instructions and output format (the user's handoff,
# 2026-11-25, kept unchanged), and the agent it runs by default. The thread compacts at 600k tokens, the user's
# choice: a list of twenty pull requests is researched over several cycles.
GENERATE_TEMPLATE = "llm-dlc/loops/brief-generation-template.md"
GENERATE_HANDOFF = "llm-dlc/loops/brief-generation-handoff.md"
GENERATE_CLIENT, GENERATE_MODEL, GENERATE_EFFORT, GENERATE_COMPACT = "codex", "gpt-6.3-astra", "ultra", "600k"
# What a generation phase is given to work from (`generate --kind`): each kind is a pair of texts and the instructions
# they name. `pull-requests`, the first, writes a verification brief from a list of pull requests. `product-planning`
# (the user, 2026-12-04) turns any other handoff (research notes, a product question, a review of opportunities) into a
# brief a run can carry out, with texts forked from the first and kept high-level, on the same model. brief_queue.py
# keeps each kind's sessions apart, so a planner never continues the pull-request author's thread.
PLANNING_TEMPLATE = "llm-dlc/loops/product-planning-template.md"
# Admitted briefs and saved continuation messages can still name the original file.
LEGACY_PLANNING_HANDOFF = "llm-dlc/loops/product-planning-handoff.md"
PLANNING_HANDOFF = "llm-dlc/loops/product-planning-handoff-v2.md"
GENERATE_KINDS = {"pull-requests": (GENERATE_TEMPLATE, GENERATE_HANDOFF),
                  "product-planning": (PLANNING_TEMPLATE, PLANNING_HANDOFF)}
# A pre-landing review / fixer phase (`review`): reviews a product brief's unlanded commits before landing,
# applies confident fixes directly, notes uncertainties without blocking the queue, and updates the brief.
REVIEW_TEMPLATE = "llm-dlc/loops/review-agent-template.md"
REVIEW_AUTO = "auto"
REVIEW_CLIENT, REVIEW_MODEL, REVIEW_EFFORT = "agy", "gemini-4-neon", "xhigh"
REVIEW_OPPOSING_GEMINI = ("codex", "gpt-6.3-astra", "max")
REVIEW_CLIENT_DEFAULTS = {"agy": ("gemini-4-neon", "xhigh"), "codex": ("gpt-6.3-astra", "max"), "claude": ("claude-fable-5-2", "high")}
REVIEW_CYCLES, REVIEW_COMPACT = "1", "450k"
REVIEW_SECTION = "## Review & Fixer Notes"


def opposing_review(domain_client: str | None = None, domain_model: str | None = None) -> tuple[str, str, str]:
    """Default pre-landing review (client, model, effort) from an opposing model family to the domain session.

    REVIEW_OPPOSING_GEMINI applies to Gemini and agy sessions. Other sessions use the review defaults above.
    """
    client = (domain_client or "").strip().lower()
    model = (domain_model or "").strip().lower()
    if client == "agy" or "gemini" in model:
        return REVIEW_OPPOSING_GEMINI
    return REVIEW_CLIENT, REVIEW_MODEL, REVIEW_EFFORT


def infer_review_client(model: str, fallback: str = REVIEW_CLIENT) -> str:
    """Infer client from an explicit review model name when reviewClient is auto."""
    low = (model or "").strip().lower()
    if low.startswith("gpt-") or "astra" in low or "sol" in low:
        return "codex"
    if low.startswith("claude-"):
        return "claude"
    if low.startswith("gemini-"):
        return "agy"
    return fallback


def resolve_review(review_client: str | None, review_model: str | None, review_effort: str | None,
                   domain_client: str | None = None, domain_model: str | None = None) -> tuple[str, str, str]:
    """Resolve (reviewClient, review, reviewEffort), handling `auto` opposing-family selection and partial overrides."""
    def_client, def_model, def_effort = opposing_review(domain_client, domain_model)
    explicit_model = None if review_model in (None, "", REVIEW_AUTO) else review_model
    explicit_client = None if review_client in (None, "", REVIEW_AUTO) else review_client
    explicit_effort = None if review_effort in (None, "", REVIEW_AUTO) else review_effort
    if explicit_client and not explicit_model:
        client = explicit_client
        model, client_effort = REVIEW_CLIENT_DEFAULTS.get(client, (def_model, def_effort))
        effort = explicit_effort or client_effort
        return client, model, effort
    model = explicit_model or def_model
    client = explicit_client or (infer_review_client(explicit_model, def_client) if explicit_model else def_client)
    _, client_effort = REVIEW_CLIENT_DEFAULTS.get(client, (model, def_effort))
    effort = explicit_effort or (client_effort if (explicit_client or explicit_model) else def_effort)
    return client, model, effort


class Problem(Exception):
    pass


def single_parent(queue: dict) -> bool:
    """Whether this admitted domain leg owns its case work in the parent session."""
    return (queue.get("phase") == "domain" and queue.get("kind") != "proof-domain"
            and (queue.get("settings") or {}).get("proofMode") in ("single-parent", "whole-brief"))


def owning_parent(home: Path, submitter: dict | None) -> dict | None:
    """Use the settings frozen at the enclosing run's launch."""
    if submitter:
        run = Run(home, submitter["run"]).read()
        queued = run.get("queue") or {}
        if single_parent(queued) or (queued.get("wholeBrief") and queued.get("phase") in ("generate", "setup", "domain")):
            return run
    return None


class Run(run_common.Run):
    """A single agent's run: its directory in this checkout, and the watcher's state in it."""

    def continuation(self, data):
        """One request per leg: an earlier checkpoint can never restart a later leg."""
        return self.dir / f"continue-case-{len(data.get('legs') or [])}"

    def __init__(self, root: Path, name: str):
        if not NAME.fullmatch(name):
            raise Problem(f"a run's name is lower-case letters, digits and dashes, 48 at most: {name!r}")
        self.root = root
        self.name = name
        self.loop = f"single-{name}"
        self.dir = root / "llm-dlc" / "loop-summaries" / self.loop
        self.path = self.dir / "watch.json"
        self.first = self.dir / "first.md"
        self.message = self.dir / "continue.md"
        self.history = self.dir / "messages.jsonl"

    @property
    def folder(self) -> Path:
        return Path(self.read().get("folder") or self.root)

    def running(self) -> bool:
        loop = self.read().get("loop") or {}
        return bool(loop.get("pid")) and not loop.get("ended") and run_common.alive(loop["pid"])


def person_at_terminal() -> bool:
    """Whether a person is typing this command (as sync.py's person_at_terminal): a session's shell is not one,
    Claude Code's, Codex's, or Antigravity's, whose commands may have a terminal but carry its mark."""
    return sys.stdin.isatty() and sys.stdout.isatty() and not (
        os.environ.get("CLAUDECODE") or os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID")
        or os.environ.get("ANTIGRAVITY_AGENT") or os.environ.get("ANTIGRAVITY_CONVERSATION_ID"))


def thread_named(data: dict) -> str | None:
    """The Codex thread a run's last record names (feature-loop.sh writes the line once the thread exists)."""
    for leg in reversed(data.get("legs") or []):
        try:
            found = loop_stats.RECORD_THREAD.search(Path(leg.get("record") or "").read_text())
        except OSError:
            continue
        if found:
            return found["thread"]
    return None


def text_of(text: str | None, file: str | None, what: str, *, verbatim=False) -> str | None:
    """A text given on the command line or in a file; None when neither is."""
    if text is not None and file is not None:
        raise Problem(f"{what}: give the text or a file, not both")
    if file is not None:
        try:
            path = Path(file).expanduser()
            text = path.read_bytes().decode("utf-8") if verbatim else path.read_text()
        except OSError as e:
            raise Problem(f"{what}: {file} can't be read ({e.strerror})")
    if text is not None and not text.strip():
        raise Problem(f"{what}: the text is empty")
    return text if verbatim or text is None else text.strip() + "\n"


def write(path: Path, text: str) -> None:
    """In one step: the loop reads the continue message whenever a cycle starts."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def template_texts(template: str, fills: dict[str, str], name: str = SETUP_TEMPLATE) -> tuple[str, str]:
    """A template's first text and continue message: its two sections, with each `{KEY}` of FILLS filled in. What
    comes before the first section is the template's own explanation, not a text."""
    parts = re.split(r"^## (First text|Continue message)[ \t]*$", template, flags=re.M)
    if sorted(parts[1::2]) != ["Continue message", "First text"]:
        raise Problem(f"{name} needs two sections, `## First text` and `## Continue message`, each exactly once")
    sections = dict(zip(parts[1::2], parts[2::2]))
    for title, body in sections.items():
        if not body.strip():
            raise Problem(f"{name} has an empty `## {title}` section")

    def fill(text: str) -> str:
        text = text.strip()
        for key, value in fills.items():
            text = text.replace("{" + key + "}", value)
        return text + "\n"
    return fill(sections["First text"]), fill(sections["Continue message"])


def needs_now(data: dict) -> dict | None:
    """What a run's state still asks a person for: what its last leg stopped for (`loop.needs`), until the run is
    started again (`start` begins a new loop record), landed as it is, or gone with its folder. A run that was
    landed or abandoned after a sign-in stop went on saying "a person must sign in" in every status until then."""
    needs = (data.get("loop") or {}).get("needs")
    if not isinstance(needs, dict) or data.get("landed"):
        return None
    folder = data.get("folder")
    return None if folder and not Path(folder).is_dir() else needs


def notes_of(text: str) -> str | None:
    """What a page holds for the domain agent: its SETUP_RECORD section, from its heading to the next heading of
    the same or a higher level; in a page written before there was one, its SETUP_NOTES section (which a brief may
    still have, and which the record then replaces: `notes` hands over no such section from a setup's record)."""
    for heading in (SETUP_RECORD, SETUP_NOTES):
        m = re.search(rf"^{re.escape(heading)}[ \t]*$.*?(?=^#{{1,2}} |\Z)", text, flags=re.M | re.S)
        if m:
            return m.group(0).rstrip()
    return None


def record_gaps(notes: str) -> list[str]:
    """The sections a setup record lacks, or has with nothing under them. None for the older free-form notes, which
    had no fixed sections."""
    if not notes.startswith(SETUP_RECORD):
        return []
    return [title for title in SETUP_SECTIONS
            if not (re.search(rf"^### {re.escape(title)}[ \t]*$(.*?)(?=^#{{1,3}} |\Z)", notes, flags=re.M | re.S) or [None, ""])[1].strip()]


def record_state(text: str) -> tuple[str, list[str]]:
    """Where a setup's record page stands, as `notes` reads it: (`written`, []) when it has its SETUP_RECORD section
    with every one of its parts; (`missing`, []) with no such section or an empty one; (`free-form`, []) with only
    the SETUP_NOTES of setups before 2026-11-28; (`gaps`, the parts it lacks) otherwise. The brief queue asks the
    same before it lands a setup phase (brief_queue.setup_owes): a setup that ended without its record is continued,
    not landed."""
    notes = notes_of(text)
    if notes and notes.startswith(SETUP_NOTES):
        return "free-form", []
    if not notes or notes.strip() == SETUP_RECORD:
        return "missing", []
    gaps = record_gaps(notes)
    return ("gaps", gaps) if gaps else ("written", [])



def setup_record_owed(data: dict, root: Path) -> dict | None:
    """What the setup still owes from its five-section record, as read in its own checkout."""
    setup = data.get("setup") or {}
    if not setup.get("record"):
        return None
    folder = Path(data.get("folder") or root)
    page = next((p for p in (folder / setup["record"], root / setup["record"]) if p.is_file()), None)
    state, gaps = record_state(page.read_text()) if page else ("missing", [])
    if state != "written":
        said = {"missing": "has no `## Setup record` section, or an empty one", "gaps": "lacks, or has empty: " + "; ".join(gaps),
                "free-form": "has the free-form notes of setups before 2026-11-28 and no `## Setup record`"}[state]
        return {"kind": "record", "why": f"{setup['record']} {said}: `python3 jobs/setup.py record REQUEST --into {setup['record']}` writes it"}
    return None


def _review_span(text: str) -> tuple[int, int] | None:
    """Match a single review section, ignoring example headings inside Markdown fences."""
    start = fence = None
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        if fence:
            if stripped.startswith(fence) and not stripped.rstrip().strip(fence[0]):
                fence = None
        elif block := re.match(r"^(`{3,}|~{3,})", stripped):
            fence = block.group(1)
        elif start is not None and (re.match(r"^#{1,2}(?:[ \t]|$)", line) or line.startswith("<!-- durable-brief:")):
            return start, offset
        elif start is None and line.rstrip() == REVIEW_SECTION:
            start = offset
        offset += len(line)
    return None if start is None else (start, len(text))


def outside_review_notes(text: str) -> str:
    if span := _review_span(text):
        text = text[:span[0]] + text[span[1]:]
    return text.rstrip()


def review_notes_of(text: str) -> str | None:
    """Read the same section the dispatcher compares and the watcher mirrors."""
    if span := _review_span(text):
        found = text[slice(*span)].rstrip()
        if found != REVIEW_SECTION:
            return found
    return None


def with_review_notes(text: str, section: str) -> str:
    """Replace just the matched section, leaving fenced examples and later sections intact."""
    if span := _review_span(text):
        end = span[0] + len(text[slice(*span)].rstrip())
        return text[:span[0]] + section.rstrip() + text[end:]
    return text.rstrip() + "\n\n" + section.rstrip() + "\n"


def unfinished_setup(run: Run) -> dict | None:
    if owed := setup_record_owed(run.read(), run.root):
        return {"stopped": run.name, "unfinished": run.name, "owed": owed, "next": f"single_run.py start {run.name}"}
    return None
