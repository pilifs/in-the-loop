"""Render an offline review. The adapter supplies plain text and visible source locators."""
from __future__ import annotations

from base64 import b64encode
from hashlib import sha256
from html import escape
from pathlib import Path
import sys
import re

from run_review import Card, Comparison, Phase, Source, regular


# Standalone adapters use flat imports. Keep the package spelling identical.
if __name__ == "projects.run_html":
    sys.modules["run_html"] = sys.modules[__name__]
elif __name__ == "run_html" and Path(__file__).parent.name == "projects":
    sys.modules["projects.run_html"] = sys.modules[__name__]


def _link(root: Path, source: Source, label: str) -> str:
    # Line numbers locate records in the original file. Link to that file only.
    path = re.sub(r"(?<=\.jsonl):[1-9][0-9]*$", "", source.path)
    if not regular(root, path):
        return ""
    url = escape((root / path).as_uri())
    return f'<a href="{url}" target="_blank" rel="noreferrer">{escape(label)}</a>'


def _sources(root: Path, sources: list[Source]) -> str:
    if not sources:
        return ""
    items = []
    for source in sources:
        link = _link(root, source, source.path)
        if link:
            items.append(f'<li><b>{escape(source.role)}</b> · {link}'
                         f'<code>SHA-256 {escape(source.sha256)}</code></li>')
        else:
            items.append('<li>Source unavailable</li>')
    return (f'<details class="sources"><summary>{len(items)} source{"s" if len(items) != 1 else ""}</summary>'
            f'<ol>{"".join(items)}</ol></details>')


def _phase(root: Path, phase: Phase) -> str:
    starts = f'{phase.starts} start record{"s" if phase.starts != 1 else ""}' if phase.starts else "No start recorded"
    if phase.returns:
        starts += f' · {phase.returns} round return{"s" if phase.returns != 1 else ""}'
    return (f'<li data-phase="{escape(phase.phase)}"><b>{escape(phase.phase)}</b> · '
            f'<code>{escape(phase.run)}</code><br>Entry <code>{escape(phase.entry)}</code> · {escape(starts)}'
            f'{_sources(root, phase.sources)}</li>')


def _card(root: Path, card: Card) -> str:
    report = next((s for s in card.sources if s.role == "report"), None)
    link = _link(root, report, "Read report ↗") if report else ""
    extra = ""
    if card.details:
        lines = "".join(f'<li>{escape(d)}</li>' for d in card.details)
        extra = f'<details><summary>Details</summary><ul>{lines}</ul></details>'
    if card.phases:
        phases = "".join(_phase(root, p) for p in card.phases)
        extra += (f'<details class="phases"><summary>Phases · {len(card.phases)}</summary>'
                  f'<ol>{phases}</ol></details>')
    return f"""<article data-kind="{escape(card.kind)}">
<div class="label"><small>{escape(card.kind)}</small><code>{escape(card.id)}</code></div>
<h2>{escape(card.title)}</h2>
<p>{escape(card.summary)}</p>
<div class="actions">{link}{extra}{_sources(root, card.sources)}</div>
</article>"""


def _comparison(root: Path, comparison: Comparison) -> str:
    state = "Comparison" if comparison.complete else "Partial comparison"
    # Leading labelled observations are easiest to compare side by side.
    items = []
    for line in comparison.details:
        label, separator, text = line.partition(" · ")
        if not separator:
            break
        items.append(f'<li><strong>{escape(label)}</strong>{escape(text)}</li>')
    grid = f'<ol class="observations">{"".join(items)}</ol>' if items else ""
    notes = "".join(f'<p>{escape(line)}</p>' for line in comparison.details[len(items):])
    return f"""<section>
<small>{state}</small>
<h2>{escape(comparison.title)}</h2>
{grid}{notes}
{_sources(root, comparison.sources)}
</section>"""


def _filter(name: str, values: set[str]) -> str:
    if not values:
        return ""
    options = "".join(f'<option>{escape(v)}</option>' for v in sorted(values))
    return (f'<select id="{name}" aria-label="Filter by {name}">'
            f'<option value="">All {name}s</option>{options}</select>')


def _hash(text: str) -> str:
    return b64encode(sha256(text.encode()).digest()).decode()


def render(root: Path, loop: str, cards: list[Card], comparison: Comparison | None, notes: list[str]) -> str:
    """Produce a self-contained snapshot with optional in-page filtering."""
    root = root.absolute()
    title = escape(loop.replace("-", " ").capitalize())
    scope = "".join(f'<p>{escape(note)}</p>' for note in notes)
    kinds = _filter("kind", {c.kind for c in cards})
    phases = _filter("phase", {p.phase for c in cards for p in c.phases})
    body = "\n".join(_card(root, card) for card in cards)
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
style-src 'sha256-{_hash(STYLE)}'; script-src 'sha256-{_hash(SCRIPT)}'">
<title>{title} · Run review</title>
<style>{STYLE}</style>
</head><body><main>
<header><strong>itl &nbsp; / &nbsp; Run review</strong><small>Private snapshot</small></header>
<h1>{title}</h1>
{_comparison(root, comparison) if comparison else ""}
<div class="scope">{scope}</div>
<form hidden role="search">
<input type="search" aria-label="Search records" placeholder="Search by title, ID or phase">
{kinds}{phases}<button type="reset">Clear</button>
</form>
<p id="count" role="status">{len(cards)} records</p>
{body}
<footer>Links open local files. Their contents may have changed since this snapshot was made.</footer>
</main><script>{SCRIPT}</script></body></html>
"""


# The script handles only filtering. All records and sources work without JavaScript.
SCRIPT = """
const form = document.querySelector('form');
const search = form.querySelector('input');
const kind = document.getElementById('kind');
const phase = document.getElementById('phase');
const rows = Array.from(document.querySelectorAll('article'), el => ({
  el,
  // A short issue number would otherwise match unrelated source digests.
  text: Array.from(el.querySelectorAll('.label > *, h2, p, ul > li, [data-phase] > b, [data-phase] > code'),
                   item => item.textContent).join(' ').toLowerCase(),
  phases: Array.from(el.querySelectorAll('[data-phase]'), item => item.dataset.phase),
}));
function filter() {
  const query = search.value.trim().toLowerCase();
  let shown = 0;
  for (const {el, text, phases} of rows) {
    el.hidden = (kind?.value && kind.value !== el.dataset.kind) ||
                (phase?.value && !phases.includes(phase.value)) || !text.includes(query);
    if (!el.hidden) shown++;
  }
  document.getElementById('count').textContent = shown + ' of ' + rows.length + ' records';
}
form.addEventListener('input', filter);
form.addEventListener('submit', event => event.preventDefault());
form.addEventListener('reset', () => requestAnimationFrame(filter));
form.hidden = !rows.length;
filter();
"""


STYLE = """
* { box-sizing:border-box }
body { color:#183239; background:#fcfbf7; margin:0; font:16px/1.5 system-ui,sans-serif }
main { max-width:1050px; padding:24px 5% 60px; margin:auto; overflow-wrap:anywhere }
header,.label,form,.actions { display:flex; flex-wrap:wrap; gap:8px 16px; align-items:baseline }
header { justify-content:space-between; border-bottom:1px solid #becfc9; padding-bottom:16px }
header strong { font:700 21px Georgia,serif }
small { font:600 12px/1.5 monospace; text-transform:uppercase; letter-spacing:1px; color:#316359 }
h1,section h2 { font:normal clamp(34px,5vw,46px)/1.15 Georgia,serif; letter-spacing:-1px; margin:24px 0 16px }
h2 { font-size:19px; line-height:1.3; margin:6px 0 }
p { margin:4px 0 10px }
section { background:#edf4ef; border:1px solid #c5d8ce; border-radius:10px; padding:20px 24px; margin-bottom:20px }
section h2 { font-size:29px; margin:6px 0 18px }
ol,ul { margin:8px 0; padding-left:22px }
li { margin:6px 0; font-size:15px }
.observations { display:grid; gap:16px; padding:0; list-style:none; grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr)) }
.observations li { border-top:2px solid #9abdae; margin:0; padding:8px 0 }
.observations strong { display:block; margin-bottom:4px }
section p { font-size:15px }
form { gap:8px; margin:22px 0 12px }
[hidden] { display:none }
input,select,button { border:1px solid #adc1b8; border-radius:6px; padding:10px; font:inherit; background:white; color:inherit; max-width:100% }
input { flex:1 1 240px; min-width:0 }
select,button,summary { cursor:pointer }
#count,.scope,footer { font-size:14px; color:#42605d }
article,footer { border-top:1px solid #cfdbd4; padding:18px 0 }
article p { color:#394f56 }
code { font:13px/1.5 monospace; color:#425e65 }
summary,a { color:#006450; font-size:14px; font-weight:600; text-underline-offset:4px }
summary:hover,a:hover,button:hover { color:#7d3e09 }
.actions > details[open] { width:100% }
details > summary { width:fit-content }
.sources ol { max-height:18rem; overflow:auto; padding:0; list-style:none }
.sources li { padding:8px 10px; background:#ffffffb0; border-left:2px solid #b9cfc7 }
.sources code { display:block }
@media(max-width:794px) {
  .observations { grid-template-columns:1fr }
}
@media(max-width:620px) {
  input { flex-basis:100% }
  section { padding:16px }
  .label { display:block }
  .label code { display:block }
}
"""
