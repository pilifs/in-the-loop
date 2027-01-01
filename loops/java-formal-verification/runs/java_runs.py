"""Review visible Java run records. Only explicit report/admission pins join the two histories."""
from collections import Counter
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from run_review import Card, Catalog, Comparison, directories, files, read, strict_json
import sweeps

LOOP = "java-formal-verification"
BASE = "llm-dlc/loops"
LINKS = f"loops/{LOOP}/runs/links.json"
ACCEPTED = "briefs/accepted", "planning/accepted"    # as in factory/base/brief_paths.py. This reader needs no Factory code
SHA = re.compile("[0-9a-f]{64}")


def _inventory(root, flat):
    """Count source families without opening archives, sealed notes or traces."""
    counts = Counter()
    for name in flat:
        if name.endswith("-results.md"):
            counts["reports"] += 1
        elif name.endswith("-setup.md"):
            counts["setupPages"] += 1
        elif name.endswith("-generation.md"):
            counts["generationPages"] += 1
        elif name.endswith(".md"):
            counts["otherMarkdown"] += 1
        else:
            counts["frozenJournal" if name == "queue.jsonl" else "otherInputs"] += 1
    for folder in directories(root, BASE):
        pending = [f"{BASE}/{folder}"]
        while pending:
            directory = pending.pop()
            counts["files/" + folder] += len(files(root, directory))
            pending.extend(f"{directory}/{d}" for d in directories(root, directory))
    return {"visibleFiles": sum(counts.values()), **counts}


def _links(root):
    item = read(root, LINKS, "attribution")
    if not item:
        return None, {}
    source, raw = item
    doc = strict_json(raw)
    if not isinstance(doc, dict) or doc.get("schema") != "java-report-links/v1" or not isinstance(doc.get("reports"), list):
        raise ValueError("invalid Java report links")
    links = {}
    for row in doc["reports"]:
        if (not isinstance(row, dict) or not isinstance(row.get("admissions"), list)
                or not all(isinstance(x, str) and SHA.fullmatch(x)
                           for x in [row.get("reportSha256"), *row["admissions"]])
                or not isinstance(row.get("kind"), str) or not re.fullmatch("[a-z-]+", row["kind"])
                or len(set(row["admissions"])) != len(row["admissions"])
                or row["reportSha256"] in links):
            raise ValueError("ambiguous Java report links")
        links[row["reportSha256"]] = row
    return source, links


def _plain(text, limit):
    text = re.sub(r"\[([^]\n]+)\](?:\([^\n]*?\)|\[[^]\n]*\])", r"\1", text)
    line = " ".join(text.replace("`", "").replace("**", "").split())
    line = "".join(c for c in line if c.isprintable())
    return line if len(line) <= limit else line[:limit].rsplit(" ", 1)[0] + "…"


def _report(raw, stem):
    """Take a short authored excerpt. Do not turn a heading into a machine verdict."""
    text = raw.decode(errors="replace")
    heading = re.search(r"^# +(.+)$", text, re.M)
    title = _plain(heading[1], 140) if heading else stem
    body = text[heading.end():] if heading else text
    sections = re.split(r"^## +(.+?)\s*$", body, flags=re.M)
    stops = next((s for h, s in zip(sections[1::2], sections[2::2]) if h.lower() == "stopping point"), "")

    def lead(section):
        for paragraph in re.split(r"\n\s*\n", section.strip()):
            if paragraph and not paragraph.startswith(("#", "```", "[", "|", ">", "<", "    ")):
                return _plain(paragraph, 330)
        return ""

    summary = lead(sections[0]) or lead(stops) or (lead(sections[2]) if len(sections) > 2 else "")
    if len(sections) > 2 and sections[1] == "Outcome":
        # A short result about the collector is more useful than a list of build hashes.
        for paragraph in sections[2].split("\n\n"):
            if "collector recorded" in paragraph:
                summary = _plain(paragraph, 330)
                break
    stop = lead(stops)
    return title, summary or "Open the report for its scope and limitations.", stop


def _candidates(root, stem, flat):
    # Historical naming variations are navigation hints only.
    names = [stem, stem + "-brief", stem + "-briefs", stem + "-restart"]
    names.extend(p[:-3] for p in sorted(flat) if re.fullmatch(r"\d+[a-z]?-" + re.escape(stem) + r"\.md", p))
    for name in names:
        if name + ".md" in flat:
            item = read(root, f"{BASE}/{name}.md", "candidate brief")
            if item:
                yield item[0]
    for folder in ACCEPTED:
        item = read(root, f"{folder}/{stem}.md", "candidate brief")
        if item:
            yield item[0]


def catalog(root: Path, *, queue=None) -> Catalog:
    """QUEUE is the application's reader of the queue, such as `queue_reader.history`. Reports need none."""
    flat = set(files(root, BASE))
    counts = _inventory(root, sorted(flat))  # a set has another order in each process
    notes = []
    entries = queue(root, counts, notes) if queue else None
    if entries is None:
        notes.append("Factory reader unavailable. Showing documents without queue attribution.")
        entries = {}
    by_pin = {e.admission.sha256: e.card for e in entries.values()}
    source, links = _links(root)
    reports = []
    for name in sorted(flat):
        if not name.endswith("-results.md"):
            continue
        item = read(root, f"{BASE}/{name}", "report")
        if item:
            reports.append((name.removesuffix("-results.md"), *item))
    # A copy is no reason to pick one of two paths. Keep both reports independently visible.
    occurrences = Counter(s.sha256 for _, s, _ in reports)
    order = {pin: i for i, pin in enumerate(links)}
    reports.sort(key=lambda r: order.get(r[1].sha256, len(order)))
    cards = []
    linked = set()
    for stem, report, raw in reports:
        title, summary, stop = _report(raw, stem)
        link = links.get(report.sha256) if occurrences[report.sha256] == 1 else None
        contributing = []
        if link:
            contributing = [by_pin[pin] for pin in link["admissions"] if pin in by_pin]
        if contributing:
            for card in contributing:
                if card.id not in linked:
                    linked.add(card.id)
                    card.title, card.summary, card.kind = title, summary, link["kind"]
                    if len(contributing) > 1:
                        card.title += " · shared report"
                    card.sources[:0] = [report, source]
                    if stop and stop != summary:
                        card.details.append("Stopping point · " + stop)
                    cards.append(card)
                else:
                    card.sources.append(report)
                for other in contributing:
                    if other is not card:
                        card.details.append(f"Shared report with {other.id}.")
        else:
            sources = [report, *_candidates(root, stem, flat)]
            if link:
                sources.append(source)
            details = ["Report only. Execution attribution is unavailable."]
            if stop and stop != summary:
                details.append("Stopping point · " + stop)
            cards.append(Card("report:" + stem, title, link["kind"] if link else "report", summary, sources, details))

    cards.extend(e.card for name, e in entries.items() if name not in linked)
    # Phase documents can exist without any surviving queue record.
    covered = {s.path for c in cards for s in c.sources}
    for name in sorted(flat):
        path = f"{BASE}/{name}"
        if not name.endswith(".md") or name.endswith("-results.md") or path in covered:
            continue
        role = "setup" if name.endswith("-setup.md") else "generation" if name.endswith("-generation.md") else "document"
        item = read(root, path, role)
        if item:
            cards.append(Card("file:" + name[:-3], name, role, "Historical material without an assigned run.", [item[0]]))

    counts.update(readableReports=len(reports), linkedEntries=len(linked))
    notes += [f"{len(reports)} readable reports · {len(linked)} linked queue entries · "
              f"{counts.get('phaseRuns', 0)} named phase runs.",
              "Visible files only. A report can cover several entries. Phase records alone cannot establish completion."]
    return Catalog(cards, notes, counts)


def compare(root: Path, left: str, right: str, *, queue=None) -> Comparison:
    if left == right:
        raise ValueError("choose two different review IDs")
    if {left, right} == {sweeps.EARLIER, sweeps.FOLLOWUP}:
        return sweeps.compare(root, left, right)
    index = {c.id: c for c in catalog(root, queue=queue).cards}
    if left not in index or right not in index:
        raise ValueError("unknown ID in this view")
    pair = index[left], index[right]
    details = [f"{c.id} · {c.summary}" for c in pair]
    for card in pair:
        if card.phases:
            details.append(f"{card.id} records " + ", ".join(p.run for p in card.phases) + ".")
    if {s.sha256 for s in pair[0].sources if s.role == "report"} & {
            s.sha256 for s in pair[1].sources if s.role == "report"}:
        details.append("Both entries cite the same report.")
    details.append("Side-by-side records only. No shared question or change in verdict is inferred.")
    sources = [s for c in pair for s in c.sources]
    sources.extend(s for c in pair for phase in c.phases for s in phase.sources)
    return Comparison("Recorded scope", details, list(dict.fromkeys(sources)))
