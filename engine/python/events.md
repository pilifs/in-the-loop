# Record an application event

Start in a Git worktree with a commit. Install [itl](../cli/README.md#install-one-binary).
Export the standalone client with `itl python --events .` in your script directory.
Run the script below from the worktree. Only a short edition reference and the count enter history.

```python
from itl_events import Events, event

events = Events()
words = "the local guide".split()
events.subscribe("docs", "Edited", "count", lambda row, request: {"words": len(words)})
edition = events.emit(event("docs", "guide@1", "Edited", {"document": "guide"}))
events.append([event("docs", "index@1", "Indexed", {}, inputs=[edition])])
for row in events.read():
    print(row["kind"], row["data"])
```

Try [word_count.py](word_count.py) against an actual document. From this repository run
`python3 engine/python/word_count.py README.md`, then `itl events`. Run it twice on the same bytes.
Only the first delivery counts words. Change the document for another edition.
Omit the subscription to record without automation. The previous request and outcome remain readable.

## React to a group of changes

For example, record a documentation build and two pages together. The application
chooses which handlers to install. Page names are the only content stored here.

```python
from itl_events import Events, event, identity

history = Events()
history.subscribe("docs", "PageBuilt", "preview",
                  lambda row, token: {"page": row["data"]["name"], "ready": True})
build = event("docs", "build/14", "BuildStarted", {})
pages = [event("docs", "build/14/" + name, "PageBuilt", {"name": name},
               inputs=[identity("docs", "build/14")]) for name in ("intro", "api")]
print(history.emit_many([build, *pages]))
```

`emit_many` returns the newly added IDs in order. It checks and commits the entire
source batch before requesting any reactions. A conflicting retry rejects the batch.
Repeated occurrences within it and IDs already in history cause no extra calls.
Subscriptions are fixed for the call. A callback can install one for the next call.
Use separate subscriptions for independent work. To require a previous step to
succeed, let your application check its outcome before emitting the next event.

## Connect a command to its session

Save this beside the exported client as `guide.py` and run `itl run --events -- python3 guide.py`.

```python
from itl_events import Events, event

history, start = Events.launched()
history.append([event("docs", start, "GuideChecked", {"pages": 2}, inputs=[start])])
print(history.read(focus=start))
```

Only opt in for a trusted program. The wrapper sets `ITL_EVENT_CLI` and `ITL_EVENT_INVOCATION`
for the child and its descendants after recording the start. Use a trusted launcher environment.
The identifier lets a program declare a relationship in this worktree. It grants no permissions.
The Python client uses the current worktree by default. Supply `root=` if the program changed directories.
Use `itl show` to find direct references. Follow inputs and results with `itl events --from ID`
or `history.read(focus=ident, offline=copy)`. Each follows only explicit application inputs.
Reusing an input does not make every result of that input part of this event's history.

## Contract

* `itl events append` reads a JSON array on standard input. Each item has a source namespace, occurrence key,
  kind, positive integer version, optional occurred time string, ordered inputs and a JSON data object.
  Use one source per independent stream and include the native position or attempt in the key.
  Every object, including nested data and handler results, needs unique string keys.
  The client refuses numeric keys before Python can turn them into strings. The CLI
  rejects duplicate names even if one spelling uses JSON escapes.
  Use exact JSON integers in the signed 64-bit range, strings for wider identifiers and decimal quantities.
  Choose the data explicitly. This is a private store with no redaction or access grant.
* The ID is the first 16 SHA-256 bytes of UTF-8 `itl-event/v1`, NUL, source, NUL and key.
  Use `identity(source, key)` to reference an earlier event, even within a batch.
  An input can also be an existing standard observation such as an invocation ID.
  The worktree writer checks prior inputs, rejects conflicting retries and returns only newly added IDs.
  A group permits up to 4,095 events, 8 MiB of input and 1 MiB per encoded payload.
* Version 1 of the local envelope stores the event with its first recording time in milliseconds.
  Standard extension topic 0x49544c0a binds its bytes under a single Git observation of the initial checkout.
  Events appended together share a private JSON array of entries up to 1 MiB including framing.
  Each observation keeps its own ID and journal offset. The reader also accepts the original single-entry object.
  Use the current binary for packed files. Earlier application readers can refuse arrays.
  That anchor does not assert contribution. Older standard readers retain opaque commitments.
  `itl events --json` checks payloads and adds the ID, recording time and journal offset.
  Use offsets for arrival order and inputs for declared dependencies. Treat source names as claims.
  `itl events --json --offline DIRECTORY` reads the same events from a private snapshot.
* Only a new event passed to `emit` or `emit_many` on this configured Python object can invoke a handler.
  Subscriptions match source, kind and version. A request is committed first.
  Use its ID for destination deduplication. A handler returns a JSON object or raises an exception.
  An ordinary callback exception or invalid return records `Failed` with the exception class.
  This includes results exceeding the size or nesting limits. For malformed JSON,
  out-of-range integers and byte limits, `events append` exits 3 before committing
  any events. The matching client reports this as `InvalidPayload`, a `ValueError`.
  Other handlers still run, each with its own copy of the input. The caller then receives
  the original exception or a Python 3.11 `ExceptionGroup` for multiple errors.
  Failure says nothing about whether an external destination changed.
  A journal error stops dispatch immediately. A process interruption can leave an event without a
  request or a request without a known outcome. Reconcile with the destination before attempting the work again.
  Reading, importing through `append`, restoring a snapshot and repeating the same event never retry effects.
