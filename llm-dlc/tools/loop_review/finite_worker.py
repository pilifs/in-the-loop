"""A separate public comparison on a budget selected from the complete question inventory."""
from . import bundle, digest, encode, files, jvm_comparison, prepared_test


class Target(prepared_test.Target):
    """A complete pick can supply direct measurements only, never a test count for a changed setup."""

    def select(self, key, question):
        row, link = super().select(key, question)
        job = row["id"]
        if self.schema(job) != self.jvm:
            raise ValueError("a full inventory branch needs a direct finite measurement")
        if any(r["causes"] != [job] for r in self.graph["questions"] if not r["gap"] and r["job"] == job):
            raise ValueError("the measurement also depends on other changed inputs")
        return row, link


def target(review, selection, rows, requests):
    """Give the branch reader publisher indices without mutating the signed question graph."""
    graph = selection.paths
    choice = graph["choices"]["picked"]
    pick = graph["pick"]
    if (pick["reached"] != [i for i, r in enumerate(rows) if r["state"] == "blocked"]
            or any(rows[i]["state"] != "available" for i in pick["keep"])):
        raise ValueError("branch inputs differ from the complete worker replay")

    questions = []
    for row in rows:
        workers = []
        if not row["gap"]:
            for key in row["needs"]:
                if key.startswith("job/"):
                    workers.append(dict(job=key[4:], role="measurement" if key[4:] == row["job"] else "setup",
                                        receiptSha256=graph["nodes"][key]["receiptSha256"]))
        questions.append(dict(row, workers=workers))
    states = [r["state"] for r in rows]
    counts = dict(blocked=states.count("blocked"), unknown=states.count("unknown") + states.count("unlinked"))
    picked = dict(choice, states=states, summary=dict(choice["summary"], questions=counts))
    expanded = dict(graph, schema=jvm_comparison.WORKER, questions=questions, choices=dict(picked=picked))
    users = {"job/" + req["id"]: req["users"] for req in requests}
    # Bind the original solved choice. Its pick pins the two extra inventories.
    result = Target(review, selection)
    result.graph, result.users, result.jvm = expanded, users, jvm_comparison.FINITE
    return result


def attach(reference, review, selection, rows, requests):
    """A new reading can answer the pinned original rule. It has no answer in the earlier signed edit."""
    path, pin = reference
    bundle._hex(pin)
    packet, _ = files.read(path, pin)
    if digest(encode(packet)) != pin or packet["schema"] != jvm_comparison.FINITE:
        raise ValueError("expected a canonical full-inventory worker comparison")
    worker = target(review, selection, rows, requests)
    comparison = prepared_test.verify(packet, worker)
    replay, fact = comparison["replay"], packet["fact"]
    job = packet["original"]
    indices = [i for i, r in enumerate(rows) if not r["gap"] and r["job"] == job]
    if (not indices or any(rows[i]["controlIndex"] not in indices for i in indices)
            or replay["packetSha256"] != pin):
        raise ValueError("the worker cannot supply every measurement and control on this branch")
    answers = {}
    if replay["status"] == "checked":
        if not replay["baselineChecked"] or [q["index"] for q in replay["questions"]] != indices:
            raise ValueError("incomplete replay of the new worker results")
        answers = {q["index"]: dict(before=q["verdict"]) for q in replay["questions"]}
    result = dict(indices=indices, revision=packet["revision"], stepSeconds=fact["steps"][0]["wall"],
                  wallSeconds=fact["wall"], rows=comparison["rows"], replay=replay, context=comparison["context"],
                  replaySha256=comparison["replaySha256"], matched=comparison["matched"],
                  **{k: replay[k] for k in ("originalJob", "freshJob", "candidateRequest", "freshRequest",
                                            "packetSha256", "receiptSha256")})
    return result, answers, packet
