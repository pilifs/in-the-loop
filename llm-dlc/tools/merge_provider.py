"""Read-only GitHub transport and replay of the facts used by merge discovery."""
from __future__ import annotations

import datetime as dt
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from urllib.parse import parse_qs, quote, urlsplit

import project_pr
from factory.landing.writer_ledger import encoded


def digest(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def instant(value):
    stamp = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.utcoffset() != dt.timedelta(0) or stamp.microsecond:
        raise ValueError("give a whole-second UTC timestamp")
    return stamp


def utc(stamp=None):
    return (stamp or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        json.dump(value, stream, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, path)


class Unavailable(Exception):
    def __init__(self, source, reason, retry_at=None):
        self.source, self.reason, self.retry_at = source, reason, retry_at
        super().__init__(f"{source}: {reason}")


def compact_files(files):
    rows = []
    for item in files:
        fields = {k: item[k] for k in ("filename", "status", "previous_filename") if k in item}
        try:
            changes = project_pr.file_changes([item])
            fields["changeDigest"] = digest(next(iter(changes.values())))
        except project_pr.Problem as exc:
            fields["patchProblem"] = str(exc)
        rows.append(fields)
    return rows


def changes(files):
    result = {}
    for f in files:
        key = f["filename"], f["status"], f.get("previous_filename", "")
        if key in result or not re.fullmatch("[0-9a-f]{64}", f.get("changeDigest", "")):
            raise project_pr.Problem(f.get("patchProblem", "duplicate or incomplete submitted file evidence"))
        result[key] = f["changeDigest"]
    return result


def next_page(headers, page):
    for url, rel in re.findall(r'<([^>]+)>;\s*rel="([^"]+)"', headers.get("link", "")):
        if rel == "next":
            n = parse_qs(urlsplit(url).query).get("page")
            if n != [str(page + 1)] or urlsplit(url).hostname != "api.github.com":
                raise ValueError("invalid next-page link")
            return page + 1
    return None


FIELDS = """number title state merged mergedAt updatedAt url baseRefName baseRefOid headRefOid changedFiles
commits { totalCount } mergeCommit { oid parents(first:3) { totalCount nodes { oid } }
history(first:10) { nodes { oid parents(first:3) { totalCount nodes { oid } } } } }"""


class GitHub:
    """One operation per tape. Replay uses its recorded clock and never opens a connection."""
    def __init__(self, record=None, replay=None):
        if record and replay is not None:
            raise ValueError("choose capture or replay")
        self.record = Path(record) if record else None
        self.replay = replay is not None
        if self.record and self.record.exists():
            raise ValueError("record each new read to a new tape")
        if self.replay:
            # Round readers pass the bytes whose digest they just checked.
            self.tape = json.loads(replay if isinstance(replay, bytes) else Path(replay).read_bytes())
        else:
            self.tape = {"schema": "github-merge-reads/v1", "startedAt": utc(), "reads": {}}
        if self.tape["schema"] != "github-merge-reads/v1":
            raise ValueError("unknown provider tape")
        self.started = self.tape["startedAt"]
        self.refs = []
        self.last_request = 0.0
        self.not_before = None

    def read(self, key, api, project, query=None):
        reads = self.tape["reads"]
        if key not in reads:
            if self.not_before and utc() < self.not_before:
                raise Unavailable(key, "provider backoff in effect", self.not_before)
            if self.replay:
                raise Unavailable(key, "response absent from the recorded source")
            time.sleep(max(0, 1 - (time.monotonic() - self.last_request)))
            self.last_request = time.monotonic()
            args = ["gh", "api", "--include", "--hostname", "github.com", api]
            payload = None
            if query is not None:
                args.extend(["--input", "-"])
                payload = json.dumps({"query": query}).encode()
            else:
                args.extend(["--method", "GET"])
            entry = {"at": utc(), "endpoint": api}
            if query:
                entry["querySha256"] = hashlib.sha256(query.encode()).hexdigest()
            try:
                proc = subprocess.run(args, input=payload, capture_output=True, timeout=75)
                header, separator, body = proc.stdout.partition(b"\r\n\r\n")
                if not separator:
                    header, separator, body = proc.stdout.partition(b"\n\n")
                lines = header.decode(errors="replace").splitlines()
                headers = {k.lower(): v.strip() for line in lines[1:] if ":" in line
                           for k, v in [line.split(":", 1)]}
                status = int(lines[0].split()[1]) if lines and lines[0].startswith("HTTP/") else 0
                entry["responseSha256"] = hashlib.sha256(body).hexdigest()
                if status in (403, 429, 503) or headers.get("x-ratelimit-remaining") == "0":
                    now = instant(entry["at"])
                    delay = headers.get("retry-after", "60")
                    deadline = (now + dt.timedelta(seconds=max(1, int(delay))) if delay.isdigit()
                                else parsedate_to_datetime(delay))
                    if headers.get("x-ratelimit-remaining") == "0" and headers.get("x-ratelimit-reset"):
                        deadline = max(deadline, dt.datetime.fromtimestamp(int(headers["x-ratelimit-reset"]), dt.timezone.utc))
                    entry["retryAt"] = utc(deadline)
                if proc.returncode or status != 200:
                    entry["failure"] = f"GitHub read failed (HTTP {status}, gh exit {proc.returncode})"
                else:
                    obj = json.loads(body)
                    if isinstance(obj, dict) and obj.get("errors"):
                        entry["failure"] = "incomplete GraphQL response: " + str(obj["errors"][0].get("type", "error"))
                    else:
                        entry["data"] = project(obj, headers)
            except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, IndexError, TypeError) as exc:
                entry["failure"] = f"unreadable or incomplete provider response ({type(exc).__name__})"
            reads[key] = entry
            if self.record:
                save(self.record, self.tape)
        entry = reads[key]
        if entry.get("retryAt"):
            self.not_before = entry["retryAt"]
        ref = {"key": key, "sha256": digest(entry), "at": entry["at"]}
        self.refs.append(ref)
        if "failure" in entry:
            raise Unavailable(key, entry["failure"], entry.get("retryAt"))
        return entry["data"]

    def repo(self, locator):
        api = f"/repositories/{locator}" if isinstance(locator, int) else f"/repos/{locator}"
        return self.read(api.lower(), api, lambda d, _: {"id": d["id"], "name": d["full_name"]})

    def closed(self, repo, page, size):
        api = f"/repositories/{repo}/pulls?state=closed&sort=updated&direction=desc&per_page={size}&page={page}"
        def select(items, headers):
            rows = [{"number": p["number"], "updated": p["updated_at"], "merged": p["merged_at"],
                     "repository": p["base"]["repo"]["id"]} for p in items]
            return {"rows": rows, "next": next_page(headers, page)}
        return self.read(api, api, select)

    def details(self, repo, numbers):
        owner, name = repo["name"].split("/")
        keys = " ".join(f"p{n}:pullRequest(number:{n}){{{FIELDS}}}" for n in numbers)
        query = f"query {{ repository(owner:{json.dumps(owner)},name:{json.dumps(name)}) {{ databaseId nameWithOwner {keys} }} }}"
        def select(data, headers):
            result = data["data"]["repository"]
            if result["databaseId"] != repo["id"]:
                raise ValueError("detail came from another repository")
            return {"name": result["nameWithOwner"], "rows": [result[f"p{n}"] for n in numbers]}
        return self.read("details/" + str(repo["id"]) + "/" + ",".join(map(str, numbers)), "graphql", select, query)

    def resolved(self, repo, pr):
        name = repo["name"].lower()
        landing = pr["mergeCommit"] or {}
        history = {c["oid"]: c for c in landing.get("history", {}).get("nodes", [])}
        if landing:
            history[landing["oid"]] = landing
        detail = {"number": pr["number"], "title": pr["title"], "merged": pr["merged"], "state": "closed",
                  "base": {"sha": pr["baseRefOid"], "repo": {"full_name": name}}, "head": {"sha": pr["headRefOid"]},
                  "merge_commit_sha": landing.get("oid"), "commits": pr["commits"]["totalCount"], "changed_files": pr["changedFiles"]}
        def get(resource):
            action = resource.removeprefix(name + "/")
            if action == f"pulls/{pr['number']}":
                return detail
            api = "/repos/" + resource
            if action.startswith("commits/"):
                commit = history.get(action.split("/")[1])
                if commit and len(commit["parents"]["nodes"]) == commit["parents"]["totalCount"]:
                    return {"sha": commit["oid"], "parents": [{"sha": p["oid"]} for p in commit["parents"]["nodes"]]}
                return self.read(api, api, lambda d, _: {"sha": d["sha"], "parents": [{"sha": p["sha"]} for p in d["parents"]]})
            if action.startswith("compare/"):
                return self.read(api, api, lambda d, _: {"merge_base_commit": {"sha": d["merge_base_commit"]["sha"]},
                                                        "files": compact_files(d.get("files", []))})
            if action.startswith(f"pulls/{pr['number']}/files?"):
                return self.read(api, api, lambda d, _: compact_files(d))
            raise ValueError("unrecognized resolver read")
        return project_pr.comparison(pr["url"], get, changes=changes)

    def inventory(self, repo, start, end, size=100):
        """Independent search-index enumeration. Split a capped interval before paging it."""
        last = utc(instant(end) - dt.timedelta(seconds=1))
        query = quote(f"repo:{repo['name']} is:pr is:merged merged:{start}..{last}", safe="")
        prefix = f"/search/issues?q={query}&per_page={size}&page="
        found, count, page = {}, None, 1
        while True:
            api = prefix + str(page)
            def select(data, headers):
                rows = [{"number": p["number"], "url": p["pull_request"]["html_url"], "merged": p["pull_request"]["merged_at"]}
                        for p in data["items"]]
                return {"total": data["total_count"], "incomplete": data["incomplete_results"], "rows": rows,
                        "next": next_page(headers, page)}
            data = self.read(api, api, select)
            if data["incomplete"] is not False:
                raise Unavailable(api, "provider marked the independent enumeration incomplete")
            if data["total"] > 1000:
                seconds = int((instant(end) - instant(start)).total_seconds())
                if seconds < 2:
                    raise Unavailable(api, "search cap reached in the smallest supported interval")
                middle = utc(instant(start) + dt.timedelta(seconds=seconds // 2))
                left = self.inventory(repo, start, middle, size)
                right = self.inventory(repo, middle, end, size)
                if set(left) & set(right):
                    raise Unavailable(api, "one identity occurred on both sides of a split")
                return left | right
            if count is None:
                count = data["total"]
            if count != data["total"]:
                raise Unavailable(api, "independent population changed during pagination")
            for row in data["rows"]:
                owner, name, number = project_pr.identity(row["url"])
                n = row["number"]
                if (f"{owner}/{name}" != repo["name"].lower() or int(number) != n or n in found
                        or not start <= utc(instant(row["merged"])) < end):
                    raise Unavailable(api, "duplicate, foreign or out-of-window search identity")
                found[n] = row["merged"]
            if data["next"] is None:
                if len(found) != count:
                    raise Unavailable(api, "truncated search page or total")
                return found
            if data["next"] != page + 1 or not data["rows"]:
                raise Unavailable(api, "search pagination did not advance")
            page += 1
