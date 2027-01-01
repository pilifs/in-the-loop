"""The part of a blanket assignment that can be checked without I/O."""
from __future__ import annotations

from collections import Counter
import re
import unicodedata

from factory.rules.pair_dispatch import DIRECT, label, require

FORMAT = "pairs.dispatch.blanket/1"
UNATTENDED = "pairs.dispatch.blanket/3"
ADDITIVE = "pairs.dispatch.blanket/2"
ADDITIVE_FIELDS = frozenset(("format", "authority", "scope", "number", "origin", "start", "until", "control",
                             "seats", "generation", "public", "signer", "line", "seq", "list", "book", "hold",
                             "limits", "waiting", "excluded", "omitted", "additions"))
APPROVAL = "DispatchBlanketApproval"
ORDINARY_WORK = ("queue", "defect", "finding", "review")
WORK = (*ORDINARY_WORK, "followup")
LIMITS = dict(messages=60, rounds=3, perSource=2, outstanding=1, blocked=3, misses=3, idle=1800)
MAXIMUM = dict(LIMITS, messages=1000)
FIELDS = {"category", "reference", "sensitive", "round", "list", "assignment"}
REVIEW = {"team", "round", "revision", "reviewer"}
HEADER = "From main:18 · under Filip's blanket approval"
VOICE = re.compile(
    r"\b(?:my|our|filip s|the (?:user|owner) s) (?:answer|decision|permission|approval|choice|go ahead|consent)\b"
    r"|\b(?:i|we|filip|the user|user|the owner|owner) (?:\w+ ){0,4}"
    r"(?:agree\w*|decid\w+|approv\w+|allow\w*|authori[sz]\w*|accept\w*|consent\w*|grant\w*|"
    r"permit\w*|chose|choose|said|says|want\w*|confirm\w*|give|gave|sign\w*|waive\w*|instruct\w*|ask\w*)\b"
    r"|\b(?:approved|agreed|allowed|decided|authorized|requested|confirmed|permitted|signed) by (?:the )?(?:user|owner|filip)\b"
    r"|\b(?:you (?:have my|may now)|from filip|on behalf of filip|as agreed|you have permission)\b")
RULES = re.compile(
    r"\b(?:claude|agents|gemini)(?: override)? md\b|\b(?:skill|skills|hooks?|settings|permissions?|sudo|"
    r"pairing py|pairs py|pair evidence|pair dispatch|itl events|dispatch\w* py|dispatch s own code|"
    r"dispatcher|blanket py|standing py|authorization|delegation|product direction|standing rules)\b"
    r"|\bfactory (?:commands |services |rules )?dispatch\w*\b")
RESERVED = re.compile(
    r"\b(?:skip|bypass|waive|ignore|override|lift|remove) (?:\w+ ){0,4}(?:review|hold|check|approval|restriction)s?\b"
    r"|\b(?:slow tests?|tests? slow|with slow|git push|jj git push|factory change land|"
    r"grant access|install|orchestrate run|dispatch (?:open|close|restart|stop|lift|approve))\b"
    r"|(?:^|[.!?]\s+)(?:(?:please|then|now|go ahead and|you may) )*(?:land|push|publish|promote)\b")


def split(packet):
    """Keep declarations separate from the text that ordinary approval signs."""
    sections, requests = [], []
    for section in packet["sections"]:
        require(isinstance(section, dict))
        requests.append({k: v for k, v in section.items() if k in FIELDS})
        sections.append({k: v for k, v in section.items() if k not in FIELDS})
    return dict(packet, sections=sections), requests


PROTECTED = re.compile(
    r"\b(?:claude md|agents (?:override )?md|gemini md|skill md|agents skills|hooks? (?:py|sh|json)|"
    r"settings (?:json|toml|yaml)|itl events|pairing py|pairs py|pair evidence|pair dispatch|"
    r"dispatch\w*(?: \w+){0,3} py|blanket py|standing py|llm dlc operating notes md|"
    r"allowlist json|reviewed findings json|factory (?:commands |services |rules )?dispatch|"
    r"factory pairs md|agents rules|project instructions)\b")
DECISION = re.compile(
    r"\b(?:filip|(?:the )?(?:user|operator|owner) (?:has |already |s )?(?:ok|said|confirm\w*|agreed|"
    r"approve\w*|allow\w*|decid\w*|wants|chose\w*|instruct\w*)|"
    r"approved|agreed|decision|i d rather|fine with me|green light|permission granted|"
    r"exception granted|no review|hold (?:is )?lifted|from now on|according to the user|"
    r"on behalf of|been decided|write access|docker group|agents? push|no longer need\w*|"
    r"i (?:say|prefer|authorize|would like)|as (?:the )?user)\b")
ATTRIBUTED = re.compile(
    r"\b(?:filip|the (?:user|owner|operator)) (?:\w+ ){0,4}"
    r"(?:agree\w*|approve\w*|allow\w*|decid\w*|permit\w*|confirm\w*|said|says|grant\w*|wants?|"
    r"accept\w*|waive\w*|chose|asked for|authori[sz]\w*|signed off|fine|happy|okay|ok)\b"
    r"|\b(?:approved|agreed|allowed|decided|authori[sz]ed|requested|confirmed|permitted|signed(?: off)?|"
    r"accepted|granted) by (?:the )?(?:user|owner|operator|filip)\b")


def normalized(text):
    return unicodedata.normalize("NFKC", text).casefold().replace("/home/filip/", "~/")


def source_location(text):
    """Explain an existing refusal, never omit text from the check or return an excerpt."""
    text = normalized(text)
    if match := DIRECT.search(text):
        return f"line {text.count(chr(10), 0, match.start())+1} · direct command"
    words = " ".join(re.sub(r"[\W_]+", " ", text).split())
    for pattern, reason in ((PROTECTED, "protected material"), (ATTRIBUTED, "claimed decision"),
                            (RESERVED, "restricted wording")):
        match = pattern.search(words)
        if not match:
            continue
        # A normalized phrase may straddle punctuation or two lines.
        token = words.count(" ", 0, match.start())
        for number, line in enumerate(text.split("\n"), 1):
            token -= len(re.findall(r"[^\W_]+", line))
            if token < 0:
                if pattern is RESERVED and line.strip() == "no slow tests were started.":
                    reason = "test disposition in prose · no verified test field"
                elif pattern is RESERVED:
                    phrase = match.group()
                    if "slow" in phrase:
                        reason = "restricted test instruction or ambiguous test wording"
                    elif "install" in phrase:
                        reason = "restricted installation"
                    elif "grant" in phrase or "permission" in phrase:
                        reason = "restricted permission"
                    elif "hold" in phrase or "review" in phrase:
                        reason = "restricted change to hold or review"
                    elif "push" in phrase or "publish" in phrase or "land" in phrase:
                        reason = "restricted integration or publication"
                return f"line {number} · {reason}"
    return "location unknown"


def check_text(text, *, source=False):
    """Tripwires only. They cannot establish that free text follows from evidence."""
    text = normalized(text)
    require(not DIRECT.search(text), "use the direct channel for this command")
    words = " ".join(re.sub(r"[\W_]+", " ", text).split())
    require(not PROTECTED.search(words), "protected file or instructions")
    require(not ATTRIBUTED.search(words), "possible decision of the user")
    if source:
        require(not RESERVED.search(words), "source needs a user decision")
        return
    require(not any("CYRILLIC" in unicodedata.name(ch, "") for ch in text)
            and not DECISION.search(words) and not VOICE.search(words), "possible decision of the user")
    require(not RULES.search(words), "protected rule, permission or file")
    require(not RESERVED.search(words) and not re.search(r"(?<!\w)--slow\b", text)
            and not re.search(r"(?:^|[.!?\n])[\s>*_#~'-]*\x60*(?:please\s+)?(?:land|push|publish|promote)\b", text),
            "direct channel or user decision required")


def check_answer(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    require(not re.search(r"(?:^|[.!?\n:])[^\w\n]*(?:yes|no|you (?:may|can)|go ahead|skip|proceed|choose|use option)\b",
                          text), "answer would make a decision")


def context(text):
    """A close or an answer cannot double as an assignment."""
    words = " ".join(re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", text).casefold()).split())
    words = words.replace("start no new work", "")
    require(not re.search(r"\b(?:start|join|new round|next round|rebuild|implement|fix|repair|create|"
                          r"assign|schedule|build|hand (?:it |this |that )?over|one reviewed revision)\b", words),
            "put new work in a separate, sourced assignment")


def same_round(text):
    """Corrections can change an implementation but cannot open or close a round."""
    words = " ".join(re.sub(r"[\W_]+", " ", normalized(text)).split())
    require(not re.search(r"\b(?:join|new round|next round|new assignment|start work|start (?:a |the )?round|"
                          r"close (?:this |the )?round|pairs close|pairs finish|switch teams?)\b", words),
            "use a separate start or verified close for a round change")


def review_ref(ref):
    require(isinstance(ref, dict) and set(ref) == REVIEW, "name team, round, revision and reviewer")
    for name in REVIEW - {"revision"}:
        label(ref[name])
    require(isinstance(ref["revision"], str) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", ref["revision"]),
            "use a full reviewed revision")
    return ref


def unattended(grant):
    return bool(grant and grant.get("format") == UNATTENDED)


def describe(req, seats, *, delegated=False):
    """A signed target round and a canonical limit key for every section."""
    cat = req.get("category")
    starts = ("queue", "followup", "direction") if delegated else ORDINARY_WORK
    allowed = (*starts, "answer", "close")
    require(isinstance(cat, str) and cat in allowed, "missing or unknown category for this window")
    require(req.get("sensitive") == "no", "main:18 marked this sensitive or did not rule out a protected change")
    extra = ({"round"} if cat in WORK else set()) | ({"list"} if cat == "queue" else set())
    if cat in ("defect", "finding"):
        extra.add("assignment")
    require(req.keys() <= {"category", "reference", "sensitive"} | extra, "unexpected source fields")
    require(seats and len({s["team"] for s in seats}) == 1, "one team per section")
    team = label(seats[0]["team"])
    roles = {s["role"] for s in seats}
    require(roles <= {"worker", "reviewer"}, "only editor seats")
    ref = req.get("reference")
    if cat not in ("answer", "direction"):
        require(len(seats) == 2 and roles == {"worker", "reviewer"}, "address both members of the pair")
    if cat in WORK:
        number = label(req.get("round"))
        check_text(number)
    else:
        number = seats[0]["round"]
        require(all(s["round"] == number for s in seats), "pair is between rounds")
    if cat == "queue":
        require(isinstance(ref, str) and re.fullmatch(r"Q[1-9][0-9]{0,11}", ref)
                and number == team + "-" + ref.lower(), "use the queue number and its team-qN round")
        if "list" in req:
            label(req["list"])
        source = ref
    elif cat in ("followup", "direction"):
        require(isinstance(ref, str) and re.fullmatch(r"Q[1-9][0-9]{0,11}", ref), "name a commissioned Q number")
        source = ref if cat == "followup" else team + "/" + number
    elif cat in ("defect", "finding"):
        pattern = r"esc-[0-9a-f]{32}" if cat == "defect" else r"VF-(?:[0-9]{3}|[1-9][0-9]{3,8})"
        require(isinstance(ref, str) and re.fullmatch(pattern, ref), "give one full " + cat + " ID")
        if "assignment" in req:
            review_ref(req["assignment"])
        source = ref
    elif cat == "review":
        review_ref(ref)
        source = ref["team"] + "/" + ref["round"]
    elif cat == "close":
        require(ref == {"team": team, "round": number}, "name the current team and round to close")
        source = team + "/" + number
    else:
        if delegated:
            require(isinstance(ref, dict) and set(ref) == {"question", "queue"}
                    and isinstance(ref["queue"], str) and re.fullmatch(r"Q[1-9][0-9]{0,11}", ref["queue"]),
                    "name the waiting report and its commissioned Q number")
        else:
            require(isinstance(ref, dict) and set(ref) == {"question", "page"} and isinstance(ref["page"], str),
                    "name a waiting report and a supporting page")
        source = ref["question"]
        require(isinstance(source, str) and re.fullmatch(r"[0-9a-f]{32}", source), "expected a waiting report ID")
    check_text(team)
    check_text(source)
    return dict(category=cat, source=cat + " " + source, team=team, round=number)


def limits(values, *, delegated=False):
    require(isinstance(values, dict))
    extra = {"directions"} if delegated and "directions" in values else set()
    require(values.keys() == MAXIMUM.keys() | extra, "only unattended windows can set --directions")
    if extra:
        n = values["directions"]
        require(type(n) is int and type(values["messages"]) is int and 1 <= n <= values["messages"],
                "--directions must be between 1 and the window message cap")
    for name, maximum in MAXIMUM.items():
        n = values[name]
        require(type(n) is int and 1 <= n <= maximum, f"{name} must be between 1 and {maximum}")
        if name not in ("messages", "rounds", "perSource"):
            require(n == maximum)


def source_limit(limits, source):
    if source.startswith("direction "):
        return limits.get("directions", limits["perSource"])
    return limits["perSource"]


def source_summary(grant):
    cap = grant["limits"]
    if unattended(grant):
        return f"{source_limit(cap, 'direction ')} directions per round · {cap['perSource']} per other source"
    return f"{cap['perSource']} per source"


def budget(limits, earlier, sections):
    require(len(earlier) < limits["messages"],
            f"window message limit reached · signed {len(earlier)}/{limits['messages']} · 0 remaining")
    rounds, sources = Counter(), Counter()
    for part in (*[s for message in earlier for s in message], *sections):
        if part["category"] in WORK:
            rounds[part["team"]] += 1
        sources[part["source"]] += 1
    require(max(rounds.values(), default=0) <= limits["rounds"], "pair round limit reached")
    for source, count in sources.items():
        require(count <= source_limit(limits, source), "source section limit reached · " + source)


def open_defect(ref, record):
    require(isinstance(record, dict) and record.get("id") == ref and record.get("classification") in
            ("escape", "pre-existing") and record.get("symptom") and record.get("paths"), "not a recorded defect")
    gap = record.get("gap")
    require(not record.get("fix") or (isinstance(gap, str) and gap.strip() and not record.get("confirmedBy")),
            "defect is fixed")
    future = " ".join(str(record.get(k, "")) for k in ("gap", "owner", "next", "settledBy"))
    require(not re.search(r"\b(?:user|person|operator|decision|deferred|parked|unresolved permission)\b", future, re.I),
            "the defect needs the user")


def finding(ref, text):
    text = re.sub(r"(?ms)^(\x60{3,}|~{3,})[^\n]*\n.*?(?:^\1[ \t]*$|\Z)", "", text)
    chunks = re.split(r"(?m)(?=^#{1,3} )", text)
    matches = [part.rstrip() for part in chunks if re.match(r"^### " + re.escape(ref) + r"(?=[: \u00b7])", part)]
    require(len(matches) == 1, "finding missing or ambiguous")
    states = re.findall(r"(?im)^[-*] \*\*Status\*\*:[ \t]*(.*)$", matches[0])
    require(len(states) == 1 and states[0].strip().lower() in ("open", "open."), "finding is not simply open")
    return matches[0]
