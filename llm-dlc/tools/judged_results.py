"""What a proof found, judged in a few answers, and the full record that the register and the viewer read.

Before the proof every predicted defect says in plan.json:

    promise   who said that it should be otherwise: {"says": SENTENCE, "url": LINK, "from": documentation}, or "none: REASON"
    notice    who would notice: {"who": SENTENCE, "effect": exception, "input": ordinary}
    attack    that nobody can use it to harm people: "no: REASON" (held_results.py)

After it CASE/judgments.json says for each result what it is, why, and what a search upstream found. All the rest comes
from the case: revisions, observations, controls, releases, files and dates. `python3 factory result judge CASE` says what
is still missing.

The same file holds under `noticed` what somebody noticed beside the claims, also by reading alone. It has a `name` in place
of a claim and gives the same answers. The list reads it from there, so no landing has to record it. Where no case has the
JARs, the file lies in verification/noticed/OWNER/REPOSITORY and names them itself (release_check.by_name).
"""
from __future__ import annotations

import json
from pathlib import Path
import posixpath
import re
from typing import NamedTuple
from urllib.parse import urlsplit

from cache_files import atomic_write
import finding_confirmation as confirmation
import finding_reports as reports
import held_results
import release_check
import review_findings

FILE, SCHEMA = "judgments.json", held_results.JUDGMENT_SCHEMA
SOURCES = ("specification", "documentation", "test", "change")
EFFECTS = {"data": "Data is lost or wrong", "hang": "It hangs or leaks", "exception": "An exception nobody expects", "message": "A wrong message"}
INPUTS = ("ordinary", "unusual", "contrived")
ASK_RELEASE = "the newest release: python3 factory result check {}"
PROMISE = ('"promise": who said that it should be otherwise? {"says": THE SENTENCE, "url": AN HTTPS LINK WITHOUT "?", "from": ' + ", ".join(SOURCES) +
           '}. If nobody did, "none: REASON", and it is a question')
NOTICE = ('"notice": who would notice, and what? {"who": ONE SENTENCE, "effect": ' + ", ".join(EFFECTS) + ', "input": ' + ", ".join(INPUTS) + "}")


class Outcome(NamedTuple):
    means: str
    interpretation: str
    impact: str
    action: str
    asks: tuple      # beyond a title and why
    because: str     # the recommendation, in the record


OUTCOMES = {
    "report": Outcome("a bug: somebody promised otherwise, and nobody has reported it", "breach", "demonstrated", "draft-issue",
                      ("against", "promise", "notice", "attack", "upstream", "release"), "Worth a report: somebody promised otherwise, and a caller can see it."),
    "ask": Outcome("nobody promised otherwise, so only the maintainers can say what is right", "ambiguous", "demonstrated", "draft-question",
                   ("against", "promise", "notice", "attack", "upstream", "release"), "Worth a question: nobody says which behaviour is right."),
    "repaired": Outcome("a bug, and the project has repaired it: name the fix", "breach", "demonstrated", "link-only",
                        ("attack", "upstream"), "Nothing to report: the project has repaired it."),
    "intended": Outcome("the project wants it so: the promise says where", "intended", "demonstrated", "archive",
                        ("promise", "attack"), "Nothing to report: the project wants it so."),
    "harmless": Outcome("different from what one would expect, and nobody is worse off", "ambiguous", "not-demonstrated", "archive",
                        ("against", "attack"), "Nothing to report: nobody is worse off."),
    "wrong-prediction": Outcome("our claim was wrong and the program is right", "claim-error", "not-demonstrated", "correct-local",
                                (), "Nothing to report: our own claim was wrong."),
    "own-setup": Outcome("our own setup caused it", "artefact", "not-demonstrated", "correct-local", (), "Nothing to report: our own setup caused it."),
    "open": Outcome("cannot be judged yet: next says what is missing", "unresolved", "unknown", "hold", ("attack", "next"), "Cannot be judged yet."),
}
CHOOSE = '"outcome": ' + "; ".join(f"{name} ({outcome.means})" for name, outcome in OUTCOMES.items())
ASKED = ("promise", "notice", "attack")
KEYS = {"claim", "outcome", "title", "why", "against", "cause", "sameAs", "upstream", "release", "program", "shows", "steps", "next", "origin", "surface", "seen", *ASKED}
NOTICED = "noticed"
BESIDE = ("name", "url", "told")    # what a noticed thing says beyond the answers of a judgment
SHOWS = '"shows": a piece of the program\'s output that only the defect prints'
CAUSE = ('"cause": the line behind it on the project\'s main branch today, as a permanent link. Is it repaired there, or explained by now? '
         'Neither a search nor the newest release would say so')
STEPS = '"steps": this case has no Java caller, so tell in Markdown what to do and what happens then'
OURS = held_results.OURS
PROGRAM = release_check.PROGRAM


NOT_PUBLIC = re.compile(r"file:|/home/|/tmp/|~/|/srv/|://|<[^>]*>")


def words(value) -> bool:
    return bool(reports.filled(value))


def a_title(value) -> bool:
    return words(value) and len(value) <= 120 and "\n" not in value and not NOT_PUBLIC.search(value)


def none(value) -> bool:
    return isinstance(value, str) and bool(re.match(r"none\b\W+\w+", value.strip(), re.I))


def a_link(value) -> bool:
    try:
        return not reports.link(value)
    except ValueError:
        return False


def source_line(link: str, project: str) -> bool:
    """The link has already passed a_link. A moving branch or issue is not a GitHub source permalink."""
    source = urlsplit(link)
    if source.hostname != "github.com":
        return bool(source.path.strip("/") and source.fragment)
    path = re.fullmatch(r"/([^/]+/[^/]+)/blob/[0-9a-fA-F]{7,40}/.+", source.path)
    return bool(path and path[1].lower() == "/".join(project.split("/")[3:5]).lower()
                and re.fullmatch(r"L[1-9]\d*(?:C\d+)?(?:-L[1-9]\d*(?:C\d+)?)?", source.fragment))


def search_complete(value) -> bool:
    if not isinstance(value, dict) or set(value) - {"on", "for", "issues", "fixes"} or not words(value.get("for")):
        return False
    try:
        reports.day(value.get("on"))
    except ValueError:
        return False
    return all(isinstance(links, list) and all(a_link(url) for url in links)
               for links in (value.get("issues", []), value.get("fixes", [])))


# What makes each answer complete, and how to ask for it.
COMPLETE = {
    "title": (a_title, '"title": what somebody sees, in one line without links, paths or tags'),
    "why": (words, '"why": two or three sentences'),
    "promise": (lambda v: none(v) or isinstance(v, dict) and set(v) == {"says", "url", "from"} and words(v["says"]) and a_link(v["url"])
                and v["from"] in SOURCES, PROMISE),
    "notice": (lambda v: isinstance(v, dict) and set(v) == {"who", "effect", "input"} and words(v["who"]) and words(v["effect"]) and v["effect"] in EFFECTS
               and v["input"] in INPUTS, NOTICE),
    "attack": (held_results.answered, held_results.ASK),
    "against": (words, '"against": the strongest reason why it is no bug'),
    "next": (words, '"next": what would settle it'),
    "upstream": (search_complete,
                 '"upstream": search the issues and pull requests, open and closed: {"on": YYYY-MM-DD, "for": WORDS, "issues": [LINKS], "fixes": [LINKS]}'),
}


def unasked(claim: dict) -> list[str]:
    """What a predicted defect still has to say before its proof. Its security answer is asked with the job itself."""
    return [ask for key in ("promise", "notice") for good, ask in [COMPLETE[key]] if not good(claim.get(key))]


def own_answers(row: dict, claim: dict, judgment: dict) -> dict:
    """The judgment with what its claim said before the proof. A claim spoke only for the behaviour it predicted."""
    foreseen = row["kind"] == review_findings.REMAINING and row["shape"] != review_findings.CONTRADICTED
    said = {key: claim[key] for key in ASKED if foreseen and key in claim}
    outcome = judgment.get("outcome")
    return linked({**said, **({"attack": OURS[outcome]} if outcome in OURS else {}), **judgment})


def linked(value):
    """VALUE with the brackets in its links written so that every page can show them. Javadoc has them in its anchors."""
    if isinstance(value, (dict, list)):
        return {key: linked(part) for key, part in value.items()} if isinstance(value, dict) else [linked(part) for part in value]
    return value.replace("(", "%28").replace(")", "%29") if isinstance(value, str) and re.fullmatch(r"https://\S+", value) else value


# -- The newest release.


def matches(row: dict, release: dict | None) -> bool:
    """Only a check of the measured job on this pair can supply a version or test date. A noticed thing has no such job."""
    if row.get("kind") == NOTICED:
        return (isinstance(release, dict) and release.get("about") == row.get("about")
                and release.get("revisions", row["revisions"]) == row["revisions"]
                and str(release.get("url", row["sourceUrl"])).lower() == row["sourceUrl"].lower())
    receipt = row["evidence"].get("fix") or ""
    job = re.search(r"(?:^|/)runs/([^/]+)/", receipt)
    return bool(isinstance(release, dict) and job and release.get("of") == job[1]
                and release.get("revisions", row["revisions"]) == row["revisions"]
                and str(release.get("url", row["url"])).lower() == row["url"].lower())


def printed(run) -> bool:
    """An uncaught exception may be the defect. A failed build or incomplete record cannot show it."""
    return isinstance(run, dict) and "problem" not in run and type(run.get("exit")) is int and isinstance(run.get("output"), str)


def programs_run(judgment: dict, release: dict | None) -> dict:
    """What the judgment's program did, on the `release` and on the `merge`."""
    programs = release.get("programs") if isinstance(release, dict) else None
    name = judgment.get("program")
    ran = programs.get(name) if isinstance(programs, dict) and isinstance(name, str) else None
    return ran if isinstance(ran, dict) else {}


def current_output(judgment: dict, release: dict | None, program: bytes | None) -> dict | None:
    """Keep the comparison even when an edited program can no longer speak for it."""
    ran = programs_run(judgment, release)
    if ran and (program is None or ran.get("sha256") != release_check.digest(program)):
        return {**release, "programs": {}}
    return release


def shown_by(judgment: dict, release: dict | None, place: str) -> dict | None:
    """The run of the judgment's program at PLACE, if its output shows the defect."""
    run, sign = programs_run(judgment, release).get(place), judgment.get("shows")
    return run if printed(run) and words(sign) and sign in run["output"] else None


def newest(row: dict, release: dict | None, judgment: dict) -> tuple[str, str]:
    """What the check of the newest release says about this result: a word for the record, and a sentence. Where the controls
    can't tell, the program of the JUDGMENT can."""
    if not matches(row, release):
        return "not-run", "The newest release was not run."
    if "problem" in release:
        return "blocked", f"The newest release could not be run: {release['problem']}."
    standing, version = release["standing"], release["release"]
    if row.get("kind") == NOTICED:
        return by_its_program(judgment, release)
    sentence = f"In the newest release: {release_check.worded(standing, row['claim'], version)}."
    state = standing["claims"].get(row["claim"]) if standing["comparable"] else None
    if state == "as before the change":
        return ("not-yet" if standing["hasChange"] is False else "absent"), sentence
    if state != "same" and shown_by(judgment, release, "release"):
        return "reproduced", f"In the newest release: its own program shows it in {version}."
    return {"same": "reproduced"}.get(state, "inconclusive"), sentence


def by_its_program(judgment: dict, release: dict) -> tuple[str, str]:
    """No claim and no control speaks for a noticed thing, only its own program."""
    version, ran = release["release"], programs_run(judgment, release)
    if not ran:
        return "not-run", "Its program was not run."
    if shown_by(judgment, release, "release"):
        return "reproduced", f"In the newest release: its own program shows it in {version}."
    if release["standing"]["hasChange"] is False and shown_by(judgment, release, "merge"):
        return "not-yet", f"In the newest release: {version} does not have the change yet."
    return ("absent", f"In the newest release: its own program does not show it in {version}.") if printed(ran.get("release")) else (
        "inconclusive", f"In the newest release: its own program could not be run on {version}.")


def release_missing(case: str, judgment: dict, state: str, sentence: str, *, runnable=True) -> str | None:
    """Why a report or a question has to wait for the newest release."""
    if state == "absent":
        return f'{sentence} Then the outcome is "repaired", with the fix under "upstream"'
    if state in ("reproduced", "not-yet") or words(judgment.get("release")):
        return None
    if state == "not-run" and not runnable:
        return 'This case has no public caller. Describe what is known about the release in "release"'
    return ASK_RELEASE.format(case) if state == "not-run" else f'{sentence} If it cannot say, tell in "release" what is known about it'


def reported(answers: dict) -> bool:
    """Whether the search found it upstream. Then nothing is left to report, and no release has to be asked."""
    found = answers.get("upstream")
    return isinstance(found, dict) and bool(found.get("issues") or found.get("fixes"))


# -- The judgment and its record.


def missing(case: str, row: dict, claim: dict, judgment: dict, release: dict | None, *, runnable=True) -> list[str]:
    """What the judgment of ROW still needs, in words for the agent that judges."""
    if unknown := sorted(set(judgment) - KEYS):
        return [f"no such answers: {', '.join(unknown)}"]
    outcome = OUTCOMES.get(judgment.get("outcome")) if isinstance(judgment.get("outcome"), str) else None
    if not outcome:
        return [CHOOSE]
    answers = own_answers(row, claim, judgment)
    required = ("title", "why", *outcome.asks)
    questions = [*required, *(key for key in COMPLETE if key in answers and key not in required)]
    said = [ask for key in questions if key in COMPLETE for good, ask in [COMPLETE[key]] if not good(answers.get(key))]
    if "sameAs" in judgment and (not words(judgment["sameAs"]) or judgment["sameAs"] in (row["claim"], row["id"])):
        said.append('"sameAs": name a different claim or candidate')
    if "program" in judgment and not PROGRAM.fullmatch(str(judgment["program"])):
        said.append('"program": report/NAME.java in the case, without a package')
    if "program" in judgment and not words(judgment.get("shows")):
        said.append(SHOWS)
    if "release" in judgment and not words(judgment["release"]):
        said.append('"release": say what is known about the release')
    if "steps" in judgment and (runnable or not words(judgment["steps"])):
        said.append(STEPS if not runnable else '"steps" is for a case without a Java caller. Here a program shows it: "program"')
    if "steps" in judgment and "program" in judgment:
        said.append('Choose either "steps" or "program" for this result')
    for key, choices in (("origin", reports.CHOICES["origin"]), ("surface", reports.CHOICES["surface"])):
        if key in judgment and judgment[key] not in choices.split():
            said.append(f'"{key}": one of {choices}')
    if "cause" in judgment and not a_link(answers["cause"]):
        said.append('"cause": an https link without "?" to the line that causes it')
    if said:
        return said
    if judgment["outcome"] == "repaired" and not answers["upstream"].get("fixes"):
        said.append('"upstream": name the fix under "fixes"')
    if judgment["outcome"] == "report" and none(answers["promise"]):
        said.append('nobody promised otherwise, so the outcome is "ask", or give the promise')
    if judgment["outcome"] == "intended" and none(answers["promise"]):
        said.append('"promise": the sentence that says the project wants it so, with its link')
    if "release" in outcome.asks and row["pullRequest"] == "landed" and not reported(answers):
        if ("cause" not in answers and "sameAs" not in judgment) or ("cause" in answers and not source_line(answers["cause"], row["url"])):
            said.append(CAUSE)
        if why := release_missing(case, judgment, *newest(row, release, judgment), runnable=runnable):
            said.append(why)
        if not runnable and "steps" not in judgment:
            said.append(STEPS)
    if judgment.get("seen", row["observedSha256"][:12]) != row["observedSha256"][:12]:
        said.append('the program has said something else since this was judged. Look again, then take out "seen"')
    return said


def origin(row: dict) -> str:
    """Whether the change brought it in, as far as the two observations tell."""
    if row["pullRequest"] != "landed":
        return "proposal-only"
    seen = row.get("observed") or {}
    if set(seen) != set(review_findings.SIDES):
        return "unknown"
    return "pre-existing" if seen["parent"] == seen["fix"] else "introduced"


def decided(row: dict, answers: dict) -> dict:
    """The fields that sort a result, from its outcome, what a search found and where it can be seen."""
    outcome, search = OUTCOMES[answers["outcome"]], answers.get("upstream") or {}
    came = answers.get("origin") or ("unknown" if answers["outcome"] in OURS and row["pullRequest"] == "landed" else origin(row))
    surface = answers.get("surface") or ("none" if answers["outcome"] == "own-setup" else "public-api")
    upstream = ("fix-merged" if answers["outcome"] == "repaired" else "fix-proposed" if search.get("fixes") else
                "tracked" if search.get("issues") else "no-match" if search else "unchecked")
    impact = "plausible" if outcome.impact == "demonstrated" and surface == "internal" else outcome.impact
    action = outcome.action
    if action in reports.DRAFTS:
        elsewhere = confirmation.RC.fullmatch(answers.get("sameAs") or "")
        action = "hold" if came == "proposal-only" or elsewhere else action if upstream == "no-match" else "link-only"
    return {"review": "blocked" if answers["outcome"] == "open" else "reviewed", "interpretation": outcome.interpretation, "surface": surface,
            "impact": impact, "origin": came, "upstream": upstream, "action": action}


def shown(text: str, limit: int = 300) -> str:
    """TEXT for a public record, which holds no links, paths or tags. The evidence beside it has the original."""
    text = " ".join(str(text).split())
    text = NOT_PUBLIC.sub("…", text)
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


def record(case: str, row: dict, claim: dict, control: dict | None, judgment: dict, release: dict | None, facts: dict) -> dict:
    """The full record of one judged result. FACTS: `by`, `on`, `jdk`, `tested`, `files`, the `releaseFile` and whether its
    control held."""
    answers = own_answers(row, claim, judgment)
    controlled = "It behaved as predicted." if facts["controlHeld"] else "It did not behave as predicted, so the claim shows nothing by itself."
    names = {"parent": f"Parent {row['revisions']['parent'][:12]}",
             "fix": ("Merge" if row["pullRequest"] == "landed" else "Submitted revision") + f" {row['revisions']['fix'][:12]}"}
    fields, (state, newest_says) = decided(row, answers), newest(row, release, answers)
    pull = "{}/{} #{}".format(*re.fullmatch(r"https://github\.com/([^/]+)/([^/]+)/pull/(\d+)", row["url"]).groups())
    receipts, seen = confirmation.resolved_receipts(row), row.get("observed") or {}
    promise, notice, search = answers.get("promise"), answers.get("notice") or {}, answers.get("upstream") or {}
    says = promise["says"] if isinstance(promise, dict) else None
    good_before = fields["origin"] == "introduced"
    checks = [{"target": names[side], "result": ("absent" if side == "parent" and good_before else "reproduced") if side in seen else "not-run",
               "detail": shown(review_findings.value(seen[side])) if side in seen else "Not observed.", "evidence": receipts[side] or case + "/plan.json"}
              for side in review_findings.SIDES]
    if control:
        checks.append({"target": f"Control {control['id']}", "result": "absent" if facts["controlHeld"] else "inconclusive",
                       "detail": shown(f"{control['statement']} {controlled}"), "evidence": receipts["fix"] or case + "/plan.json"})
    if row["pullRequest"] == "landed":
        checks.append({"target": f"Release {release['release']}" if release and "release" in release else "Newest release",
                       "result": {"not-yet": "absent"}.get(state, state), "detail": shown(newest_says),
                       "evidence": facts["releaseFile"] if state != "not-run" else case + "/plan.json"})
    if says:
        checks.append({"target": f"Promised by the {promise['from']}", "result": "source-only", "detail": shown(says), "evidence": promise["url"]})
    if answers.get("cause"):
        checks.append({"target": "Cause in the source", "result": "source-only", "detail": "The line that causes it.", "evidence": answers["cause"]})
    against = f" Against it: {answers['against']}" if words(answers.get("against")) else ""
    found = [*(search.get("issues") or []), *(search.get("fixes") or [])]
    ran = f"One program on JDK {facts['jdk']}, on the setup's own builds of both revisions." if facts.get("jdk") else "One program, on the setup's own builds of both revisions."
    # Changing the sign of the defect must change the recorded judgment even if the program stays the same.
    sign = f'The report program must print {json.dumps(answers["shows"], ensure_ascii=False)}.' if answers.get("program") else None
    steps = None
    if text := answers.get("steps"):
        # The public summary drops markup and shortens long text. The report uses the exact instructions.
        summary = shown(text, 2000)
        steps = f"To see it: {summary}" + (f" (steps {confirmation.digest(text)[:16]})" if summary != text else "")
    return {
        "id": row["id"], "date": facts["on"], "lastTested": facts["tested"], "assessor": facts["by"], "public": True, "attack": answers["attack"],
        "title": answers["title"], "summary": shown(answers["why"], 700), "subject": f"{pull} · {row['claim']} · {row.get('assessment') or 'original'}",
        "scope": shown(f"{pull}: the same calls on {names['parent']} and {names['fix']}"
                       + (f", and on the published {release['release']}" if state not in ("not-run", "blocked") else "") + "."),
        "obligation": shown(says or (promise if words(promise) else "Not asked, because the outcome does not depend on it.")),
        "prediction": f"{row['statement'] or 'No statement.'} Registered before the run. " + (
            "Both revisions did as predicted." if set(row["standing"].values()) == {"held"} else "Not everything went as predicted."),
        "basis": (f"{says} ({promise['from']}, {promise['url']})" if says else promise if words(promise) else answers["why"]) + against,
        "reach": f"{notice['who'].rstrip('.')}. {EFFECTS[notice['effect']]}, with {notice['input']} input." if notice else "Not asked, because the outcome does not depend on it.",
        "control": shown(f"{control['id']}: {control['statement']} {controlled}") if control else "The claim names no control.",
        "limits": " ".join(filter(None, [ran, newest_says if row["pullRequest"] == "landed" else None, answers.get("release"), sign, steps])),
        "search": f"Searched on {search['on']} for {search['for']}. " + (f"Found {', '.join(found)}." if found else "Nothing found.") if search else "Not searched.",
        "rationale": OUTCOMES[answers["outcome"]].because + (f" It has the same cause as {answers['sameAs']}." if answers.get("sameAs") else ""),
        "revisit": answers.get("next") or "The claim, its evidence or the promise changes, or the maintainers say something about it.",
        "issues": search.get("issues") or [], "fixes": search.get("fixes") or [], "checks": checks, "inputs": facts["files"], **fields}


def without_first(records: dict, judgments: dict) -> dict[str, list[str]]:
    """The judged results that name another one as their cause, and that one is not judged itself."""
    needs = {}
    for claim in records:
        first = judgments[claim].get("sameAs")
        if not first or confirmation.RC.fullmatch(first):
            continue
        if first not in records:
            needs[claim] = [f'"sameAs": judge {first} first']
        elif judgments[first].get("sameAs"):
            needs[claim] = ['"sameAs": point directly to the primary result']
    return needs


def grouped(records: dict[str, dict], judgments: dict[str, dict]) -> dict[str, dict]:
    """RECORDS by claim, with those of one cause joined under the result the others name in `sameAs`."""
    groups = {}
    for claim, judgment in judgments.items():
        if claim in records and (first := judgment.get("sameAs")) in records and first != claim:
            groups.setdefault(first, [first]).append(claim)
    out = dict(records)
    for first, claims in groups.items():
        members = sorted(records[claim]["id"] for claim in claims)
        for claim in claims:
            out[claim] = {**records[claim], "primary": records[first]["id"], "members": members, "groupReason": f"One cause: {records[first]['title']}",
                          **({"action": "hold"} if claim != first and records[claim]["action"] in reports.DRAFTS else {})}
    return out


# -- A case and its file.


def load(path: Path):
    return json.loads(path.read_bytes())


def checked(document: dict) -> dict:
    """Never collapse two answers for one claim or discard other fields while marking a file."""
    if (not isinstance(document, dict) or document.get("schema") != SCHEMA or set(document) - {"schema", "by", "on", "results", NOTICED, "about"}
            or not all(isinstance(document.get(key, []), list) for key in ("results", NOTICED)) or not {"results", NOTICED} & set(document)):
        raise ValueError(f'{FILE} needs schema {SCHEMA}, a results or a noticed list and optionally by and on')
    names = set()
    for item, key in [*((item, "claim") for item in document.get("results", [])), *((item, "name") for item in document.get(NOTICED, []))]:
        if not isinstance(item, dict) or not words(item.get(key)):
            raise ValueError(f"each {'result' if key == 'claim' else 'noticed thing'} in {FILE} needs a {key}{' name' if key == 'claim' else ''}")
        if item[key] in names:
            raise ValueError(f"{FILE} has more than one judgment for {item[key]}")
        names.add(item[key])
    return {"results": [], **document}


def of_asset(root: Path, plan: dict) -> list[str]:
    """The files of the case's public asset. Python leaves its cache beside a script that somebody ran, and Git ignores it."""
    asset = (plan.get("route") or {}).get("asset")
    return [p.relative_to(root).as_posix() for p in sorted((root / asset).rglob("*")) if p.is_file() and "__pycache__" not in p.parts] if asset else []


def facts_of(root: Path, case: str, row: dict, plan: dict, judged: dict) -> tuple[dict | None, dict]:
    """The newest release check of CASE, and what else its record takes from the files."""
    fix = confirmation.resolved_receipts(row)["fix"]
    run = root / posixpath.dirname(fix) if fix else None
    found = sorted((root / case / "runs").glob("*/release.json"))
    release = load(found[-1]) if found else None
    if not matches(row, release):
        release, found = None, []
    files = [p for p in ("plan.json", "comparison.json", "original-deployment.json") if (root / case / p).is_file()]
    material = [f"{case}/{p}" for p in files] + of_asset(root, plan)
    if row.get("supersededBy"):
        material.append(row["supersededBy"]["review"])
    day = re.match(r"(\d{4})(\d\d)(\d\d)-", run.name) if run else None
    observed = {c["id"]: c for c in load(root / row["review"])["claims"] if isinstance(c, dict) and "id" in c}
    control = observed.get(observed.get(row["claim"], {}).get("control"), {}).get("sides") or {}
    return release, {"by": judged["by"], "on": judged["on"], "files": sorted(set(material)),
                     "jdk": load(run / "runtime.json").get("jdk") if run and (run / "runtime.json").is_file() else None,
                     "tested": release["at"] if release and release.get("release") else "-".join(day.groups()) if day else judged["on"],
                     "releaseFile": found[-1].relative_to(root).as_posix() if found else None,
                     "controlHeld": bool(control) and all(review_findings.standing(side) == "held" for side in control.values() if isinstance(side, dict))}


def proposals(root: Path, case: str, rows: list[dict], judged: dict, *, newest_says=None) -> tuple[list[dict], dict[str, list[str]]]:
    """The records of the judged results of CASE, and what every other result still needs. ROWS: its results
    (review_candidates.candidates). JUDGED: the content of its judgments.json."""
    plan = load(root / case / "plan.json")
    claims = {c["id"]: c for c in plan["claims"]}
    judgments = {str(j.get("claim")): j for j in judged.get("results") or []}
    records, needs, cache = {}, {claim: ["no result of this case has this claim"] for claim in judgments}, {}
    for row in rows:
        name, needs[row["claim"]] = row["claim"], []
        claim, judgment = claims.get(name, {}), judgments.get(name, {})
        release, facts = facts_of(root, case, row, plan, judged)
        if program := judgment.get("program"):
            facts["files"] = sorted({*facts["files"], f"{case}/{program}"})
            if programs_run(judgment, release):
                source = release_check.program_path(root, case, program)
                release = current_output(judgment, release, source.read_bytes() if source else None)
        if newest_says is not None and row["pullRequest"] == "landed":
            newest_says[name] = newest(row, release, judgment)
        if not (lacking := missing(case, row, claim, judgment, release, runnable=release_check.runnable(plan))):
            full = record(case, row, claim, claims.get(claim.get("control")), judgment, release, facts)
            try:
                reports.validate(full)
                confirmation.inputs_for(root, row, full, cache=cache)
                records[name] = full
            except ValueError as error:
                lacking = [str(error)]
        needs[name] = lacking
    needs.update(without_first(records, judgments))
    records = {claim: full for claim, full in records.items() if not needs[claim]}
    return list(grouped(records, judgments).values()), {claim: lacking for claim, lacking in needs.items() if lacking}


def declined(value) -> bool:
    return isinstance(value, str) and bool(re.match(r"no\b\W+\w+", value))


def noticed(root: Path, case: str, document: dict) -> list[dict]:
    """What DOCUMENT, the judgments.json of CASE, holds beside its results: each thing in the form of a result, so that the
    list and the report treat both alike, with its `answers` and what it still `needs`."""
    if not document.get(NOTICED):
        return []
    plan, release, out = release_check.plan_of(root, case), release_check.latest(root, case), []
    primary = {item["claim"] for item in document.get("results", []) if not item.get("sameAs")}
    for item in document[NOTICED]:
        if not item.get("sameAs"):
            primary.update((item["name"], "NT-" + confirmation.digest([case, item["name"]])[:10]))
    for item in document[NOTICED]:
        answers = linked({key: value for key, value in item.items() if key not in BESIDE})
        where = item.get("url", plan["url"])
        known = (isinstance(where, str) and bool(re.fullmatch(r"https://github\.com/[^/]+/[^/]+/(pull|issues)/\d+", where))
                 and where.lower().split("/")[:5] == plan["url"].lower().split("/")[:5])
        row = {"id": "NT-" + confirmation.digest([case, item["name"]])[:10], "claim": item["name"], "kind": NOTICED, "statement": item["name"], "shape": "",
               "url": where if known else plan["url"], "pullRequest": "landed", "revisions": plan["revisions"], "review": f"{case}/review.json",
               "observedSha256": "", "sourceUrl": plan["url"], "told": item.get("told"), "answers": answers}
        source = release_check.program_path(root, case, answers.get("program"))
        problem = None
        if source and release_check.without_a_case(case):
            try:
                row["about"] = release_check.by_name(root, case, document)
            except release_check.Problem as error:
                problem = str(error)
        own = current_output(answers, release, source.read_bytes() if source else None)
        row["release"] = own = own if not problem and matches(row, own) else None
        needs = missing(case, row, {}, answers, own, runnable="steps" not in answers)
        if problem:
            needs.append(problem)
        worth = answers.get("outcome") in ("report", "ask") and not reported(answers)
        same = answers.get("sameAs")
        if worth and words(same) and same not in primary and not confirmation.RC.fullmatch(same):
            needs.append('"sameAs": name the primary result or noticed item directly')
        if not known:
            needs.append('"url": the pull request where it was noticed')
        if worth and not source and "steps" not in answers:
            needs.append('"program": report/NAME.java beside this file, which shows it by itself')
        if row["told"] is not None and not a_link(row["told"]) and not declined(row["told"]):
            needs.append('"told": the link of the report, or "no: REASON" if the user decided against it')
        # What is known about the release can stand in for a check, but not for a program that shows nothing.
        if worth and not needs and source and not any(shown_by(answers, own, place) for place in ("release", "merge")):
            needs.append(f'"shows": its program does not print {json.dumps(answers["shows"], ensure_ascii=False)}' if programs_run(answers, own) else ASK_RELEASE.format(case))
        row["needs"], row["confirmation"] = needs, None if needs else {"title": answers["title"], "revisit": answers.get("next"), **decided(row, answers)}
        out.append(row)
    return out


def material(root: Path, case: str, listing: list[str]) -> set[str]:
    """What the records of CASE are made from: its program, what its jobs measured and which receipts its review names. ROOT
    has its plan and its review, LISTING every file there is."""
    import review_candidates
    asset = (load(root / case / "plan.json").get("route") or {}).get("asset") or case + "/public"
    receipts = {path for row in review_candidates.candidates(root, folder=case) for path in confirmation.resolved_receipts(row).values() if path}
    ran = re.compile(re.escape(case) + r"/(runs/[^/]+/(observations|runtime|release)\.json|report/[^/]+|[^/]+)")
    return {path for path in listing if path in receipts or path.startswith(asset + "/") or ran.fullmatch(path)}


def recorded(root: Path) -> dict[str, list[str]]:
    """Take the judgments of every case below ROOT, a scratch copy, into its decisions, and say what keeps others out.
    The same files give the same decisions, so a landing can ask again. A person's word on a report stands."""
    import finding_decisions
    import review_candidates
    files = sorted((root / review_candidates.PROJECTS).rglob(FILE))
    if not files:
        return {}
    out, cases = {}, {}
    for row in review_candidates.joined(root)["candidates"]:
        # Questions for maintainers share the review but have no claim to judge.
        if "claim" in row:
            cases.setdefault(posixpath.dirname(row["review"]), []).append(row)
    # Reading them checks the history of every decision, so it happens once and not for every case.
    before = now = review_candidates.decisions(root)
    for file in files:
        case = file.parent.relative_to(root).as_posix()
        try:
            judged = checked(load(file))
            # Only a complete judgment was marked with what the program had said.
            attributed = words(judged.get("by")) and words(judged.get("on"))
            named = {j["claim"] for j in judged["results"] if "seen" in j and attributed}
            unready = [j["claim"] for j in judged["results"] if j["claim"] not in named]
            rows = {r["id"]: r for r in cases.get(case, []) if r["claim"] in named and r["triggered"] and r.get("choice", "pending") == "pending"}
            settled = {r["claim"] for r in cases.get(case, [])} - {r["claim"] for r in rows.values()}
            eligible = named - settled
            judged = {**judged, "results": [j for j in judged["results"] if j["claim"] in eligible]}
            records, needs = proposals(root, case, list(rows.values()), judged)
            new = {d["id"] for d in records if d != finding_decisions.latest(now.get(d["id"], {})).get("proposal")}
            due = [d for d in records if d["id"] in new or new.intersection(d.get("members", ()))]
            if due:
                _, now = finding_decisions.prepare(root, due, rows=rows, actor=judged["by"], timestamp=judged["on"] + "T00:00:00+00:00", decisions=now)
            lacking = [f"{claim}: {ask}" for claim, asks in needs.items() for ask in asks]
            lacking += [f"{claim}: not complete yet, python3 factory result judge {case}" for claim in unready]
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
            lacking = [str(error)]
        if lacking:
            out[case] = lacking
    if now is not before:
        (root / review_candidates.DECISIONS).write_text(review_candidates.encoded(root, now))
    return out


def measured(root: Path, folder: str) -> list[dict]:
    """The results needing judgment across the visible assessments of this pair."""
    import review_candidates
    return [row for row in review_candidates.joined(root, folder=folder)["candidates"] if row["triggered"]]


def elsewhere(root: Path, place: str | None) -> str:
    """Check the hold in the original checkout before naming another assessment."""
    if not place:
        return "no result of this case has this claim"
    if why := held_results.before_a_job(root, place, {}):
        return why[0]
    return f"it is a result of {place}. Judge it there"


def judge(root: Path, case: str, *, by: str, on: str) -> dict:
    """Check the judgments of CASE against its newest evidence. A complete one is marked with what the program had said, so
    that nobody records it for something else later."""
    import finding_decisions
    import finding_workflow
    alone = release_check.without_a_case(case)
    case = alone or finding_workflow.scope(root, case).as_posix()
    if why := held_results.before_a_job(root, case, {}):
        raise ValueError(why[0])
    file = root / case / FILE
    if file.is_symlink():
        raise ValueError(f"{FILE} must be a file in this case")
    original = file.read_bytes() if file.is_file() else None
    judged = checked(json.loads(original)) if original is not None else {}
    judged = {**judged, "schema": SCHEMA, "by": judged.get("by") or by, "on": judged.get("on") or on, "results": judged.get("results") or []}
    if alone and judged["results"]:
        raise ValueError('A folder without a case has no claims. Use "noticed" instead of "results"')
    beside = noticed(root, case, judged)
    lacking = {row["claim"]: row["needs"] for row in beside if row["needs"]}
    if alone:
        return {"case": case, "file": f"{case}/{FILE}", "rows": [], "records": [], "needs": lacking, "newest": {}, "settled": {}, "questions": [],
                "runnable": False, "noticed": beside, "attacks": {}}
    plan = load(root / case / "plan.json")
    with finding_workflow.prepared(root, case, extra=of_asset(root, plan)) as tree:
        pair = measured(tree, case)
        rows = [row for row in pair if posixpath.dirname(row["review"]) == case]
        named = {j.get("claim") for j in judged["results"]}
        settled = {r["claim"]: r["confirmation"] for r in rows if r["claim"] not in named and r.get("confirmation") and not r["needsReview"]}
        rows = [r for r in rows if r["claim"] not in settled]
        newest_says = {}
        records, needs = proposals(tree, case, rows, judged, newest_says=newest_says)
        fresh = [j for j in judged["results"] if j["claim"] not in needs and "seen" not in j]
        if fresh and (judged["by"], judged["on"]) != (by, on):
            judged.update(by=by, on=on)
            records, needs = proposals(tree, case, rows, judged, newest_says=newest_says)
        if missing_here := named - {r["claim"] for r in rows}:
            places = {}
            for row in pair:
                places.setdefault(row["claim"], posixpath.dirname(row["review"]))
            for claim in missing_here:
                needs[claim] = [elsewhere(root, places.get(claim))]
        if records:
            finding_decisions.prepare(tree, records, rows={r["id"]: r for r in rows}, repo=root, actor=by)
    fresh = [j for j in judged["results"] if j.get("claim") not in needs and "seen" not in j]
    if fresh:
        seen = {r["claim"]: r["observedSha256"][:12] for r in rows}
        for judgment in fresh:
            judgment["seen"] = seen[judgment["claim"]]
        if file.is_symlink() or file.read_bytes() != original:
            raise ValueError(f"{FILE} changed during review. Check it again")
        atomic_write(file, json.dumps(judged, ensure_ascii=False, indent=1) + "\n")
    return {"case": case, "file": f"{case}/{FILE}", "rows": rows, "records": records, "needs": {**needs, **lacking}, "newest": newest_says, "settled": settled,
            "questions": plan.get("questions") or [], "runnable": release_check.runnable(plan), "noticed": beside,
            "attacks": attacks(rows, plan, judged)}


def attacks(rows: list[dict], plan: dict, judged: dict) -> dict[str, tuple[str, str]]:
    """For each judged claim why nobody can use it, and the job it was seen in. A judgment of what the program said earlier is none."""
    claims, said, found = {c["id"]: c for c in plan["claims"]}, {j.get("claim"): j for j in judged["results"]}, {}
    for row in rows:
        judgment, now, job = said.get(row["claim"]), row["observedSha256"][:12], re.search(r"/(\d{8}-[^/]+)/", row["evidence"].get("fix") or "")
        if judgment and job and judgment.get("seen", now) == now:
            why = own_answers(row, claims.get(row["claim"], {}), judgment).get("attack")
            found |= {row["claim"]: (why, job[1])} if held_results.answered(why) else {}
    return found


def told(answer: dict) -> list[str]:
    """The answer of `judge` for the agent that judges: what each result is by now, and what to write."""
    judged, lines, open_ = {r["id"]: r for r in answer["records"]}, [], [r for r in answer["rows"] if answer["needs"].get(r["claim"])]
    lines += [f"{claim}: recorded before, {confirmation.status(d)}" for claim, d in answer["settled"].items()]
    lines += [f"{r['claim']}: judged, {confirmation.status(judged[r['id']])}: {judged[r['id']]['title']}" for r in answer["rows"] if r["id"] in judged]
    lines += [f"{r['claim']}: noticed, {confirmation.status(r['confirmation'])}: {r['confirmation']['title']}" for r in answer["noticed"] if not r["needs"]]
    release, names = ASK_RELEASE.format(answer["case"]), {"parent": "before the change", "fix": "with the change"}
    for row in open_:
        needs, (state, sentence) = answer["needs"][row["claim"]], answer["newest"].get(row["claim"], ("", ""))
        if needs == [release]:
            lines.append(f"{row['claim']} ({row['id']}) is answered and waits for the newest release")
            continue
        lines += [f"{row['claim']} ({row['id']}) is not judged yet. {row['statement'] or ''}".rstrip()]
        lines += [f"  {names[side]}: {review_findings.value(row['observed'][side])}" for side in review_findings.SIDES if side in (row.get("observed") or {})]
        lines += [f"  {sentence}"] if state not in ("", "not-run") else []
        lines += [f"  needs {ask}" for ask in needs if ask not in (CHOOSE, release)]
    if answer["runnable"] and any(answer["newest"].get(row["claim"], ("",))[0] == "not-run" for row in open_):
        lines.append(f"A report or a question needs {release}")
    lines += [f"The plan asked: {question}" for question in answer["questions"] if open_]
    lines += [f"{claim}: {ask}" for claim, asks in answer["needs"].items() if claim not in {r["claim"] for r in answer["rows"]} for ask in asks]
    if any(answer["needs"][row["claim"]] == [CHOOSE] for row in open_):
        lines += ["", f'Write {answer["file"]} and ask again: {{"schema": "{SCHEMA}", "results": [{{"claim": ..., "outcome": ..., ...}}]}}', f"  {CHOOSE}",
                  *(f"  {COMPLETE[key][1]}" for key in ("title", "why", "against", "upstream")),
                  '  For what the plan has not answered yet: ' + ", ".join(ASKED),
                  '  For a report or a question: "program", a file report/NAME.java in the case that shows it by itself with the published JARs',
                  f"  With a program: {SHOWS}",
                  '  If it helps: "cause" (a link to the line), "sameAs" (another claim or RC with the same cause)']
    return lines or ["nothing to judge here"]
