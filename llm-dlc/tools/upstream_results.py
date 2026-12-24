"""What could be told to other projects: what is ready for the user, and what an agent still has to do for the rest.

A result needs the newest release, a judgment (judged_results.py) and, if it is worth a report or a question, a small
program that shows it by itself. Then the user files it or decides against it. The same goes for what somebody noticed
beside the claims. This says how far each one is, and writes the text from what the case holds. `python3 factory upstream`
shows it.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import contextlib
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import posixpath
import re
from urllib.parse import urlencode
from urllib.request import urlopen

from factory.base.problem import Problem
import held_results
import judged_results as judged
import release_check
import review_candidates

FILE, CHECK, JUDGE, PROGRAM, LAND, OPEN, TOLD, DONE = "file", "check", "judge", "program", "land", "open", "told", "done"
RECORDED = "It is judged. The next landing of its case records it"
FOR_AN_AGENT = {CHECK: "to run on the newest release", JUDGE: "to judge", PROGRAM: "to show with a program"}
ASK = {CHECK: "python3 factory result check CASE", JUDGE: "python3 factory result judge CASE"}
WRITE = 'Write report/NAME.java in the case, one file without a package that shows it, and name it as "program" in judgments.json. Then: ' + ASK[CHECK]
GONE = "Its program ran on the release alone, because the JARs of the merge are no longer on this machine. Run the case's setup again (/run-setup). Then: " + ASK[CHECK]
LINK = 7500    # GitHub refuses a longer address, and then the text is copied by hand


def seen(row: dict, judgment: dict, release: dict | None) -> tuple[dict, dict | None]:
    """What the judgment's program printed everywhere, and the run that shows the result. Where the claim still happens in the
    newest release, that is the only one that counts. Otherwise the merge can show it."""
    if not judged.matches(row, release):
        return {}, None
    places = ("release",) if judged.newest(row, release, judgment)[0] == "reproduced" else ("release", "merge")
    return judged.programs_run(judgment, release), next(filter(None, (judged.shown_by(judgment, release, place) for place in places)), None)


def step(row: dict, judgment: dict | None, release: dict | None, program: bytes | None) -> tuple[str, str]:
    """How far one result is, and what it needs next. PROGRAM is the file its judgment names, as it is now."""
    judgment, record, choice = judgment or {}, row.get("confirmation"), row.get("choice", "pending")
    if choice != "pending":
        return (TOLD, row["decision"]["choices"][-1]["issue"]) if choice == "reported" else (DONE, choice)
    if (record and record["action"] == "hold" and row["pullRequest"] == "landed" and judgment.get("outcome") in ("ask", "report")
            and not {"seen", "sameAs"} & judgment.keys()):
        record = None    # a new answer goes on where an earlier one had stopped
    if record and not row["needsReview"] and record["action"] not in judged.reports.DRAFTS:
        return (OPEN, record["revisit"]) if record["action"] == "hold" else (DONE, record["interpretation"])
    if "seen" in judgment and (not record or row["needsReview"]) and judgment["seen"] == row["observedSha256"][:12]:
        return LAND, RECORDED
    asks = judged.OUTCOMES[judgment["outcome"]].asks if judgment.get("outcome") in judged.OUTCOMES else ("release",)
    if row["pullRequest"] == "landed" and "release" in asks and not judged.matches(row, release) and not judgment.get("release") and not judged.reported(judgment):
        return CHECK, ASK[CHECK]
    if not record or row["needsReview"] or not judgment:
        return JUDGE, ASK[JUDGE]
    if program is None:
        return PROGRAM, WRITE
    if not judged.words(judgment.get("shows")):
        return JUDGE, judged.SHOWS
    ran, shows = seen(row, judgment, release)
    if ran.get("sha256") != hashlib.sha256(program).hexdigest():
        # A check that failed as a whole ran no program either. Asking again without a change would go round in circles.
        problem = release.get("problem") if not ran and judged.matches(row, release) else None
        stopped = f"The last check stopped: {problem.rstrip('.')}. Once that is solved: " if judged.words(problem) else ""
        return PROGRAM, stopped + ASK[CHECK]
    if shows:
        return FILE, ""
    place = "release" if judged.newest(row, release, judgment)[0] == "reproduced" else "merge"
    ran_there = ran.get(place)
    if isinstance(ran_there, dict) and "problem" in ran_there:
        return PROGRAM, f"Its program shows nothing: {ran_there['problem']}"
    if place == "merge" and place not in ran:
        return PROGRAM, GONE
    if not judged.printed(ran_there):
        return PROGRAM, f"The program has no complete output on the {place}. " + ASK[CHECK]
    return PROGRAM, "Its program does not print " + json.dumps(judgment["shows"], ensure_ascii=False)


def step_beside(row: dict) -> tuple[str, str]:
    """How far a noticed thing is. Its answers say all, since no landing has to record them."""
    record, release = row["confirmation"], judged.ASK_RELEASE.format(posixpath.dirname(row["review"]))
    if judged.a_link(row["told"]):
        return TOLD, row["told"]
    if judged.declined(row["told"]):
        return DONE, "declined"
    if row["needs"]:
        return (CHECK, ASK[CHECK]) if row["needs"] == [release] else (JUDGE, ASK[JUDGE])
    if record["action"] in judged.reports.DRAFTS:
        return FILE, ""
    return (OPEN, record["revisit"] or "") if record["action"] == "hold" else (DONE, record["interpretation"])


def strength(row: dict, answers: dict) -> tuple:
    """The strongest first: a report before a question, then by how ordinary the input is, what happens, who promised
    otherwise, and whether the change brought it in."""
    promise, notice = answers.get("promise"), answers.get("notice")
    notice = notice if isinstance(notice, dict) else {}
    place = lambda known, value: list(known).index(value) if isinstance(value, str) and value in known else len(known)
    return (answers.get("outcome") != "report", place(judged.INPUTS, notice.get("input")), place(judged.EFFECTS, notice.get("effect")),
            place(judged.SOURCES, promise.get("from") if isinstance(promise, dict) else None), judged.origin(row) != "introduced", row["id"])


def card(cards: dict, url: str) -> dict:
    """What we know about the project behind URL: where it takes reports and security problems, and what it asks for."""
    owner, name = url.split("/")[3:5]
    usual = {"reports": f"https://github.com/{owner}/{name}/issues/new", "security": f"https://github.com/{owner}/{name}/security"}
    return {**usual, **cards.get("owners", {}).get(owner.lower(), {}), **cards.get("projects", {}).get(f"{owner}/{name}".lower(), {})}


def fenced(text: str, language: str = "") -> list[str]:
    marks = "`" * max(3, 1 + max(map(len, re.findall("`+", text)), default=0))
    return ["", marks + language, text.strip("\n"), marks, ""]


def written(row: dict, answers: dict, release: dict | None, program: str | None, jdk: str | None) -> str:
    """The text of a report or a question, for the user to read, change and send. Without a PROGRAM the steps of the judgment
    show it."""
    number = "#" + row["url"].rsplit("/", 1)[1]
    since = {"introduced": f"It came with {number}.", "pre-existing": f"It was the same before {number}, where I noticed it.",
             "proposal-only": f"It is in {number}, which is still open."}.get(answers.get("origin") or judged.origin(row), f"It concerns {number}.")
    build = f"a build of {number} (`{row['revisions'].get('fix', '')[:12]}`)"
    version = re.match(r"[0-9]+([.][0-9]+){0,2}", jdk) if isinstance(jdk, str) else None
    environment = f" on JDK {version[0]}" if version else ""
    if program is None:
        # The steps of a noticed thing say themselves what they were tried on.
        lines = [answers["why"], "", (f"Seen with {build}{environment}. " if row.get("kind") != judged.NOTICED else "") + since, ""]
        if note := answers.get("release"):
            lines += [note, ""]
        lines += [answers["steps"], ""]
    else:
        ran, shows = seen(row, answers, release)
        artifact, name = release.get("artifact", ""), Path(answers["program"]).name    # its dependencies stand in the release check
        # The project's own JARs, first the one of the module that the source line stands in. Test JARs help nobody.
        folders = (answers.get("cause") or "").partition("/blob/")[2].split("/")[1:]
        own = [jar.split(":") for jar in release.get("jars", {}) if jar.startswith(artifact.rpartition(":")[0] + ":")]
        own = [":".join(jar) for jar in sorted((jar for jar in own if len(jar) == 3), key=lambda jar: (jar[1] not in folders, ":".join(jar[:2]) != artifact, jar))]
        jars = " and ".join([f"`{jar}`" for jar in own[:1 if own[2:] else 2]] + ([f"{len(own) - 1} more of its JARs"] if own[2:] else []))
        published = shows is ran.get("release")
        lines = [answers["why"], "", f"Seen with {jars if published else build}{environment}. {since}", "",
                 f"This program, run with `java -cp JARS {name}`,", *fenced(program, "java"), "prints:", *fenced(shows["output"] or "(nothing)")]
        if not published and judged.printed(older := ran.get("release")):
            before = "The newest release does not have the change yet. " if judged.newest(row, release, answers)[0] == "not-yet" else ""
            lines += [f"{before}With {jars} it prints:", *fenced(older["output"] or "(nothing)")]
    if isinstance(promise := answers["promise"], dict):
        lines += [f"Expected: {promise['says'].rstrip('.')} ([{'the pull request' if promise['from'] == 'change' else promise['from']}]({promise['url']})).", ""]
    if answers["outcome"] == "ask":
        lines += [f"Is this intended? {answers['against']}", ""]
    if answers.get("cause"):
        lines += [f"The line behind it: {answers['cause']}", ""]
    return "\n".join(lines)


def page(place: str) -> list[str]:
    """Keep spaces inside source lines. They can be part of the value a program returns."""
    with urlopen(f"https://raw.githubusercontent.com/{place}", timeout=10) as answer:
        return answer.read().decode("utf-8").splitlines()


def on_main(cause: str | None) -> str:
    """Whether the lines around CAUSE still stand on the project's main branch. Weeks can pass between a judgment and its
    report, and what was repaired meanwhile may not be released yet."""
    link = re.fullmatch(r"https://github\.com/([^/]+/[^/]+)/blob/([0-9a-fA-F]{7,40})/([^#]+)#L(\d+)(?:C\d+)?(?:-L(\d+)(?:C\d+)?)?", cause or "")
    if not link:
        return ""
    project, commit, path, start, end = link.groups()
    now = f"https://github.com/{project}/blob/HEAD/{path}"
    try:
        first, last = int(start), int(end or start)
        then = page(f"{project}/{commit}/{path}")
        if not 1 <= first <= last <= len(then) or not any(line.strip() for line in then[first - 1:last]):
            return f"LOOK FIRST: the link does not identify a source line in the cited file. Check it against {now}"
        today = page(f"{project}/HEAD/{path}")
    except (OSError, HTTPException, ValueError) as error:
        return f"The main branch could not be looked up ({error}). Compare it before you send anything: {now}"
    # Match complete lines, including the whole cited range. A second copy can survive a change to the first.
    around = "\n" + "\n".join(then[max(0, first - 4):last + 3]) + "\n"

    def unique(lines):
        text = "\n" + "\n".join(lines) + "\n"
        first_match = text.find(around)
        return first_match >= 0 and first_match == text.rfind(around)

    if then == today or (unique(then) and unique(today)):
        return "The cited source excerpt is the same on the main branch today."
    return f"LOOK FIRST: the cited lines changed or could not be matched uniquely on the main branch. Check {now}"


def address(place: str, title: str, text: str) -> str:
    """The project's own form with title and text filled in, where it has one that takes them."""
    if not re.fullmatch(r"https://github\.com/[^/]+/[^/]+/issues/new", place):
        return place
    full = f"{place}?{urlencode({'title': title, 'body': text})}"
    return full if len(full) <= LINK else f"{place}?{urlencode({'title': title})}"


# -- Every result of this checkout.


def load(path: Path):
    return json.loads(path.read_bytes())


def withheld(root: Path) -> set[str]:
    return {h["case"] for h in held_results.holds(root) if h["state"] != held_results.CLEARED}


def hidden(case: str, holds: set[str]) -> bool:
    return any(case == h or case.startswith(h + "/") or h.startswith(case + "/") for h in holds)


def of_case(root: Path, case: str, rows=()):
    """Only offer the actual recorded judgment. A partially edited case can still be listed."""
    file = root / case / judged.FILE
    decisions = {} if rows else None
    try:
        doc = judged.checked(load(file)) if file.is_file() and not file.is_symlink() else {"results": []}
        answers = {j["claim"]: j for j in doc["results"]}
        plan = load(root / case / "plan.json")
        claims = {c["id"]: c for c in plan.get("claims", [])}
        runnable = release_check.runnable(plan)
        release = release_check.latest(root, case)
        checked = [r for r in rows if r.get("choice", "pending") == "pending" and "seen" in answers.get(r["claim"], {})]
        if checked and judged.words(doc.get("by")) and judged.words(doc.get("on")):
            proposals, _ = judged.proposals(root, case, checked, doc)
            decisions = {proposal["id"]: proposal for proposal in proposals}
        return answers, claims, release, decisions, runnable
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        return {}, {}, None, {}, None


def result(root: Path, case: str, row: dict, about: tuple) -> dict:
    """How far one result is, with everything its report needs."""
    judgments, claims, release, decisions, runnable = about
    judgment, record = judgments.get(row["claim"]), row.get("confirmation") or {}
    if judgment and not isinstance(judgment.get("outcome"), str):
        judgment = None
    answers = judged.own_answers(row, claims.get(row["claim"], {}), judgment or {})
    program = None
    if record.get("action") in judged.reports.DRAFTS and not row.get("needsReview"):
        program = release_check.program_path(root, case, answers.get("program"))
    data = program.read_bytes() if program else None
    release = judged.current_output(answers, release, data)
    now, needs = step(row, judgment, release, data)
    if now in FOR_AN_AGENT and runnable is None:
        now, needs = JUDGE, "Check the plan, judgments and release record. " + ASK[JUDGE]
    elif now == PROGRAM and not runnable and "program" not in answers and judged.words(answers.get("steps")):
        now, needs = FILE, ""
    elif now in (CHECK, PROGRAM) and not runnable:
        now, needs = JUDGE, "It has no Java caller. " + ASK[JUDGE]
    if decisions is not None and now not in (TOLD, DONE):
        newer = decisions.get(row["id"])
        if newer and newer != record:
            now, needs = LAND, RECORDED
        elif now == LAND or (now == FILE and not newer):
            now, needs = JUDGE, ASK[JUDGE]
    return entry(row, answers, release, program, now, needs)


def entry(row: dict, answers: dict, release: dict | None, program: Path | None, now: str, needs: str) -> dict:
    """One line of the list, and what its report is written from."""
    case, record, title = posixpath.dirname(row["review"]), row.get("confirmation") or {}, answers.get("title")
    return {"id": row["id"], "case": case, "claim": row["claim"], "url": row["url"], "of": record.get("primary", row["id"]),
            "title": title if judged.a_title(title) else record.get("title") or row["statement"], "step": now, "needs": needs.replace("CASE", case),
            "outcome": answers.get("outcome") if isinstance(answers.get("outcome"), str) else None,
            "newest": judged.newest(row, release, answers)[1], "strength": strength(row, answers), "parts": (row, answers, release, program)}


def beside(root: Path, holds: set[str]) -> list[dict]:
    """What was noticed beside the claims, in every case and where there is none. `result judge` says what is wrong with a
    file that can't be read."""
    out = []
    for place in (review_candidates.PROJECTS, "verification/noticed"):
        for file in (root / place).rglob(judged.FILE):
            case, data = file.parent.relative_to(root).as_posix(), b"" if file.is_symlink() else file.read_bytes()
            if b'"noticed"' in data and not hidden(case, holds):
                with contextlib.suppress(ValueError, KeyError, TypeError, AttributeError, OSError):
                    out += [entry(row, row["answers"], row["release"], release_check.program_path(root, case, row["answers"].get("program")), *step_beside(row))
                            for row in judged.noticed(root, case, judged.checked(json.loads(data)))]
    return out


def results(root: Path) -> list[dict]:
    """How far every result is, the strongest first. The first one of several with the same cause stands for them all."""
    cards, out, cases = load(root / release_check.CARDS), [], defaultdict(list)
    holds = withheld(root)
    for row in review_candidates.joined(root)["candidates"]:
        case = posixpath.dirname(row["review"])
        if row["triggered"] and row["pullRequest"] != "fixture" and not hidden(case, holds):
            cases[case].append(row)
    for case, rows in cases.items():
        about = of_case(root, case, rows)
        out += [result(root, case, row, about) for row in rows]
    out = [{**row, "card": card(cards, row["url"])} for row in out + beside(root, holds)]
    # What names another one as its cause stands behind it from the start, and not only once a landing has recorded the group.
    named, rows = {(row["case"], row["claim"]): row for row in out}, {row["id"]: row for row in out}
    # Start pending answers from the current form. Mixing a new primary with the old one can hide both.
    for row in out:
        if row["of"] not in rows or (row["outcome"] and row["step"] not in (TOLD, DONE)):
            row["of"] = row["id"]
    for row in out:
        cause = row["parts"][1].get("sameAs")
        first = (named.get((row["case"], cause)) or rows.get(cause)) if isinstance(cause, str) else None
        if first and first is not row and first["of"] == first["id"] and not first["parts"][1].get("sameAs"):
            row["of"] = first["id"]
    alike = Counter(row["of"] for row in out)
    return sorted(({**row, "alike": alike[row["id"]] - 1} for row in out if row["of"] == row["id"]), key=lambda row: row["strength"])


def left(root: Path, answer: dict) -> list[str]:
    """What the results still need that `judged_results.judge` just called worth telling. ANSWER is what it said."""
    rows, about = {row["id"]: row for row in answer["rows"]}, of_case(root, answer["case"])
    now = [result(root, answer["case"], {**rows[d["id"]], "confirmation": d, "needsReview": False}, about) for d in answer["records"]]
    return [f"  {row['claim']} is {FOR_AN_AGENT[row['step']]}. {row['needs']}" for row in now if row["step"] in FOR_AN_AGENT and row["of"] == row["id"]]


def report(root: Path, ready: dict) -> dict:
    """The text of a result that is READY, and where it goes. Only the user sends it."""
    case = ready["case"]
    if ready["step"] != FILE or hidden(case, withheld(root)):
        raise Problem("This result is unavailable for reporting")
    row, answers, release, _ = ready["parts"]
    if row.get("about") and row["about"] != release_check.by_name(root, case):
        raise Problem("The JDK or JARs changed. Check the program again before reporting")
    program = release_check.program_path(root, case, answers.get("program"))
    data = program.read_bytes() if program else None
    if judged.current_output(answers, release, data) != release:
        raise Problem("The program changed. Check it again before reporting")
    fix = judged.confirmation.resolved_receipts(row)["fix"]
    runtime = (root / fix).with_name("runtime.json") if fix else None
    jdk = load(runtime).get("jdk") if runtime and runtime.is_file() else (release or {}).get("jdk")
    text = written(row, answers, release, data.decode("utf-8") if data is not None else None, jdk)
    return {"text": text, "to": address(ready["card"]["reports"], ready["title"], text), "wants": ready["card"].get("wants"), "against": answers["against"],
            "notice": answers["notice"], "cause": answers.get("cause")}


def project(row: dict) -> str:
    return "/".join(row["url"].split("/")[3:5])


def by_project(rows: list[dict]) -> list[tuple[str, Counter]]:
    """How many results wait for an agent at which step, the project with the most first."""
    out = defaultdict(Counter)
    for row in rows:
        if row["step"] in FOR_AN_AGENT:
            out[project(row)][row["step"]] += 1
    return sorted(out.items(), key=lambda item: (-item[1].total(), item[0]))


def cases_of(root: Path, names: list[str]) -> list[str]:
    """NAMES with each project, written OWNER/NAME, replaced by its cases that wait for the newest release."""
    projects = {name.lower() for name in names if re.fullmatch(r"[\w.-]+/[\w.-]+", name) and not (root / name).exists()}
    rows = [row for row in results(root) if row["step"] == CHECK] if projects else []
    if none := projects - {project(row).lower() for row in rows}:
        raise ValueError(f"no result of {', '.join(sorted(none))} waits for the newest release")
    return list(dict.fromkeys(case for name in names for case in ([row["case"] for row in rows if project(row).lower() == name.lower()] if name.lower() in projects else [name])))
