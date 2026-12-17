"""Frame an offline review with one stylesheet, one program and inert JSON.

The body, program and CSS are trusted templates. Observations belong in
data. Preserve the original spacing and element IDs of pinned documents.
"""
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
import re

from . import encode


def _integrity(text):
    return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"


def _policy(style, script, chapters):
    styles, scripts = [_integrity(style)], [_integrity(script)]
    # A srcdoc chapter inherits the parent's restrictions as well as its
    # own. Use only freshly generated chapters, never a received page.
    for chapter in chapters:
        for tag, hashes in (("style", styles), ("script", scripts)):
            content, = re.findall(f"<{tag}>(.*?)</{tag}>", chapter, re.DOTALL)
            hashes.append(_integrity(content))
    return ("default-src 'none'; base-uri 'none'; form-action 'none'; "
            f"style-src {' '.join(styles)}; script-src {' '.join(scripts)}")


def inert(payload: bytes):
    """Keep even a closing script tag inside the JSON data element."""
    return payload.replace(b"<", br"\u003c")


def recover(payload: bytes):
    """Reverse inert() on canonical JSON, preserving literal escape text."""
    if br"\\u003c" in payload:
        # Runs of backslashes can encode a literal backslash followed by
        # the characters u003c. Let the JSON codec distinguish them.
        decoded = encode(json.loads(payload))
        if inert(decoded) != payload:
            raise ValueError("noncanonical embedded JSON")
        return decoded
    if b"<" in payload:
        raise ValueError("unexpected markup in embedded JSON")
    return payload.replace(br"\u003c", b"<")


def render(title, body, data, style, script, *, element="report", runner=False):
    if element == "pages":
        # Chapter order is navigation order and part of the tour digest.
        payload = json.dumps(data, separators=(",", ":"), allow_nan=False).encode("ascii")
        attributes = 'type="application/json" id="pages"'
        chapters = data.values()
    else:
        payload = encode(data)
        attributes = f'id="{escape(element)}" type="application/json"'
        chapters = ()
    payload = inert(payload).decode("ascii")
    policy = _policy(style, script, chapters)
    # The original runner report puts its tags on separate lines.
    line, gap = ("\n", "") if runner else ("", "\n")
    head = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">{line}<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · In the Loop</title>{line}<style>{style}</style></head>{gap}"""
    return (f"{head}<body>{body}<script {attributes}>{payload}</script>{line}"
            f"<script>{script}</script></body></html>{line}")


def review(title, main, data, style, script, *, element="report", label="Private review",
           revision="rev", notice="This local file needs JavaScript to display the comparisons."):
    header = (f'<header><div class="wrap bar"><strong>In the Loop</strong> {escape(label)} '
              f'<code id="{escape(revision)}"></code></div></header>\n')
    if notice:
        header += f"<noscript>{escape(notice)}</noscript>\n"
    return render(title, header + main, data, style, script, element=element)


STYLE = """
* {box-sizing:border-box}
body {margin:0;background:#f5f7f6;color:#152f32;font:15px/1.45 system-ui,sans-serif;--edge:#d6e0df;--teal:#006d65;--muted:#51686b}
code,h2 {font:13px/1.5 ui-monospace,monospace;overflow-wrap:anywhere}
button,input {color:inherit;font:inherit;border:1px solid var(--edge);border-radius:7px;background:white;padding:8px 12px}
button {cursor:pointer;font-weight:600;font-size:13px}
button:hover:enabled {background:#edf6f4}
button:disabled {cursor:default;color:#788989;background:transparent}
:focus-visible {outline:3px solid #1480cf;outline-offset:2px}
.wrap {width:min(1190px,94%);margin:auto}
header {background:#0f3236;color:white}
.bar,.line,.headline,.toolbar,.toolbar div,#rules {display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.bar {min-height:56px;font-size:14px;color:#c4dedc}
.bar strong {color:white;font-size:17px;margin-right:8px}
.bar svg {color:#65d8b2}
.bar code {margin-left:auto}
.line,.headline,.toolbar {justify-content:space-between}
.headline {margin:24px 0 10px}
h1 {margin:0;font-size:clamp(24px,3vw,34px);letter-spacing:-.04em}
#rules {gap:4px 20px;font-size:14px}
#rules b {color:var(--teal)}
#intent span {display:block}
#coverage,p,dt,.pager,small {color:var(--muted)}
p {margin:6px 0 14px;font-size:14px;overflow-wrap:anywhere}
#trust {margin-bottom:14px;font-size:13px;color:var(--muted);overflow-wrap:anywhere}
#trust button {font-size:13px;padding:4px 8px;margin-right:8px}
#witness,#journal,#combination,#repair,#implementation {background:white;border:1px solid var(--edge);border-left:4px solid var(--tone);border-radius:10px;padding:12px 16px;margin:12px 0}
#witness strong,#journal strong,#combination strong,#repair strong,#implementation strong {color:var(--tone)}
#witness p,#journal p,#combination p,#repair p,#implementation p {margin:4px 0;overflow-wrap:anywhere}
#repair select {max-width:100%;color:inherit;background:white;font:13px system-ui,sans-serif;padding:6px;border:1px solid var(--edge);border-radius:6px}
#repair .decision {background:var(--tint);border-radius:7px;padding:10px 14px;margin:8px 0}
#repair .answers {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px;margin-top:6px}
#repair .answers b {display:block;font-size:clamp(16px,2vw,22px);font-weight:600;overflow-wrap:anywhere}
#repair .answers div:last-child b {color:var(--tone)}
#repair details {padding-top:8px;margin-top:10px}
#combination {background:var(--tint)}
#combination button {color:var(--tone)}
#combination details {margin-top:10px;padding-top:8px}
#witness .line {margin:5px 0;justify-content:flex-start;font-size:14px}
#witness button {padding:5px 8px}
#witness button[aria-pressed=true] {background:#0f4847;color:white}
#witness .attempt {gap:5px 12px;align-items:baseline;border-top:1px solid var(--edge);padding-top:6px}
#witness .attempt code {font-size:12px;color:var(--muted)}
#witness details,#implementation details {margin-top:10px;padding-top:8px}
#implementation .notice {margin:8px 0}
.patch {overflow:auto;max-height:19rem;border:1px solid var(--edge);border-radius:6px;margin:8px 0}
.patch code {display:block;white-space:pre-wrap;tab-size:4;padding:1px 10px;min-height:1.5em}
.patch .added {background:#def5e6;color:#0a5233}
.patch .removed {background:#ffe9e2;color:#863120}
.patch .file {background:#eaf0f2;color:#254b55;font-weight:600}
.patch .range {background:#edf4ff;color:#315697}
#conflicts {background:white;border:1px solid var(--edge);margin:12px 0;padding:14px;overflow-wrap:anywhere}
#conflicts strong {font-size:16px}
#conflicts button {margin:2px 8px 6px 0;text-align:left}
#edit {background:#e6f2ef;border:1px solid #c7e3da;padding:12px 16px;margin:12px 0;border-radius:10px}
#edit p {margin:6px 0 0}
#edit button,.actions button {padding:6px 10px}
.actions {display:flex;gap:6px;flex-wrap:wrap}
article .actions {margin:10px 0}
#exceptions:not(:empty) {margin-top:8px}
#exceptions button {color:#17483f;border:1px solid #afcfc5}
#save:enabled {background:#006d65;color:white}
.notice.flag {color:#8b4018;background:#fff2de}
#totals {display:grid;grid-template-columns:repeat(5,1fr);gap:10px}
#totals button {padding:10px 16px;text-align:left;overflow-wrap:anywhere}
#totals strong {font-size:26px;font-weight:650;display:block;letter-spacing:-.03em}
#totals span:before {content:"";display:inline-block;width:8px;height:8px;border-radius:100%;background:var(--tone);margin-right:7px}
.preserved {--tone:#08695b;--tint:#e0f4ef}
.intended {--tone:#2355a6;--tint:#e6efff}
.unexpected,.alert {--tone:#a13711;--tint:#ffede3}
.unknown {--tone:#59616a;--tint:#e9eef2}
#totals button[aria-pressed=true],.toolbar button[aria-pressed=true] {border-color:#0f4847;background:#0f4847;color:white}
#totals button[aria-pressed=true] span:before {background:#65d8b2}
.toolbar {margin:14px 0;gap:8px}
.toolbar div {gap:6px}
.toolbar button {color:var(--teal)}
.toolbar button:disabled {color:var(--muted);font-weight:400}
.review {display:grid;grid-template-columns:minmax(0,37%) minmax(0,1fr);gap:16px;align-items:start}
#catalog,article {border:1px solid var(--edge);background:white;border-radius:12px;padding:16px;min-width:0}
input {width:100%}
.pager {padding:10px 0;font-size:13px}
.pager button {padding:4px 10px;font-size:16px}
#list {position:relative;max-height:60vh;overflow:auto;padding:4px;scrollbar-width:thin}
#list button {display:block;width:100%;text-align:left;border:0;border-top:1px solid #e9eeee;border-radius:0;padding:12px 10px}
#list code {display:block;font-size:12px;margin:6px 0 0}
#list [aria-pressed=true] {background:#e8f5f2;box-shadow:inset 4px 0 var(--teal)}
#list small {font-size:12px;font-weight:500;overflow-wrap:anywhere}
.tag {display:inline-block;font-size:12px;font-weight:650;padding:3px 8px;background:var(--tint);color:var(--tone);border-radius:5px}
article {padding:22px;overflow-wrap:anywhere}
h2 {margin:8px 0 0;font-size:16px;font-weight:600}
.notice {padding:10px 12px;background:var(--tint,#f1f5f4);color:var(--tone,#365553);border-radius:6px;font-size:14px;margin-top:10px}
table {border-collapse:collapse;width:100%;font-size:14px;margin:16px 0 8px}
td,th {border-bottom:1px solid var(--edge);padding:9px 6px;font-variant-numeric:tabular-nums;text-align:right}
th {font-weight:600;font-size:13px}
th:first-child {text-align:left}
td:nth-child(3) {color:var(--teal);font-weight:600}
tr.alert {background:var(--tint);color:var(--tone)}
details {border-top:1px solid var(--edge);margin-top:16px;padding-top:12px}
summary {font-size:14px;font-weight:600;cursor:pointer}
dl {display:grid;grid-template-columns:minmax(105px,24%) 1fr;gap:7px 12px;font-size:14px;overflow-wrap:anywhere}
dd {margin:0}
.source {display:block;margin:8px 0;padding:10px;border-radius:6px;background:#f3f6f6}
.source small {display:block;font-size:12px;margin-top:4px}
main {padding-bottom:36px}
@media(max-width:920px) {
  th,td {font-size:12px;padding:7px 3px}
  article {padding:14px}
}
@media(max-width:780px) {
  .review {grid-template-columns:1fr}
  #list {max-height:210px}
  .headline {gap:0;margin-top:12px}
  #totals {grid-template-columns:repeat(3,1fr);gap:5px}
  #totals button {padding:6px;font-size:12px}
  #totals strong {font-size:21px}
  .bar span {display:none}
  article,#catalog {padding:12px}
  th,td {font-size:12px;padding:7px 3px}
  #flags button {padding:7px 8px}
}
"""
