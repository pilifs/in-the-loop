"""Turn authored text and reviewed settings into a definition. No queue edits or delivery."""
import re

from factory.briefs import durable_brief as db
from factory.briefs import queue_settings as settings
from factory.briefs.queue_settings import Problem


def front_matter(text: str) -> dict:
    """A brief's own settings: `durable-brief/v1` specification, or legacy `queue.KEY: VALUE` lines in a `---` block at its very top."""
    if db.is_durable_text(text):
        return db.extract_flat_settings(db.parse(text, strict=True)["definition"])
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*\n", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        k = re.match(r"\s*queue\.([A-Za-z]+)\s*:\s*(.*?)\s*$", line)
        if k and k.groups() != settings.NO_GENERATION:
            out[k.group(1)] = k.group(2)
    return out


def parse(text, read_settings=front_matter):
    """Consume queue directives only. Preserve unrelated front matter."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if db.is_durable_text(text):
        raise Problem("this is a durable record. Queue it with `brief_queue.py add FILE`, which keeps its identity")
    over = read_settings(text)
    if re.match(r"---[ \t]*\n", text):
        front = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
        if not front:
            raise Problem("incomplete front matter")
        kept, keys = [], []
        for line in front[1].splitlines():
            if not line.lstrip().startswith("queue."):
                kept.append(line)
                continue
            key, _, value = (part.strip() for part in line.strip()[6:].partition(":"))
            if (key, value) == settings.NO_GENERATION:
                continue
            if key not in over or key in keys:
                raise Problem(f"duplicate or malformed setting {key}")
            keys.append(key)
        text = ("---\n" + "\n".join(kept) + "\n---\n" if any(l.strip() for l in kept) else "") + text[front.end():]
    if not text.strip() or "\0" in text:
        raise Problem("provide nonempty Markdown instructions without null bytes")
    return text, over


def build(root, data, name, body, own, overrides, placement_info, artifacts, *, source, pull_requests, actor, reason):
    """Resolve defaults and origins on a copy. Intake supplies the selected files and actor."""
    own = {**own, **overrides}
    guess = "pull-requests" if pull_requests(body) else "product"
    settings.checked(own, root=root, source=source)
    seed = {"name": name, "kind": guess, "settingsBy": "kind", "settings": own}
    flat, origins = settings.resolved(data, seed)
    for key in own:
        label = "review override" if key in overrides else "front matter"
        if origins.get(key) == "entry":
            origins[key] = label
        elif origins.get(key) == "opposing family (entry)":
            origins[key] = f"opposing family ({label})"
    if own.get("kind", "auto") == "auto":
        origins["kind"] = "inferred from content"
    review = {name: ("auto" if origins[k].startswith("opposing family") else flat[k])
              for name, k in (("model", "review"), ("client", "reviewClient"), ("effort", "reviewEffort"))}
    return db.build(brief_id=name, body=body, flat_settings=flat, origins=origins, root=root,
                    raw_review=review, placement=placement_info, artifacts=artifacts,
                    actor=actor, reason=reason or "Interactive intake")
