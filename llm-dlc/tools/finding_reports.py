"""Render a private assessment or a gated, local GitHub draft. No network or repository writes."""
import html
from datetime import date
import json
import finding_confirmation as confirmation
import held_results
import re
from urllib.parse import urlsplit

CHOICES = {
    "review": "pending in-progress blocked reviewed needs-review",
    "interpretation": "breach ambiguous intended claim-error artefact out-of-domain unresolved",
    "surface": "public-api extension internal model-only none",
    "impact": "demonstrated plausible not-demonstrated excluded-in-scope unknown",
    "origin": "introduced pre-existing proposal-only mixed unknown",
    "upstream": "unchecked unavailable no-match tracked fix-proposed fix-merged verified-fixed",
    "action": "draft-issue draft-question link-only hold correct-local archive",
}
DRAFTS = {"draft-issue", "draft-question"}
RESULTS = {"reproduced", "absent", "source-only", "blocked", "not-run", "inconclusive"}
TEXT = "summary scope obligation title date assessor subject prediction basis reach control limits search rationale revisit".split()
FIELDS = {"source", "id", "inputs", "public", "withdrawn", "lastTested", "primary", "members", "groupReason",
          "repair", "affectedTargets", "discoverySession", "confirmationSession", "attempts", "effects"} | set(TEXT) | set(CHOICES) | {"attack", "checks", "issues", "fixes", "report", "exclusion", "fixed_target"}
PUBLIC = "summary audience setup code command expected actual comparison".split()
LINKS = ["Contract", "Implementation", "Reproducer", "Results", "Viewer", "Related change", "Public review log"]


def require(test, reason):
    if not test:
        raise ValueError(reason)


def filled(value):
    return isinstance(value, str) and value.strip() and not re.search(r"\{\{.*?\}\}|\b(?:TODO|TBD)\b", value)


def validate_text(obj, keys):
    for k in keys:
        require(filled(obj.get(k)), f"Fill in {k}")


def link(value):
    require(filled(value) and not re.search(r'[\s()<>\\]', value), f"Invalid link {value!r}")
    parts = urlsplit(value)
    require(parts.scheme == 'https' and parts.hostname and parts.username is None and parts.password is None and not parts.query,
            f"Expected an HTTPS URL without credentials, got {value!r}")


def day(value):
    require(isinstance(value, str) and date.fromisoformat(value).isoformat() == value, "Expected YYYY-MM-DD")
    return value


def validate_repair(d):
    repair = d.get("repair")
    require(isinstance(repair, dict) and set(repair) == {"url", "passing", "failing", "witness", "control", "contains"},
            "Give the passing and failing targets, common witness, control and evidence the repair was included")
    validate_text(repair, repair)
    require(repair["url"] in d["fixes"], "Identify the matching repair")
    bad = {c["target"] for c in d["checks"] if c["result"] == "reproduced"}
    good = {c["target"] for c in d["checks"] if c["result"] == "absent"}
    require(repair["failing"] in bad and repair["passing"] == d.get("fixed_target") and repair["passing"] in good - bad,
            "Specify a distinct passing target containing the repair and the failing comparison")
    # Distinct targets alone are insufficient. Require evidence identifying
    # the included repair and reject the common passing-predecessor mistake.
    def version(target):
        if re.fullmatch(r"v?[0-9]+(?:\.[0-9]+){1,3}", target):
            parts = [int(n) for n in target.lstrip("v").split(".")]
            return tuple(parts + [0] * (4 - len(parts)))
    before, after = version(repair["failing"]), version(repair["passing"])
    if before and after:
        require(after > before, "A passing predecessor cannot verify a repair")
    require(repair["passing"] in repair["contains"] and any(
        c["result"] == "source-only" and c["evidence"] in repair["contains"] for c in d["checks"]),
        "Cite the source check showing the passing build contains the repair")
    affected = d.get("affectedTargets", [])
    require(isinstance(affected, list) and all(t in bad for t in affected), "Other affected branches need reproduction")


def validate(d):
    require(isinstance(d, dict), "Expected a JSON object")
    require(not set(d) - FIELDS, f"Unknown fields {sorted(set(d)-FIELDS)}")
    validate_text(d, TEXT)
    require('\n' not in d["title"] and '\r' not in d["title"], "Use a one-line title")
    day(d["date"])
    require("lastTested" in d and (d["lastTested"] is None or day(d["lastTested"]) <= d["date"]), "Check test date")
    require(type(d.get("public")) is bool and type(d.get("withdrawn", False)) is bool, "Specify disclosure")
    require(not (d["public"] and d.get("withdrawn")), "Withdrawn assessments must stay private")
    identity = confirmation.identity(d)
    require(isinstance(d.get("inputs", []), list), "Expected a list of input files")
    for path in d.get("inputs", []):
        confirmation.checked_path(path)
    for name in ("discoverySession", "confirmationSession"):
        if name in d:
            require(d["public"] and isinstance(d[name], str)
                    and re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", d[name]),
                    "Link a verified public session by ID only")
    if any(k in d for k in ("members", "primary", "groupReason")):
        members = d.get("members")
        require(isinstance(members, list) and all(isinstance(m, str) and confirmation.RC.fullmatch(m) for m in members)
                and len(set(members)) == len(members) and identity in members and d.get("primary") in members
                and filled(d.get("groupReason")), "Name a primary, unique members and the shared obligation and remedy")
    if "attack" in d:
        require(held_results.answered(d["attack"]), held_results.ASK)
    if "attempts" in d:
        require(isinstance(d["attempts"], list) and all(filled(a) for a in d["attempts"]), "Describe prior attempts")
    if "effects" in d:
        require(isinstance(d["effects"], list) and d["effects"], "List distinct effects")
        for e in d["effects"]:
            require(isinstance(e, dict) and set(e) == {"property", "origin", "comparison"}
                    and e.get("origin") in CHOICES["origin"].split(), "Record an origin per property")
            validate_text(e, e)
    for key, choices in CHOICES.items():
        require(d.get(key) in choices.split(), f"{key} must be one of {choices}")
    for k in ("issues", "fixes"):
        require(isinstance(d.get(k), list), f"{k} must be a list")
        for url in d[k]:
            link(url)
    require(isinstance(d.get("checks"), list) and d["checks"], "List checks, including blocked ones")
    for row in d["checks"]:
        require(isinstance(row, dict) and set(row) == {"target", "result", "detail", "evidence"},
                "Each check needs target, result, detail and evidence")
        validate_text(row, ["target", "result", "detail", "evidence"])
        if row["evidence"].startswith("https://"):
            link(row["evidence"])
        else:
            path, sep, frag = row["evidence"].partition("#")
            confirmation.checked_path(path)
            if sep:
                require(bool(frag) and not re.search(r"[\s()<>\\]", frag), f"Invalid evidence anchor {row['evidence']!r}")
        require(row["result"] in RESULTS, f"Unexpected result {row['result']}")
    if d["public"]:
        text = json.dumps([d[key] for key in ("title","summary","scope","obligation","control")] +
                          [c["detail"] for c in d["checks"]] + [c["target"] for c in d["checks"]])
        require(not re.search(r"file:|/home/|/tmp/|~/|/srv/|://|<[^>]+>", text), "Public summary must be path and link free")
    witnessed = any(c["result"] == "reproduced" for c in d["checks"])
    if witnessed and d["review"] == "reviewed" and d["interpretation"] in ("breach", "ambiguous"):
        require(d["lastTested"], "Date the tested target")
    if d["impact"] == "excluded-in-scope":
        require(filled(d.get("exclusion")), "Give the exclusion scope, invariant or exhaustive argument, and evidence")
    else:
        require(d.get("exclusion") is None, "Use exclusion only with excluded-in-scope")
    if d["impact"] == "demonstrated":
        require(witnessed and d["surface"] in {"public-api", "extension"}, "External impact requires a supported witness")
    if d["interpretation"] == "breach":
        require(witnessed and d["surface"] not in {"model-only", "none"}, "Breach requires in-domain implementation evidence")
    up = d["upstream"]
    if up == "tracked":
        require(d["issues"], "Missing matching upstream issue")
    if up in {"fix-proposed", "fix-merged", "verified-fixed"}:
        require(d["fixes"], "Missing upstream fix link")
    if up == "verified-fixed":
        validate_repair(d)
    else:
        require(not any(k in d for k in ("repair", "fixed_target", "affectedTargets")),
                "Use repair details only with verified-fixed")
    if d["action"] == "link-only":
        require(d["issues"] or d["fixes"], "Missing upstream link")
    if up == "no-match":
        require(not d["issues"] and not d["fixes"], "An exact issue or fix contradicts no-match")
    if d["action"] not in DRAFTS:
        require(d.get("report") is None, "Drop the public report from a non-draft record")
        return
    require(d["review"] == "reviewed" and witnessed, "A draft requires a completed review and a witness")
    require(up == "no-match", "Hold drafts until a tracker check finds no matching issue or fix")
    require(d["origin"] != "proposal-only", "Prepare local feedback on the proposal")
    require(d["surface"] in {"internal", "extension", "public-api"}, "Model-only evidence stays local")
    required = "breach" if d["action"] == "draft-issue" else "ambiguous"
    require(d["interpretation"] == required, f"{d['action']} requires {required}")
    if d["surface"] != "internal":
        require(d["impact"] == "demonstrated", "A public or extension report needs demonstrated impact")
    require(not d.get("withdrawn"), "No draft for a withdrawal")
    if "report" not in d:
        return  # A recommendation is stored independently of the private draft.
    p = d.get("report")
    require(isinstance(p, dict) and set(p) <= set(PUBLIC) | {"suggestion", "links"}, "Check the report fields")
    validate_text(p, PUBLIC)
    require(all("```" not in p[k] for k in ("code", "command")), "Provide raw code and command without fences")
    if "suggestion" in p:
        validate_text(p, ["suggestion"])
    links = p.get("links")
    require(isinstance(links, dict) and {"Contract", "Implementation", "Results"} <= set(links) <= set(LINKS),
            "Provide contract, implementation and results links. See the allowed labels in finding_reports.py")
    for label, url in links.items():
        link(url)
        if label == "Public review log":
            raise ValueError("Use the withdrawal-aware viewer for live session links")
    require(not re.search(r"file:|/home/|/tmp/|/srv/|~/|://", json.dumps({k:v for k,v in p.items() if k!="links"})),
            "Keep machine paths out of drafts and put URLs in the links object")


def assessment(d):
    validate(d)
    lines = [f"# {d['title']}", "", f"{d['subject']}  ", f"{d['date']} · {d['assessor']}", "",
             "| Decision | Assessment |", "|---|---|"]
    lines += [f"| Scope | {d['scope']} |", f"| Obligation | {d['obligation']} |"]
    for k in CHOICES:
        lines.append(f"| {k.capitalize()} | {d[k]} |")
    for k, label in [("prediction", "Recorded prediction and outcome"), ("basis", "Contract and alternative reading"),
                     ("reach", "Who can observe it"), ("control", "Control"), ("limits", "Limits"),
                     ("exclusion", "Argument for exclusion")]:
        if d.get(k):
            lines += ["", "## " + label, "", d[k]]
    lines += ["", "## Evidence", ""]
    for c in d["checks"]:
        ref = c["evidence"]
        if ref.startswith("https://"):
            link(ref)
            ref = f"[Evidence]({ref})"
        else:
            ref = f"`{ref}`"
        lines.append(f"- **{c['target']}** · {c['result']} · {c['detail']} {ref}")
    if d.get("attempts"):
        lines += ["", "## Earlier attempts", ""] + ["- " + a for a in d["attempts"]]
    for effect in d.get("effects", []):
        lines += ["", f"**{effect['property']}** · {effect['origin']} · {effect['comparison']}"]
    if d.get("members"):
        lines += ["", "## Group", "", ", ".join(d["members"]), "", d["groupReason"]]
    lines += ["", "## Upstream check", "", d["search"]]
    if d.get("fixed_target"):
        lines += ["", f"Tested after the repair on **{d['fixed_target']}**."]
    for k, label in (("issues", "Issue"), ("fixes", "Fix")):
        for url in d[k]:
            lines += ["", f"[{label}]({url})"]
    return "\n".join(lines + ["", "## Recommendation", "", d["rationale"], "", "## Revisit when", "", d["revisit"]]) + "\n"


def body(d):
    validate(d)
    require(d["action"] in DRAFTS and d.get("report"), "No public draft for this disposition")
    p = d["report"]
    lines = [p["summary"], "", "## Who is affected", "", p["audience"], "", "## Reproduction", "",
             p["setup"], "", "```java", p["code"].strip(), "```", "", "```sh", p["command"].strip(), "```", "",
             "## Expected and actual behaviour", "", p["expected"], "", p["actual"], "", p["comparison"]]
    if p.get("suggestion"):
        lines += ["", "## Suggested next step", "", p["suggestion"]]
    links = " · ".join(f"[{k}]({p['links'][k]})" for k in LINKS if k in p["links"])
    return "\n".join(lines + ["", "## Evidence", "", links]) + "\n"


def local_html(drafts):
    """Offline copy controls. Everything supplied by a reviewer is rendered as text."""
    parts = ['<!doctype html><meta charset="utf-8"><title>Maintainer drafts</title>',
             '<style>body{font:16px system-ui;max-width:52rem;margin:auto;padding:2rem}'
             'textarea{width:100%;margin:1rem 0}button{padding:.5rem}</style>',
             '<h1>Local drafts for review</h1><p>Check the reproduction and links before filing.</p>']
    for ident, title, text in drafts:
        parts.append(f"<h2>{html.escape(ident)}</h2>")
        for label, value, rows in (("title", title, 2), ("Markdown", text, 25)):
            parts.append(f'<button>Copy {label}</button><textarea aria-label="{label}" readonly rows="{rows}">'
                         f'{html.escape(value)}</textarea>')
    parts.append("""<script>document.querySelectorAll('button').forEach(b=>b.onclick=async()=>{
      const field=b.nextElementSibling; field.select();
      try{await navigator.clipboard.writeText(field.value);b.textContent="Copied"}
      catch{b.textContent="Selected for manual copy"}
    })</script>""")
    return "\n".join(parts)
