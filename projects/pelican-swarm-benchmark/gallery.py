"""Write a private offline bookshelf and machine comparison from Pelican run directories."""
from argparse import ArgumentParser
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import quote

import panel


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; base-uri 'none'">
<title>Pelican Swarm · Bookshelf</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:24px clamp(16px,4vw,60px) 56px;max-width:1480px;
 background:#f6efe1;color:#142f40;font:16px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
header,footer{display:flex;justify-content:space-between;flex-wrap:wrap;align-items:center;gap:10px}
header{border-bottom:1px solid #d8cfc1;padding-bottom:16px;font:bold 22px Georgia,serif}
small{font:700 11px system-ui,sans-serif;text-transform:uppercase;letter-spacing:.13em;color:#ad3b29}
h1,h2,h3{font:normal clamp(38px,5vw,68px)/1.05 Georgia,serif;letter-spacing:-.04em;margin:28px 0 10px}
h2{font-size:34px;margin-top:42px}h3{font-size:26px;margin:8px 0}
p{margin:6px 0 20px;color:#415960;font-size:15px}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:22px}
article,.scroll{background:#fffaf0;border:1px solid #d8cfc1;border-radius:14px;overflow:auto}
article{display:flex;flex-direction:column;min-width:0;padding:14px;overflow-wrap:anywhere}
img{width:100%;aspect-ratio:1.6;display:block;border-radius:6px;margin-bottom:16px;box-shadow:0 4px 8px #142f4020}
footer{margin-top:auto}a{color:#19596a;font-size:14px;font-weight:650;text-underline-offset:3px}
footer a:first-child{background:#142f40;border-radius:7px;padding:8px 14px;color:white;text-decoration:none}
a:hover{text-decoration:underline}a:focus-visible{outline:3px solid #b84834;outline-offset:2px}
table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap}th,td{text-align:right;padding:12px}
th{color:#415960;font-size:12px}tr+tr{border-top:1px solid #e8dfcf}tr>*:first-child{text-align:left}
strong{color:#14716e}.rss{color:#ad3b29}svg{display:block;background:#f3ebde;border-radius:5px}
meter{display:block;width:100%;accent-color:#14716e}article table{margin-top:12px}
</style><header>Pelican Swarm <small>Private studio report</small></header>"""


def text(value):
    return escape(str(value))


def card(path, run, title, base):
    link = "./" + quote(os.path.relpath(path, base))
    viewer = link + "/viewer.html"
    return f"""<article><a href="{viewer}"><img src="{link}/submission/01.svg" alt="Read {text(title)}"></a>
    <small>{text(run['profile'])} · {text(run['workflow'])} · {int(run['agents']):,} agent{'s' if run['agents'] != 1 else ''}</small>
    <h3>{text(title)}</h3><p>{text(path.name)} · {text(run['vehicle'])} · start {int(run['start'])}</p>
    <footer><a href="{viewer}">Read &amp; swap cover →</a><a href="{link}/submission/book.pdf">Open PDF</a></footer></article>"""


def performance(path, run):
    name = f"<td><b>{text(path.name)}</b><br>{text(run['status'])}</td>"
    if not (path / "resources.json").exists():
        return f'<tr>{name}<td colspan="8">No final measurement</td></tr>'
    stats = json.loads((path / "resources.json").read_bytes())
    wall = stats["seconds"]
    workers = int(run["workers"])
    rss = max(1, stats["peak_rss_bytes"])
    events = path / "events.jsonl"
    ok = sum(json.loads(line)["ok"] is True for line in events.read_bytes().splitlines()) if events.exists() else 0
    samples = [json.loads(line) for line in (path / "samples.jsonl").read_bytes().splitlines()]
    chart = '<svg width="208" height="48" viewBox="0 0 208 48" aria-label="Worker occupancy and memory over time">'
    for field, ceiling, color in (("calls_active", workers, "#14716e"), ("rss_bytes", rss, "#ad3b29")):
        points = " ".join(f"{207*s['seconds']/wall:.1f},{46-44*s[field]/ceiling:.1f}" for s in samples)
        chart += f'<polyline fill="none" stroke="{color}" stroke-width="1.8" points="{points}"/>'
    occupancy = 100 * stats["call_seconds"] / (wall * workers)
    return (f'<tr>{name}<td>{ok} / {int(stats["calls"])}</td><td>{wall:.1f}s</td><td>{60*ok/wall:.1f}</td>'
            f'<td>{int(stats["peak_calls"])} / {workers}</td><td>{occupancy:.0f}%'
            f'<meter max="100" value="{occupancy:.1f}"></meter></td><td>{stats["cpu_seconds"]/wall:.2f}</td>'
            f'<td>{rss / 2**20:,.0f}</td><td>{chart}</svg></td></tr>')


def comparison(path, run, titles):
    raw = (path / "results.json").read_bytes()
    if sha256(raw).hexdigest() != run["pins"]["results.json"]:
        raise ValueError("panel results lock mismatch")
    scores = json.loads(raw)["scores"]
    a, b = [text(titles.get(e["manifest_sha256"], e["profile"] + " " + e["workflow"]))
            for e in (run["entries"][k] for k in panel.SIDES)]
    rows = []
    for label, key in zip(("Keep", "Cover", "Other cover"), panel.TRIALS):
        r = scores[key]
        rows.append(f'<tr><td>{label}</td><td>{int(r["swarm"])}</td><td>{int(r["comparator"])}</td>'
                    f'<td>{int(r["neither"])}</td><td>{int(r["unfinished"])}</td><td>{int(r["assigned"])}</td></tr>')
    differences = run.get("exploratory_differences")
    warning = f'<p>Exploratory comparison. Differences in {text(", ".join(differences))}.</p>' if differences else ""
    return f"""<article><small>{text(path.name)} · {text(run['profile'])} judge</small>
    <h3>1. {a}<br>2. {b}</h3><strong>{scores['keep']['net_per_100']:+g} net keeps per 100 for book 1</strong>
    <table><tr><th>Trial</th><th>1</th><th>2</th><th>Neither</th><th>Missed</th><th>All</th></tr>
    {''.join(rows)}</table>{warning}</article>"""


def gallery(output, directories):
    if output.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("keep the private report outside the checkout")
    runs = {d.resolve(): json.loads((d / "run.json").read_bytes()) for d in directories}
    books, panels, titles = [], [], {}
    for path, run in runs.items():
        if run["workflow"] == "synthetic-panel":
            panels.append((path, run))
        elif run["status"] == "complete":
            _, source = panel.locked(path)
            titles[run["manifest_sha256"]] = source["title"]
            books.append(card(path, run, source["title"], output.parent.resolve()))
    failed = sum(r["status"] == "failed" for r in runs.values())
    page = [PAGE, "<h1>The bedtime bookshelf</h1>",
            f"<p>Books finished {len(books)} / {len(runs)-len(panels)} · Panels {len(panels)} · Failed runs {failed}</p>",
            "<section>", *books, "</section>"]
    if panels:
        page.extend(["<h2>Synthetic choices</h2><p>Models judged text and scene descriptions. Only book 1 "
                     "changes in the second cover test. Missed assignments count in the denominator.</p><section>"])
        page.extend(comparison(path, run, titles) for path, run in panels if (path / "results.json").exists())
        page.append("</section>")
    page.append("""<h2>Inside the press</h2><p>Compare successful calls per minute at different worker limits on like workloads.
    Each chart spans one run. <strong>Teal shows occupied worker slots</strong> and
    <strong class="rss">red shows RSS relative to that run’s peak</strong>.</p>
    <div class="scroll"><table><tr><th>Run</th><th>OK / calls</th><th>Wall</th><th>OK/min</th><th>Peak / slots</th>
    <th>Mean use</th><th>Mean cores</th><th>Peak MiB</th><th>Start → finish</th></tr>""")
    page.extend(performance(path, run) for path, run in runs.items())
    page.append("</table></div><p>Sampled RSS includes shared pages more than once and can miss short peaks.</p></html>")
    with os.fdopen(os.open(output, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "w") as file:
        file.write("\n".join(page))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("directories", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        gallery(args.output, args.directories)
    except (KeyError, ValueError, OSError) as error:
        parser.error(str(error))
    print(args.output)
