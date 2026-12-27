"""What a Proof Workflow review found wrong, read from its claims and their observations and from nothing else.

A review answers the pull request's own question, and often finds more: a `Remaining defect` claim is a prediction,
registered before it was observed, of something still wrong or newly wrong, and the original JVM then ran it on both
revisions. Until 2026-12-04 a review's first lines said only "covered", "open" or "refuted", and what it had found
wrong was read by whoever opened the claim that held it (VF-113: 71 such claims in 49 reviews, none of which reached
the register of upstream defects by itself).

This file is the one place that says what counts as a finding and how a review's first lines word it:

  findings(review)   every finding of a review, each with an id that is the same however often the review is
                     published: a `Remaining defect` claim, a claim the fix side did not bear out, a question for
                     the maintainers
  headline(review)   the first lines: what the change altered that the review calls a defect, what the fix side did
                     that no prediction expected, what the pull request left in place
  own_question(...)  the pull request's own question, worded as the comparison it is

Nothing here reads a file, and nothing here is a judgment: whether a behaviour that differs between the two revisions
is a regression or an intended change is somebody's classification, kept apart (review_candidates.py). The words
here say what was predicted and what was observed.
"""
from __future__ import annotations

import hashlib
import json

SIDES = ("parent", "fix")
REMAINING, UNPREDICTED, QUESTION = "remaining-defect", "unpredicted", "question"
# The shape of a finding, from the observations alone.
CHANGED, BOTH, MERGE_ONLY, ONE_SIDE, UNOBSERVED = "changed", "both", "merge-only", "one-side", "not-observed"
CONTRADICTED = "not-as-predicted"  # a `Remaining defect` claim a revision was observed not to bear out
PAGE = "review-candidates.md"  # under verification/: the list every finding reaches (review_candidates.py)

AS_PREDICTED = {"matched", "matched on every replayed input", "established"}
NOT_AS_PREDICTED = {"unexpected difference", "refuted by original JVM", "refuted"}
REASSESSMENT_ANSWERS = frozenset(AS_PREDICTED | NOT_AS_PREDICTED | {"observed only", "open"})
ABSENT = object()


def recorded_conclusion(side):
    """The side answer shared by change rows and confirmation checks, before any display label."""
    if "conclusion" in side:
        return side["conclusion"]  # An explicit null also takes precedence.
    # project_assessment.question_result copies the answer to outcome.
    word = side.get("outcome")
    return word if isinstance(word, str) and word in REASSESSMENT_ANSWERS else None


def observed(row):
    """What the JVM observed on one side of a claim, or ABSENT. A review collected from jobs keeps it as
    `observation`, a reassessment of earlier evidence as `observed`. A property replayed on registered inputs has
    the inputs that violated it (`witnesses`), and a checker's counterexample that the JVM reproduced has its input
    and what the code gave there."""
    for key in ("observation", "observed"):
        if key in row:
            return row[key]
    if row.get("witnesses"):
        return {"violatedAt": [" ".join(str(part) for part in args) if isinstance(args, list) else str(args) for args in row["witnesses"]]}
    if row.get("kind") == "qualified counterexample":
        witness = next(iter(row.get("witness") or []), None)
        if isinstance(witness, dict) and witness.get("input"):
            return {"counterexample": witness["input"], **({"actual": witness["actual"]} if "actual" in witness else {})}
    return ABSENT


def standing(row):
    """Where one side of a claim stands against its prediction: `held`, `failed`, `observed` (seen, with no
    prediction to hold it to) or `open`. A side graded by its own finite verdict takes that."""
    verdict = row.get("finiteVerdict")
    if verdict in ("established", "refuted"):
        return "held" if verdict == "established" else "failed"
    conclusion = row.get("conclusion", row.get("outcome"))
    if conclusion in AS_PREDICTED:
        return "held"
    if conclusion in NOT_AS_PREDICTED:
        return "failed"
    return "observed" if conclusion == "observed only" else "open"


def role(claim):
    return str(claim.get("role") or "").strip().lower()


def candidate_id(review, kind, key):
    """The id of a finding: the pull request, the two revisions, what kind of finding it is and the claim (or the
    question's words). The same for every publication of the review, and for a later assessment that keeps the claim."""
    revisions = review.get("revisions") or {}
    named = [str(review.get("url") or "").lower(), revisions.get("parent"), revisions.get("fix"), kind, key]
    return "RC-" + hashlib.sha256(json.dumps(named, ensure_ascii=False).encode()).hexdigest()[:10]


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _claim_finding(review, claim, kind, shape):
    seen = {side: observed(row) for side, row in claim["sides"].items() if side in SIDES}
    seen = {side: value for side, value in seen.items() if value is not ABSENT}
    receipts = {side: row["receipt"] for side, row in claim["sides"].items() if side in SIDES and row.get("receipt")}
    found = {"id": candidate_id(review, kind, claim["id"]), "kind": kind, "shape": shape, "claim": claim["id"],
             "role": claim.get("role"), "statement": claim.get("statement"), "domain": claim.get("domain"),
             "observed": seen, "standing": {side: standing(row) for side, row in claim["sides"].items() if side in SIDES},
             "conclusions": {side: row.get("conclusion", row.get("outcome")) for side, row in claim["sides"].items() if side in SIDES},
             "evidence": receipts, "observedSha256": _sha(seen)}
    if claim.get("expected"):
        found["expected"] = claim["expected"]
    return found


def findings(review):
    """Every finding of REVIEW, in the order a maintainer reads them: what the change altered, then what it left in
    place, then the questions, then the predictions nothing observed.

    - A `Remaining defect` claim is one whatever it observed: `changed` when the two revisions gave different
      observations, `both` when they gave the same, `one-side` when one revision was observed, and `not-observed`
      when neither was (a registered prediction with nothing yet to classify). One whose prediction a revision
      did not bear out is `not-as-predicted`, whatever the two observations are and whether or not the record
      kept that revision's value: the defect as the plan predicted it was not seen, and the page must not say it
      was. That holds for a predicted regression that showed with another value than the predicted one, too: it
      is listed to be classified, and not among the regression candidates.
    - Any other claim whose fix side did not bear out its prediction is one: `merge-only` when the parent behaved as
      predicted, `both` when the parent missed its prediction too. A parent that alone misses its prediction is no
      finding about the change: where the claim is the pull request's own, that is the bug reproducing.
    - Each question the plan put to the maintainers is one.
    """
    if review.get("state", "reported") != "reported" or not (review.get("revisions") or {}).get("fix"):
        return []
    altered, kept, unseen = [], [], []
    for claim in review.get("claims") or []:
        sides = claim.get("sides") or {}
        fix = sides.get("fix") if isinstance(sides, dict) else None
        if not isinstance(fix, dict):
            continue
        contrary = (standing(fix) == "failed" or fix.get("conclusion") == "violation"
                    or fix.get("kind") == "qualified counterexample")
        if "parent" not in sides:
            # Reassessment copies conclusion to outcome. A present conclusion, even null, wins.
            answer = fix.get("conclusion", fix.get("outcome"))
            if not contrary and not (role(claim) == "remaining defect" and answer
                                     in ("matched", "matched on every replayed input", "observed only")):
                continue
            sides = {"parent": {}, "fix": fix}
        seen = {side: observed(sides[side]) for side in SIDES}
        if role(claim) == "remaining defect":
            present = [side for side in SIDES if seen[side] is not ABSENT]
            if contrary or standing(sides["parent"]) == "failed":
                kept.append(_claim_finding(review, claim, REMAINING, CONTRADICTED))
            elif not present:
                unseen.append(_claim_finding(review, claim, REMAINING, UNOBSERVED))
            elif len(present) == 1:
                kept.append(_claim_finding(review, claim, REMAINING, ONE_SIDE))
            elif seen["parent"] != seen["fix"]:
                altered.append(_claim_finding(review, claim, REMAINING, CHANGED))
            else:
                kept.append(_claim_finding(review, claim, REMAINING, BOTH))
        elif contrary:
            if standing(sides["parent"]) == "failed":
                kept.append(_claim_finding(review, claim, UNPREDICTED, BOTH))
            else:
                altered.append(_claim_finding(review, claim, UNPREDICTED, MERGE_ONLY))
    asked = {}
    for question in review.get("questions") or []:
        text = question.get("question") if isinstance(question, dict) else question
        if isinstance(text, str) and text.strip():
            text = " ".join(text.split())
            ident = candidate_id(review, QUESTION, _sha(text))
            asked.setdefault(ident, {"id": ident, "kind": QUESTION, "shape": QUESTION, "question": text, "observedSha256": _sha(text)})  # asked twice, one finding
    # A remaining defect before a missed prediction, and each in the plan's own order.
    order = (CHANGED, MERGE_ONLY, BOTH, ONE_SIDE, CONTRADICTED)
    first = lambda rows: sorted(rows, key=lambda r: (r["kind"] != REMAINING, order.index(r["shape"])))
    return first(altered) + first(kept) + list(asked.values()) + unseen


# -- words


def later(review):
    """What the fix side is called: the merge of a landed pull request, the submitted revision of an open one."""
    return "the merge" if review.get("kind", "landed") == "landed" else "the submitted revision"


LONGEST = 240  # characters of one value in the first lines; the claim's own section has it whole
MOST = 6       # inputs named of those that violated a property; the claim's own section has them all


def _code(text):
    text = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False)
    text = " ".join(text.split())  # one line: a value with a line break would end the list item
    if len(text) > LONGEST:
        text = text[:LONGEST] + "…"
    if not text:
        return "an empty value"
    if "`" not in text:
        return f"`{text}`"
    longest = max(len(part) for part in "".join(c if c == "`" else " " for c in text).split())
    fence = "`" * (longest + 1)                      # a fence one longer than any run of backticks inside
    return f"{fence} {text} {fence}"


def value(outcome, predicted=False):
    """One outcome in a sentence: what a revision did ("returned `x`"), or with PREDICTED what it was predicted to
    do ("to return `x`")."""
    returned, threw, gave = ("to return", "to throw", "to give") if predicted else ("returned", "threw", "gave")
    if isinstance(outcome, dict) and isinstance(outcome.get("violatedAt"), list):
        at, more = outcome["violatedAt"][:MOST], len(outcome["violatedAt"]) - MOST
        return "violated the property at " + ", ".join(_code(one) for one in at) + (f" and {more} more" if more > 0 else "")
    if isinstance(outcome, dict) and "counterexample" in outcome:
        return (f"has a counterexample at {_code(outcome['counterexample'])} that the original JVM reproduced"
                + (f" (it gave {_code(outcome['actual'])})" if "actual" in outcome else ""))
    if isinstance(outcome, dict) and "throws" in outcome:
        return f"{threw} {_code(outcome['throws'])}"
    if isinstance(outcome, dict) and set(outcome) == {"return"}:
        return f"{returned} {_code(outcome['return'])}"
    if isinstance(outcome, dict) and set(outcome) == {"contains"} and isinstance(outcome["contains"], list):
        return f"{returned} text containing " + ", ".join(_code(part) for part in outcome["contains"])
    return f"{gave} {_code(outcome)}"


def _one(claim):
    """One intent claim for own_question: whether its prediction is of a change, and where each side stands. A side
    that threw where its prediction expected a value, or another exception than the one predicted, stands as
    (`threw`, the exception): the words say that, and not that the property failed."""
    expected = claim.get("expected") or {}
    change = set(expected) >= set(SIDES) and expected["parent"] != expected["fix"]
    sides = {}
    for side in SIDES:
        row = dict((claim.get("sides") or {}).get(side) or {})
        formal = (claim.get("formal") or {}).get(side) or {}
        where = standing(row)
        if where == "open" and formal.get("status") in ("established", "refuted"):
            where = "held" if formal["status"] == "established" else "failed"
        seen, predicted = observed(row), expected.get(side) if isinstance(expected, dict) else None
        short = lambda name: str(name).rsplit(".", 1)[-1]
        if (where == "failed" and isinstance(seen, dict) and "throws" in seen
                and not (isinstance(predicted, dict) and short(predicted.get("throws")) == short(seen["throws"]))):
            where = ("threw", str(seen["throws"]))
        sides[side] = where
    verdict = claim.get("verdict") or (claim.get("paired") or {}).get("status")
    return change, sides["parent"], sides["fix"], verdict


PAIRS = {
    # one property, registered for both revisions
    (False, "held", "held"): "the property holds on the parent and on {later}",
    (False, "failed", "held"): "the bug reproduced on the parent, and the fix holds on {later}",
    (False, "held", "failed"): "the property held on the parent and fails on {later}",
    (False, "failed", "failed"): "the property fails on the parent and on {later}",
    # a prediction that differs between the revisions
    (True, "held", "held"): "the change was observed as predicted, on the parent and on {later}",
    (True, "failed", "held"): "{later} behaves as predicted; the parent did not behave as predicted",
    (True, "held", "failed"): "the parent behaves as predicted; {later} does not",
    (True, "failed", "failed"): "neither the parent nor {later} behaved as predicted",
}
ALONE = {
    (False, "parent", "held"): "the property holds on the parent", (False, "parent", "failed"): "the bug reproduced on the parent",
    (False, "fix", "held"): "the property holds on {later}", (False, "fix", "failed"): "the property fails on {later}",
    (True, "parent", "held"): "the parent behaves as predicted", (True, "parent", "failed"): "the parent did not behave as predicted",
    (True, "fix", "held"): "{later} behaves as predicted", (True, "fix", "failed"): "{later} does not behave as predicted",
}


def _worded(change, parent, fix, verdict, name):
    threw = lambda where: isinstance(where, tuple)
    if (change, parent, fix) in PAIRS:
        words = PAIRS[change, parent, fix]
    elif threw(parent) and parent == fix:
        words = f"the parent and {{later}} both threw {_code(parent[1])}, which neither prediction expected"
    elif parent == fix:
        words = "open on both revisions" if parent == "open" else "observed on both revisions, with no prediction registered"
    else:
        def half(side, where):
            who = "the parent" if side == "parent" else "{later}"
            if threw(where):
                return f"{who} threw {_code(where[1])}, which its prediction did not expect"
            if where == "open":
                return "open on " + who
            if where == "observed":
                return who + " was observed, with no prediction registered"
            return ALONE[change, side, where]
        words = half("parent", parent) + "; " + half("fix", fix)
    words = words.replace("{later}", name)
    # A prediction that matched on both revisions is not yet established while its verdict is not (a control that
    # did not match, a paired check that stayed open), and the page must not read as if it were.
    if (parent, fix) == ("held", "held") and verdict and verdict != "established":
        words += f" (not yet established: its verdict is {verdict})"
    return words


def own_question(review, questions=None):
    """The pull request's own question, worded as the comparison it is: what the parent did against its prediction
    and what the fix side did against its own. Never a bare "refuted" where the fix held: "the bug reproduced on the
    parent, and the fix holds on the merge". None where the review registered no intent claim.

    QUESTIONS are the claims to read: a routed review's qualified questions, a reassessment's claims, and otherwise
    the review's own claims."""
    if questions is None:
        questions = review.get("qualifiedQuestions") or review.get("claims") or []
    intents = [q for q in questions if role(q) == "intent"]
    if not intents:
        return None
    name = later(review)
    worded = [(q.get("id"), _worded(*_one(q), name)) for q in intents]
    if len({words for _, words in worded}) == 1:
        words = worded[0][1]
    else:
        words = "; ".join(f"`{ident}`: {text}" for ident, text in worded)
    return words


def page_link(review):
    """From a review's folder to the list of candidates under verification/."""
    depth = 5 + (2 if review.get("assessment") else 0)  # projects/OWNER/REPO/NUMBER/PAIR[/assessments/KEY]
    return "../" * depth + PAGE


def anchor(found):
    """The heading of the claim in the review's own page (`### Role · id`), as Markdown readers name it."""
    text = f"{found['role']} · {found['claim']}".lower()
    kept = "".join(ch for ch in text if ch.isalnum() or ch in " -_")
    return "#" + kept.replace(" ", "-")


def _links(review, found, anchors):
    links = [f"[Claim]({anchor(found)})"] if anchors else []
    receipts = found.get("evidence") or {}
    if receipts.get("parent") and receipts.get("parent") == receipts.get("fix"):
        links.append(f"[Evidence]({receipts['parent']})")
    else:
        for side, label in (("parent", "Parent evidence"), ("fix", "Fix-side evidence")):
            if receipts.get(side):
                links.append(f"[{label}]({receipts[side]})")
    links.append(f"candidate [`{found['id']}`]({page_link(review)}#{found['id'].lower()})")
    return " · ".join(links)


def unseen(found, side):
    """What is said of a side whose record keeps no value: where it stands against its prediction, in the record's
    own word for it."""
    where = (found.get("standing") or {}).get(side)
    word = (found.get("conclusions") or {}).get(side)
    if where == "failed":
        return f"did not bear out its prediction ({word})"
    if where == "held":
        return f"bore out its prediction ({word})"
    return "was not observed"


def _values(review, found):
    revisions, seen = review["revisions"], found["observed"]
    label = {"parent": f"The parent `{revisions['parent'][:12]}`",
             "fix": ("The merge" if review.get("kind", "landed") == "landed" else "The submitted revision") + f" `{revisions['fix'][:12]}`"}
    if found["shape"] == BOTH and found["kind"] == REMAINING:
        return f"Both revisions {value(seen['parent'])}."
    if all(side in seen for side in SIDES) and seen["parent"] != seen["fix"] and value(seen["parent"]) == value(seen["fix"]):
        # Two values that differ only past where the first lines cut them, or in their line breaks.
        return (f"The two revisions gave different values that read the same as far as they are shown here "
                f"({value(seen['parent'])}): the claim's own section has each whole.")
    said = []
    for side in SIDES:
        if side not in seen:
            said.append(f"{label[side]} {unseen(found, side)}.")
            continue
        text = f"{label[side]} {value(seen[side])}"
        expected = (found.get("expected") or {}).get(side)
        if found["standing"].get(side) == "failed" and expected is not None:
            text += f", where it was predicted {value(expected, predicted=True)}"
        said.append(text + ".")
    return " ".join(said)


def headline(review, anchors=True):
    """The first lines of a review, after its summary: what it found wrong, in the order that matters to a maintainer.
    Generated from the findings; an empty list where there is none. ANCHORS: whether the page has a section per
    claim to point at (a reassessment's page has a table).

    The words say what was registered and what was observed, and no more. A `Remaining defect` claim whose two
    observations differ is a candidate regression: the difference may be the defect, or the change at work beside a
    defect it left (Logback #1077's `q5` has both in one observed string), and telling them apart is a
    classification."""
    found = [f for f in findings(review) if f["kind"] != QUESTION and f["shape"] != UNOBSERVED]
    if not found:
        return []
    name = later(review)
    groups = (
        ((REMAINING, CHANGED), "Changed by {name}, and registered as a defect — {n}.",
         "The plan registered each as a defect, and the original JVM observed a different result on {name} than on the "
         "parent. Read it as a candidate regression until someone has classified it: the difference may also be the "
         "change at work beside a defect it left."),
        ((UNPREDICTED, MERGE_ONLY), "Not as predicted on {name} — {n}.",
         "The parent bore out its prediction, or was not observed, and {name} did not bear out its own."),
        ((REMAINING, BOTH), "Left in place by the pull request — {n}.",
         "The plan registered each as a defect, and the original JVM observed the same on both revisions."),
        ((REMAINING, ONE_SIDE), "Registered as a defect, and observed on one revision only — {n}.",
         "Nothing says yet what the other revision does."),
        ((REMAINING, CONTRADICTED), "Registered as a defect, and not observed as predicted — {n}.",
         "A revision the original JVM observed did not bear out the prediction: read what each did before taking this "
         "for a defect."),
        ((UNPREDICTED, BOTH), "Not as predicted on either revision — {n}.",
         "Neither revision bore out the prediction: the behaviour, the prediction or the fixture is wrong."),
    )
    lines = ["## What this review found", ""]
    for (kind, shape), title, note in groups:
        rows = [f for f in found if (f["kind"], f["shape"]) == (kind, shape)]
        if not rows:
            continue
        title = title.format(name=name, n=len(rows))
        lines += [f"**{title[0].upper() + title[1:]}** {note.format(name=name)}", ""]
        for row in rows:
            what = f" ({row['role']})" if row["kind"] == UNPREDICTED else ""
            statement = " ".join(str(row["statement"] or "").split())     # one line: a line break would end the list item
            statement += "." if statement[-1:].isalnum() else ""          # and a sentence of its own before the values
            lines.append(f"- `{row['claim']}`{what} · {statement} {_values(review, row)} {_links(review, row, anchors)}")
        if (kind, shape) == (UNPREDICTED, BOTH) and any(role(row) == "control" for row in rows):
            # On both revisions alone: a control that fails on the fix side only is the change reaching it.
            lines += ["", "A control is among them: the harness or the fixture is the likelier cause."]
        lines.append("")
    return lines


def with_first_lines(page, review):
    """PAGE, the published page of REVIEW, with the first lines today's renderer gives it and nothing else of it
    changed: what the review found, after its summary, and its own question worded as the comparison it is. For a
    review published before 2026-12-04. The page itself when it has those lines or they add nothing; None when the
    page does not begin as a review of this record does, or does not word its outcome where the record says, so
    that nothing is guessed. Where today's renderer still reproduces a page, this gives the same bytes as rendering
    it again."""
    head = f"# Proof Workflow review\n\n{review.get('summary')}\n\n"
    reassessment = bool(review.get("reuse"))
    block = "".join(line + "\n" for line in headline(review, anchors=not reassessment))
    own = own_question(review, review.get("claims") or [] if reassessment else None)
    if review.get("sourceEvidence") or (not block and not own):
        return page
    if not page.startswith(head):
        return None
    body = page[len(head):]
    if block and body.startswith(block):
        body = body[len(block):]                    # it has them already
    elif body.startswith("## What this review found\n"):
        return None                                 # first lines its record does not give
    if reassessment or review.get("qualifiedQuestions"):
        # These pages word the outcome in a line of their own, which stays where it is.
        if own:
            label = "Primary outcome" if reassessment else "Primary intent"
            old, new = f"**{label} — {review.get('primaryOutcome')}.**", f"**{label} — {own}.**"
            first = body.split("\n## ", 1)[0]
            if first.count(new) != 1:
                if first.count(old) != 1:
                    return None
                body = body.replace(old, new, 1)
        return head + block + body
    # The link to a previous assessment, where the page has one, stays before the question (project_review.render).
    link = f"[Previous assessment]({review.get('previousAssessment')})\n\n"
    link = link if review.get("previousAssessment") and body.startswith(link) else ""
    line, body = f"**Primary intent — {own}.**\n\n" if own else "", body[len(link):]
    if line and body.startswith(line):
        body = body[len(line):]
    elif body.startswith("**Primary intent — "):
        return None                                 # it words its question another way than its record gives today
    return head + block + link + line + body
