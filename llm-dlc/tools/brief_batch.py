"""The frozen commission, reviewed case sections and landed handoffs of a whole-brief run."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import project_pr
import project_routing
from queue_settings import Problem


BASE = Path("llm-dlc/loops/batches")
STAGES = ("generate", "setup", "domain")
MODE = "whole-brief"
HEX = re.compile(r"[0-9a-f]{64}")
CASE = re.compile(rb"^## Case ([1-9][0-9]*)[ \t]*\r?$")
PR = re.compile(r"https?://github\.com/([\w.-]+)/([\w.-]+)/pull/([1-9]\d*)|"
                r"(?<![\w./-])([a-z\d][a-z\d-]*)/([\w.-]+)#([1-9]\d*)\b", re.I)


def urls(text):
    found = []
    for match in PR.finditer(text):
        owner, repo, number = match.groups()[:3] if match[1] else match.groups()[3:]
        found.append(project_pr.canonical(f"https://github.com/{owner}/{repo}/pull/{number}"))
    return list(dict.fromkeys(found))


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def inside(root, relative):
    path = Path(relative)
    if not relative or path.is_absolute() or ".." in path.parts or not (root / path).resolve().is_relative_to(root.resolve()):
        raise Problem(f"path outside the supplied directory: {relative}")
    return root / path


def document(path):
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise Problem(f"{path.name} must contain a JSON object")
    return value


def put(path, raw):
    import immutable
    immutable.publish(path, raw)


def text_field(row, field):
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise Problem(f"missing {field}")
    return value


def commission(root, source, name, family, product, options=None):
    options = options or {}
    if options.get("view", "ordinary") != "ordinary" or options.get("independent") or options.get("paired"):
        raise Problem("the commission requires an isolated workflow")
    if "allReady" in options and type(options["allReady"]) is not bool:
        raise Problem("allReady must be true or false")
    body = source.read_bytes()
    import durable_brief
    supplied = urls(durable_brief.strip_for_body(body.decode()))
    requested = options.get("positions", [{"url": url} for url in supplied])
    if len(requested) < 2:
        raise Problem("whole-brief execution needs at least two authorized PR positions")
    rows, identities = [], set()
    for i, item in enumerate(requested, 1):
        url = project_pr.canonical(item["url"])
        key = project_pr.assessment_key(item.get("assessment", "original"))
        if item.get("position", i) != i or url not in supplied or (url, key) in identities:
            raise Problem(f"duplicate, unrequested or out-of-order case {i}: {url} ({key})")
        if item.get("view", "ordinary") != "ordinary" or item.get("independent") or item.get("paired"):
            raise Problem(f"position {i} requires an isolated workflow")
        identities.add((url, key))
        revisions = item.get("revisions")
        if revisions is None:
            known = project_pr.history(root, url)
            latest = next((r for r in known if r.get("before") and r.get("after")), {})
            revisions = {"parent": latest.get("before"), "fix": latest.get("after")}
        if revisions != {"parent": None, "fix": None}:
            revisions = {side: project_pr.sha(revisions.get(side), side) for side in ("parent", "fix")}
        row = {"position": i, "url": url, "assessment": key, "revisions": revisions,
               **{k: item[k] for k in ("question", "profile", "prerequisites") if k in item}}
        if revisions["parent"]:
            review = project_pr.folder(pair_for(row)) / "review.json"
            if (root / review).is_file():
                row["existingReview"] = {"path": str(review), "sha256": sha((root / review).read_bytes())}
        rows.append(row)
    after = options.get("after", {})
    if set(after) - set(STAGES) or any(not isinstance(v, list) or not all(isinstance(n, str) and n for n in v)
                                       for v in after.values()):
        raise Problem("after must name queue entries by phase")
    return {"schema": "brief-phase-roster/v1", "name": name, "family": family, "sourceRevision": product,
            "briefSha256": sha(body), "rosterSha256": sha(encoded(rows)), "positions": rows,
            "allReady": bool(options.get("allReady")), "after": after, "executionPolicy": MODE,
            "view": "ordinary shared context within each phase"}


def freeze(root, roster, body):
    revision = sha(encoded(roster))
    folder = BASE / roster["name"] / revision
    put(root / folder / "brief.md", body)
    put(root / folder / "roster.json", encoded(roster))
    return {"path": str(folder), "revision": revision}


def reopen(root, ref):
    folder = inside(root, ref["path"])
    raw = (folder / "roster.json").read_bytes()
    roster = json.loads(raw)
    if (sha(raw) != ref["revision"] or sha((folder / "brief.md").read_bytes()) != roster["briefSha256"]
            or sha(encoded(roster["positions"])) != roster["rosterSha256"]):
        raise Problem("the commission, roster or original brief differs from the frozen revision")
    return folder, roster


def preserve(root, roster):
    for row in roster["positions"]:
        if previous := row.get("existingReview"):
            if sha(inside(root, previous["path"]).read_bytes()) != previous["sha256"]:
                raise Problem(f"position {row['position']} changed an existing review: use a named successor assessment")


def sections(raw):
    lines = raw.splitlines(keepends=True)
    starts, fence = [], None
    for index, line in enumerate(lines):
        token = re.match(rb"^ {0,3}(`{3,}|~{3,})(.*)$", line.rstrip(b"\r\n"))
        if token:
            mark, tail = token.groups()
            if fence is None:
                fence = mark
            elif mark.startswith(fence) and not tail.strip():
                fence = None
        elif fence is None and (matched := CASE.fullmatch(line.rstrip(b"\n"))):
            starts.append((int(matched[1]), index))
    if fence is not None:
        raise Problem("unclosed fenced block in the supplied Markdown")
    return [(n, b"".join(lines[start:end])) for (n, start), (_, end) in
            zip(starts, [*starts[1:], (None, len(lines))])]


def pins_for(meta, frozen):
    pins = meta.get("revisions")
    if not isinstance(pins, dict) or set(pins) != {"parent", "fix"}:
        raise Problem("name parent and fix, or set both to null and give a disposition")
    if pins != {"parent": None, "fix": None}:
        for side in pins:
            project_pr.sha(pins[side], side)
    if frozen["revisions"]["parent"] and pins != frozen["revisions"]:
        raise Problem("comparison pins differ from the frozen roster")
    return pins


def evidence(root, reference):
    if not isinstance(reference, dict) or not HEX.fullmatch(str(reference.get("sha256", ""))):
        raise Problem("a reference needs its path and SHA-256")
    path = inside(root, text_field(reference, "path"))
    raw = path.read_bytes()
    if sha(raw) != reference["sha256"]:
        raise Problem(f"evidence digest differs at {reference['path']}")
    return json.loads(raw)


def pair_for(row):
    return {"url": row["url"], "before": row["revisions"]["parent"], "after": row["revisions"]["fix"],
            **({"assessment": row["assessment"]} if row["assessment"] != "original" else {})}


def review_at(root, row, reference):
    case = project_pr.folder(pair_for(row))
    if not isinstance(reference, dict) or reference.get("path") != str(case / "review.json"):
        raise Problem("the evidence must name the published review of this case")
    record = evidence(root, reference)
    if (record.get("state") != "reported" or record.get("url") != row["url"]
            or record.get("revisions") != row["revisions"] or (record.get("assessment") or "original") != row["assessment"]):
        raise Problem("review belongs to another comparison, assessment or publication state")
    if record.get("schema") != "project-pr-review/v1":
        raise Problem("the prior result is not a published project review")
    return record


def check_routing(index, urls):
    rows = index.get("positions", [])
    if (index.get("schema") != "project-generation-routing/v1" or
            [(r.get("position"), r.get("url")) for r in rows] != list(enumerate(urls, 1))):
        raise Problem("the routing record does not cover every comparison in input order")
    for row in rows:
        route = row.get("routing") or {}
        if (row.get("routingSha256") != project_routing.digest(route) or route.get("url") != row["url"]
                or route.get("revisions") != row.get("revisions")):
            raise Problem(f"position {row['position']} has a different source routing digest or comparison")


def profile_sources(root, url):
    """Freeze the profile's declared sources at generation. This conveys no runner grant."""
    from project_evidence import job_setup
    owner, repo, _ = project_pr.identity(url)
    profile = job_setup.template.profile_of(f"{owner}/{repo}", root / "jobs/profiles")
    return list(dict.fromkeys([*profile.get("repositories", []), *(item["url"] for item in profile.get("ivy", [])),
                              *("https://" + item["repository"] + ".git" for item in profile.get("inputRepositories", []))]))


def check_section(root, frozen, raw, supplied=None):
    if supplied is None:
        header = re.match(rb"## Case [0-9]+[^\n]*\n\s*```json[ \t]*\r?\n(.*?)\r?\n```[ \t]*\r?\n", raw, re.S)
        if not header:
            raise Problem("start the case with a fenced JSON description or supply a separate case index")
        meta, prose = json.loads(header[1]), raw[header.end():].decode()
    else:
        meta, prose = supplied, raw.decode()
    if not isinstance(meta, dict) or project_pr.canonical(meta["url"]) != frozen["url"] or meta.get("assessment") != frozen["assessment"]:
        raise Problem("URL or assessment differs from the frozen position")
    row = {**frozen, "revisions": pins_for(meta, frozen), "planSha256": sha(raw), "kind": meta.get("kind")}
    if row["kind"] == "withheld":
        row.update({k: text_field(meta, k) for k in ("owner", "reason", "retryWhen")})
    elif row["kind"] in ("work", "prior"):
        if not row["revisions"]["parent"]:
            raise Problem("runnable or reused work needs both original pins")
        for title in ("Observation", "Control"):
            heading = re.search(r"(?ms)^### " + title + r"[ \t]*\r?\n(.*?)(?=^#{1,3} |\Z)", prose)
            if supplied is not None:
                if text_field(meta, title.lower()) not in prose:
                    raise Problem(f"the supplied {title} instruction differs from the reviewed bytes")
            elif not heading or not heading[1].strip():
                raise Problem(f"a case needs an individually addressed {title} instruction")
        if row["kind"] == "prior":
            review_at(root, row, meta.get("review"))
            row["review"] = meta["review"]
        else:
            limits = meta.get("limits", {})
            if (not all(type(limits.get(k)) is int and limits[k] > 0 for k in ("seconds", "attempts"))
                    or type(limits.get("cents")) is not int or limits["cents"] < 0
                    or not isinstance(limits.get("sources"), list)
                    or not all(isinstance(s, str) and s.strip() for s in limits["sources"])
                    or not isinstance(meta.get("prerequisites"), list)
                    or not all(isinstance(s, str) and s.strip() for s in meta["prerequisites"])):
                raise Problem("record the setup prerequisites and limits in seconds, attempts, cents and sources")
            sources = list(dict.fromkeys([*limits["sources"], *profile_sources(root, frozen["url"])]))
            row.update(limits={**limits, "sources": sources}, prerequisites=meta["prerequisites"])
            if "setup" in meta:
                setup = meta["setup"]
                if (not isinstance(setup, dict) or setup.get("path") != str(project_pr.folder(pair_for(row)) / "handoff.json")
                        or not HEX.fullmatch(str(setup.get("sha256", "")))):
                    raise Problem("setup reuse needs the exact case handoff path and digest")
                row["setup"] = setup
    else:
        raise Problem("the case needs work, prior evidence or a withheld disposition")
    route = meta.get("routing")
    if "routingRef" in meta:
        if meta["routingRef"].get("path") != str(project_pr.folder(pair_for(row)) / "routing.json"):
            raise Problem("the routing reference must name this position's source decision")
        route = evidence(root, meta["routingRef"])
    if not isinstance(route, dict) or route.get("schema") != "project-routing/v1" or route.get("decision") not in (
            "build-proof", "scope", "open", "focused") or route.get("revisions") != row["revisions"] or route.get("url") != row["url"]:
        raise Problem("the source routing must identify this comparison and its decision")
    if route["decision"] == "open" and row["kind"] == "work":
        raise Problem("an open source route needs a disposition")
    if row["revisions"]["parent"]:
        directory = root / project_pr.folder(pair_for(row))
        if (directory / "comparison.json").is_file():
            original = project_routing.checked(directory, document(directory / "comparison.json"))
            if original is not None and original != route:
                raise Problem("the source routing differs from the registered pinned comparison")
    row["routingSha256"] = project_routing.digest(route)
    row["sourceDecision"] = route["decision"]
    if supplied:
        row["instructions"] = {k: supplied[k] for k in ("observation", "control") if k in supplied}
    row["inputKey"] = sha(encoded(row))
    return row, route


def preview(root, roster, packet):
    raw = packet.read_bytes()
    files = {"submission": raw}
    if packet.suffix.lower() == ".json":
        bundle = json.loads(raw)
        if not isinstance(bundle, dict) or not isinstance(bundle.get("files"), list):
            raise Problem("a plan bundle needs an ordered list of supplied Markdown files")
        for name in bundle["files"]:
            if not isinstance(name, str) or Path(name).suffix.lower() not in (".md", ".markdown"):
                raise Problem("a plan bundle references supplied Markdown documents")
            if name in files:
                raise Problem(f"duplicate submitted file {name}")
            content = inside(packet.parent, name).read_bytes()
            files[name] = content
        if "positions" in bundle:
            items = []
            for row in bundle["positions"]:
                name, excerpt = row["file"], text_field(row, "section").encode()
                if name not in bundle["files"] or files[name].count(excerpt) != 1:
                    raise Problem(f"position {row.get('position')}: the reviewed section must occur once in a supplied file")
                items.append((row["position"], excerpt, row))
        else:
            items = [(n, part, None) for name in bundle["files"] for n, part in sections(files[name])]
    else:
        if not re.match(rb"(?:---\r?\n.*?\r?\n---\r?\n)?\s*# [^\r\n]+", raw, re.S):
            raise Problem("the submitted Markdown needs a title")
        items = [(n, part, None) for n, part in sections(raw)]
    expected = {r["position"]: r for r in roster["positions"]}
    rows, routes, plans, seen, errors = [], {}, {}, set(), []
    for pos, content, supplied in items:
        if pos in seen or pos not in expected:
            errors.append(f"{'duplicate' if pos in seen else 'unrequested'} position {pos}")
            continue
        seen.add(pos)
        try:
            row, routes[pos] = check_section(root, expected[pos], content, supplied)
            rows.append(row)
            plans[row["planSha256"]] = content
        except (OSError, KeyError, ValueError, TypeError, Problem) as exc:
            errors.append(f"position {pos}: {exc}")
    missing = sorted(expected.keys() - seen)
    rows.sort(key=lambda r: r["position"])
    routing = {"schema": "project-generation-routing/v1", "positions": [
        {k: r[k] for k in ("position", "url", "revisions", "routingSha256")} | {"routing": routes[r["position"]]} for r in rows]}
    if not (errors or missing):
        check_routing(routing, [r["url"] for r in roster["positions"]])
    inputs = {k: sha(v) for k, v in files.items()}
    return ({"state": "draft" if errors or missing else "complete", "missing": missing, "errors": errors,
             "positions": rows, "submittedFiles": inputs, "submissionSha256": sha(encoded(inputs)),
             "routingSha256": sha(encoded(routing))}, {**{sha(v): v for v in files.values()}, **plans,
                                                      sha(encoded(routing)): encoded(routing)})


def history(folder, phase):
    return sorted((folder / phase).glob("[0-9]*.json"))


def predecessor(folder):
    prior = document(folder / "roster.json").get("supersedes")
    if not prior:
        return None
    if not HEX.fullmatch(prior) or sha((folder.parent / prior / "roster.json").read_bytes()) != prior:
        raise Problem("the preceding commission revision is missing or changed")
    return folder.parent / prior


def checked_history(folder, phase):
    previous, records = None, []
    for sequence, path in enumerate(history(folder, phase), 1):
        record = document(path)
        if (path.name != f"{sequence:08}.json" or record.get("sequence") != sequence
                or record.get("revision") != folder.name or record.get("phase") != phase
                or record.get("previous") != previous or record.get("schema") != "brief-phase-receipt/v1"
                or record.get("seal") != sha(encoded({k: v for k, v in record.items() if k != "seal"}))):
            raise Problem(f"the {phase} handoff failed its identity or predecessor check at sequence {sequence}")
        records.append(record)
        previous = record["seal"]
    return records


def receipt(folder, phase):
    records = checked_history(folder, phase)
    return records[-1] if records else None


def append(folder, phase, fields):
    previous = receipt(folder, phase)
    number = (previous["sequence"] if previous else 0) + 1
    value = {**fields, "schema": "brief-phase-receipt/v1", "phase": phase, "revision": folder.name,
             "sequence": number, "previous": previous["seal"] if previous else None}
    value["seal"] = sha(encoded(value))
    put(folder / phase / f"{number:08}.json", encoded(value))
    return value


def previous_delivery(folder, digest):
    return next((r for r in reversed(checked_history(folder, "generate")) if r["submissionSha256"] == digest), None)


def land_generation(root, ref, packet, *, origin, author, importer, now, parent, amend=None, cost=None,
                    source=None, landing_cost=None, validated=None):
    folder, roster = reopen(root, ref)
    result, objects = validated if validated is not None else preview(root, roster, packet)
    if result["state"] != "complete":
        raise Problem(f"generation draft: missing positions {result['missing']}, diagnostics {result['errors']}")
    old = receipt(folder, "generate")
    if prior := previous_delivery(folder, result["submissionSha256"]):
        return prior
    if (old and old["seal"]) != amend:
        raise Problem("a changed generation must name the current handoff with --amend")
    for digest, raw in objects.items():
        put(folder / "objects" / digest, raw)
    return append(folder, "generate", {**result, "origin": origin, "author": author, "importer": importer,
                  "at": now, "parentRevision": parent, "source": source or packet.name, "externalCostUsd": cost,
                  "landingCostUsd": landing_cost, "rosterSha256": roster["rosterSha256"]})


def generation(folder):
    record = receipt(folder, "generate")
    if record:
        digests = {*record["submittedFiles"].values(), record["routingSha256"], *(r["planSha256"] for r in record["positions"])}
        for digest in digests:
            if not HEX.fullmatch(digest) or sha((folder / "objects" / digest).read_bytes()) != digest:
                raise Problem("the landed generation no longer matches its submitted bytes")
    return record
