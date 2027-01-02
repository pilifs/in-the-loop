"""A session's manifest written on two lines, merged: a freeze's publication acknowledgments reconciled with a
manifest that went on growing (reconcile), and two snapshots of one session taken in two workspaces (union)."""
import copy
import json
import re
import subprocess


MANIFEST = re.compile(r"^(?:llm-dlc/traces|changes/traces|traces)/([A-Za-z0-9_-]+)/manifest\.json$")
CUT_FACTS = ("cutId", "stream", "generation")


def publication_facts(rows):
    """Latest decision per qualified digest, with permanent withdrawal precedence."""
    out = {}
    for row in sorted(rows, key=lambda r: str(r.get("at") or "")):
        key = row["session"], row["digest"]
        if out.get(key, {}).get("disposition") == "withdrawn" and row["disposition"] != "withdrawn":
            continue
        out[key] = row
    return out


def public_locations(facts, tagged, log_url):
    """Resolve only positive publication receipts. A manifest address is historical metadata."""
    urls = {pair: log_url(*pair) for pair, row in tagged.items() if row["disposition"] == "public"}
    successors = {pair: row["as"].split(":", 1)[1] for pair, row in tagged.items() if row["disposition"] == "resealed"}
    for (sid, digest), fact in facts.items():
        pair = (sid, digest.split(":", 1)[1])
        successors.pop(pair, None)
        if fact["disposition"] == "public" and fact.get("url"):
            urls[pair] = fact["url"]
        else:
            urls.pop(pair, None)
            if fact["disposition"] == "resealed" and re.fullmatch(r"sha256:[0-9a-f]{64}", str(fact.get("as"))):
                successors[pair] = fact["as"].split(":", 1)[1]
    return urls, successors


def reconcile(base, left, right, expected_url):
    """A manifest one line froze and acknowledged the publication of (only URLs added to logs the base listed)
    while the other went on: the growing side with the acknowledged addresses. None when that is not what the
    sides are."""
    sid = base.get("session_id")
    if not sid or any(side.get("session_id") != sid for side in (left, right)):
        return None
    for frozen, active in ((left, right), (right, left)):
        if {k:v for k,v in base.items() if k != "logs"} != {k:v for k,v in frozen.items() if k != "logs"}:
            continue
        old, new = base.get("logs", {}), frozen.get("logs", {})
        if old.keys() != new.keys():
            continue
        merged = copy.deepcopy(active)
        kept = merged.setdefault("logs", {})
        valid = True
        for sha in sorted(old):
            before, after = old[sha], new[sha]
            if before == after:
                if before.get("cutId"):
                    if sha in kept and any(before.get(k) is not None and kept[sha].get(k) is not None
                                            and kept[sha][k] != before[k] for k in LOG_FACTS):
                        return None
                    kept[sha] = {**before, **{k: v for k, v in kept.get(sha, {}).items() if v is not None}}
                continue
            url = expected_url(sid, sha)
            if (not re.fullmatch("[a-f0-9]{64}", sha) or set(before) - set(LOG_FACTS)
                    or before.get("url") or after != {**before, "url":url}
                    or (sha in kept and kept[sha] not in (before, after))):
                valid = False
                break
            kept[sha] = dict(after)
        if valid and new != old:
            return merged
    return None


LOG_FACTS = ("bytes", "lines", "gzip_bytes", "url", *CUT_FACTS)  # what two manifests may not say differently of one log
OF_THE_LINE = ("commits", "logs", "status", "redaction_policy")  # what is not derived from the current log alone


def _shared_cut(entries, prior):
    """Choose a complete binding for one stream. A cut ID has one generation."""
    chosen = prior if prior.get("cutId") else entries[0]
    generations = {}
    for item in (*entries, chosen):
        identity, stream, generation = (item[k] for k in CUT_FACTS)
        if (not isinstance(identity, str) or not identity
                or not isinstance(stream, str) or not stream or stream != chosen["stream"]
                or type(generation) is not int or generation < 1
                or generations.setdefault(identity, generation) != generation):
            raise ValueError("inconsistent cut binding")
    return {key: chosen[key] for key in CUT_FACTS}


def _current_log(left, right, bound):
    """One log that both sides name. If only its cut differs, the line's binding stands, as in the inventory.

    Neither side has to name that cut. A pointer keeps its stream's latest one, see writer_commit.bind_log.
    """
    if left == right:
        return left
    prior = bound.get(left["sha256"]) or {}
    if not prior.get("cutId"):
        raise ValueError("the line binds no cut for this log")
    cut = _shared_cut((left, right), prior)
    if {**left, **cut} != {**right, **cut}:
        raise ValueError("different current logs")
    return {**left, **cut}


def _align_current(left, right, bound):
    """Compare the main and subagent pointers without relaxing any other fields."""
    log = _current_log(left["log"], right["log"], bound)
    left, right = {**left, "log": log}, {**right, "log": log}
    if left.get("subagents") != right.get("subagents"):
        agents = []
        for a, b in zip(left["subagents"], right["subagents"], strict=True):
            log = _current_log(a["log"], b["log"], bound)
            if {**a, "log": log} != {**b, "log": log}:
                raise ValueError("different subagent descriptions")
            agents.append({**a, "log": log})
        left["subagents"] = right["subagents"] = agents
    return left, right


def union(left, right, *, retain_bindings=False, bound=None):
    """Two snapshots of one session's manifest, each written by a sync in its own workspace, as one: what the
    merge of their lines should hold. A session's log only grows, and so do the commits that name its snapshots
    and the logs a manifest lists for them, so nothing here is a choice between the sides:

    - what is derived from the log (the current log, its title, statistics, span and subagents) is the later
      snapshot's, by the session's last activity, then the redaction policy, then the log's size;
    - the commits are both sides' (a change both list is the published entry if one side saw it published, else
      the later side's), each side's order kept;
    - the logs are those the merged manifest still refers to: the current one, the subagents', every one a commit
      of either side names, every one withheld or withdrawn, and every one either side records an address for. A
      withdrawal on either side stands. A published snapshot no commit names is still at its address, and this is
      the record of it (a withdrawal looks for it here): until 2026-12-07 it was dropped, 107 of the watcher's in one
      merge of that day. The local writer passes retain_bindings because its admitted inventory is cumulative,
      including historical entries which no current commit names;
    - a log has one binding. Both sides can have sealed the same public bytes, and a scanner change in between gives
      each its own cut ID. The local writer passes BOUND, what its line binds for this session. That binding stands,
      because an admitted one never changes. For a log the line has not bound yet, the later snapshot's stands.

    None when the sides really disagree, which a person or the session's own sync settles: they are not one
    session's, they give one log two sizes, two streams or two addresses (without BOUND also two cuts), or they
    name the same current log and describe it differently. Until 2026-12-03 only a change of URLs alone was
    reconciled, and a session synced from two workspaces (a standing session's own commits in one, a watcher's
    commits beside it in another) left its manifest in conflict at every landing, for someone to render again by
    name."""
    def is_manifest(m):
        return (isinstance(m, dict) and isinstance(m.get("log"), dict) and isinstance(m["log"].get("sha256"), str)
                and isinstance(m.get("logs") or {}, dict) and isinstance(m.get("commits") or [], list)
                and isinstance(m.get("subagents") or [], list))
    if not is_manifest(left) or not is_manifest(right):
        return None
    sid = left.get("session_id")
    if not sid or right.get("session_id") != sid or left.get("schema") != right.get("schema"):
        return None

    def age(m):
        size = ((m.get("logs") or {}).get(m["log"]["sha256"]) or {}).get("bytes") or m["log"].get("bytes") or 0
        policy = m.get("redaction_policy")
        return (str(m.get("ended") or ""), policy if isinstance(policy, int) else 0, size)
    if left["log"]["sha256"] == right["log"]["sha256"]:
        if bound:
            try:
                left, right = _align_current(left, right, bound)
            except (KeyError, ValueError, TypeError, AttributeError):
                return None
        if any(left.get(k) != right.get(k) for k in left.keys() | right.keys() if k not in OF_THE_LINE):
            return None  # one log, told two ways
        later, earlier = left, right
    elif age(left) == age(right):
        return None  # two current logs and nothing to say which came after the other
    else:
        later, earlier = (left, right) if age(left) > age(right) else (right, left)
    merged = copy.deepcopy(later)

    try:
        commits = [dict(c) for c in later.get("commits") or []]
        place = {c["change_id"]: i for i, c in enumerate(commits)}
        named, after = set(), -1  # every log a commit of either side names; where the earlier side's next commit goes
        for c in earlier.get("commits") or []:
            named.update(x for x in [c.get("log_sha256"), *(c.get("also_log_sha256") or [])] if x)
            at = place.get(c["change_id"])
            if at is None:
                after += 1
                commits.insert(after, dict(c))
                place = {x["change_id"]: i for i, x in enumerate(commits)}
            else:
                if c.get("immutable") and not commits[at].get("immutable"):
                    commits[at] = dict(c)
                after = max(after, at)
        for c in commits:
            named.update(x for x in [c.get("log_sha256"), *(c.get("also_log_sha256") or [])] if x)
        agents = {s["agent"]: s for s in earlier.get("subagents") or []} | {s["agent"]: s for s in later.get("subagents") or []}
        subagents = [agents[a] for a in dict.fromkeys([s["agent"] for s in later.get("subagents") or []]
                                                      + [s["agent"] for s in earlier.get("subagents") or []])]
        keep = {later["log"]["sha256"]} | {s["log"]["sha256"] for s in subagents} | named
        sides = [later.get("logs") or {}, earlier.get("logs") or {}]
        keep |= {sha for logs in sides for sha, info in logs.items()
                 if isinstance(info, dict) and (retain_bindings or info.get("cutId") or info.get("withdrawn") or info.get("withheldOccurrence") or info.get("url"))}
        logs = {}
        for sha in sorted(keep):
            told = [logs_[sha] for logs_ in sides if isinstance(logs_.get(sha), dict)]
            if bound is not None and len({info["cutId"] for info in told if info.get("cutId")}) > 1:
                cut = _shared_cut(told, bound.get(sha) or {})
                told = [{**info, **cut} for info in told]
            for field in CUT_FACTS:
                if len({info[field] for info in told if info.get(field) is not None}) > 1:
                    return None
            withdrawn = next((info for info in told if info.get("withdrawn")), None)
            if withdrawn is not None:
                logs[sha] = dict(withdrawn)  # it stands, whatever the other side still says of an address
                for info in told:
                    logs[sha].update({k: info[k] for k in CUT_FACTS if info.get(k) is not None})
                continue
            entry = {"bytes": None, "lines": None, "gzip_bytes": None, "url": None}
            for info in reversed(told):  # the later side's last: its other fields stand
                for k, v in info.items():
                    if k in LOG_FACTS and v is not None and entry.get(k) is not None and entry[k] != v:
                        return None  # one log with two sizes or two addresses
                    if v is not None or k not in entry:
                        entry[k] = v
            logs[sha] = entry
    except (KeyError, TypeError, AttributeError, ValueError):
        return None  # not the shape a sync writes: nothing is guessed
    merged["commits"], merged["subagents"], merged["logs"] = commits, subagents, logs
    policies = [m.get("redaction_policy") for m in (left, right) if isinstance(m.get("redaction_policy"), int)]
    if policies:
        merged["redaction_policy"] = max(policies)
    return merged


def merged_manifests(root, jj, conflicts, expected_url):
    from factory.base.refs import LINE

    parents = jj("log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\\n"').stdout.split()
    if len(parents) != 2:
        return
    def git(*args):
        return subprocess.run(["git", *args], cwd=root, capture_output=True)
    base = git("merge-base", "--all", *parents)
    if base.returncode or len(base.stdout.split()) != 1:
        return
    ancestor = base.stdout.decode().strip()
    line = git("rev-parse", "--verify", "--quiet", LINE).stdout.decode().strip()
    paths = [set(git("diff", "--name-only", ancestor, rev, "--", "llm-dlc/traces").stdout.decode().splitlines())
             for rev in parents]
    for path in sorted(paths[0] & paths[1]):
        if not MANIFEST.fullmatch(path):
            continue
        try:
            sides = [json.loads(git("show", rev + ":" + path).stdout) for rev in parents]
            try:
                base = json.loads(git("show", ancestor + ":" + path).stdout)
            except ValueError:
                base = None  # both lines met the session after they parted
            merged = reconcile(base, *sides, expected_url) if base is not None else None
            if merged is None:
                # With a local writer, its line settles which cut stands, as it does when the writer joins them.
                bound = None
                if line in parents:
                    bound = sides[parents.index(line)].get("logs", {})
                elif line:
                    # An unreadable binding cannot break a tie. Distinguish it
                    # from a session that is genuinely new to the line.
                    entry = git("ls-tree", "-z", line, "--", path)
                    if entry.returncode:
                        continue
                    bound = json.loads(git("show", line + ":" + path).stdout).get("logs", {}) if entry.stdout else {}
                merged = union(*sides, retain_bindings=True, bound=bound)
                if merged is None:
                    continue
                if path not in conflicts:
                    # The text merged cleanly, which can still join one side's statistics to the other's log. Local
                    # work is kept: a manifest a sync wrote here since the merge names a log neither side did.
                    actual = json.loads((root / path).read_bytes())
                    if actual == merged or (actual.get("log") or {}).get("sha256") not in {s["log"]["sha256"] for s in sides}:
                        continue
                yield path, merged
                continue
            if path not in conflicts:
                # Preserve local work. A clean textual merge can attach an old URL to a newer log at the same line.
                actual = json.loads((root / path).read_bytes())
                if {k:v for k,v in actual.items() if k != "logs"} != {k:v for k,v in merged.items() if k != "logs"}:
                    continue
                if any(sha not in merged["logs"] or {k:v for k,v in info.items() if k!="url"} !=
                       {k:v for k,v in merged["logs"][sha].items() if k!="url"} for sha,info in actual["logs"].items()):
                    continue
                if merged == actual:
                    continue
            yield path, merged
        except (OSError, KeyError, TypeError, AttributeError, ValueError):
            continue
