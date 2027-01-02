"""What a run is checked against: the parts that really took part, and the records that its facts were read from.

Nobody's word counts here. Which revision of a part ran is asked of Git, and the facts are read from the kept records once more.
"""
from __future__ import annotations

from pathlib import Path
import re
import subprocess

from build.libs import area_map, layout

from . import reader

ROOT = Path(__file__).resolve().parents[2]
PARTS = {  # the files without which a part isn't there, by their first names. placed() finds them after a move and in an older tree
    "Q107": ("factory/rules/campaigns.py", "factory/services/campaigns.py"),
    "Q108": ("factory/rules/campaign_dispatch.py", "factory/services/dispatch_campaign.py", "factory/services/dispatch_campaign_evidence.py"),
    "Q109": ("factory/rules/campaign_branches.py", "factory/services/campaign_workspaces.py"),
    "Q110": ("factory/rules/campaign_queue.py", "factory/services/campaign_queue.py"),
    "Q111": ("factory/rules/campaign_integration.py", "factory/services/campaign_integration.py", "factory/services/campaign_trials.py"),
    "Q112": ("factory/rules/campaign_admission.py", "factory/services/campaign_admission.py", "factory/landing/campaign_line.py"),
    "Q146": ("factory/rules/campaign_receipts.py", "factory/services/campaign_receipts.py"),  # tells the queue what the messages and the pairs have recorded
}

OWN = ("factory/campaign_rehearsal", "factory/services/campaign_rehearsal_lab.py", "factory/services/campaign_rehearsal_runs.py")  # the rehearsal itself, by its first names too

READER = reader.read  # sources -> facts, each with the `ref` of its source


def git(root, *args):
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=10)
    return done.stdout.strip() if done.returncode == 0 else None


def tree(root=ROOT, line="HEAD"):
    """The full name of this revision. A run records it, because a part is only what it was in the tree that ran."""
    return git(root, "rev-parse", "--verify", f"{line}^{{commit}}")


def placed(files):
    """Both places of each file. Its old name stays behind as a small file, so a history that asks for one place alone misses the move or what came after it."""
    return [place for path in files for place in layout.places(path)]


def stands(root, line, path):
    """The places of PATH that this revision has, and whether its code is at one of them. A file that only keeps the old name isn't the code."""
    there = [place for place in layout.places(path) if git(root, "cat-file", "-t", f"{line}:{place}") == "blob"]
    texts = [git(root, "show", f"{line}:{place}") for place in there]
    return there, any(text is not None and not area_map.MOVED.match(re.sub(r"\A#!.*\n", "", text)) for text in texts)


def versions(root=ROOT, line="HEAD"):
    """{part: (the last revision of LINE that changed it, or None, and why it can't take part, or None)}"""
    found = {}
    for part, files in PARTS.items():
        spots = {path: stands(root, line, path) for path in files}
        missing = [path for path, (_, code) in spots.items() if not code]
        changed = [place for there, _ in spots.values() for place in there if git(root, "diff", "--quiet", line, "--", place) is None]
        why = "nobody has said which files it is" if not files else f"{', '.join(missing)} isn't there" if missing else f"{', '.join(changed)} is changed here" if changed else None
        found[part] = None if missing or not files else git(root, "log", "-1", "--format=%H", line, "--", *placed(files)), why
    return found


def changed_here(root=ROOT):
    """The files of the rehearsal itself that aren't committed as they are. A run with one of these can't be repeated from its revision. Without Git, all of them."""
    said = git(root, "status", "--porcelain", "--untracked-files=all", "--", *placed(OWN))
    return [*OWN] if said is None else [line.strip().rpartition(" ")[2] for line in said.splitlines() if "/records/" not in line]


def moved_on(ran, root=ROOT):
    """Whether the rehearsal has another judge, reader or scenario now than in the tree that RAN."""
    return git(root, "cat-file", "-t", f"{ran}^{{commit}}") == "commit" and git(root, "diff", "--quiet", str(ran), "HEAD", "--", *placed(OWN)) is None


def known(part, revision, ran, root=ROOT):
    """Whether this part stood at this revision in the tree that RAN, and the history of this checkout has that tree. The checkout may be newer."""
    if any(not isinstance(one, str) or not re.fullmatch("[0-9a-f]{40}", one) for one in (revision, ran)) or git(root, "merge-base", "--is-ancestor", ran, "HEAD") is None:
        return False
    return bool(PARTS[part] and all(stands(root, ran, path)[1] for path in PARTS[part]) and git(root, "log", "-1", "--format=%H", ran, "--", *placed(PARTS[part])) == revision)


def simulated(sources):
    """What the records themselves show to be simulated: the queue has heard of a delivery or of work from the fixture and not from Q146."""
    told = [one for one in sources if one.get("kind") == "CampaignQueueEntry" and one["data"].get("action") in ("delivery", "activity") and one["actor"].get("id") == "campaign-queue-fixture"]
    return ["the connection from the messages to the queue"] if told else []


def doubts(facts, sources):
    """Why these facts don't follow from the kept records. SOURCES are what the parts recorded and, for a refused step, what the rehearsal kept of it."""
    told = [fact for fact in facts if fact["kind"] != "trouble"]
    out = [f"{missing} facts name no event or receipt"] if (missing := sum(not fact.get("ref") for fact in told)) else []
    ids = [one.get("id") for one in sources]
    if len(ids) != len(set(ids)) or None in ids:
        out.append("two of the kept records have the same name, or one has none")
    if lost := sum(bool(fact.get("ref")) and fact["ref"] not in ids for fact in told):
        out.append(f"{lost} facts name a record that isn't kept with the run")
    # The journal numbers its records, and so does the rehearsal those of the writer. It names its own after their place in the list.
    numbers, writer = ([one[name] for one in sources if name in one and not str(one.get("id")).startswith("seen-")] for name in ("seq", "nth"))
    if (any(row != [row[0] + at for at in range(len(row))] for row in (numbers, writer) if row) or writer[:1] not in ([], [1])
            or any(one["id"] != f"seen-{at}" if str(one.get("id")).startswith("seen-") else ("seq" in one) == ("nth" in one) for at, one in enumerate(sources))):
        out.append("the kept records aren't complete or not in their order")
    if not sources:
        return [*out, "no records are kept with the run"]
    try:
        again = [fact for fact in READER(sources) if fact["kind"] != "trouble"]
    except (ValueError, LookupError, TypeError, StopIteration) as why:
        return [*out, f"the records can't be read: {why!r}"]
    if added := sum(fact not in again for fact in told):
        out.append(f"{added} facts say something else than the records")
    if left := sum(fact not in told for fact in again):
        out.append(f"{left} things in the records are missing from the facts")
    if not added and not left and again != told:
        out.append("the facts have another order than the records")
    return out
