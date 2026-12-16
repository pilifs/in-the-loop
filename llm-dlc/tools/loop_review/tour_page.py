"""One offline entry point for the reader's four self-contained reviews."""
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
import re


def render(entries, *, preview=None):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    option = context = ""
    style = STYLE
    if preview is not None:
        option = " --progress"
        style += "#home #signed{display:block;width:fit-content;padding:10px;color:#006d65}"
        context = f"""<p>The last two commands use the same numbered, signed import.</p>
<a id="signed" download="stall-preview.json" href="data:application/json;base64,{b64encode(preview).decode()}">Save stall-preview.json ↓</a>
<p>Import SHA-256 · {sha256(preview).hexdigest()}</p>"""
    styles, scripts = [integrity(style)], [integrity(SCRIPT)]
    cards, checks, pages = [], [], {}
    for i, item in enumerate(entries, 1):
        key, page = item["key"], item["html"]
        if key in pages or not re.fullmatch("[a-z]+", key) or sha256(page.encode()).hexdigest() != item["sha256"]:
            raise ValueError("invalid tour chapter or digest")
        pages[key] = page
        # srcdoc inherits this policy in addition to its own. Allow only the exact chapter scripts and styles.
        for tag, hashes in (("style", styles), ("script", scripts)):
            content, = re.findall(f"<{tag}>(.*?)</{tag}>", page, re.DOTALL)
            hashes.append(integrity(content))
        title = escape(item["title"])
        cards.append(f"""<a href="#{key}" id="open-{key}">
<small><b>0{i}</b>{escape(item['kind'])}<span aria-hidden="true">→</span></small>
<h2>{title}</h2><strong>{escape(item['lead'])}</strong><p>{escape(item['description'])}</p></a>""")
        checks.append(f"""<h3>{title}</h3><code>{escape(item['command'])}</code>
<p>HTML SHA-256 · {item['sha256']}</p>""")
    payload = json.dumps(pages, separators=(",", ":")).replace("<", r"\u003c")
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {' '.join(styles)}; script-src {' '.join(scripts)}")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Review the proof factory · In the Loop</title><style>{style}</style></head>
<body><main id="home">
<header><div class="wrap"><strong>In the Loop</strong>Offline review</div></header>
<div class="wrap"><h1>Where does the evidence stop?</h1>
<p>Try a change to the Java proof factory. Follow the first decision it changes and see which observations still hold.
Everything runs in this file. No jobs or model calls start.</p>
<noscript>Open with JavaScript enabled to explore the examples.</noscript>
<nav aria-label="Reviews">{''.join(cards)}</nav>
<details id="verify"><summary>Reproduce all four reviews</summary>
<p>Check this file with a trusted copy of the same reader before opening it. Use Python 3.11 or later with cryptography 40 or later.</p>
<code>python3 -I reader.pyz tour{option} --verify tour.html</code>{context}
<p>To rebuild one page, use its command and compare the saved HTML digest.</p>{''.join(checks)}</details>
</div></main>
<section id="viewer" hidden><nav id="controls" aria-label="Review navigation">
<a id="back" href="#home">← All reviews</a><strong id="current" aria-live="polite"></strong>
<a id="previous" aria-label="Previous review">←</a><a id="next" aria-label="Next review">→</a>
</nav></section>
<script type="application/json" id="pages">{payload}</script><script>{SCRIPT}</script></body></html>"""


STYLE = """
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:#f5f7f6;color:#152f32;font:16px/1.48 system-ui,sans-serif}
.wrap{width:min(100% - 32px,980px);margin:auto}
header{background:#103437;color:#fff;font-size:14px}
header .wrap,#controls,small{display:flex;align-items:center;gap:12px}
header .wrap{height:56px;justify-content:space-between}
header strong{font-size:18px}
h1,h2{letter-spacing:-.035em;line-height:1.15}
h1{font-size:clamp(32px,5vw,48px);margin:1em 0 12px}
h2{font-size:25px;margin:14px 0 8px}
h3{font-size:17px;margin-bottom:6px}
p{margin:0;color:#51686b;max-width:78ch}
a,summary{color:#006d65;font-weight:600;text-decoration:none;cursor:pointer}
a:hover,a:focus-visible,summary:focus-visible{outline:2px solid #007169;outline-offset:2px}
#home nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(360px,100%),1fr));gap:16px;margin:26px 0}
#home a{background:white;border:1px solid #d6e0df;border-radius:13px;padding:clamp(18px,3vw,25px);color:inherit;font-weight:400}
#home a p{margin-top:6px;font-size:15px}
small{font-weight:600;color:#006d65}
small b{border-radius:50%;background:#dcf4ee;padding:6px 8px;font-variant-numeric:tabular-nums}
small span{margin-left:auto;font-size:21px}
details{padding:16px 0 44px;border-top:1px solid #d6e0df;overflow-wrap:anywhere}
details p{font-size:14px;margin:12px 0}
code{display:block;color:#eafbf8;background:#152f32;border-radius:8px;padding:12px;user-select:all}
#viewer{height:100vh;height:100dvh;display:flex;flex-direction:column}
#controls{font-size:14px;padding:4px 12px;background:#e0f3ee;gap:6px}
#controls a{padding:9px 12px;white-space:nowrap}
#controls a:not(#back){font-size:18px;padding:6px 14px;background:white;border-radius:8px}
#current{margin:auto;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
iframe{width:100%;flex:1;border:0;min-height:0}
@media(max-width:550px){#controls{padding:4px}#controls a{padding-inline:6px}#current{font-size:13px}}
"""


SCRIPT = """
"use strict";
const el=id=>document.getElementById(id), pages=JSON.parse(el("pages").textContent), keys=Object.keys(pages);
const viewer=el("viewer"), title=document.title;
let active;
function show(){
  const key=location.hash.slice(1), i=keys.indexOf(key), total=keys.length;
  el("home").hidden=i>=0;
  viewer.hidden=i<0;
  if(active)active.hidden=true;
  if(i<0){
    document.title=title;
    if(active)el(active.id.replace("frame-","open-")).focus();
    return;
  }
  const label=el("open-"+key).querySelector("h2").textContent;
  el("current").textContent=(i+1)+" / "+total+" · "+label;
  document.title=label+" · In the Loop";
  el("previous").href="#"+keys[(i+total-1)%total];
  el("next").href="#"+keys[(i+1)%total];
  active=el("frame-"+key);
  if(!active){
    active=document.createElement("iframe");
    active.id="frame-"+key;
    active.title=label;
    active.sandbox="allow-scripts allow-downloads";
    active.srcdoc=pages[key];
    viewer.append(active);
  }
  active.hidden=false;
  el("back").focus();
}
addEventListener("hashchange",show);
show();
"""
