"""Build the small, invented Q99 export in a new local directory. No services or imports from the comparator."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path


def digest(data):
    return sha256(data).hexdigest()


def encode(doc):
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()


def journal(rows):
    return dict(through=7, last=1, batches=[dict(number=1, rows=rows)])


def example():
    # The last column is the independent answer. Never derive it from candidate or publication code.
    cases = [
        ("alpha", "codex", "main", "ordinary", "verified", "public"),
        ("beta", "claude-code", "coactive", "ordinary", "verified", "public"),
        ("child", "codex", "helper", "restricted", "verified", "pending"),
        ("end", "agy", "tail", "restricted", "verified", "pending"),
        ("tool", "claude-code", "tool-output", "restricted", "excluded", "pending"),
        ("old", "claude-code", "main", "ordinary", "absent", "withdrawn"),
        ("taken", "codex", "main", "ordinary", "verified", "unpublished"),
        ("first", "agy", "main", "ordinary", "verified", "resealed"),
        ("next", "agy", "successor", "ordinary", "verified", "public"),
        ("closed", "codex", "main", "restricted", "verified", "withheld"),
        ("put", "agy", "main", "ordinary", "verified", "pending"),
        ("loose", "codex", "uncommitted", "restricted", "verified", "pending"),
        ("mark", "codex", "main", "restricted", "verified", "withdrawn"),
    ]
    blobs, rows, decisions = {}, {}, {}
    for name, client, kind, access, state, decision in cases:
        data = b"same bytes\n" if name in ("alpha", "beta") else (name + "\n").encode()
        if state == "verified":
            blobs[access, name] = data
        sid = {"child": "alpha", "tool": "beta", "next": "first"}.get(name, name)
        rows[name] = dict(occurrence=name, client=client, kind=kind, session=sid, state=state, access=access,
                          sha256=digest(data), bytes=len(data), cutId=None if name == "old" else digest(name.encode()),
                          generation=None if name == "old" else 1, stream=None if name == "old" else name)
        decisions[name] = dict(session=sid, sha256=digest(data), disposition=decision, successor=None)
    decisions["first"]["successor"] = rows["next"]["sha256"]

    def capture(name, **fields):
        item = rows[name].copy()
        if item["state"] == "verified":
            del item["state"]
            item["file"] = name
        return item | fields

    def event(name):
        return {k: v for k, v in decisions[name].items() if v is not None}

    sources = {
        "traces": [capture("old", withdrawn=True)],
        "changes-traces": [capture("beta", address=True)],
        "llm-dlc-traces": [capture("first", resealed=rows["next"]["sha256"]), capture("next"), capture("put", address=True)],
        "trailers": [capture("alpha", binding="c1")],
        "commits": [capture("beta", binding="c1")],
        "jobs": [capture("taken", binding="j1")],
        "providers": [capture("child"), capture("end"), capture("loose"), capture("mark")],
        "raw": [capture("child"), capture("closed"), capture("tool")],
        "ledger": [event("alpha")], "tags": [event("beta")],
        "attempts": [dict(event("put"), disposition="attempted")],
        "fences": [event("taken")], "closures": [dict(sha256=rows["closed"]["sha256"], disposition="withheld")],
        "workspace-0": [], "workspace-1": [event("mark")],
    }
    docs = {name: journal(items) for name, items in sources.items()}
    docs["facts"] = dict(through=7, last=2, batches=[dict(number=1, rows=[event("first")]),
                                                   dict(number=2, rows=[event("next")])])
    # The second batch is the only evidence of a workspace withdrawal.
    docs["workspace-1"] = dict(through=7, last=2, batches=[dict(number=1, rows=[]),
                                                          dict(number=2, rows=sources["workspace-1"])])
    links = [dict(source=source, binding=binding, occurrence=name) for source, binding, name in
             [("trailers", "c1", "alpha"), ("commits", "c1", "beta"), ("jobs", "j1", "taken")]]
    docs["candidate"] = journal([*rows.values(), *decisions.values(), *links])
    for store, names in {
        "archive": ("alpha", "beta", "first", "next", "put", "taken"),
        "private": ("child", "end", "loose", "mark", "closed"),
        "legacy": ("alpha", "beta", "next"),
        "replacement": ("alpha", "beta", "next"),
    }.items():
        plan, pages = [], []
        for number, name in enumerate(names, 1):
            record = rows[name]
            data = blobs[record["access"], name]
            access = "public" if store in ("legacy", "replacement") else record["access"]
            encoding = "gzip" if store in ("legacy", "replacement") else "identity"
            encoded = gzip.compress(data, mtime=0) if encoding == "gzip" else data
            pieces = [encoded[:5], encoded[5:]] if store == "replacement" and name == "next" else [encoded]
            parts, objects = [], []
            for seq, piece in enumerate(pieces):
                file = name if len(pieces) == 1 else f"{name}-{seq}"
                blobs[store, file] = piece
                part = dict(key="log/" + file, sha256=digest(piece), bytes=len(piece))
                receipt = dict(part, source="origin", store=store, access=access, generation=1, encoding=encoding)
                parts.append(part)
                objects.append(dict(part, receipt=receipt, file=file))
            item = {k: record[k] for k in ("occurrence", "stream", "generation", "cutId", "sha256", "bytes")}
            plan.append(dict(item, access=access, parts=parts, encoding=encoding))
            pages.append(dict(page=number, objects=objects, last=number == len(names), snapshot="fixed"))
        docs["plan-" + store] = dict(store=store, cutoff=7, items=plan)
        docs[store] = dict(store=store, cutoff=7, source="origin", snapshot="fixed", pages=pages,
                           reconciled=dict(snapshot="fixed", through=7, objects=sum(len(p["objects"]) for p in pages)))
    # A toy cost model with one read per available occurrence and one PUT and GET per object.
    clients, stores = {}, {}
    for client in ("codex", "agy", "claude-code"):
        sizes = [r["bytes"] for r in rows.values() if r["state"] == "verified" and r["client"] == client]
        clients[client] = dict(sourceReads={"modelled": len(sizes)}, sourceBytes={"modelled": sum(sizes)})
    for name in ("archive", "private", "legacy", "replacement"):
        sizes = [len(piece) for (area, _), piece in blobs.items() if area == name]
        stores[name] = dict(payloadBytes={"modelled": sum(sizes)}, objects={"modelled": len(sizes)},
                            classA={"modelled": len(sizes)}, classB={"modelled": len(sizes)})
    workload = dict(inputs=digest(encode(rows)), clients=clients, stores=stores)
    docs["work"] = dict(baseline=workload, candidate=workload)
    return docs, blobs


def write(root, docs, blobs):
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError("choose a new absolute local directory")
    root.mkdir(mode=0o700)
    boundary = dict(base="1"*40, revision="2"*40, cutoff=7, workspaces=2,
                    policies=dict(normalizer="n1", scanner="s1", disclosure="d1"))
    files = {}
    for (area, file), data in blobs.items():
        (root / area).mkdir(exist_ok=True)
        (root / area / file).write_bytes(data)
    for name, doc in docs.items():
        data = encode(dict(name=name, boundary=digest(encode(boundary)), data=doc))
        (root / (name + ".json")).write_bytes(data)
        files[name] = digest(data)
    index = encode(dict(schema="session-parity/v1", boundary=boundary, files=files))
    (root / "index.json").write_bytes(index)
    return digest(index)


def empty_receiver(docs, blobs):
    dest = docs["replacement"]
    dest["pages"] = [dict(page=1, objects=[], last=True, snapshot="fixed")]
    dest["reconciled"]["objects"] = 0
    docs.pop("work")  # The complete-store workload no longer describes the empty control.
    for key in list(blobs):
        if key[0] == "replacement":
            del blobs[key]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory under your isolated scratch area")
    parser.add_argument("--empty", action="store_true", help="leave the receiving origin empty")
    options = parser.parse_args()
    documents, payloads = example()
    if options.empty:
        empty_receiver(documents, payloads)
    print(write(options.output, documents, payloads))
