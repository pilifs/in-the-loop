#!/usr/bin/env python3
"""The brief queue: the briefs a watcher runs one after the other, each as a single-agent run (single_run.py), with
a setup phase before it by default (.claude/skills/orchestrate-run/queue.md).

Until 2026-11-23 a watcher kept its queue as prose in its own memory, and the user sent the same message with each
brief: the path, copy it into llm-dlc/loops/, Astra at max effort in the same session, the two prompts, start it
after the current run. The queue is now data any session reads, the message is the defaults below, and the handover
between two briefs is one command.

  llm-dlc/loop-summaries/queue.json   the queue as it stands (gitignored: it changes too often to commit)
  llm-dlc/loops/queue.jsonl           every change to it, one JSON line each, committed with the queue's own commits
  ~/code/scripts/analysis/queue/      the inbox (BRIEF_QUEUE_INBOX overrides it): a brief copied or linked here is
                                      added by the next `inbox` or `next`, in the order the files were put there

Commands (python3 llm-dlc/tools/brief_queue.py COMMAND ...):

  add BRIEF [--name NAME] [--first | --after NAME | --before NAME] [--no-setup] [--generate] [KEY=VALUE ...]
        put a brief on the queue: its copy goes into llm-dlc/loops/ unchanged and is committed. KEY=VALUE overrides a
        default for this brief alone (the keys of DEFAULTS), as does a front-matter block at the brief's top
        (`---`, `queue.KEY: VALUE` lines, `---`). A list of pull requests instead of a brief (a file whose every
        line is a GitHub pull request's link, or any file with --generate) is a generation entry: a brief author
        writes its brief (single_run.py generate) into llm-dlc/loops/NAME-brief.md; once it is landed and names
        every pull request, its copy goes beside the list (~/code/scripts/analysis/NAME-brief.md) and is queued as
        the brief NAME-brief, a brief of the user's like any other: setup phase, notes, domain run. It goes right
        after its list (generatedBrief=next, the default), so each list is generated, set up and proved before the
        next list starts; generatedBrief=end puts it at the end of the queue instead.
  inbox                         add every brief of the inbox that the queue does not have yet
  list | status                 the queue, the run under way, and what `next` would do; `status --json` as data
  move NAME (--first | --after NAME | --before NAME)
  remove NAME                   take a brief off the queue (not one whose run is under way)
  set NAME KEY=VALUE ...        change a brief's settings; `run=RUN` makes the queue follow another run (a fresh
                                session started by hand after a client refused the old one, say)
  defaults [KEY=VALUE ...] [--last-session ID [--last-session-client CLIENT]] [--last-generate-session ID]
                                print or change the queue's defaults; --last-session names the session `previous`
                                continues for that client (the defaults' client unless named) when the queue has
                                started no domain run of it yet; `previous` is kept per client, so a Codex brief never
                                continues a Claude session or the reverse; --last-generate-session the brief author's,
                                which is kept apart from both
  next [--finished]             the handover. It does every step that is due, in order, and records each, so that it
        can be run again after a failure or a crash and carries on where it stopped: bring the inbox in; for a list
        of pull requests at the head, start its generation run, and when that has finished, land it, check that the
        brief accounts for every pull request, put its copy beside the list, queue that copy (next or at the end) and
        checkpoint develop; for the brief at the head, move the workspace onto the line and start its setup run; when that has finished, land it, put its
        notes into both copies of the brief and commit; move the workspace onto the line again and start the domain
        run; when that has finished, land it, checkpoint develop, clear what is safe to clear, and go on to the next
        brief. A run that has stopped is taken as finished only with --finished: one stopped to wait on its jobs is
        continued with `single_run.py jobs` and `start`, not handed over. It never promotes `main` and never runs the
        default tests: both are the user's to decide, and it says so when a brief is done.
  hold [--reason TEXT]          hold the queue: `next` still lands, checkpoints and clears what has finished, but
                                starts no run (no generation, setup or domain run) until `resume`; for a pause
                                between briefs, such as work by hand on the code the next run will start from
  resume                        end a hold: the next `next` starts what is due. A brief with holdAfter=yes holds the
                                queue itself once it is done, so that the briefs before it run on and it stops after
  report [--json]               each brief with its runs, cycles, landing and state
  rules BRIEF ...               what each written brief shows of the four rules a brief author is given for each case
                                (llm-dlc/loops/brief-generation-template.md): the cases with a `Variation` row and
                                those without, the `Remaining defect` rows, and the cases whose words leave an order
                                open. A count, which `next` also gives for a generated brief when it queues it: it
                                refuses nothing, and whether a row keeps its rule takes reading the case

Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import fcntl
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import conductor
import landing
import project_pr
import project_routing
import proof_line
import run_common
import single_run

REPO = Path(__file__).resolve().parents[2]
QUEUE = "llm-dlc/loop-summaries/queue.json"
LOG = "llm-dlc/loops/queue.jsonl"
LOOPS = "llm-dlc/loops"
PROMPT_TEMPLATE = "llm-dlc/loops/domain-prompt-{}.md"  # a template's two texts, as the setup agent's template has
# What the user asked for with each brief from 2026-11-19 to 2026-11-23: an Opus 5.5 setup phase first (from
# 2026-11-22), then Codex Astra 6.2 at max effort, continuing the session of the domain run before it, in the
# workspace the domain runs share, with no limit on cycles and the two "aspirational" texts. From 2026-11-25 a list
# of pull requests has a generation phase before those: Codex Astra 6.2 at ultra effort writes the brief, in a
# session of its own that every generation continues (never the domain runs' session), compacting at 600k tokens.
DEFAULTS = {
    "generate": "none",                # the brief author's model for a list of pull requests (set by `add`), or none
    "generateClient": single_run.GENERATE_CLIENT,
    "generateEffort": single_run.GENERATE_EFFORT,
    "generateSession": "previous",     # previous (the last generation run's session), new, or a session id
    "generateCompactAt": single_run.GENERATE_COMPACT,
    # Where a generated brief is queued: `next`, right after its list, so that one list is generated, set up and
    # proved before the next list is generated (the user, 2026-11-25: a run that executes the earlier entries first
    # can learn from them); or `end`, the end of the queue, as every generated brief was queued until then.
    "generatedBrief": "next",
    "setup": single_run.SETUP_MODEL,   # the setup agent's model, or `none` for no setup phase
    "setupEffort": single_run.SETUP_EFFORT,
    "client": "codex",
    "model": "gpt-6.2-astra",
    "effort": "max",
    "session": "previous",             # previous (the last domain run's session of the same client), new, or an id
    "workspace": "foundation-domain-streams",
    # yes: when this brief is done (landed, checkpointed, cleared), the queue holds itself (`hold`) before the next
    # one starts, for a person to look at what it did (the user, 2026-11-27, after an architecture refactor).
    "holdAfter": "no",
    "memory": "20G",
    "cycles": "0",
    # PROMPT_TEMPLATE's name, or `by-kind`: the template of the brief's kind (KIND_PROMPT). Until 2026-12-03 the
    # default was `aspirational` for every brief.
    "prompt": "by-kind",
    # What the brief is for: `pull-requests` (it proves pull requests: a list of their links, the brief generated
    # from one, a campaign over such lists), `product` (work on this repository's own tooling or product), or
    # `auto`: what `add` made of the brief's text when it was queued.
    "kind": "auto",
    # Texts of the entry's own, given inline (`set NAME first="..." continue="..."`), each in place of the
    # template's: the domain run's two, and the setup run's two. Empty: the template's.
    "first": "", "continue": "", "setupFirst": "", "setupContinue": "",
}
# The domain texts a brief gets when nothing names any (the user, 2026-12-02): a brief that proves pull requests
# keeps the texts with "The last few runs have gone quite well"; for product work that sentence suggests that
# fewer changes may be needed, so a product brief gets the texts without it.
KIND_PROMPT = {"pull-requests": "aspirational", "product": "aspirational-product"}
BY_KIND = "by-kind"
# The inline texts, and what each may have filled in.
TEXT_KEYS = {"first": ("brief",), "continue": ("brief",), "setupFirst": ("brief", "record"), "setupContinue": ("brief", "record")}
TEXT_MAX = 6000
# A brief that tells the agent working it to queue it (briefs 46 and 47 began so, and were mended by hand).
SELF_COMMISSION = re.compile(r"brief_queue\.py\s+add\b|/orchestrate-run\b|single_run\.py\s+start\b")
STEPS_GENERATE = ("generate-start", "generate-land", "brief")  # then the brief is queued (generatedBrief)
STEPS_SETUP = ("setup-start", "setup-land", "notes")
# A pull request as a list of them names it: a GitHub URL, which `add` reads to tell a list from a brief and the
# `brief` step to check that the brief accounts for each one.
PULL = re.compile(r"https?://github\.com/([\w.-]+)/([\w.-]+)/pull/(\d+)")
STEPS_DOMAIN = ("domain-start", "domain-land", "checkpoint", "cleanup")
ORDER = ("first", "after", "before")


def previous_session(data: dict, client: str) -> str | None:
    """The session `session=previous` continues for a domain run of CLIENT: the last one the queue started, or was
    told of, for that client (`lastSessions`). None when there is none, so the run starts a new session: a Codex brief
    after a Claude (Fable) run must not be given the Claude session to continue, and the reverse (backlog #10,
    2026-11-27, when entry 28 had to be pinned to its session by hand). A last session recorded before the queue kept
    one per client says nothing of its client, so it is refused rather than guessed."""
    by_client = data.get("lastSessions") or {}
    if client in by_client:
        return by_client[client]
    if data.get("lastSession") and not by_client and not data.get("lastSessionClient"):
        raise Problem(f"the queue's last session {data['lastSession']} was recorded without its client, so `previous` "
                      f"cannot tell whether a {client} run may continue it: give the brief `session=new` or a session "
                      f"id, or record it with `defaults --last-session ID --last-session-client CLIENT`")
    return None


def record_session(data: dict, client: str, session: str | None) -> None:
    """Remember SESSION as the last domain session of CLIENT, and as the queue's last session overall."""
    if not session:
        return
    data.setdefault("lastSessions", {})[client] = session
    data["lastSession"], data["lastSessionClient"] = session, client


class Problem(Exception):
    pass


def inbox() -> Path:
    return Path(os.environ.get("BRIEF_QUEUE_INBOX") or "~/code/scripts/analysis/queue").expanduser()


def shown(path: Path) -> str:
    """A path as a person writes it: under the home folder with `~`."""
    try:
        return "~/" + str(path.resolve().relative_to(Path.home().resolve()))
    except ValueError:
        return str(path)


def now() -> str:
    return conductor.now()


@contextlib.contextmanager
def locked(root: Path):
    """The queue, read and written under one lock: two sessions changing it at once would lose a change."""
    path = root / QUEUE
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = read(root)
        yield data
        import attempts
        attempts.write_durably(path, data)


def read(root: Path) -> dict:
    try:
        data = json.loads((root / QUEUE).read_text())
    except FileNotFoundError:
        data = {}
    except (OSError, ValueError) as exc:
        raise Problem(f"cannot read the existing queue at {root / QUEUE}: {exc}") from None
    if not isinstance(data, dict) or not isinstance(data.get("entries", []), list):
        raise Problem(f"invalid existing queue at {root / QUEUE}")
    data.setdefault("defaults", {})
    data.setdefault("entries", [])
    return data


def who() -> str:
    """Who changed the queue, for its log: a person at a terminal, or the session whose shell ran the command, named
    by the id its client gives it (sessions are published under those ids with their logs)."""
    if single_run.person_at_terminal():
        return "a person, at their terminal"
    if os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return f"Claude Code session {os.environ['CLAUDE_CODE_SESSION_ID']}"
    if os.environ.get("CODEX_THREAD_ID"):
        return f"Codex thread {os.environ['CODEX_THREAD_ID']}"
    return "a session"


def inbox_briefs(folder: Path) -> list[Path]:
    """The inbox's briefs in the order they were put there: by the time of the file itself (a link's own time, not
    its target's), then by name. Until 2026-11-24 they went by name alone, and a later brief whose name sorted first
    jumped ahead."""
    return sorted(folder.glob("*.md"), key=lambda p: (p.lstat().st_mtime, p.name))


def log(root: Path, action: str, name: str | None, **fields) -> None:
    path = root / LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps({"time": now(), "action": action, **({"name": name} if name else {}), "by": who(), **fields}) + "\n")


def changed(root: Path, paths: list[str]) -> list[str]:
    """Which of these files the working copy has changed."""
    found = []
    for path in dict.fromkeys(paths):
        query = run_common.jj(root, "diff", "-r", "@", "--name-only", "--", path)
        if query.returncode:
            raise Problem(f"could not inspect the queue files before committing: {query.stderr.strip()[-350:]}")
        if query.stdout.strip():
            found.append(path)
    return found


def commit(root: Path, paths: list[str], title: str, body: str) -> None:
    """Commit these files alone, as CLAUDE.md says (`sync.py commit --only`); a failure that left them uncommitted
    stops the step. Files that did not change are left out."""
    paths = changed(root, paths)
    if not paths:
        return
    r = subprocess.run([sys.executable, str(root / "llm-dlc/tools/sync.py"), "commit", "--only", *paths, "-m", title,
                        "-m", body], cwd=root, capture_output=True, text=True)
    left = changed(root, paths)
    if left:
        raise Problem(f"could not commit {', '.join(left)}: {(r.stderr or r.stdout).strip()[-600:]}")


def checkpoint(root: Path) -> dict:
    """Put the line's last commit on develop (sync.py checkpoint): unattended, as the user decided on 2026-11-21."""
    r = subprocess.run([sys.executable, str(root / "llm-dlc/tools/sync.py"), "checkpoint", "--rev", "@-"], cwd=root,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise Problem(f"the develop checkpoint was refused (a refusal is reported, not worked round): "
                      f"{(r.stderr or r.stdout).strip()[-800:]}")
    return {"checkpoint": (r.stdout.strip().splitlines() or ["done"])[-1]}


def pruned(root: Path) -> dict | None:
    """What the pipeline's own prune removed and what it kept, with the reason for each (`pipeline.py prune --json`),
    or None when it could not be asked."""
    r = subprocess.run([sys.executable, str(root / "jobs/pipeline.py"), "prune", "--json"],
                       cwd=root, capture_output=True, text=True)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else None
    except ValueError:
        return None


def cleanup(root: Path) -> dict:
    """What is safe to clear between two briefs: the work folders the runner keeps for jobs that did not pass. The
    pipeline decides which, by one rule (`pipeline.py prune`): the job's result is collected, and the original
    sealed from that very attempt's work folder is verified in the archive. Until 2026-11-27 this function had a
    rule of its own, that every original of the *job* was verified, which says nothing of a later attempt whose
    capture failed. Nothing else is touched."""
    report = pruned(root)
    if report is None:
        return {"cleared": 0, "freedGB": 0.0, "keptNotYetSealed": 0, "problem": "the pipeline's prune could not be asked"}
    return {"cleared": len(report["removed"]), "freedGB": round(report["bytes"] / 2**30, 2),
            "keptNotYetSealed": len(report["kept"])}


def front_matter(text: str) -> dict:
    """A brief's own settings: `queue.KEY: VALUE` lines in a `---` block at its very top."""
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*\n", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        k = re.match(r"\s*queue\.([A-Za-z]+)\s*:\s*(.*?)\s*$", line)
        if k:
            out[k.group(1)] = k.group(2)
    return out


def settings(pairs: list[str]) -> dict:
    out = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            raise Problem(f"a setting is KEY=VALUE: {pair!r}")
        out[key.strip()] = value.strip()
    return out


def checked(over: dict, allow_run: bool = False, root: Path | None = None, source: str | None = None) -> dict:
    """Settings as they may be kept. With `root`, a named prompt template must be there and hold its two texts
    (until 2026-12-03 `set NAME prompt=X` took any name, and the mistake showed when the run was to start). An
    inline text is checked as it is set: not empty, no placeholder but the ones that are filled in, and it names
    the brief (`{brief}`, or with `source` the brief's own file name), since a text that does not tells the agent
    nothing to work on after its first compaction."""
    keys = set(DEFAULTS) | ({"run"} if allow_run else set())
    unknown = sorted(set(over) - keys)
    if unknown:
        raise Problem(f"unknown setting(s) {', '.join(unknown)}: the keys are {', '.join(sorted(keys))}")
    if "cycles" in over and not str(over["cycles"]).isdigit():
        raise Problem("cycles is a count, 0 for no limit")
    if "holdAfter" in over and over["holdAfter"] not in ("yes", "no"):
        raise Problem("holdAfter is yes (hold the queue once this brief is done) or no")
    if "generatedBrief" in over and over["generatedBrief"] not in ("next", "end"):
        raise Problem("generatedBrief is next (right after its list) or end (the end of the queue)")
    if "kind" in over and over["kind"] not in ("auto", *KIND_PROMPT):
        raise Problem(f"kind is {', '.join(KIND_PROMPT)} or auto (what `add` made of the brief's text)")
    if root is not None and over.get("prompt") not in (None, BY_KIND):
        template = root / PROMPT_TEMPLATE.format(over["prompt"])
        try:
            single_run.template_texts(template.read_text(), {}, PROMPT_TEMPLATE.format(over["prompt"]))
        except OSError:
            there = sorted(p.name[len("domain-prompt-"):-3] for p in (root / LOOPS).glob("domain-prompt-*.md"))
            raise Problem(f"no prompt template {PROMPT_TEMPLATE.format(over['prompt'])}: the templates here are {', '.join(there) or 'none'}, "
                          f"`{BY_KIND}` takes the one of the brief's kind, and first=... continue=... give texts inline") from None
        except single_run.Problem as e:
            raise Problem(str(e)) from None
    for key, fills in TEXT_KEYS.items():
        text = over.get(key)
        if not text:
            continue  # KEY= takes an inline text away again: the template's text is back
        if len(text) > TEXT_MAX:
            raise Problem(f"{key}: {len(text):,} characters, over the {TEXT_MAX:,} a text given inline may have: name a template (prompt=NAME)")
        strange = sorted(set(re.findall(r"\{([A-Za-z_]\w*)\}", text)) - set(fills))
        if strange:
            raise Problem(f"{key}: {', '.join('{' + n + '}' for n in strange)} is not filled in: a text names "
                          + " and ".join("{" + n + "}" for n in fills))
        if "{brief}" not in text and not (source and Path(source).name in text):
            raise Problem(f"{key}: the text does not name the brief ({{brief}} stands for its path): after a compaction the agent "
                          "would not be told what to work on")
        if key == "setupFirst" and "{record}" not in text:
            raise Problem("setupFirst: the text does not say where the setup is written down ({record})")
    return over


def kind_of(s: dict, entry: dict) -> str:
    """What a brief is for, `pull-requests` or `product`: what its settings say, else what `add` made of its text,
    else, for an entry from before kinds were recorded (2026-12-03), what its fields show. An entry that shows
    nothing is from when every brief had the pull-request texts, and keeps them."""
    if s.get("kind") in KIND_PROMPT:
        return s["kind"]
    if entry.get("kind") in KIND_PROMPT:
        return entry["kind"]
    return "pull-requests"


def effective(data: dict, entry: dict) -> dict:
    s = {**DEFAULTS, **data["defaults"], **entry.get("settings", {})}
    if entry.get("generatedBy"):
        s.update(prompt="project", generate="none")
        if entry.get("project") and s["setup"] == "none":
            s["setup"] = single_run.SETUP_MODEL
    elif entry.get("project") and s["generate"] == "none":
        s["generate"] = single_run.GENERATE_MODEL
    s["kind"] = kind_of(s, entry)
    if s["prompt"] == BY_KIND:  # nothing names a template: the one of the brief's kind
        s["prompt"] = KIND_PROMPT[s["kind"]]
    return s


def self_commissioning(text: str) -> list[str]:
    """The lines of a brief that tell whoever reads it to queue or start it. A brief is read by the agent that
    works it, and an agent never starts a run or queues its own brief: how to queue a brief is said to the
    person, outside it."""
    body = re.sub(r"\A---[ \t]*\n.*?\n---[ \t]*\n", "", text, flags=re.S)
    return [f"line {n}: {' '.join(line.split())[:160]}" for n, line in enumerate(body.splitlines(), 1 + text.count("\n") - body.count("\n"))
            if SELF_COMMISSION.search(line)]


def workflow_name(entry: dict) -> str:
    return "Proof Workflow" if entry.get("project") or entry.get("brief") or entry.get("generatedBy") else "Brief Workflow"


def name_for(path: Path, taken: set[str]) -> str:
    stem = re.sub(r"[^a-z0-9]+", "-", path.stem.lower()).strip("-")
    stem = re.sub(r"-brief$", "", stem)[:40].strip("-") or "brief"
    name, n = stem, 2
    while name in taken:
        name, n = f"{stem}-{n}", n + 1
    return name


def placed(entries: list[dict], entry: dict, where: str | None, other: str | None) -> None:
    if where is None:
        entries.append(entry)
        return
    if where == "first":
        at = next((i for i, e in enumerate(entries) if e["state"] == "queued"), len(entries))
        entries.insert(at, entry)
        return
    i = next((i for i, e in enumerate(entries) if e["name"] == other), None)
    if i is None:
        raise Problem(f"no brief {other} on the queue")
    entries.insert(i + 1 if where == "after" else i, entry)


def position(a: argparse.Namespace) -> tuple[str | None, str | None]:
    if getattr(a, "first", False):
        return "first", None
    if getattr(a, "after", None):
        return "after", a.after
    if getattr(a, "before", None):
        return "before", a.before
    return None, None


def pull_requests(text: str) -> list[str]:
    """The pull requests a text names, as owner/repo#number, in order and each once."""
    out = []
    for owner, repo, number in PULL.findall(text):
        key = f"{owner}/{repo}#{number}"
        if key.lower() not in [k.lower() for k in out]:
            out.append(key)
    return out


# The four rules for each case that the generation template gives a brief author (VF-075), as far as a written brief
# shows them to a count: the two roles the rules name for a claim row, and the words that leave an order open. The
# count is for whoever compares the brief, and is never a verdict: whether a `Variation` row changes one input, and
# whether an order may stay open, takes reading the case.
VARIATION, REMAINING_DEFECT = "Variation", "Remaining defect"
CLAIM_ROW = re.compile(r"^\|[^|\n]*?\.\d+\s*·\s*([^|\n]+?)\s*\|", re.M)  # `| ID.N · Role |`, the handoff's format
ORDER_OPEN = re.compile(r"\b(?:either|any|no particular|arbitrary) order\b|\bas (?:a |an unordered )?sets?\b"
                        r"|\border[- ]insensitive\b|\b(?:regardless|irrespective) of (?:the |their )?order\b", re.I)


def case_rules(text: str) -> dict:
    """What a brief shows of the four case rules. Its cases are the sections with claim rows in the handoff's format:
    how many have a `Variation` row and which have none, how many `Remaining defect` rows there are, and which cases
    have words that leave an order open."""
    cases, variation, remaining, without, order_open = 0, 0, 0, [], []
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        roles = [role.lower() for role in CLAIM_ROW.findall(section)]
        if not roles:
            continue
        cases += 1
        name = re.split(r" [·—] ", section.splitlines()[0], maxsplit=1)[0].strip()
        if any(VARIATION.lower() in role for role in roles):
            variation += 1
        else:
            without.append(name)
        remaining += sum(REMAINING_DEFECT.lower() in role for role in roles)
        if ORDER_OPEN.search(section):
            order_open.append(name)
    return {"cases": cases, "variation": variation, "withoutVariation": without, "remainingDefect": remaining,
            "orderLeftOpen": order_open}


def rules_note(rules: dict) -> str:
    """The count of `case_rules` in a sentence, for a person."""
    if not rules["cases"]:
        return ("no section of it has claim rows in the handoff's format (`| ID.N · Role |`), so the four case rules "
                "could not be counted")

    def some(n: int, what: str) -> str:
        return f"{n} {what}" + ("" if n == 1 else "s")

    def named(names: list[str]) -> str:
        return ", ".join(names[:8]) + (f" and {len(names) - 8} more" if len(names) > 8 else "")
    note = f"a `{VARIATION}` row in {rules['variation']} of its {some(rules['cases'], 'case')}"
    if rules["withoutVariation"]:
        note += f" (none in {named(rules['withoutVariation'])})"
    note += f", {some(rules['remainingDefect'], f'`{REMAINING_DEFECT}` row')}"
    if rules["orderLeftOpen"]:
        note += (f", and words that leave an order open in {some(len(rules['orderLeftOpen']), 'case')} "
                 f"({named(rules['orderLeftOpen'])}), which is right only where a contract leaves the order unspecified")
    return note


# A line of a list of pull requests: the URL alone, or as a Markdown link, bulleted, numbered or bare.
PULL_LINE = re.compile(r"\s*(?:[-*+]|\d+[.)])?\s*(?:\[[^\]]*\]\(\s*<?|<)?" + PULL.pattern + r"[^\s)>]*>?\s*\)?\s*")


def is_pull_request_list(text: str) -> bool:
    """A list of pull requests, not a brief: every line with words on it is a pull request's link (a heading
    aside). A brief that mentions one in a sentence is a brief."""
    lines = [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    return bool(lines) and all(PULL_LINE.fullmatch(l) for l in lines)


def make_entry(root: Path, data: dict, source: Path, name: str | None = None, where: str | None = None,
               other: str | None = None, over: dict | None = None, *, recover: bool = False) -> dict:
    """A brief's entry, or a list of pull requests' entry, put on the queue DATA (read under its lock): the file's
    copy is written into llm-dlc/loops/, and the caller logs the entry and commits the copy."""
    source = source.expanduser().resolve()
    if not source.is_file():
        raise Problem(f"no brief at {source}")
    text = source.read_text()
    over = {**front_matter(text), **(over or {})}
    if over.get("generate") in (None, "auto") and is_pull_request_list(text):
        over["generate"] = single_run.GENERATE_MODEL
    elif over.get("generate") == "auto":
        over.pop("generate")
    checked(over, root=root if (root / LOOPS).is_dir() else None, source=str(source))
    generating = over.get("generate", "none") != "none"
    if generating and not pull_requests(text):
        raise Problem(f"{shown(source)} names no GitHub pull request (https://github.com/OWNER/REPO/pull/N): a "
                      f"generation phase writes a brief from a list of them")
    copy = f"{LOOPS}/{source.name}"
    try:
        inside = source.relative_to(root.resolve())
    except ValueError:
        inside = None
    for e in data["entries"]:
        if Path(e["source"]).expanduser().resolve() == source and e["state"] != "removed":
            raise Problem(f"{shown(source)} is on the queue already, as {e['name']}")
    taken = {e["name"] for e in data["entries"]}
    name = name or name_for(source, taken)
    if name in taken:
        raise Problem(f"a brief named {name} is on the queue already")
    single_run.Run(root, name + "-setup")  # the name must make valid run names
    extra = {}
    if generating:
        try:
            single_run.Run(root, name + "-generate")
            single_run.Run(root, name + "-brief-setup")
        except single_run.Problem:
            raise Problem(f"{name} is too long for the names of its runs ({name}-brief-setup): give a shorter --name")
        # The brief the author writes, in the checkout, and its copy beside the list, which is queued as a brief of
        # the user's once it is written: its setup notes go there. Neither may exist yet.
        written, beside = f"{LOOPS}/{name}-brief.md", source.parent / f"{name}-brief.md"
        for path in (root / written, beside):
            if path.exists() and not recover:
                raise Problem(f"{shown(path)} exists: the brief generated from {shown(source)} would overwrite it. "
                              f"Give another --name")
        extra = {"brief": written, "beside": shown(beside), "pullRequests": pull_requests(text)}
    target = root / copy
    if inside is None:
        if target.exists() and target.read_text() != text:
            raise Problem(f"{copy} exists and differs from {shown(source)}: name the brief's file differently")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    else:
        copy = str(inside)
    # What the brief is for decides the texts it gets when nothing names any (KIND_PROMPT): it proves pull requests
    # when it is a list of them or names any, and is product work otherwise. `kind=...` says so where this is wrong.
    kind = "pull-requests" if generating or pull_requests(text) else "product"
    warnings = [f"the brief tells whoever reads it to queue or start it ({where_}): an agent never queues its own brief, so say "
                f"that to the person, outside the brief" for where_ in self_commissioning(text)]
    entry = {"name": name, "source": shown(source), "copy": copy, "settings": over, "state": "queued", "done": [],
             "runs": {}, "added": now(), "kind": kind, **({"warnings": warnings} if warnings else {}), **extra}
    placed(data["entries"], entry, where, other)
    return entry


def queued(root: Path, entry: dict, where: str | None = None, other: str | None = None, why: str = "") -> None:
    """An entry just made, logged and its copy committed."""
    at = "at the head" if where == "first" else f"{where} {other}" if where else "at the end"
    over = entry["settings"]
    log(root, "add", entry["name"], source=entry["source"], copy=entry["copy"], settings=over, workflow=workflow_name(entry),
        **({"project": entry["project"], "queueFile": shown(root / QUEUE),
            "submission": entry.get("submission")} if entry.get("project") else {}),
        **({"position": where, "other": other} if where else {}),
        **({"brief": entry["brief"], "pullRequests": len(entry["pullRequests"])} if entry.get("brief") else {}),
        **({"generatedBy": entry["generatedBy"]} if entry.get("generatedBy") else {}))
    if entry.get("brief"):
        commit(root, [entry["copy"], LOG, *entry.get("projectFiles", [])],
               f"Queue a brief to be generated from {len(entry['pullRequests'])} pull requests: {entry['name']}",
               f"The list of pull requests {entry['source']} is copied unchanged to {entry['copy']} and put on the brief "
               f"queue (llm-dlc/tools/brief_queue.py), {at}. A brief author ({over['generate']}) writes its brief into "
               f"{entry['brief']}, and that brief is then queued "
               + ("right after the list" if over.get("generatedBrief", DEFAULTS["generatedBrief"]) == "next"
                  else "at the end")
               + ", with a setup phase and a domain run as any other.")
    else:
        commit(root, [entry["copy"], LOG], f"Queue the brief {entry['name']}",
               f"The brief {entry['source']} is copied unchanged to {entry['copy']} and put on the brief queue "
               f"(llm-dlc/tools/brief_queue.py), {at}" + (f", with its own settings {json.dumps(over)}" if over else "")
               + (f". {why}" if why else "") + ".")


def add(root: Path, source: Path, name: str | None = None, where: str | None = None, other: str | None = None,
        over: dict | None = None) -> dict:
    with locked(root) as data:
        entry = make_entry(root, data, source, name, where, other, over)
        if entry.get("brief"):
            entry["routingFile"] = str(Path(entry["brief"]).with_suffix(".routing.json"))
        took = effective(data, entry)
    queued(root, entry, where, other)
    for warning in entry.get("warnings") or []:
        print(f"warn: {entry['name']}: {warning}", file=sys.stderr)
    # What the entry will be told, said when it is queued: the kind `add` took it for decides the default texts.
    entry["texts"] = {"kind": took["kind"], "prompt": took["prompt"],
                      **{k: "given inline" for k in TEXT_KEYS if took.get(k)}}
    return entry


def project_status(root: Path, url: str, revision: str | None = None, *, selected=None, live=False, assessment=None) -> dict:
    record = selected or project_pr.lookup(root, url, revision, assessment)
    directory = project_pr.folder(record)
    rows = [e for e in read(root)["entries"] if e.get("project") == str(directory)]
    entry = next((e for e in rows if e.get("generatedBy")), rows[0] if rows else {})
    state = entry.get("state", "submitted")
    review = root / directory / "review.json"
    published = json.loads(review.read_text()) if review.is_file() else {}
    stopped = root / directory / "setup-stop.json"
    setup_stop = json.loads(stopped.read_bytes()).get("firstBlocker") if stopped.is_file() and not (stopped.parent / "handoff.json").is_file() else None
    jobs = []
    if live and (root / directory / "job.manifest.json").is_file():
        import project_evidence
        batch = project_evidence.load(root / directory / "job.manifest.json")["batch"]
        snapshot = project_evidence.job_setup.pipeline("view", "--batch", batch)
        if snapshot.stdout:
            for j in json.loads(snapshot.stdout)["jobs"]:
                jobs.append({"job": j["id"], "state": j["state"], "why": project_pr.public_reason(j["why"]),
                             "receiptCommit": (j.get("result") or {}).get("commit")})
    return {**record, "workflow": "Proof Workflow", "state": (published.get("state") if published.get("state") != "queued" else None) or
            ("open" if record.get("blocker") or setup_stop else state), "queueEntry": entry.get("name", record["entry"]),
            "generation": entry.get("generation"), "disposition": entry.get("disposition"),
            "firstBlocker": published.get("firstBlocker") or record.get("blocker") or setup_stop or entry.get("problem"), "report": str(directory / "review.md"), "jobs": jobs}


def show_project(row):
    print(f"Proof Workflow · {row['url']} · {row['state']}")
    if row.get("before"):
        print(f"  {row['kind'].capitalize()} comparison  {row['before'][:12]} → {row['after'][:12]}")
    if row.get("firstBlocker"):
        print(f"  First blocker  {row['firstBlocker']}")
    for job in row["jobs"]:
        print(f"  {job['job']}  {job['state']}")
    print(f"  Review  {row['report']}")


def watcher_root(root):
    if not (root / ".jj").exists():
        return root
    default = run_common.jj(root, "workspace", "root", "--name", "default", snapshot=False)
    if default.returncode or not default.stdout.strip():
        raise Problem("cannot locate the default workspace that owns the watcher's project queue")
    return Path(default.stdout.strip()).resolve()


def submit_project(root: Path, argument: str, get=None, *, assessment=None, revision=None, audit=False, reuse_from=None, routing_index=None, correction=None) -> list[dict]:
    if assessment is not None:
        project_pr.assessment_key(assessment)
    if correction and (not assessment or reuse_from):
        raise Problem("a corrected subject or method needs its own assessment and fresh qualification")
    amendment = json.loads(Path(correction).read_bytes()) if correction else None
    if reuse_from and (not assessment or audit or not re.fullmatch("[0-9a-f]{40}", reuse_from)):
        raise Problem("select a reassessment key and full baseline commit for evidence reuse")
    if (revision or audit) and not assessment:
        raise Problem("select a reassessment key for a pinned replay or an optional audit")
    if argument.lower().startswith(("http:", "https:")):
        urls = [project_pr.canonical(argument)]
    else:
        path = Path(argument).expanduser()
        if not path.is_file() or not is_pull_request_list(source := path.read_text()):
            raise Problem("prove expects a public GitHub PR URL or a file listing PR URLs")
        urls = [project_pr.canonical(f"https://github.com/{owner}/{repo}/pull/{number}")
                for owner, repo, number in PULL.findall(source)]
    frozen = {}
    if routing_index is not None:
        index = json.loads(Path(routing_index).read_bytes())
        members = [r for r in index["positions"] if r["url"] in urls]
        if index.get("schema") != "project-generation-routing/v1" or [r["url"] for r in members] != urls:
            raise Problem("the routing generation has different PRs or input positions")
        frozen = {r["url"]: r for r in members}
        for r in members:
            if project_routing.digest(r["routing"]) != r["routingSha256"] or r["routing"]["revisions"] != r["revisions"]:
                raise Problem("a frozen source decision has different evidence or revisions")
    # All project submissions use the watcher's queue. Read the supplied list in the caller's checkout first.
    root = watcher_root(root)
    if (revision or correction) and len(set(urls)) != 1:
        raise Problem("a pinned revision selects one PR")
    result = []
    collector = None
    completed_files = []
    batch_id = proof_line.digest([urls, assessment] if assessment else urls)
    seen = set()
    for position, url in enumerate(urls, 1):
        if url in seen:
            continue
        seen.add(url)
        try:
            if assessment:
                original = project_pr.lookup(root, url, revision or (frozen[url]["revisions"]["fix"] if url in frozen else None))
                if original.get("blocker"):
                    raise project_pr.Problem(original["blocker"])
                record = {k: original[k] for k in ("schema", "url", "before", "after", "kind", "title", "submittedHead",
                                                   "targetTip", "method", "compare", "variant") if k in original}
                record["assessment"] = assessment
                if reuse_from:
                    record["reuseFrom"] = reuse_from
                missing = {"url": url, "assessment": assessment}
                for wanted in ({"parent": original["before"], "fix": original["after"]}, None):
                    stop = project_pr.folder({**missing, "requestedRevisions": wanted}) / "first-publication-stop.json"
                    if (root / stop).is_file():
                        record["discoveryStop"] = str(stop)
                        break
                record["previousReport"] = str(project_pr.folder(original) / "review.md")
                former = [json.loads(p.read_bytes()) for p in (root / project_pr.folder(original) / "assessments").glob("*/comparison.json")
                          if p.parent.name != assessment and (p.parent / "review.json").is_file()]
                if former:
                    prior = max(former, key=lambda r:r["submittedAt"])
                    record["previousReport"] = str(project_pr.folder(prior) / "review.md")
            else:
                record = project_pr.comparison(url, get or project_pr.github)
        except project_pr.Problem as exc:
            if assessment and revision:
                raise Problem(str(exc)) from None
            record = {"schema": "project-pr-comparison/v1", "url": url, "blocker": str(exc)}
        except (KeyError, TypeError, AttributeError) as exc:
            record = {"schema": "project-pr-comparison/v1", "url": url,
                      "blocker": f"incomplete GitHub comparison metadata; recover the missing revision field ({exc})"}
        if assessment and record.get("blocker"):
            record["assessment"] = assessment
            if reuse_from:
                record["reuseFrom"] = reuse_from
            if url in frozen and all(frozen[url]["revisions"].values()):
                record["requestedRevisions"] = frozen[url]["revisions"]
        elif url in frozen and {"parent": record.get("before"), "fix": record.get("after")} != frozen[url]["revisions"]:
            raise Problem("the resolved comparison differs from the selected generation")
        directory = project_pr.folder(record)
        name = project_pr.run_name(record)
        made = None
        prepared_routing = None
        if not record.get("blocker") and not (root / directory / "comparison.json").is_file():
            prepared_routing = project_routing.assess(record, audit, get or project_pr.github)
        with locked(root) as data:
            path = root / directory / "comparison.json"
            if path.is_file() and record.get("kind") and json.loads(path.read_text()).get("kind") != record["kind"]:
                record["variant"] = record["kind"]
                directory, name = project_pr.folder(record), project_pr.run_name(record)
                path = root / directory / "comparison.json"
            if not path.is_file():
                previous = project_pr.history(root, url)
                record.update(submittedAt=datetime.now(timezone.utc).isoformat(timespec="microseconds"), entry=name)
                if previous and not assessment:
                    record["previousReport"] = str(project_pr.folder(previous[0]) / "review.md")
                if not assessment and (hints := project_pr.project_hints(root, url)):
                    record["projectHints"] = hints
                path.parent.mkdir(parents=True, exist_ok=True)
                files = [str(directory / "comparison.json")]
                if not record.get("blocker"):
                    routing = prepared_routing or project_routing.assess(record, audit, get or project_pr.github)
                    if url in frozen and routing != frozen[url]["routing"]:
                        raise Problem("the pinned source no longer reproduces the supplied generation")
                    import project_evidence
                    if amendment:
                        project_evidence.write(path.parent / "routing-before.json", routing)
                        routing = project_routing.amend(routing, amendment)
                        project_evidence.write(path.parent / "routing-correction.json", amendment)
                        files.extend(str(directory / n) for n in ("routing-before.json","routing-correction.json"))
                    record["routingSha256"] = project_routing.digest(routing)
                    project_evidence.write(path.parent / "routing.json", routing)
                    files.append(str(directory / "routing.json"))
                    if routing["decision"] != "scope":
                        record["setup"] = project_pr.setup_request(root, record)
                        if record["setup"].get("created"):
                            files.append(record["setup"]["request"])
                seed = path.parent / f"{name}-urls.md"
                note = (f"\nThe frozen routing decision is `{directory}/routing.json` "
                        f"with digest `{record['routingSha256']}`.\n" if record.get("routingSha256") else "")
                project_pr.atomic_text(seed, f"# Proof Workflow\n\n{url}\n\n## Pinned comparison in `{files[0]}`\n{note}")
                project_pr.atomic_text(path, json.dumps(record, indent=2) + "\n")
            else:
                record = json.loads(path.read_text())
                seed = path.parent / f"{name}-urls.md"
                files = [str(directory / "comparison.json")]
                if record.get("routingSha256"):
                    routing = project_routing.checked(path.parent, record)
                    if url in frozen and (routing.get("supersedes") or record["routingSha256"]) != frozen[url]["routingSha256"]:
                        raise Problem("this assessment key is frozen to another source decision")
                    if routing.get("correctionSha256") != (project_routing.digest(amendment) if amendment else None):
                        raise Problem("this assessment key already has a different source correction")
                    if record.get("reuseFrom") != reuse_from:
                        raise Problem("this reassessment key is frozen to another evidence registration")
                    if assessment and routing["auditRequested"] != audit:
                        raise Problem("this reassessment key already has a different audit choice")
                    files.append(str(directory / "routing.json"))
                if record.get("setup", {}).get("created"):
                    files.append(record["setup"]["request"])
                if (not reuse_from and record.get("routingSha256") and routing["decision"] == "scope"
                        and any(e.get("project") == str(directory) and "publish" in e.get("done", [])
                                for e in data["entries"])):
                    import project_review
                    if project_review.published_scope(path.parent, record):
                        result.append(project_status(root, url, selected=record))
                        continue
            if assessment and record.get("blocker"):
                import project_review
                if record.get("reuseFrom") != reuse_from:
                    raise Problem("this reassessment key is frozen to another evidence registration")
                project_review.record_publication_stop(root, record, record["blocker"])
                completed_files.append(str(directory))
            elif record.get("routingSha256") and (routing["decision"] == "scope" or reuse_from):
                import project_evidence
                import project_review
                import immutable
                try:
                    if reuse_from:
                        import project_assessment
                        plan = project_assessment.register(root, record, routing, reuse_from)
                        completed_files.extend(project_assessment.recover_inputs(root, record, reuse_from))
                    else:
                        plan = project_routing.source_plan(record, routing)
                    immutable.publish(path.parent / "plan.json", immutable.encoded(plan))
                    if routing["decision"] == "scope":
                        handover = project_evidence.handoff(root, record, {})
                    else:
                        handover = {"schema": "project-reuse-handoff/v1", "url": url, "assessment": assessment,
                                    "revisions": routing["revisions"], "routingSha256": record["routingSha256"],
                                    "reuse": plan["reuse"], "tasks": []}
                    immutable.publish(path.parent / "handoff.json", immutable.encoded(handover))
                    if reuse_from and collector is None:
                        collector = project_evidence.job_setup.queue_view()
                    project_review.publish(root, record, collector or {"jobs": []})
                except (project_evidence.job_setup.Problem, OSError, KeyError, ValueError) as exc:
                    project_review.record_publication_stop(root, record, str(exc))
                    completed_files.append(str(directory))
                    result.append(project_status(root, url, selected=record))
                    continue
                handoff_stage = "reuse-handoff" if reuse_from else "source-handoff"
                generation = proof_line.digest([str(directory),record["routingSha256"],project_routing.digest(plan)])
                immutable.publish(path.parent / "admission.json", immutable.encoded({
                    "schema":"project-routing-admission/v1","case":str(directory),"generation":generation,
                    "assessment":assessment,"planSha256":project_routing.digest(plan),
                    "routingSha256":record["routingSha256"],"handoffSha256":project_routing.digest(handover),
                    "handoff":"reuse-handoff" if reuse_from else "source-handoff","newSetupTasks":0,"newProofJobs":0}))
                if not any(e["name"] == name for e in data["entries"]):
                    data["entries"].append({"name": name, "state": "done", "ended": now(), "added": record["submittedAt"],
                                            "project": str(directory), "source": str(seed), "copy": str(seed.relative_to(root)),
                                            "runs": {}, "done": ["classify", handoff_stage, "publish"], "settings": {},
                                            "disposition": plan["route"]["kind"], "submission": {"batch": batch_id, "position": position}})
                    log(root, handoff_stage, name, project=str(directory), decision=record["routingSha256"])
                direct_entry = next(e for e in data["entries"] if e["name"] == name)
                direct_entry["generation"] = generation
                direct_entry["done"] = ["classify", handoff_stage, "publish"]
                if reuse_from:
                    completed_files.append(str(directory))
                else:
                    commit(root, [str(directory), LOG], "Publish the project review from its registered evidence", record["url"])
            elif record.get("blocker"):
                review = directory / "review.md"
                if not (root / review).exists():
                    (root / review).write_text(f"# Proof Workflow review\n\n{url}\n\nOpen at revision discovery. "
                                               f"{record['blocker']}.\n")
                files.extend([str(seed.relative_to(root)), str(review)])
                if not any(e["name"] == name for e in data["entries"]) and not (root / LOOPS / f"{name}-brief.md").exists():
                    made = make_entry(root, data, seed, name=name, over={"generate": single_run.GENERATE_MODEL})
                    made.update(project=str(directory), projectFiles=files)
            elif not any(e["name"] == name and e["state"] != "removed" for e in data["entries"]):
                report_json = path.parent / "review.json"
                if report_json.is_file() and json.loads(report_json.read_text()).get("state") == "reported":
                    result.append(project_status(root, url, selected=record))
                    continue
                written = root / LOOPS / f"{name}-brief.md"
                recover = written.is_file()
                if recover:
                    saved = subprocess.run(["git", "-C", str(root), "show", "HEAD:" + str(written.relative_to(root))],
                                           capture_output=True)
                    if saved.returncode or saved.stdout != written.read_bytes():
                        raise Problem("the previous generated brief must be committed before it can be resumed")
                    prose = written.read_text()
                    if any(value not in prose for value in (url, record["before"], record["after"], record["setup"]["request"])):
                        raise Problem("the existing generated brief is for different project inputs")
                if any(e["name"] == name and e["state"] == "removed" for e in data["entries"]):
                    raise Problem(f"{name} was removed from this queue; its comparison record is still available")
                made = make_entry(root, data, seed, name=name, over={"generate": single_run.GENERATE_MODEL}, recover=recover)
                if recover:
                    made["recoveredGeneration"] = str(written.relative_to(root))
                review = path.parent / "review.md"
                if not review.exists():
                    review.write_text(f"# Proof Workflow review\n\n{record['title']}\n\nQueued for brief generation. "
                                      f"[Pinned {record['kind']} comparison]({record['compare']})\n")
                    files.append(str(review.relative_to(root)))
                made.update(project=str(directory), projectFiles=files)
            # The watcher may run next immediately. Publish queue state only after its inputs are committed.
            if made:
                made["submission"] = {"batch": batch_id, "position": position, "queue": shown(root / QUEUE)}
                older = {str(project_pr.folder(p)) for p in project_pr.history(root, url)
                         if not assessment and project_pr.folder(p) != directory}
                for prior in data["entries"]:
                    if prior is not made and prior.get("project") in older:
                        prior["supersededBy"] = str(directory)
                queued(root, made)
            elif record.get("blocker") and not assessment:
                commit(root, files, f"Record the open project comparison for {url}", record["blocker"])
        result.append(project_status(root, url, selected=record))
    # The same URL list can later resolve to new heads. Retain each resolved batch and its original ordering.
    by_url = {r["url"]: r for r in result}
    members = [{"position": i, "url": url, "case": str(project_pr.folder(by_url[url]))} for i, url in enumerate(urls, 1)]
    batch_path = Path("verification/project-submissions") / batch_id / (proof_line.digest(members) + ".json")
    import immutable
    immutable.publish(root / batch_path, immutable.encoded({"schema": "project-submission/v1", "members": members}))
    commit(root, [str(batch_path), *completed_files, *([LOG] if completed_files else [])], "Record the revision pairs and input order of a project submission",
           "Each input position names its immutable project comparison, including duplicates and unresolved entries.")
    for row in result:
        row["submissionBatch"] = batch_id
    return result


def take_inbox(root: Path) -> list[str]:
    folder = inbox()
    if not folder.is_dir():
        return []
    known = {Path(e["source"]).expanduser().resolve() for e in read(root)["entries"] if e["state"] != "removed"}
    added = []
    for path in inbox_briefs(folder):
        if path.resolve() not in known:
            added.append(add(root, path)["name"])
    return added


def run_tool(root: Path, *args: str) -> dict:
    """A single_run.py command, in this process: what it printed, as data, or the problem it named."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = single_run.main([str(a) for a in args], root=root)
    if status != 0:
        raise Problem(f"single_run.py {' '.join(map(str, args[:2]))}: {(err.getvalue() or out.getvalue()).strip()}")
    try:
        return json.loads(out.getvalue())
    except ValueError:
        return {"output": out.getvalue().strip()}


def onto_line(root: Path, workspace: str) -> str:
    """landing.onto_line, with its refusal as this tool's."""
    try:
        return landing.onto_line(root, workspace)
    except run_common.Problem as e:
        raise Problem(str(e))


def inline_text(text: str, brief: str, record: str = "") -> str:
    """A text given inline with its placeholders filled in, as a template's are."""
    return single_run.template_texts(f"## First text\n\n{text}\n\n## Continue message\n\n-\n", {"brief": f"`{brief}`", "record": record})[0]


def prompt_files(root: Path, entry: dict, s: dict) -> tuple[Path, Path]:
    template = root / PROMPT_TEMPLATE.format(s["prompt"])
    first = inline_text(s["first"], entry["source"]) if s.get("first") else None
    cont = inline_text(s["continue"], entry["source"]) if s.get("continue") else None
    if first is None or cont is None:  # the template gives what the entry does not give itself
        try:
            texts = single_run.setup_texts(template.read_text(), entry["source"], "")
        except OSError:
            raise Problem(f"no prompt template {template.relative_to(root)}")
        first, cont = first or texts[0], cont or texts[1]
    if directory := entry.get("project"):
        pair = json.loads((root / directory / "comparison.json").read_text())
        detail = (f"\n\nThis Proof Workflow review belongs in `{directory}`. Its verified pair is "
                  f"{pair['before']} and {pair['after']}. Use `{pair['setup']['request']}` and the worker commands in "
                  "`llm-dlc/project-proof.md`. Preserve all registered claims and publish the review there.")
        first, cont = first + detail, cont + detail
    folder = Path.home() / ".cache" / "in-the-loop" / "prompts"
    folder.mkdir(parents=True, exist_ok=True)
    paths = folder / f"{entry['name']}-prompt.txt", folder / f"{entry['name']}-continue.txt"
    paths[0].write_text(first)
    paths[1].write_text(cont)
    return paths


def run_state(root: Path, name: str) -> str:
    run = single_run.Run(root, name)
    data = run.read()
    if not data.get("session"):
        return "none"
    return "running" if run.running() else "stopped"


def step(root: Path, data: dict, entry: dict, s: dict, name: str, finished: bool) -> dict | None:
    """Do one step. None means it is done; a dict means stop here (a run started, or one is under way or stopped)."""
    if name == "setup-start" and entry.get("project"):
        directory = root / entry["project"]
        pair = json.loads((directory / "comparison.json").read_bytes())
        routing = project_routing.checked(directory, pair)
        if routing and routing["decision"] == "open":
            return {"project": entry["project"], "problem": routing["firstBlocker"]}
    if name in ("generate-start", "generate-land") and entry.get("recoveredGeneration"):
        return None
    if name in ("generate-start", "setup-start", "domain-start"):
        kind = name.split("-")[0]
        run = entry["runs"].get(kind) or (entry["name"] if kind == "domain" else f"{entry['name']}-{kind}")
        state = run_state(root, run)
        if state != "none":  # started by an earlier `next` that was cut off before it recorded the step
            entry["runs"][kind] = run
            return None
        moved = onto_line(root, s["workspace"])
        common = ["--workspace", s["workspace"], "--memory", s["memory"], "--cycles", s["cycles"]]
        if kind == "generate":
            # The brief author's own session, which every generation continues: never the domain runs'.
            session = (data.get("lastGenerateSession") if s["generateSession"] == "previous" else None
                       if s["generateSession"] == "new" else s["generateSession"])
            out = run_tool(root, "generate", run, "--input", entry["copy"], "--output", entry["brief"],
                           "--client", s["generateClient"], "--model", s["generate"], "--effort", s["generateEffort"],
                           "--compact-at", s["generateCompactAt"], *common, *(["--session", session] if session else []))
            data["lastGenerateSession"] = out.get("session") or session
        elif kind == "setup":
            own = []  # the entry's own setup texts: the setup command fills in the brief and the record, as in its template
            for key, flag in (("setupFirst", "--prompt-file"), ("setupContinue", "--continue-file")):
                if s.get(key):
                    folder = Path.home() / ".cache" / "in-the-loop" / "prompts"
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / f"{entry['name']}-{key}.txt").write_text(s[key] + "\n")
                    own += [flag, str(folder / f"{entry['name']}-{key}.txt")]
            out = run_tool(root, "setup", run, "--brief", entry["copy"], "--model", s["setup"], "--effort", s["setupEffort"], *common, *own)
        else:
            first, cont = prompt_files(root, entry, s)
            session = (previous_session(data, s["client"]) if s["session"] == "previous" else None
                       if s["session"] == "new" else s["session"])
            out = run_tool(root, "start", run, "--prompt-file", first, "--continue-file", cont, "--brief", entry["copy"],
                           "--client", s["client"], "--model", s["model"], "--effort", s["effort"], *common,
                           *(["--session", session] if session else []))
            record_session(data, s["client"], out.get("session") or session)
        entry["runs"][kind] = run
        entry["state"] = kind
        return {"started": run, "workspace": moved, "session": out.get("session"), "model": out.get("model"),
                "next": f"watch it (`single_run.py wait {run}` as a background task); when it has finished, "
                        f"`brief_queue.py next --finished`"}
    if name in ("generate-land", "setup-land", "domain-land"):
        run = entry["runs"][name.split("-")[0]]
        state = run_state(root, run)
        if state == "running":
            return {"underWay": run, "next": f"`single_run.py wait {run}`: nothing to hand over yet"}
        if not finished:
            return {"stopped": run, "next": f"if {run} has finished, `brief_queue.py next --finished`; if it only waits on "
                                            f"its jobs, `single_run.py jobs {run}` and then `single_run.py start {run}`"}
        landed = single_run.Run(root, run).read().get("landed")
        if not landed and single_run.Run(root, run).read().get("workspace"):
            # The watcher's verdicts on the run, and the queue's log, are committed first: a landing that needs a
            # merge refuses while the default workspace has uncommitted files.
            mine = [f"llm-dlc/decisions/single-{run}.jsonl", f"llm-dlc/decisions/single-{run}.md", LOG]
            commit(root, mine, f"Record the watcher's decisions on {run}",
                   f"The watcher's verdicts on the single-agent run {run} (llm-dlc/decisions/single-{run}.jsonl), committed "
                   f"before the run lands, with the brief queue's log.")
            out = run_tool(root, "land", run)
            entry.setdefault("landed", {})[run] = out.get("commit") or out.get("landed")
        return None
    if name == "brief":
        return written_brief(root, data, entry)
    if name == "notes":
        run = entry["runs"]["setup"]
        source = str(Path(entry["source"]).expanduser())
        out = run_tool(root, "notes", run, "--to", source)
        project_files = []
        if directory := entry.get("project"):
            import project_evidence
            case = root / directory
            pair = project_evidence.load(case / "comparison.json")
            try:
                setup = project_evidence.handoff(root, pair, project_evidence.job_setup.queue_view())
                destination = case / "handoff.json"
            except (OSError, ValueError, KeyError, project_evidence.job_setup.Problem) as exc:
                setup = {"url": pair["url"], "setup": pair["setup"], "stoppedAt": "setup", "firstBlocker": str(exc)}
                destination = case / "setup-stop.json"
            project_evidence.write(destination, setup)
            project_files.append(str(destination.relative_to(root)))
        log(root, "notes", entry["name"], changed=out.get("changed", []))
        commit(root, [entry["copy"], LOG, *project_files], f"Put the setup record of {entry['name']} into its brief",
               f"The setup run {run} left a 'Setup record' section in its record (jobs/setup.py writes it, in five fixed "
               f"sections), and brief_queue.py put it into {entry['copy']} and {entry['source']}, for the domain agent.")
        return None
    if name == "checkpoint":
        if entry.get("project") and entry.get("generatedBy"):
            import project_evidence
            import project_review
            directory = root / entry["project"]
            pair = project_evidence.load(directory / "comparison.json")
            if not (directory / "plan.json").is_file():
                raise Problem(f"the domain run still owes the registered project plan at {entry['project']}/plan.json")
            try:
                review = project_review.publish(root, pair, project_evidence.job_setup.queue_view())
            except (ValueError, OSError, KeyError, project_evidence.job_setup.Problem) as exc:
                raise Problem(f"the Proof Workflow report could not be verified: {exc}") from None
            if review["state"] != "reported":
                return {"project": entry["project"], "next": "wait for the project's verification job receipts"}
            commit(root, [entry["project"]], f"Publish the Proof Workflow review for {pair['url']}",
                   "The project review is rendered from the registered claims, setup handoff and collected evidence.")
        entry["checkpoint"] = checkpoint(root)["checkpoint"]
        return None
    if name == "cleanup":
        entry["cleanup"] = cleanup(root)
        return None
    raise Problem(f"no step {name}")


def brief_place(s: dict, entry: dict) -> tuple[str | None, str | None]:
    """Where a list's generated brief is queued, as `placed` takes it: right after the list (generatedBrief=next), so
    that it is set up and proved before the next list starts, or at the end of the queue (generatedBrief=end)."""
    return ("after", entry["name"]) if s["generatedBrief"] == "next" else (None, None)


def written_brief(root: Path, data: dict, entry: dict) -> None:
    """The generated brief, landed: it is there, it is a brief, and it accounts for every pull request of the list.
    Its copy then goes beside the list, and that copy is queued as a brief of the user's, right after the list or at
    the end (generatedBrief), with the list's own settings but the generation's: its setup notes go there, and from
    there on nothing differs."""
    brief = root / entry["brief"]
    run = entry["runs"].get("generate")

    def again(why: str) -> Problem:
        # The run is continued and lands again: its next commits are not on the line yet.
        if "generate-land" in entry["done"]:
            entry["done"].remove("generate-land")
        if run:
            single_run.Run(root, run).update(landed=None)
        return Problem(f"{why}: continue the generation run (`single_run.py generate {run}`), and when it has finished, "
                       f"`brief_queue.py next --finished` lands it again and checks the brief")
    if not brief.is_file():
        raise again(f"the generation run {run} landed no brief at {entry['brief']}")
    text = brief.read_text()
    if not text.lstrip().startswith("# "):
        raise again(f"{entry['brief']} does not start with a title (`# ...`), as the handoff's format does")
    named = {k.lower() for k in pull_requests(text)}
    missing = [k for k in entry.get("pullRequests") or [] if k.lower() not in named]
    if missing:
        raise again(f"{entry['brief']} does not name {len(missing)} of the list's pull requests by URL "
                    f"({', '.join(missing[:5])}{'…' if len(missing) > 5 else ''})")
    if entry.get("routingFile") and not entry.get("project"):
        import project_evidence
        index = root / entry["routingFile"]
        if not index.is_file():
            raise again(f"freeze the ordered source routing at {entry['routingFile']}")
        document = project_evidence.load(index)
        source_urls = [project_pr.canonical(f"https://github.com/{a}/{b}/pull/{n}") for a,b,n in
                       PULL.findall((root / entry["copy"]).read_text())]
        rows = document.get("positions", [])
        if (document.get("schema") != "project-generation-routing/v1" or
                [(r.get("position"),r.get("url")) for r in rows] != list(enumerate(source_urls,1)) or
                any(r.get("routingSha256") != project_routing.digest(r.get("routing")) or
                    r["routing"].get("revisions") != r.get("revisions") or r["routing"].get("url") != r.get("url")
                    for r in rows)):
            raise again("the routing record does not cover every pinned comparison in input order")
        entry["routingSha256"] = project_evidence.digest(index.read_bytes())
        if all(r["routing"]["decision"] == "scope" for r in rows):
            for r in rows:
                pair = {"url":r["url"], "before":r["revisions"]["parent"], "after":r["revisions"]["fix"]}
                if project_routing.assess(pair, get=project_pr.github) != r["routing"]:
                    raise again("the source-only disposition differs from the original tree difference")
            entry["disposition"] = "pinned-source"
            log(root,"source-handoff",entry["name"],routingSha256=entry["routingSha256"],positions=len(rows))
            commit(root,[entry["brief"],entry["routingFile"],LOG],"Complete the source-scoped aggregate review",
                   "The original tree differences qualified every input position without upstream setup or proof jobs.")
            return None
    if directory := entry.get("project"):
        pair = json.loads((root / directory / "comparison.json").read_text())
        if pair.get("blocker"):
            # Even a URL whose revisions are unavailable went to the brief author. Keep the authored
            # stop alongside the immediate review. A repeat that resolves the pair gets a new comparison.
            if pair["blocker"] not in text:
                raise again(f"record the first missing revision fact from {directory}/comparison.json")
            entry["generationStop"] = pair["blocker"]
            log(root, "brief", entry["name"], brief=entry["brief"], workflow="Proof Workflow", stoppedAt="revision discovery")
            dest = root / directory / "review.md"
            project_pr.atomic_text(dest, f"# Proof Workflow review\n\n{pair['url']}\n\nOpen at revision discovery. "
                                   f"{pair['blocker']}. [Generated brief]({os.path.relpath(brief, dest.parent)})\n")
            commit(root, [str(dest.relative_to(root)), entry["brief"], LOG], "Record the project's revision discovery stop",
                   f"The generated brief for {pair['url']} identifies the missing comparison. Its review can be reopened by URL.")
            return None
        for key in ("before", "after"):
            if pair[key] not in text:
                raise again(f"the Proof Workflow brief is missing its verified {key} revision {pair[key]}")
        if pair["setup"]["request"] not in text:
            raise again(f"the Proof Workflow brief must hand setup its request {pair['setup']['request']}")
    beside = Path(entry["beside"]).expanduser()
    if beside.exists() and beside.read_text() != text:
        raise Problem(f"{entry['beside']} exists and differs from the generated brief: move it away, then run `next` again")
    beside.write_text(text)
    # What the brief shows of the four case rules is counted and said, and refuses nothing: a person compares it.
    entry["caseRules"] = case_rules(text)
    # So is what the brief names of the lookup of earlier work its author was told to run (earlier_work.py, VF-097
    # item 6), when the lookup is there beside it: a count for the watcher's judgment, and never a refusal.
    lookup = brief.with_name(brief.name.removesuffix(".md") + ".earlier-work.json")
    entry.pop("earlierWork", None)
    if lookup.is_file():
        import earlier_work
        try:
            entry["earlierWork"] = earlier_work.named(json.loads(lookup.read_text()), text)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            entry["earlierWork"] = {"unread": f"{lookup.relative_to(root)}: {type(e).__name__}: {e}"[:300]}
    log(root, "brief", entry["name"], brief=entry["brief"], copy=entry["beside"],
        pullRequests=len(entry.get("pullRequests") or []), caseRules=entry["caseRules"],
        **({"earlierWork": entry["earlierWork"]} if "earlierWork" in entry else {}))
    # The list's own settings, but the generation's; and a brief, whatever it looks like (one that is only links
    # and headings would otherwise be taken for another list).
    own = {**{k: v for k, v in entry.get("settings", {}).items() if not k.startswith("generate")}, "generate": "none"}
    where, other = brief_place(effective(data, entry), entry)
    made = make_entry(root, data, beside, f"{entry['name']}-brief", where, other, own)
    made["generatedBy"] = entry["name"]
    if entry.get("routingFile"):
        made.update(routingFile=entry["routingFile"],routingSha256=entry["routingSha256"])
    if entry.get("project"):
        made["project"] = entry["project"]
    entry["queued"] = made["name"]
    entry["queuedAt"] = "next" if where else "end"
    queued(root, made, where, other,
           why=f"It was written by the generation run {run} from the pull requests of {entry['source']}")
    return None


def steps_of(s: dict) -> tuple[str, ...]:
    """A list of pull requests is done once its brief is written, landed, checked and queued (and develop has it);
    a brief has its setup phase, if any, and its domain run."""
    if s["generate"] != "none":
        return STEPS_GENERATE + ("checkpoint",)
    return (STEPS_SETUP if s["setup"] != "none" else ()) + STEPS_DOMAIN


START_STEPS = ("generate-start", "setup-start", "domain-start")


def cmd_next(root: Path, finished: bool, *, acknowledge=None, parked=None, resume_run=None) -> dict:
    report = {"inbox": take_inbox(root), "done": [], "steps": []}
    while True:
        with locked(root) as data:
            entry = next((e for e in data["entries"] if e["state"] not in ("done", "removed")), None)
            if entry is None:
                report["next"] = "the queue is empty: nothing to start"
                break
            if entry.get("project") and data.get("assembly"):
                if finished and not acknowledge:
                    raise Problem("finish the exact project run with --finish RUN GENERATION")
                return proof_line.admit(root, data, sys.modules[__name__], proof_line.HostBudget(root),
                                        acknowledge=acknowledge, parked=parked, resume=resume_run)
            if acknowledge or parked or resume_run:
                raise Problem("that project run is outside the active Proof Workflow entries")
            s = effective(data, entry)
            todo = [n for n in steps_of(s) if n not in entry["done"]]
            stop = None
            for name in todo:
                if name in START_STEPS and data.get("hold"):
                    # Held: what had finished is landed, checkpointed and cleared above; nothing new starts.
                    stop = "held"
                    held = {"brief": entry["name"], "heldAt": name, "hold": data["hold"]}
                    break
                try:
                    stop = step(root, data, entry, s, name, finished)
                except Problem as e:
                    entry["problem"] = f"{name}: {e}"
                    report.update(brief=entry["name"], failedAt=name, problem=str(e),
                                  next="fix what it names, then run `brief_queue.py next` again: it carries on from this step")
                    stop = "failed"
                    break
                if stop is not None and name in ("generate-start", "setup-start", "domain-start"):
                    entry["done"].append(name)  # the start is the step; the run is what comes after it
                    entry.pop("problem", None)
                if stop is not None:
                    break
                entry["done"].append(name)
                entry.pop("problem", None)
                report["steps"].append(f"{entry['name']}: {name}")
                finished = finished and name not in ("generate-land", "setup-land")  # --finished speaks for the run that had stopped
            name = entry["name"]
            if stop is None:
                entry["state"] = "done"
                entry["ended"] = now()
                report["done"].append(name)
                if s.get("holdAfter") == "yes" and not data.get("hold"):
                    data["hold"] = {"since": now(), "by": f"the queue, after {name} (holdAfter=yes)",
                                    "reason": f"{name} is done: a person looks at it before the next brief starts"}
                    report["heldAfter"] = name
                made = entry.get("queued")
                made_at = "right after it" if entry.get("queuedAt") == "next" else "at the end"
                rules = entry.get("caseRules")
                reuse = entry.get("earlierWork")
        if stop == "failed":
            log(root, "failed", name, step=report["failedAt"], problem=report["problem"])
            break
        if stop == "held":
            report.update(**held, next=f"the queue is held (since {held['hold']['since']}"
                                        + (f": {held['hold']['reason']}" if held["hold"].get("reason") else "")
                                        + f"): {held['heldAt']} of {name} waits for `brief_queue.py resume`")
            log(root, "held", name, step=held["heldAt"])
            break
        if stop is None:
            log(root, "done", name)
            if made:
                report.setdefault("queued", []).append(made)
                report.setdefault("forTheUser", []).append(
                    f"{name}'s brief is written and queued {made_at} as {made}; it is on develop: review it whenever "
                    f"you like, before its setup phase starts or while it runs")
                if rules:
                    report.setdefault("caseRules", {})[made] = rules
                    report["forTheUser"].append(f"{made}, by the four case rules its author was given: {rules_note(rules)}")
                if reuse:
                    import earlier_work
                    report.setdefault("earlierWork", {})[made] = reuse
                    report["forTheUser"].append(
                        f"{made}, by the lookup of earlier work beside it: " + (earlier_work.named_note(reuse) if "unread" not in reuse
                                                                               else f"it could not be read ({reuse['unread']})"))
            else:
                report.setdefault("forTheUser", []).append(
                    f"{name} is landed and on develop: promoting main and running the default tests are yours to decide")
            finished = False
            continue
        report.update(brief=name, **stop)
        if "started" in stop:
            log(root, "start", name, run=stop["started"], session=stop.get("session"))
        break
    try:  # what this call did is in the log: committed now, so that the default workspace is left clean
        commit(root, [LOG], "Record the brief queue's handover",
               "The brief queue's log (llm-dlc/loops/queue.jsonl) records what `brief_queue.py next` did: the steps it "
               "took, the runs it started, and the briefs it finished.")
    except Problem as e:
        report["logNotCommitted"] = str(e)
    return report


def describe(root: Path) -> dict:
    data = read(root)
    rows = []
    for e in data["entries"]:
        if e["state"] == "removed":
            continue
        s = effective(data, e)
        runs = {k: f"{v} ({run_state(root, v)})" for k, v in e.get("runs", {}).items()}
        due = next((n for n in steps_of(s) if n not in e["done"]), None)
        rows.append({"name": e["name"], "workflow": workflow_name(e), "state": e["state"], "source": e["source"], "runs": runs, "nextStep": due,
                     **({"problem": e["problem"]} if e.get("problem") else {}),
                     **({"brief": e["brief"], "pullRequests": len(e.get("pullRequests") or []),
                         "generator": f"{s['generateClient']} {s['generate']} {s['generateEffort']}, compacting at "
                                      f"{s['generateCompactAt']}, session {s['generateSession']}"} if e.get("brief") else {}),
                     **({"generatedBy": e["generatedBy"]} if e.get("generatedBy") else {}),
                     "agent": f"{s['client']} {s['model']} {s['effort']}, session {s['session']}",
                     "setup": s["setup"]})
    folder = inbox()
    known = {Path(e["source"]).expanduser().resolve() for e in data["entries"] if e["state"] != "removed"}
    waiting = [shown(p) for p in inbox_briefs(folder)] if folder.is_dir() else []
    waiting = [w for w in waiting if Path(w).expanduser().resolve() not in known]
    return {"queue": rows, "queueFile": str(root / QUEUE), "assembly": data.get("assembly"), "inboxNotYetAdded": waiting,
            **({"hold": data["hold"]} if data.get("hold") else {}),
            "lastSession": data.get("lastSession"), "lastSessions": data.get("lastSessions") or {},
            "lastGenerateSession": data.get("lastGenerateSession"), "defaults": {**DEFAULTS, **data["defaults"]}}


def cmd_report(root: Path) -> list[dict]:
    rows = []
    for e in read(root)["entries"]:
        if e["state"] == "removed":
            continue
        runs = []
        for kind, name in e.get("runs", {}).items():
            run = single_run.Run(root, name)
            cycles = sum(1 for ev in conductor.read_events(run.dir) if ev.get("type") == "cycle-start") if run.dir.exists() else 0
            legs = len(run.read().get("legs") or [])
            runs.append({"kind": kind, "run": name, "state": run_state(root, name), "legs": legs,
                         "cyclesThisLeg": cycles, "landed": run.read().get("landed")})
        rows.append({"name": e["name"], "workflow": workflow_name(e), "state": e["state"], "added": e.get("added"), "ended": e.get("ended"),
                     "runs": runs, "checkpoint": e.get("checkpoint"), "cleanup": e.get("cleanup")})
    return rows


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", required=True)

    def where(p):
        g = p.add_mutually_exclusive_group()
        g.add_argument("--first", action="store_true")
        g.add_argument("--after")
        g.add_argument("--before")
        return p

    a = where(sub.add_parser("add", help="put a brief on the queue"))
    a.add_argument("brief")
    a.add_argument("--name")
    a.add_argument("--no-setup", action="store_true")
    a.add_argument("--generate", action="store_true", help="the file is a list of pull requests: write its brief first")
    a.add_argument("settings", nargs="*", metavar="KEY=VALUE")
    summary = sub.add_parser("routing-report", help="count the qualified records of one revision-bound submission")
    summary.add_argument("submission", type=Path)
    route = sub.add_parser("classify", help="freeze source routing for an ordered aggregate generation or one comparison")
    route.add_argument("pins", help="JSON array with url, before and after for every input position")
    route.add_argument("--isolated", action="store_true", help="run the classifier without access to the checkout or network")
    route.add_argument("--output", type=Path, help="save this generation's immutable routing record")
    proof = sub.add_parser("prove", help="Proof Workflow: generate a brief and review each PR")
    proof.add_argument("url_or_list")
    proof.add_argument("--json", action="store_true")
    proof.add_argument("--reassess", metavar="KEY", help="open a distinct assessment on a recorded pair, or resume the same key")
    proof.add_argument("--revision", help="select the exact recorded revision for a single reassessment")
    proof.add_argument("--correction", type=Path, help="revise the pinned subject and primary question in a new assessment")
    proof.add_argument("--routing-index", type=Path, help="bind intake to these previously frozen source decisions and pairs")
    proof.add_argument("--reuse-from", help="requalify explicitly selected evidence at a full repository commit after classification")
    proof.add_argument("--audit", action="store_true", help="request behavioral conformance on a separate assessment")
    prep = sub.add_parser("project-setup", help="write the project worker's verified input handoff")
    prep.add_argument("url")
    prep.add_argument("--revision")
    job = sub.add_parser("project-job", help="prepare the registered project's verification job manifest")
    job.add_argument("url")
    job.add_argument("--revision")
    publication = sub.add_parser("project-publish", help="render the review from the registered plan and collected receipts")
    publication.add_argument("url")
    publication.add_argument("--revision")
    sub.add_parser("inbox", help="add the inbox's new briefs")
    for c in ("list", "status"):
        view = sub.add_parser(c, help="the queue or a submitted PR")
        view.add_argument("url", nargs="?")
        view.add_argument("--revision")
        view.add_argument("--json", action="store_true")
    m = where(sub.add_parser("move", help="move a brief"))
    m.add_argument("name")
    remove = sub.add_parser("remove", help="take a brief off the queue")
    remove.add_argument("name")
    remove.add_argument("--generation", help="the exact admitted Proof Workflow generation")
    remove.add_argument("--run", help="the stopped project phase being withdrawn")
    s = sub.add_parser("set", help="change a brief's settings")
    s.add_argument("name")
    s.add_argument("settings", nargs="+", metavar="KEY=VALUE")
    d = sub.add_parser("defaults", help="print or change the defaults")
    d.add_argument("settings", nargs="*", metavar="KEY=VALUE")
    d.add_argument("--last-session")
    d.add_argument("--last-session-client", help="the client of --last-session (default: the defaults' client)")
    d.add_argument("--last-generate-session")
    next_ = sub.add_parser("next", help="the handover: every step that is due")
    ack = next_.add_mutually_exclusive_group()
    ack.add_argument("--finished", action="store_true")
    ack.add_argument("--finish", nargs=2, metavar=("RUN", "GENERATION"))
    ack.add_argument("--park", nargs=3, metavar=("RUN", "GENERATION", "READINESS"))
    ack.add_argument("--resume-run", nargs=3, metavar=("RUN", "GENERATION", "READINESS"))
    assembly = sub.add_parser("assembly", help="inspect or configure the Proof Workflow's one-host dispatch budget")
    assembly.add_argument("controls", nargs="*", metavar="KEY=VALUE")
    assembly.add_argument("--batch", help="all pinned editions and dispositions of this submitted list")
    assembly.add_argument("--measured", action="store_true", help="use the measured single-host 1/2/1 operating point")
    assembly.add_argument("--reserve-example", metavar="URL", help="reserve one numbered example for a project comparison")
    assembly.add_argument("--integrate", nargs=2, metavar=("URL","PROPOSAL"), help="integrate one reviewed source proposal by its digest")
    assembly.add_argument("--revision")
    view = sub.add_parser("report", help="reopen a project review or list the queue's runs")
    view.add_argument("url", nargs="?")
    view.add_argument("--revision")
    view.add_argument("--json", action="store_true")
    sub.add_parser("hold", help="land what finishes, start nothing until `resume`").add_argument("--reason", default="")
    sub.add_parser("resume", help="end a hold")
    sub.add_parser("rules", help="what a written brief shows of the four case rules").add_argument("briefs", nargs="+", type=Path)
    for command in ("status", "report", "project-setup", "project-job", "project-publish"):
        sub.choices[command].add_argument("--assessment", help="select a recorded reassessment of the pinned pair")
    args = ap.parse_args(argv)
    root = (args.root or root).resolve()
    try:
        if args.command == "routing-report":
            import project_assessment
            members = json.loads(args.submission.read_bytes())["members"]
            print(json.dumps(project_assessment.rollup(root, members), indent=2))
        elif args.command == "classify":
            import immutable
            decisions = project_routing.generation_batch(project_routing.pinned_list(args.pins), isolated=args.isolated)
            if args.output:
                immutable.publish(args.output, immutable.encoded(decisions))
                print(args.output)
            else:
                print(json.dumps(decisions, indent=2))
        elif args.command == "prove" or (args.command == "add" and args.brief.lower().startswith(("https:", "http:"))):
            if args.command == "add" and (args.no_setup or args.settings or args.name or any(position(args))):
                raise Problem("use prove URL for project admission; queue overrides apply to a supplied brief")
            projects = submit_project(root, args.url_or_list if args.command == "prove" else args.brief,
                                      assessment=getattr(args, "reassess", None), revision=getattr(args, "revision", None),
                                      audit=getattr(args, "audit", False), reuse_from=getattr(args, "reuse_from", None),
                                      routing_index=getattr(args, "routing_index", None), correction=getattr(args,"correction",None))
            if getattr(args, "json", False):
                print(json.dumps(projects, indent=2))
            else:
                for project in projects:
                    show_project(project)
                if projects:
                    print(f"Submission batch  {projects[0]['submissionBatch']}")
        elif args.command == "project-publish":
            import project_evidence
            import project_review
            pair = project_pr.lookup(root, args.url, args.revision, args.assessment)
            try:
                review = project_review.publish(root, pair, project_evidence.job_setup.queue_view())
            except (KeyError, ValueError, OSError, project_evidence.job_setup.Problem) as exc:
                raise Problem(f"cannot publish the project review: {exc}") from None
            print(json.dumps({"state": review["state"], "report": str(project_pr.folder(pair) / "review.md"),
                              "metrics": review["metrics"]}, indent=2))
        elif args.command in ("project-setup", "project-job"):
            import project_evidence
            pair = project_pr.lookup(root, args.url, args.revision, args.assessment)
            path = project_pr.folder(pair) / ("handoff.json" if args.command == "project-setup" else "job.manifest.json")
            try:
                verified = (project_evidence.handoff(root, pair, project_evidence.job_setup.queue_view())
                            if args.command == "project-setup" else project_evidence.job_manifest(root, pair))
                directory = root / project_pr.folder(pair)
                if (directory / "plan.json").is_file():
                    plan = project_evidence.registered_plan(directory, pair)
                    if plan.get("route") and plan["route"]["kind"] != "pinned-source":
                        setup = verified if args.command == "project-setup" else project_evidence.load(directory / "handoff.json")
                        bound = project_evidence.ordered_inputs(root, pair, plan, setup)
                        project_evidence.write(directory / "original-deployment.json", bound)
            except (project_evidence.job_setup.Problem, FileNotFoundError) as exc:
                raise Problem(str(exc)) from None
            project_evidence.write(root / path, verified)
            print(path)
        elif args.command in ("status", "report", "list") and args.url:
            if not project_pr.history(root, args.url):
                root = watcher_root(root)
            row = project_status(root, args.url, args.revision, live=args.command == "status", assessment=args.assessment)
            path = root / row["report"]
            if args.command == "report" and not args.json and path.is_file():
                print(path.read_text(), end="")
            elif args.command == "report" and args.json and path.with_suffix(".json").is_file():
                print(path.with_suffix(".json").read_text(), end="")
            elif args.json:
                print(json.dumps(row, indent=2))
            else:
                show_project(row)
        elif args.command in ("status", "report", "list") and args.revision:
            raise Problem("--revision needs the PR URL")
        elif args.command == "add":
            over = settings(args.settings)
            if args.no_setup:
                over["setup"] = "none"
            if args.generate:
                over.setdefault("generate", single_run.GENERATE_MODEL)
            w, other = position(args)
            print(json.dumps(add(root, Path(args.brief), args.name, w, other, over), indent=1))
        elif args.command == "inbox":
            print(json.dumps({"added": take_inbox(root)}, indent=1))
        elif args.command in ("list", "status"):
            d = describe(root)
            if args.json:
                print(json.dumps(d, indent=1))
            else:
                for i, r in enumerate(d["queue"], 1):
                    runs = ", ".join(f"{k}: {v}" for k, v in r["runs"].items()) or "no run yet"
                    given = (f"{r['source']} ({r['pullRequests']} pull requests) -> {r['brief']}" if r.get("brief")
                             else r["source"] + (f" (generated by {r['generatedBy']})" if r.get("generatedBy") else ""))
                    print(f"{i}. {r['name']} [{r['workflow']}, {r['state']}] {given}: {runs}; next step {r['nextStep'] or '-'}"
                          + (f"; PROBLEM {r['problem']}" if r.get("problem") else ""))
                if d["inboxNotYetAdded"]:
                    print("inbox, not yet added: " + ", ".join(d["inboxNotYetAdded"]))
                if not d["queue"] and not d["inboxNotYetAdded"]:
                    print("the queue is empty")
                if d.get("hold"):
                    print(f"HELD since {d['hold']['since']} by {d['hold']['by']}"
                          + (f": {d['hold']['reason']}" if d["hold"].get("reason") else "")
                          + "; `next` lands what finishes and starts nothing until `resume`")
        elif args.command == "move":
            w, other = position(args)
            if w is None:
                raise Problem("say where: --first, --after NAME or --before NAME")
            with locked(root) as data:
                e = next((e for e in data["entries"] if e["name"] == args.name and e["state"] != "removed"), None)
                if e is None:
                    raise Problem(f"no brief {args.name} on the queue")
                if e["state"] != "queued":
                    raise Problem(f"{args.name} has started ({e['state']}): only a brief still waiting moves")
                data["entries"].remove(e)
                placed(data["entries"], e, w, other)
            log(root, "move", args.name, position=w, other=other)
            print(json.dumps(describe(root)["queue"], indent=1))
        elif args.command == "remove":
            with locked(root) as data:
                e = next((e for e in data["entries"] if e["name"] == args.name and e["state"] != "removed"), None)
                if e is None:
                    raise Problem(f"no brief {args.name} on the queue")
                if any(run_state(root, r) == "running" for r in e.get("runs", {}).values()):
                    raise Problem(f"a run of {args.name} is under way: stop it first (`single_run.py stop`)")
                if e.get("project") and data.get("assembly"):
                    if not e.get("generation"):
                        pair = json.loads((root / e["project"] / "comparison.json").read_bytes())
                        proof_line.stamp(e, pair, landing.commit_id(root, "@-"))
                    if args.generation != e["generation"]:
                        raise Problem(f"withdraw this exact generation with --generation {e['generation']}")
                    active = next((s for s in proof_line.STAGES if s + "-start" in e["done"] and s + "-land" not in e["done"]), None)
                    if active and args.run != e["runs"][active]:
                        raise Problem(f"withdraw this stopped phase with --run {e['runs'][active]}")
                    if active:
                        proof_line.HostBudget(root).release(args.run)
                    e["disposition"] = "withdrawn"
                    saved = proof_line.event(root, e, "withdrawn", active or "queue", args.run or e["name"])
                    commit(root, [saved], "Withdraw one project generation", e["name"])
                e["state"] = "removed"
            log(root, "remove", args.name)
            print(json.dumps({"removed": args.name}, indent=1))
        elif args.command == "set":
            over = settings(args.settings)
            with locked(root) as data:
                e = next((e for e in data["entries"] if e["name"] == args.name and e["state"] != "removed"), None)
                if e is None:
                    raise Problem(f"no brief {args.name} on the queue")
                checked(over, allow_run=True, root=root, source=e.get("source"))
                if "run" in over:
                    kind = next((k for k in ("domain", "setup", "generate") if f"{k}-start" in e["done"] or e["state"] == k),
                                "generate" if e.get("brief") else "setup")
                    single_run.Run(root, over["run"])
                    e["runs"][kind] = over.pop("run")
                e.setdefault("settings", {}).update(over)
                for key in TEXT_KEYS:  # KEY= takes an inline text away: the template's is back
                    if key in over and not over[key]:
                        e["settings"].pop(key)
            log(root, "set", args.name, settings=over)
            print(json.dumps(next(r for r in describe(root)["queue"] if r["name"] == args.name), indent=1))
        elif args.command == "defaults":
            over = checked(settings(args.settings), root=root)
            for given in (args.last_session, args.last_generate_session):
                if given and not run_common.SESSION.fullmatch(given):
                    raise Problem(f"not a session id: {given}")
            if over or args.last_session or args.last_generate_session:
                with locked(root) as data:
                    data["defaults"].update(over)
                    if args.last_session:
                        record_session(data, args.last_session_client or {**DEFAULTS, **data["defaults"]}["client"],
                                       args.last_session)
                    if args.last_generate_session:
                        data["lastGenerateSession"] = args.last_generate_session
                log(root, "defaults", None, settings=over, **({"lastSession": args.last_session} if args.last_session else {}),
                    **({"lastGenerateSession": args.last_generate_session} if args.last_generate_session else {}))
            print(json.dumps({**DEFAULTS, **read(root)["defaults"], "lastSession": read(root).get("lastSession"),
                              "lastSessions": read(root).get("lastSessions") or {},
                              "lastGenerateSession": read(root).get("lastGenerateSession")}, indent=1))
        elif args.command == "hold":
            with locked(root) as data:
                was = data.get("hold")
                data["hold"] = was or {"since": now(), "by": who(), "reason": args.reason}
                if was and args.reason:
                    data["hold"]["reason"] = args.reason
            if not was:
                log(root, "hold", None, reason=args.reason)
            print(json.dumps({"hold": read(root)["hold"], **({"already": True} if was else {})}, indent=1))
        elif args.command == "resume":
            with locked(root) as data:
                was = data.pop("hold", None)
            if was:
                log(root, "resume", None, heldSince=was["since"])
            print(json.dumps({"resumed": bool(was), **({"heldSince": was["since"]} if was else {}),
                              "next": "run `brief_queue.py next` (with --finished if a run has ended) to start what is due"
                              if was else "the queue was not held"}, indent=1))
        elif args.command == "assembly":
            root = watcher_root(root)
            if args.integrate:
                import assembly_records
                if refusal := run_common.nested_run_refusal("integrate a shared source proposal"):
                    raise Problem(refusal)
                url, proposal = args.integrate
                if not re.fullmatch("[0-9a-f]{64}", proposal):
                    raise Problem("select a committed proposal by its complete SHA-256")
                case = str(project_pr.folder(project_pr.lookup(root, url, args.revision)))
                def original(rev, path):
                    if subprocess.run(["git","cat-file","-e",rev+"^{commit}"], cwd=root, capture_output=True).returncode:
                        raise Problem("the proposed base commit is unavailable")
                    raw = subprocess.run(["git","show",rev+":"+path], cwd=root, capture_output=True)
                    return None if raw.returncode else raw.stdout
                store = Path(run_common.store(root) or root / "verification/.state")
                with landing.writer(root), assembly_records.collector_lock(store / "assembly-writer"):
                    if changed(root, [str(Path(case) / "proposals" / proposal)]):
                        raise Problem("commit the proposed manifest and blobs before selecting them for integration")
                    result = assembly_records.integrate_proposal(root, case, proposal, original, landing.commit_id(root, "@-"))
                    files = [result["record"]] if result["state"] == "overlap" else result["paths"]
                    if result["state"] == "applied" and (root / "verification/test-costs/baseline.json.gz").is_file():
                        subprocess.run([sys.executable, str(root / "lib/tools/test_costs.py"), "estimate"],
                                       cwd=root, check=True, stdout=subprocess.DEVNULL)
                        files = [*files, "lib/tests/costs.json"]
                    commit(root, files, "Integrate the selected project proposal" if result["state"] == "applied" else
                           "Retain overlapping source changes for integration", f"{url} · {proposal}")
                print(json.dumps(result, indent=1))
                return 0
            if args.reserve_example:
                import assembly_records
                pair = project_pr.lookup(root, args.reserve_example, args.revision)
                path, number = assembly_records.reserve_example(root, str(project_pr.folder(pair)))
                commit(root, [str(path.relative_to(root))], "Reserve the project's example number", pair["url"])
                print(json.dumps(number))
                return 0
            if args.batch:
                if not re.fullmatch("[a-f0-9]{64}", args.batch):
                    raise Problem("a submission batch is the full identifier returned by prove")
                editions = {}
                for path in sorted((root / "verification/project-submissions" / args.batch).glob("*.json")):
                    members = json.loads(path.read_bytes())["members"]
                    editions[path.stem] = [{"position": m["position"], **project_status(root, m["url"], selected=json.loads(
                        (root / m["case"] / "comparison.json").read_bytes()))} for m in members]
                if not editions:
                    raise Problem("no such submitted project batch")
                print(json.dumps(editions, indent=1))
                return 0
            if args.controls or args.measured:
                with locked(root) as data:
                    measured = proof_line.configured({"setup": 2, "cpus": 12}) if args.measured else {}
                    policy = proof_line.configured({**data.get("assembly", {}), **measured, **settings(args.controls)})
                    proof_line.HostBudget(root).configure(policy)
                    data["assembly"] = policy
            state = read(root)
            print(json.dumps({"policy": state.get("assembly"), "queue": str(root / QUEUE),
                              "usage": state.get("assemblyLedger", {})}, indent=1))
        elif args.command == "next":
            print(json.dumps(cmd_next(root, args.finished, acknowledge=args.finish, parked=args.park, resume_run=args.resume_run), indent=1))
        elif args.command == "rules":
            out = {}
            for path in args.briefs:
                try:
                    rules = case_rules(path.read_text())
                except OSError:
                    raise Problem(f"no brief at {path}")
                out[str(path)] = {**rules, "note": rules_note(rules)}
            print(json.dumps(out, indent=1))
        elif args.command == "report":
            rows = cmd_report(root)
            if args.json:
                print(json.dumps(rows, indent=1))
            else:
                for r in rows:
                    runs = "; ".join(f"{x['kind']} {x['run']} {x['state']}, {x['legs']} leg(s)"
                                     + (f", landed {str(x['landed'])[:12]}" if x["landed"] else "") for x in r["runs"]) or "not started"
                    print(f"- {r['name']} [{r['workflow']}, {r['state']}]: {runs}" + (f"; ended {r['ended']}" if r.get("ended") else ""))
    except (Problem, single_run.Problem, ValueError) as e:
        print(f"brief_queue.py: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
