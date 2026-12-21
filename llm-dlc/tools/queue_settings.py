"""Queue settings, inheritance, and validation of the on-disk kinds file."""
from __future__ import annotations

import json
from pathlib import Path
import re

import agent_client
import run_record

LOOPS = "llm-dlc/loops"
PROMPT_TEMPLATE = "llm-dlc/loops/domain-prompt-{}.md"  # a template's two texts, as the setup agent's template has
# What the user asked for with each brief from 2026-11-19 to 2026-11-23: an Opus 5.5 setup phase first (from
# 2026-11-22), then Codex Astra 6.2 at max effort, continuing the session of the domain run before it, in the
# workspace the domain runs share, with no limit on cycles and the two "aspirational" texts. From 2026-11-25 a list
# of pull requests has a generation phase before those: Codex Astra 6.2 at ultra effort writes the brief, in a
# session of its own that every generation continues (never the domain runs' session), compacting at 600k tokens.
DEFAULTS = {
    "generate": "none",                # the brief author's model for a list of pull requests (set by `add`), or none
    "generateClient": run_record.GENERATE_CLIENT,
    "generateEffort": run_record.GENERATE_EFFORT,
    "generateSession": "previous",     # previous (the last generation run's session), new, or a session id
    "generateCompactAt": run_record.GENERATE_COMPACT,
    # What the generation phase works from (run_record.GENERATE_KINDS): `pull-requests`, a list of them, or
    # `product-planning` (the user, 2026-12-04), any other handoff a planner turns into a brief. `previous` continues
    # the last generation session of the same kind only.
    "generateKind": "pull-requests",
    # Where a generated brief is queued: `next`, right after its list, so that one list is generated, set up and
    # proved before the next list is generated (the user, 2026-11-25: a run that executes the earlier entries first
    # can learn from them); or `end`, the end of the queue, as every generated brief was queued until then.
    "generatedBrief": "next",
    "setup": run_record.SETUP_MODEL,   # the setup agent's model, or `none` for no setup phase
    "setupClient": run_record.SETUP_CLIENT,
    "setupEffort": run_record.SETUP_EFFORT,
    "ending": "bounded",              # only a brief can declare itself open-ended
    "earlySetup": "no",                # opt-in by this brief alone, never inherited from ambient defaults
    "client": "codex",
    "model": "gpt-6.3-astra",
    "effort": "max",
    "session": "previous",             # previous (the last domain run's session of the same client), new, or an id
    # What a domain start does when the session it is to continue (session=previous, or an id) is near its
    # compaction point: `compact`, the run's first cycle begins with a compaction, before its first text; `new`, the
    # run starts a new session instead, and says that the one before was near its compaction point; `off`, nothing
    # is measured and nothing done. Until 2026-12-03 such a session was continued as it was: one carried across
    # three briefs compacted itself in the middle of a cycle at 585,691 tokens, with nothing committed since the
    # cycle began.
    "handover": "compact",
    # "Near" is this many tokens of context or more. The loop compacts a session by itself at 600k
    # (feature-loop.sh, FEATURE_LOOP_AUTOCOMPACT), so 450k leaves a first cycle 150k before that happens in the
    # middle of its work: less than a cycle's work usually takes, which is why it is compacted at the handover.
    "handoverCompactAt": "450k",
    "workspace": "foundation-domain-streams",
    # yes: when this brief is done (landed, checkpointed, cleared), the queue holds itself (`hold`) before the next
    # one starts, for a person to look at what it did (the user, 2026-11-27, after an architecture refactor).
    "holdAfter": "no",
    "proofMode": "as-briefed",  # product defaults to single-parent; ordinary campaigns keep their declared policy
    # The dead-lettered entries this brief aims to unblock, by name, with commas between them (a brief says it in its
    # front matter: `queue.aimsToUnblock: NAME, NAME`). `brief_queue.py unblocked BRIEF` then says, for each, whether
    # the line unblocked it and by which commit, which is what the brief's results page reports.
    "aimsToUnblock": "",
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
    # template's: the domain run's two, the setup run's two, and the pre-landing review run's two. Empty: the template's.
    "first": "", "continue": "", "setupFirst": "", "setupContinue": "",
    "review": "none",                         # `auto` (opposing family to domain), explicit model, or `none` to skip
    "reviewClient": run_record.REVIEW_AUTO,
    "reviewEffort": run_record.REVIEW_AUTO,
    "reviewSession": "previous",              # previous (persistent review session per client), new, or a session id
    "reviewCycles": run_record.REVIEW_CYCLES, # default 1 cycle; 0 for no limit
    "reviewHandover": "compact",              # compact, new, or off when persistent review session nears reviewCompactAt
    "reviewCompactAt": run_record.REVIEW_COMPACT,
    "reviewFirst": "", "reviewContinue": "",
}
# The domain texts a brief gets when nothing names any (the user, 2026-12-02): a brief that proves pull requests
# keeps the texts with "The last few runs have gone quite well"; for product work that sentence suggests that
# fewer changes may be needed, so a product brief gets the texts without it.
KIND_PROMPT = {"pull-requests": "aspirational", "product": "aspirational-product"}
HANDOVER = ("compact", "new", "off")
BY_KIND = "by-kind"
# A kind's settings, kept beside its texts (the user's brief of 2026-12-04, section 5: until then every product brief
# was queued with `client=claude model=claude-fable-5-2 effort=high session=...` typed by hand, and anything not
# typed fell back to DEFAULTS). The file is committed, so its history is the record of what each kind ran with, and
# one command changes it (`defaults --kind KIND KEY=VALUE`). An entry resolves its settings in this order: its own,
# then its kind's, then the queue's defaults (`defaults KEY=VALUE`, over DEFAULTS). Only an entry queued while the
# file was there has the middle step (SETTINGS_BY on the entry): one queued before resolves as it always did.
KINDS = "llm-dlc/loops/brief-kinds.json"
KINDS_SCHEMA = "brief-kinds/v1"
SETTINGS_BY = "settingsBy"
# What a kind of brief may settle: who runs it and in which session, its setup phase, its template, and its brief
# author. `generate` here is the author's model for an entry that has a generation phase, never the switch for one.
KIND_KEYS = ("proofMode", "client", "model", "effort", "session", "handover", "handoverCompactAt", "setupClient", "setup", "setupEffort", "prompt",
             "generate", "generateClient", "generateEffort", "generateSession", "generateCompactAt",
             "review", "reviewClient", "reviewEffort", "reviewSession", "reviewCycles", "reviewHandover", "reviewCompactAt")
# The Proof Workflow's phases are kinds too, each with the settings its phase reads. Their sessions are not among
# them: the dispatcher starts every phase of a project in a session of its own (proof_line.py, `settings`).
PROOF_KINDS = {"proof-generate": ("generate", "generateClient", "generateEffort", "generateCompactAt"),
               "proof-setup": ("setupClient", "setup", "setupEffort"),
               "proof-domain": ("client", "model", "effort", "prompt")}
# Several agents of one kind (the user's brief of 2026-12-04, section 6: built, and switched off). A kind may have a
# count beside its settings (`kinds[KIND]["agents"]`, set with `defaults --kind KIND agents=N`; absent is 1, which is
# the queue as it always was: one brief at a time). A count of N lets the queue have N briefs of the kind at work at
# once: the first works in the queue's workspace and in the kind's own session (the one `previous` continues), and
# each further one in a workspace of its own and in a session forked from that one, so that it starts with what the
# session knows. Only a client that can fork a session may have a count above 1: a cold session beside a warm one is
# not what the count asks for. Today that is Claude Code (single_run.py start --fork; feature-loop.sh, fork_session).
# Since 2026-12-06 a Codex session can be forked too (agent_client.py fork), and the queue does it for one thing, a
# family's proving session that starts as a copy of its brief's session (proving.py, `proving_start` below). A kind's
# further agents were not widened with it: this list is theirs alone, and "cannot fork" in its messages means here.
FORKING_CLIENTS = ("claude",)
AGENTS = "agents"
# What a run's record names of the settings it ran with, by phase.
PHASE_KEYS = {"generate": ("generateClient", "generate", "generateEffort", "generateSession", "generateCompactAt", "generateKind"),
              "setup": ("setupClient", "setup", "setupEffort"),
              "domain": ("client", "model", "effort", "session", "handover", "handoverCompactAt", "prompt", "proofMode"),
              "review": ("reviewClient", "review", "reviewEffort", "reviewSession", "reviewCycles", "reviewHandover", "reviewCompactAt"),
              "final": ("client", "model", "effort", "session", "cycles", "memory")}
# The inline texts, and what each may have filled in.
TEXT_KEYS = {"first": ("brief",), "continue": ("brief",), "setupFirst": ("brief", "record"), "setupContinue": ("brief", "record"),
             "reviewFirst": ("brief", "base", "head", "commits", "domain_run", "section"),
             "reviewContinue": ("brief", "base", "head", "commits", "domain_run", "section")}
TEXT_MAX = 6000
# A brief that tells the agent working it to queue it (briefs 46 and 47 began so, and were mended by hand).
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


def settings(pairs: list[str], *, verbatim=False) -> dict:
    out = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            raise Problem(f"a setting is KEY=VALUE: {pair!r}")
        key = key.strip()
        out[key] = value if verbatim and key in ("first", "continue") else value.strip()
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
    if "proofMode" in over and over["proofMode"] not in ("single-parent", "two-pr-fork", "as-briefed", "whole-brief"):
        raise Problem("proofMode is single-parent, two-pr-fork, as-briefed or whole-brief")
    if "cycles" in over and not str(over["cycles"]).isdigit():
        raise Problem("cycles is a count, 0 for no limit")
    if "setupClient" in over and over["setupClient"] not in agent_client.CLIENTS:
        raise Problem(f"unknown setup client {over['setupClient']}")
    if "reviewClient" in over and over["reviewClient"] not in (run_record.REVIEW_AUTO, *agent_client.CLIENTS):
        raise Problem(f"reviewClient is {run_record.REVIEW_AUTO} or one of {', '.join(agent_client.CLIENTS)}")
    if "reviewCycles" in over and not str(over["reviewCycles"]).isdigit():
        raise Problem("reviewCycles is a count, 0 for no limit")
    if "reviewHandover" in over and over["reviewHandover"] not in HANDOVER:
        raise Problem(f"reviewHandover is {', '.join(HANDOVER)}: what a review start does with a persistent review session near reviewCompactAt")
    if "reviewCompactAt" in over:
        try:
            if agent_client.tokens(over["reviewCompactAt"]) is None:
                raise Problem("reviewCompactAt is a count of tokens (450k)")
        except agent_client.Problem as e:
            raise Problem(f"reviewCompactAt: {e}") from None
    if "ending" in over and over["ending"] not in ("bounded", "open"):
        raise Problem("ending is bounded or open")
    if "earlySetup" in over and over["earlySetup"] not in ("yes", "no"):
        raise Problem("earlySetup is yes or no")
    if "holdAfter" in over and over["holdAfter"] not in ("yes", "no"):
        raise Problem("holdAfter is yes (hold the queue once this brief is done) or no")
    if "generateKind" in over and over["generateKind"] not in run_record.GENERATE_KINDS:
        raise Problem(f"generateKind is {' or '.join(run_record.GENERATE_KINDS)}: what the generation phase works from")
    if "generatedBrief" in over and over["generatedBrief"] not in ("next", "end"):
        raise Problem("generatedBrief is next (right after its list) or end (the end of the queue)")
    if "handover" in over and over["handover"] not in HANDOVER:
        raise Problem(f"handover is {', '.join(HANDOVER)}: what a domain start does with a session to continue that is near its compaction point")
    if "handoverCompactAt" in over:
        try:
            if agent_client.tokens(over["handoverCompactAt"]) is None:
                raise Problem("handoverCompactAt is a count of tokens (450k)")
        except agent_client.Problem as e:
            raise Problem(f"handoverCompactAt: {e}") from None
    if "kind" in over:
        kinds = brief_kinds(load_kinds(root) if root is not None else None)
        if over["kind"] not in ("auto", *kinds):
            raise Problem(f"kind is {', '.join(kinds)} or auto (what `add` made of the brief's text)")
    if root is not None and over.get("prompt") not in (None, BY_KIND, "verbatim"):
        template = root / PROMPT_TEMPLATE.format(over["prompt"])
        try:
            run_record.template_texts(template.read_text(), {}, PROMPT_TEMPLATE.format(over["prompt"]))
        except OSError:
            there = sorted(p.name[len("domain-prompt-"):-3] for p in (root / LOOPS).glob("domain-prompt-*.md"))
            raise Problem(f"no prompt template {PROMPT_TEMPLATE.format(over['prompt'])}: the templates here are {', '.join(there) or 'none'}, "
                          f"`{BY_KIND}` takes the one of the brief's kind, and first=... continue=... give texts inline") from None
        except run_record.Problem as e:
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


def brief_kinds(kinds: dict | None) -> tuple[str, ...]:
    """The kinds a brief may be of: the two that have texts of their own (KIND_PROMPT), and any other the kinds' file
    defines (the Proof Workflow's phases are kinds of a phase, not of a brief)."""
    return (*KIND_PROMPT, *(k for k in kinds or {} if k not in KIND_PROMPT and k not in PROOF_KINDS))


def validate_verbatim(plan):
    if plan.get("prompt") != "verbatim":
        return
    if plan.get("kind") != "product" or plan.get("proofMode") not in ("single-parent", "as-briefed"):
        raise Problem("prompt=verbatim is for ordinary product domains")
    for key in ("first", "continue"):
        text = plan.get(key)
        if not isinstance(text, str) or "{brief}" not in text or "\0" in text:
            raise Problem(f"prompt=verbatim needs an inline {key} text containing {{brief}} and no null bytes")


def validate_early_setup(plan: dict, entry: dict | None = None) -> None:
    """Validate the complete plan. A partial override may acquire its setup model from its kind."""
    if plan.get("earlySetup") != "yes":
        return
    entry = entry or {}
    if plan.get("proofMode") == "whole-brief" or any(
            entry.get(k) for k in ("wholeBrief", "project", "member", "agent", "view")):
        raise Problem("earlySetup requires an ordinary brief without a separate owner or worker view")
    if plan.get("generate", "none") != "none" or any(
            entry.get(k) for k in ("brief", "generatorRun", "awaiting")):
        raise Problem("earlySetup needs a finished brief. Choose it after generation and any required handoff")
    if plan.get("setup", "none") == "none":
        raise Problem("earlySetup=yes requires an enabled setup phase")


def kind_settings(data: dict, entry: dict, kind: str) -> dict:
    """The kind's settings that stand between an entry's own and the queue's defaults, each with the kind it is of:
    {key: (value, kind)}. None for an entry queued before the kinds' file was there, or in a checkout without it. A
    Proof Workflow entry has its three phases' (PROOF_KINDS), whatever kind of brief it would otherwise be."""
    kinds = data.get("kinds") or {}
    if entry.get(SETTINGS_BY) != "kind" or not kinds:
        return {}
    names = tuple(PROOF_KINDS) if entry.get("project") else (kind,)
    return {key: (value, name) for name in names for key, value in ((kinds.get(name) or {}).get("settings") or {}).items()}


def kind_of(s: dict, entry: dict, kinds: dict | None = None) -> str:
    """What a brief is for, `pull-requests` or `product`: what its settings say, else what `add` made of its text,
    else, for an entry from before kinds were recorded (2026-12-03), what its fields show. An entry that shows
    nothing is from when every brief had the pull-request texts, and keeps them."""
    known = brief_kinds(kinds)
    if s.get("kind") in known:
        return s["kind"]
    if entry.get("kind") in known:
        return entry["kind"]
    return "pull-requests"


def resolved(data: dict, entry: dict) -> tuple[dict, dict]:
    """An entry's settings, and for each where it came from: `entry` (given with it: `add`, `set`, its front
    matter), `kind KIND` (KINDS), `queue` (the queue's defaults, `defaults KEY=VALUE`), `built-in` (DEFAULTS), or
    `workflow` (what the Proof Workflow or a generated brief fixes). The order is the entry's own, then its kind's,
    then the queue's defaults. For an admitted durable brief (`settingsBy == 'durable'`), its pinned settings are
    authoritative and immune to ambient default drift until an explicit amendment or defaults adoption."""
    durable = entry.get("durableBrief")
    if entry.get(SETTINGS_BY) == "durable" and isinstance(durable, dict) and isinstance(durable.get("pinnedSettings"), dict):
        s = {**DEFAULTS, **durable["pinnedSettings"]}
        pinned_orig = durable.get("pinnedOrigins") or {}
        origin = {k: pinned_orig.get(k, "durable") for k in DEFAULTS}
        for key in ("earlySetup", "ending"):
            if key not in durable["pinnedSettings"]:
                origin[key] = "built-in"
        own = entry.get("settings") or {}
        for k, v in own.items():
            if k in DEFAULTS and s.get(k) != v:
                s[k], origin[k] = v, "entry"
        kind = kind_of(s, entry, data.get("kinds"))
        if entry.get("generatedBy"):
            s["generate"], origin["generate"] = "none", "workflow"
        if entry.get("project"):
            s["review"], origin["review"] = "none", "workflow"
        elif s["review"] != "none":
            raw_client, raw_model, raw_effort = s["reviewClient"], s["review"], s["reviewEffort"]
            r_client, r_model, r_effort = run_record.resolve_review(raw_client, raw_model, raw_effort, s["client"], s["model"])
            if raw_model == run_record.REVIEW_AUTO:
                s["review"], origin["review"] = r_model, f"opposing family ({origin['review']})"
            if raw_client == run_record.REVIEW_AUTO:
                s["reviewClient"], origin["reviewClient"] = r_client, f"opposing family ({origin['reviewClient']})"
            if raw_effort == run_record.REVIEW_AUTO:
                s["reviewEffort"], origin["reviewEffort"] = r_effort, f"opposing family ({origin['reviewEffort']})"
        s["kind"] = kind
        if s["prompt"] == BY_KIND:
            s["prompt"], origin["prompt"] = KIND_PROMPT.get(kind, KIND_PROMPT["pull-requests"]), f"kind {kind}"
        return s, origin
    own = entry.get("settings", {})
    filled = {k: own[k] for k in entry.get("auto") or [] if k in own}  # put there by `add`, not given: a kind's stands over it
    given = {k: v for k, v in own.items() if k not in filled}
    s, origin = dict(DEFAULTS), dict.fromkeys(DEFAULTS, "built-in")
    for values, name in ((data["defaults"], "queue"), (filled, "entry")):
        s.update(values)
        origin.update(dict.fromkeys(values, name))
    kind = kind_of({**s, **given}, entry, data.get("kinds"))
    of_kind = kind_settings(data, entry, kind)
    if own.get("generate", "none") == "none":
        of_kind.pop("generate", None)  # the author's model, for an entry that has a generation phase: never the switch for one
    for key, (value, name) in of_kind.items():
        s[key], origin[key] = value, f"kind {name}"
    if not entry.get("project") and entry.get(SETTINGS_BY) == "kind":
        preset = ((data.get("kinds") or {}).get(kind) or {}).get("proofModes", {}).get(entry.get("name"))
        if preset:
            s["proofMode"], origin["proofMode"] = preset, f"configured for {entry['name']}"
    # Neither advance preparation nor an open ending can come from ambient defaults.
    for key in ("earlySetup", "ending"):
        s[key], origin[key] = DEFAULTS[key], "built-in"
    s.update(given)
    origin.update(dict.fromkeys(given, "entry"))
    if entry.get("generatedBy"):
        # A generated PR-list brief has the project's texts. Under the kinds' settings, a Proof Workflow case uses
        # its domain phase's template, a product-planning brief uses its kind's template, and an explicit `prompt`
        # on the entry wins over the workflow default.
        if not (of_kind and (entry.get("project") or kind == "product" or "prompt" in given) and ("prompt" in of_kind or "prompt" in given)):
            s["prompt"], origin["prompt"] = "project", "workflow"
        s["generate"], origin["generate"] = "none", "workflow"
        if entry.get("project") and s["setup"] == "none":
            s["setup"], origin["setup"] = of_kind.get("setup", (run_record.SETUP_MODEL,))[0], "workflow"
    elif entry.get("project") and s["generate"] == "none":
        s["generate"], origin["generate"] = run_record.GENERATE_MODEL, "workflow"
    if entry.get("project"):
        s["review"], origin["review"] = "none", "workflow"
    elif s["review"] != "none":
        raw_client, raw_model, raw_effort = s["reviewClient"], s["review"], s["reviewEffort"]
        r_client, r_model, r_effort = run_record.resolve_review(raw_client, raw_model, raw_effort, s["client"], s["model"])
        if raw_model == run_record.REVIEW_AUTO:
            s["review"], origin["review"] = r_model, f"opposing family ({origin['review']})"
        if raw_client == run_record.REVIEW_AUTO:
            s["reviewClient"], origin["reviewClient"] = r_client, f"opposing family ({origin['reviewClient']})"
        if raw_effort == run_record.REVIEW_AUTO:
            s["reviewEffort"], origin["reviewEffort"] = r_effort, f"opposing family ({origin['reviewEffort']})"
    s["kind"], origin["kind"] = kind, "entry"
    if s["prompt"] == BY_KIND:  # nothing names a template: the one of the brief's kind
        s["prompt"], origin["prompt"] = KIND_PROMPT.get(kind, KIND_PROMPT["pull-requests"]), f"kind {kind}"
    return s, origin


def effective(data: dict, entry: dict) -> dict:
    return resolved(data, entry)[0]


def checked_agents(name: str, count, client: str | None = None) -> int:
    """A kind's count of agents as it may be kept: a whole number, 1 or more; none for a phase of the Proof Workflow,
    whose stages have their own counts (the assembly policy); and, with CLIENT (a change, not a read), above 1 only
    for a client that can fork a session."""
    if count is None:
        return 1
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise Problem(f"the kind {name}: agents is a whole number, 1 or more (how many briefs of the kind may be at work at once)")
    if name in PROOF_KINDS and count != 1:
        raise Problem(f"the kind {name}: a phase of the Proof Workflow has no count of agents here: how many run at once is "
                      f"the assembly policy's (`brief_queue.py assembly generate=N setup=N domain=N`)")
    if client is not None and count > 1 and client not in FORKING_CLIENTS:
        raise Problem(f"the kind {name}: {client} cannot fork a session, so each further agent would start cold, knowing "
                      f"nothing of what the kind's session knows: a count above 1 is for a client that can "
                      f"({', '.join(FORKING_CLIENTS)}). The count stays 1")
    return count


def checked_kind(name: str, over: dict, root: Path | None = None) -> dict:
    """A kind's settings as they may be kept: the keys a kind settles (KIND_KEYS, or its phase's for one of the Proof
    Workflow's), each value as `add` and `set` would take it, and with ROOT (a change, not a read) a client, model
    and effort that the client's own rules accept together."""
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", name) or name == "auto":
        raise Problem(f"a kind's name is lower-case letters, digits and dashes: {name!r}")
    if over.get("prompt") == "verbatim":
        raise Problem("choose prompt=verbatim on the individual brief")
    keys = PROOF_KINDS.get(name, KIND_KEYS)
    strange = sorted(set(over) - set(keys))
    if strange:
        fixed = (" (a phase of the Proof Workflow starts in a session of its own: the dispatcher's rule, not a setting)"
                 if name in PROOF_KINDS and any("ession" in k for k in strange) else "")
        raise Problem(f"the kind {name} does not settle {', '.join(strange)}: its keys are {', '.join(keys)}{fixed}")
    if any(not isinstance(v, str) or not v for v in over.values()):
        raise Problem(f"the kind {name}: a setting is a word (KEY=VALUE)")
    checked(dict(over), root=root)
    if "generate" in over and over["generate"] == "none":
        raise Problem(f"the kind {name}: generate is the brief author's model for an entry that has a generation phase; "
                      "whether an entry has one is the entry's own (`add --generate`, a list of pull requests)")
    if name == "proof-setup" and over.get("setup") == "none":
        raise Problem("the kind proof-setup: every Proof Workflow case has a setup phase, so its model is not `none`")
    if root is not None:
        base = {**DEFAULTS, "generate": run_record.GENERATE_MODEL, **over}
        for what, keys, client in (("agent", ("client", "model", "effort"), base["client"]),
                                   ("brief author", ("generateClient", "generate", "generateEffort"), base["generateClient"]),
                                   ("setup agent", ("setupClient", "setup", "setupEffort"), base["setupClient"])):
            model, effort = base[keys[-2]], base[keys[-1]]
            if not set(keys) & set(over) or model == "none":
                continue
            try:
                agent_client.plan(client, model, effort)
            except agent_client.Problem as e:
                raise Problem(f"the kind {name}: its {what} would be {client} {model} {effort}, and {e}. Give the "
                              f"client, the model and the effort that go together in one command") from None
        if set(("reviewClient", "review", "reviewEffort")) & set(over) and base["review"] != "none":
            r_client, r_model, r_effort = run_record.resolve_review(
                base["reviewClient"], base["review"], base["reviewEffort"], base["client"], base["model"])
            try:
                agent_client.plan(r_client, r_model, r_effort)
            except agent_client.Problem as e:
                raise Problem(f"the kind {name}: its review fixer would be {r_client} {r_model} {r_effort}, and {e}. Give the "
                              f"client, the model and the effort that go together in one command") from None
    return over


def load_kinds(root: Path) -> dict | None:
    """The kinds' settings (KINDS) as {kind: {"for": ..., "settings": {...}}}, or None in a checkout without the
    file (a line from before it, a test's folder): then no entry has a kind's settings, as before. A file that is
    there and cannot be taken stops the queue, with the reason: a run must not start on another model for a typo."""
    path = root / KINDS
    try:
        document = json.loads(path.read_text())
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise Problem(f"cannot read the kinds' settings at {path}: {exc}") from None
    kinds = document.get("kinds") if isinstance(document, dict) else None
    if not isinstance(kinds, dict) or document.get("schema") != KINDS_SCHEMA:
        raise Problem(f"{path} is not the kinds' settings ({KINDS_SCHEMA}: a `kinds` map of KIND to its `settings`)")
    for name, kind in kinds.items():
        if not isinstance(kind, dict) or not isinstance(kind.get("settings"), dict):
            raise Problem(f"{path}: the kind {name} has no `settings` map")
        try:
            checked_kind(name, kind["settings"])
            modes = kind.get("proofModes", {})
            if not isinstance(modes, dict):
                raise Problem(f"{name}.proofModes must map brief names to proof modes")
            for entry_name, mode in modes.items():
                if not run_record.NAME.fullmatch(entry_name):
                    raise Problem(f"{name}.proofModes: invalid brief name {entry_name!r}")
                checked({"proofMode": mode})
            checked_agents(name, kind.get(AGENTS))
        except Problem as e:
            raise Problem(f"{path}: {e}") from None
    return kinds


def agents_of(data: dict, kind: str | None) -> int:
    """How many briefs of KIND the queue may have at work at once: the kind's count, 1 where it has none."""
    count = ((data.get("kinds") or {}).get(kind) or {}).get(AGENTS)
    return count if isinstance(count, int) and not isinstance(count, bool) and count > 1 else 1


class Problem(Exception):
    pass

