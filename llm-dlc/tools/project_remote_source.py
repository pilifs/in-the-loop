"""Read bounded, complete GitHub Git trees when the two commits have no prepared local mirror."""
from __future__ import annotations

import base64
import hashlib
from pathlib import PurePosixPath

import project_pr

MAX_FILES = 40
MAX_BYTES = 4 * 1024 * 1024


def inventory(pair, get):
    from project_routing import antora_descriptor, maven_test_input
    repository = "/".join(project_pr.identity(pair["url"])[:2])
    revs = {"parent":pair["before"], "fix":pair["after"]}
    result = {"url":pair["url"],"revisions":revs,"trees":{},"files":[],"packaging":{}}
    trees = {}
    blobs = {}
    total = 0

    def blob(entry):
        nonlocal total
        oid = entry["sha"]
        if oid not in blobs:
            size = entry.get("size")
            if type(size) is not int or size < 0 or size > 1024*1024 or total+size > MAX_BYTES:
                blobs[oid] = None
                return None
            response = get(f"{repository}/git/blobs/{oid}")
            if response.get("sha") != oid or response.get("encoding") != "base64":
                raise project_pr.Problem("recover the original Git blob at its registered digest")
            raw = base64.b64decode("".join(response["content"].split()),validate=True)
            if len(raw) != size or hashlib.sha1(b"blob "+str(size).encode()+b"\0"+raw).hexdigest() != oid:
                raise project_pr.Problem("a Git blob does not match its pinned size and identity")
            total += size
            try:
                blobs[oid] = raw.decode() if b"\0" not in raw else None
            except UnicodeDecodeError:
                blobs[oid] = None
        return blobs[oid]
    try:
        for side, revision in revs.items():
            commit = get(f"{repository}/git/commits/{revision}")
            if commit.get("sha") != revision:
                raise project_pr.Problem("the GitHub commit differs from the selected revision")
            tree = project_pr.sha(commit["tree"]["sha"], "pinned tree")
            result["trees"][side] = tree
            listing = get(f"{repository}/git/trees/{tree}?recursive=1")
            if listing.get("sha") != tree or listing.get("truncated") is not False:
                raise project_pr.Problem("pin a local mirror to recover the complete untruncated Git trees")
            entries = {e["path"]:e for e in listing["tree"]}
            if len(entries) != len(listing["tree"]):
                raise project_pr.Problem("the pinned Git tree has duplicated paths")
            trees[side] = {p:e for p,e in entries.items() if e["type"] != "tree"}
        old, new = trees.values()
        paths = [p for p in sorted(old.keys() | new.keys()) if old.get(p) != new.get(p)]
        if len(paths) > MAX_FILES:
            raise project_pr.Problem("classify the complete difference in a pinned mirror; it exceeds the remote file budget")
        # Connect exact moves. An unmatched add/delete pair with a possible edited move needs local rename detection.
        removed = {p for p in paths if p not in new}
        added = {p for p in paths if p not in old}
        moves = []
        for p in sorted(removed.copy()):
            dest = [q for q in added if new[q]["sha"] == old[p]["sha"]]
            if dest and (len(dest) != 1 or sum(old[q]["sha"] == old[p]["sha"] for q in removed) != 1):
                raise project_pr.Problem("resolve ambiguous same-blob renames against the complete local tree difference")
            if len(dest) == 1:
                moves.append((p,dest[0],"R100"))
                removed.remove(p)
                added.remove(dest[0])
        if removed and added:
            raise project_pr.Problem("resolve edited or ambiguous renames against the complete local tree difference")
        pairs = moves+[(p,p,"M") for p in paths if p in old and p in new]
        pairs += [(p,None,"D") for p in sorted(removed)]+[(None,p,"A") for p in sorted(added)]
        for left,right,status in sorted(pairs,key=lambda x:x[0] or x[1]):
            row = {"status":status,"parent":None,"fix":None}
            for side,path in (("parent",left),("fix",right)):
                if not path:
                    continue
                e=trees[side][path]
                item=row[side]={"path":path,"blob":project_pr.sha(e["sha"],"blob"),"mode":e["mode"]}
                if e["mode"] not in ("100644","100755"):
                    continue
                item["text"]=blob(e)
                descriptor = antora_descriptor(path)
                component = trees[side].get(descriptor)
                if component and component.get("type") == "blob" and component["mode"] == "100644":
                    key = side + ":" + descriptor
                    result["packaging"][key] = {"path": descriptor, "blob": component["sha"], "text": blob(component)}
                    item["antora"] = key
                if path.endswith(".java") or maven_test_input(path):
                    for directory in PurePosixPath(path).parents:
                        manifest=str(directory/"pom.xml")
                        if manifest in trees[side]:
                            m=trees[side][manifest]
                            key=side+":"+manifest
                            result["packaging"][key]={"path":manifest,"blob":m["sha"],"text":blob(m)}
                            item["pom"]=key
                            break
            result["files"].append(row)
    except (project_pr.Problem, KeyError, TypeError, ValueError, OSError) as exc:
        result.update(files=[], unknown=f"Recover the complete pinned source inventory: {project_pr.public_reason(str(exc))}")
    return result
