"""Read the pinned capture, never paths in a claim. Only the caller can name a disposable Git copy."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

from factory.base.refs import JOURNAL, LINE, PREFIX, full_sha, key
from factory.campaign_rehearsal import evidence
from factory.rules import campaign_admission as admission, campaign_dispatch
from factory.rules.pair_dispatch import decode, identity
from factory.services.dispatch_campaign import PREFIX as GRANT

from .audit import exact, metadata, require


class Git:
    """Read detached evidence under the supplied scratch directory, without discovery or fetching."""
    def __init__(self, root):
        self.path = Path(root).resolve()
        self.git = self.path / ".git"
        scratch = Path(tempfile.gettempdir()).resolve()
        if (not self.path.is_relative_to(scratch) or self.git.resolve() != self.git or not self.git.is_dir()
                or (self.git / "objects/info/alternates").exists()):
            raise OSError("unavailable disposable repository")

    def read(self, *args):
        env = dict(PATH="/usr/bin:/bin", HOME=str(self.path), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="", LC_ALL="C")
        result = subprocess.run(["/usr/bin/git", "--no-lazy-fetch", "--no-replace-objects", "--git-dir", str(self.git),
                                 *args], cwd=self.path, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=4)
        if result.returncode > 1:
            raise OSError("unavailable Git evidence")
        require(result.returncode == 0)
        return result.stdout

    def ref(self, name):
        return full_sha(self.read("rev-parse", "--verify", name).decode().strip())

    def ancestor(self, before, after):
        self.read("merge-base", "--is-ancestor", full_sha(before), full_sha(after))

    def brings(self, before, after):
        self.ancestor(before, after)
        return sorted(self.read("rev-list", after, "^" + before).decode().split())

    def descriptor(self, oid):
        return decode(self.read("cat-file", "commit", full_sha(oid)).partition(b"\n\n")[2])

    def edits(self, head, paths):
        """A two-parent automatic merge needs a separate witness. Never write a trial tree."""
        parents = self.read("show", "--no-patch", "--no-notes", "--format=%P", full_sha(head), "--").decode().split()
        if len(parents) > 1:
            possible = set()
            for oid in [head, *parents]:
                possible.update(self.read("ls-tree", "-rz", "--name-only", full_sha(oid)).decode().split("\0"))
            require(set(paths) <= possible and len(set(paths)) == len(paths))
            return False
        names = self.read("diff", "--no-ext-diff", "--no-textconv", "--name-only", "-z",
                          full_sha(parents[0]), head, "--").decode().split("\0")[:-1] if parents else []
        require(exact(names, paths))
        return True


class Boundaries:
    def __init__(self, audit, archive, source, claim, code, repository):
        self.audit, self.archive = audit, archive
        self.confirmed, self.used_checks, self.used_receipts = set(), set(), set()
        self.used_observations = set()
        self.grants, self.commands, self.bases, self.sent = {}, {}, {}, {}
        self.git = Git(repository) if repository is not None else None
        meta = metadata(source)
        versions, tree = meta["versions"], meta["tree"]
        if meta["standIns"]:
            audit.missing("substitutions")
        # The earlier six-part recordings predate the Q146 recorder. A new
        # part is missing on that cut and cannot invalidate its other facts.
        require(versions.keys() <= evidence.PARTS.keys())
        if tree:
            full_sha(tree)
        if code is None or not tree:
            audit.missing("code-history")
        else:
            snapshot = Git(code)
            snapshot.ancestor(tree, snapshot.ref("HEAD"))
        for part, files in evidence.PARTS.items():
            revision = versions.get(part)
            if not files or not revision:
                audit.missing("part-" + part)
                continue
            full_sha(revision)
            if code is not None and tree:
                for path in files:
                    require(snapshot.read("cat-file", "-t", tree + ":" + path).strip() == b"blob")
                require(snapshot.read("log", "-1", "--format=%H", tree, "--", *files).decode().strip() == revision)
            trusted = archive.get("reviewed", {}).get(part)
            if not trusted:
                audit.missing("reviewed-code")
            else:
                require(trusted == revision)
        self.raw = archive.get("journal")
        self.run = None
        if not self.raw:
            audit.missing("journal-boundary")
        else:
            journal = self.raw
            repo, head, through = archive["repository"], identity(journal["head"]), journal["through"]
            require(re.fullmatch("[0-9a-f]{32}", repo) and type(through) is int and through == len(journal["rows"]))
            self.run = key([repo, head, through, meta, key(source["sources"])])
            require(self.run == archive["run"])
            for k, value in (("run", self.run), ("repository", repo)):
                if k in claim:
                    require(claim[k] == value)
            if self.git:
                require((self.git.git / "itl/repository").read_text().strip() == repo)
        if not self.git:
            audit.missing("disposable-git")
        self.by_id = {}
        self.writer = archive.get("writer")
        if self.writer and self.git:
            require(self.git.ref(LINE) == self.writer["line"] and self.git.ref(JOURNAL) == self.writer["journal"])
        else:
            audit.missing("writer-boundary")

    def event(self, row, actor):
        if row["kind"] == "CampaignAdmitted":
            self.bases[row["data"]["campaign"]] = row["data"]["base"]
        if not self.raw:
            return
        raw = self.raw["rows"][row["seq"]-1]
        event = raw["event"]
        require(raw["seq"] == row["seq"] and event["version"] == 1 and event["actor"] == actor
                and all(exact(event[k], row[k]) for k in ("id", "kind", "data")))
        self.by_id[row["id"]] = raw
        kind, data = row["kind"], row["data"]
        if kind == "CampaignAdmitted":
            self.inputs(row, sorted(m["assignment"] for m in data["members"]))
        elif kind in ("CampaignDecision", "CampaignBranch"):
            self.inputs(row, [data["previous"]])
        elif kind == "CampaignRound":
            self.inputs(row, sorted([data["member"], data["branch"]]))
        elif kind == "PairHandoff":
            self.inputs(row, [data["member"]])
        elif kind == "CampaignDelivery":
            refs = [data["batch"]]
            if "previous" in data:
                refs.extend([data["grant"], data["previous"]])
            self.inputs(row, sorted(refs))
        if row["kind"] in ("CampaignDelivery", "DispatchDelivery"):
            self.commands[row["id"]] = "pending"
        if row["kind"] in ("CampaignReceipt", "DispatchReceipt"):
            data = row["data"]
            self.inputs(row, [data["delivery"]])
            self.commands[data["delivery"]] = "completed" if data["result"] == "acknowledged" else data["result"]
        if row["kind"] in ("CampaignDispatch", "CampaignDelivery", "CampaignReceipt"):
            grant = row["data"].get("grant")
            if row["kind"] == "CampaignReceipt":
                grant = self.by_id[row["data"]["delivery"]]["event"]["data"]["grant"]
            if grant in self.grants and row["data"].get("result") not in ("acknowledged", "withdrawn"):
                terms = self.grants[grant]
                require(terms["start"] <= raw["recorded"]["at"] / 1000 < terms["until"])

    def work(self, doc, work):
        if terms := self.grants.get(doc["grant"]):
            require(doc["operation"] in terms["operations"] and work["task"] in terms["work"]
                    and terms["work"][work["task"]]["phase"] == work["phase"])

    def inputs(self, row, refs):
        if self.raw:
            require(self.by_id[row["id"]]["event"]["inputs"] == refs)

    def permission(self, row, view, active):
        data = row["data"]
        if data["action"] == "revoke":
            self.inputs(row, [active])
        doc = self.archive.get("documents", {}).get(data["document"])
        if doc is None:
            return False
        require(key(doc) == data["document"] and key([GRANT, doc]) == row["id"] and doc["action"] == data["action"])
        require(doc["format"] == campaign_dispatch.FORMAT)
        if doc["action"] == "approve":
            require(exact(doc["commission"], campaign_dispatch.identity(dict(view, control=doc["commission"]["control"])))
                    and doc["membership"] == view["head"])
            require(doc["namespace"] and type(doc["sequence"]) is int
                    and doc["sequence"] >= 1 and doc["start"] < doc["until"])
            self.inputs(row, [doc["membership"]])
            self.grants[row["id"]] = doc
        else:
            require(doc["campaign"] == view["campaign"] and doc["grant"] == active)
            if active not in self.grants:
                return False
            require(doc["namespace"] == self.grants[active]["namespace"])
        # The accepted journal is the authority for the recorded decision. Never
        # present a copy of the unsigned permission as proof of its signing.
        if not self.raw:
            self.audit.missing("grant-journal")
            return False
        return True

    def checks(self, row, part, suite):
        witness = self.archive.get("checks", {}).get(row["id"], {}).get(part or "repeat")
        if witness is None:
            self.audit.missing("check-output")
            return False
        require(self.raw and witness["run"] == self.run and witness["revision"] == suite["revision"]
                and witness["source"] == row["id"] and witness["campaign"] == row["data"]["campaign"])
        answers = {}
        for test in witness["results"]:
            name = test["name"]
            require(name not in answers and type(test["exit"]) is int)
            require(test["revision"] == suite["revision"] and test["ran"] is True)
            answers[name] = "passed" if test["exit"] == 0 else "failed"
        require(exact(answers, suite["named"]))
        self.used_checks.add((row["id"], part or "repeat"))
        if self.git:
            require(self.git.read("cat-file", "-t", full_sha(suite["revision"])).strip() == b"commit")
        return bool(self.git)

    def ref(self, row):
        saved = self.archive.get("observations", {}).get(row["id"])
        if saved is not None:
            self.used_observations.add(row["id"])
        observed = self.observed(row, saved)
        if not self.git:
            return False
        data = row["data"]
        head = data["head"]
        self.git.ancestor(data["before"], head)
        commits = self.git.brings(self.bases[data["campaign"]], head)
        require(sorted(set(commits) - {head}) == data["contains"])
        # A claimed past ref movement needs the corresponding independently captured observation.
        if not self.git.edits(head, data["edits"]):
            self.audit.missing("automatic-merge-edits")
            return False
        return observed

    def observed(self, row, saved):
        if not saved:
            return False
        require(self.raw and saved["run"] == self.run and saved["through"] == row["seq"]
                and exact(saved["data"], row["data"]) and saved["kind"] == row["kind"])
        return True

    def line(self, row):
        if not self.git:
            return False
        data = row["data"]
        require(sorted(data["brings"]) == self.git.brings(data["before"], data["after"]))
        if data["receipt"] == "nobody" or not self.writer:
            return False
        receipt = self.git.descriptor(full_sha(data["receipt"]))
        require(receipt["before"] == data["before"] and receipt["after"] == data["after"]
                and receipt["state"] == "accepted" and receipt["repository"] == self.archive["repository"])
        self.git.ancestor(data["receipt"], self.writer["journal"])
        return True

    def disposition(self, row):
        doc = row["doc"]
        original = self.archive.get("documents", {}).get(doc["evidence"])
        if original is None:
            self.audit.missing("writer-disposition")
            return
        require(key(original) == doc["evidence"])
        if doc["result"] == "unknown":
            require(original == admission.attempt(original) and original["freeze"] == doc["subject"])
            self.sent[doc["subject"]] = original
        else:
            self.audit.missing("writer-disposition")

    def admission(self, row, combined):
        """The writer's immutable descriptor must agree with both receipt names and the reviewed freeze."""
        receipt = self.archive.get("receipts", {}).get(row["id"])
        attempt = self.sent.get(combined["freeze"])
        if receipt is not None:
            self.used_receipts.add(row["id"])
        if not receipt or not self.git or not self.writer or not self.raw or not attempt:
            self.audit.missing("writer-receipt")
            return
        admission.complete(combined)
        sent = admission.attempt(combined)
        require(exact(attempt, sent) and admission.answered(sent, receipt) and receipt["state"] == "accepted"
                and receipt["kind"] == "CommitLanded" and receipt["schema"] == "itl-commit-writer/v1"
                and receipt["repository"] == self.archive["repository"] and receipt["after"] == combined["revision"])
        evidence = receipt["evidence"]
        require(evidence["integrity"]["status"] == "passed" and type(evidence["integrity"]["errors"]) is int
                and evidence["integrity"]["errors"] == 0)
        returned = evidence["campaignReturn"]
        require(all(exact(returned[k], v) for k, v in combined.items()))
        oid = full_sha(receipt["descriptor"])
        require(exact(self.git.descriptor(oid), {k: v for k, v in receipt.items() if k != "descriptor"}))
        tree, *parents = self.git.read("show", "--no-patch", "--no-notes", "--format=%T %P",
                                      full_sha(receipt["candidate"]), "--").decode().split()
        require(tree == receipt["tree"] and parents == receipt["parents"])
        for alias in (sent["submission"], "campaign-return/" + combined["parent"]):
            require(self.git.ref(PREFIX + "accepted/" + key(alias)) == oid)
        self.git.ancestor(oid, self.writer["journal"])
        self.git.ancestor(receipt["before"], receipt["after"])
        self.git.ancestor(receipt["after"], self.writer["line"])
        observed = {k: receipt[k] for k in ("submission", "attempt", "before", "after", "candidate", "descriptor")}
        require(key(observed) == row["doc"]["evidence"])
        self.confirmed.add(row["id"])

    def end(self, seq):
        if self.raw:
            require(self.raw["through"] == seq)
            for ident, expected in self.commands.items():
                require(self.by_id[ident]["command"]["state"] == expected)
        require(self.used_receipts == set(self.archive.get("receipts", {})))
        require(self.used_observations == set(self.archive.get("observations", {})))
        require(self.used_checks == {(i, part) for i, entries in self.archive.get("checks", {}).items() for part in entries})
        if self.git and self.writer:
            require(self.git.ref(LINE) == self.writer["line"] and self.git.ref(JOURNAL) == self.writer["journal"])
