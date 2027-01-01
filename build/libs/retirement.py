"""The retirement register, also read as pinned data by the admission check."""
import re

REGISTER = "llm-dlc/retired.md"
STATUSES = ("planned", "retired")
FIELDS = ("Status", "What it was", "Replaced by", "Names", "Files", "Removed in")


class Problem(ValueError):
    pass


def entries(text: str) -> list[dict]:
    """The register's entries: each `###` heading under `## Entries`, with its `- **Field:** value` lines. A value
    runs on over the indented lines after it. `names` and `files` are the back-quoted words of those two fields."""
    _, found, body = text.partition("\n## Entries\n")
    if not found:
        raise Problem(f"{REGISTER} has no `## Entries` section")
    out = []
    for block in re.split(r"(?m)^### +", body)[1:]:
        head, _, rest = block.partition("\n")
        entry: dict = {"name": head.strip(), "fields": {}}
        key = None
        for line in rest.splitlines():
            if m := re.match(r"- \*\*([^*:]+):\*\* *(.*)$", line):
                key = m[1].strip()
                entry["fields"][key] = m[2].strip()
            elif key and line.startswith("  ") and line.strip():
                entry["fields"][key] += " " + line.strip()
            elif not line.strip() or line.startswith("#"):
                key = None
        entry["status"] = entry["fields"].get("Status", "")
        entry["names"] = [" ".join(n.split()) for n in re.findall(r"`([^`]+)`", entry["fields"].get("Names", "")) if n.strip()]
        entry["files"] = re.findall(r"`([^`]+)`", entry["fields"].get("Files", ""))
        out.append(entry)
    return out


def problems(found: list[dict]) -> list[str]:
    """What is wrong with the register's own form."""
    out, seen = [], set()
    for e in found:
        missing = [f for f in FIELDS if not e["fields"].get(f)]
        if missing:
            out.append(f"the entry {e['name']} lacks: {', '.join(missing)}")
        if e["status"] not in STATUSES:
            out.append(f"the entry {e['name']} has the status {e['status']!r}: one of {', '.join(STATUSES)}")
        if not e["names"]:
            out.append(f"the entry {e['name']} names nothing in back quotes under Names")
        for path in e["files"]:
            if "*" in path or "?" in path:
                out.append(f"the entry {e['name']} needs exact file or folder names in place of {path}")
        if e["status"] == "retired" and not re.search(r"`[k-z]{8,}`", e["fields"].get("Removed in", "")):
            out.append(f"the entry {e['name']} is retired and names no change under Removed in")
        if e["name"] in seen:
            out.append(f"two entries are called {e['name']}")
        seen.add(e["name"])
    return out
