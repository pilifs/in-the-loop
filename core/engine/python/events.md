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
`python3 core/engine/python/word_count.py README.md`, then `itl events`. Run it twice on the same bytes.
Only the first delivery counts words. The edition identifies the original UTF-8
bytes, so changing line endings also creates a new edition. The reader displays
only the result of the word-count request. A second consumer can reference that
request without its response being mistaken for a count.
Omit the subscription to record without automation. The previous request and outcome remain readable.

To read just the result, take its ID from the `Completed` line.
Run `itl events inspect ID` to see the count and a link back to the request.
Use `history.inspect(ident)` in Python or add `--json` at the command line for
one object in the same format as an item of `history.read()`. You can supply
`offline=copy` or `--offline DIRECTORY` respectively. The reader checks the
journal and the pack holding that event. Other packs can remain unread.
An unknown ID or a standard observation such as a session gives an error.

You can keep the same `Events` object after removing the original worktree.
Pass `offline=copy` on each read. The client needs the saved directory and
an accessible ITL executable. Use an absolute path to a trusted installation
outside the worktree if you plan to delete it. Relative executable paths
and relative entries on `PATH` still refer to the configured worktree.
When the worktree path contains a colon, a relative `PATH` search still
needs the original directory. An absolute executable avoids that lookup.
Live reads and writes always use that worktree, even after an offline read.

## Find a recorded session

Use the [session index](../cli/README.md#find-a-session-in-a-program)
to open the latest session with a linked commit. Keep the same journal
head when checking which steps contributed. Later work in the same
session may belong to a different commit.

```python
from itl_events import Events

history = Events()
index = history.sessions()
for session in index["sessions"]:
    if session["commits"]:
        for commit in session["commits"]:
            links = history.contributions(commit, at=index["head"])
            for step in links["invocations"]:
                if step["session"] == session["id"]:
                    print(commit, step["id"], repr(step["label"]), step["outcome"])
        break
```

For a saved copy, pass `offline=copy` to both reads. To open a particular
step's tools at the same point use `history.tools(step["id"], at=index["head"])`.

## Follow a commit to automatic work

After [linking the contributing steps](../cli/README.md#find-the-sessions-behind-a-change),
check for failed tools even when a process succeeded. The example also
lists automatic work at the same journal revision.

```python
from itl_events import Events

history = Events()
report = history.contributions(tools=True)
for call in report["invocations"]:
    print(report["commit"], call["id"], call["outcome"])
    for turn in call["turns"]:
        for tool in turn["tools"]:
            if tool["status"] == "failed":
                print(turn["basis"], tool["tool"], "failed", tool["finish"])
for result in history.reactions(commit=report["commit"], at=report["head"]):
    print(result["handler"], result["status"], result["request"])
```

With `tools=True`, one pass over the application events supplies each
step's `turns` and `capture_failure`. The [commit report](../cli/README.md#read-commit-links-in-a-program)
keeps private labels and fingerprints. Use the default `history.contributions()`
when you only need links and process details.

The reaction query includes events citing an active assertion itself. A step link
also includes events citing its invocation. A whole-session link includes
the [full session scope](../cli/README.md#find-what-ran-automatically),
which can grow later. A shared request appears once. Without an active
assertion the commit query raises `ValueError`. Use `focus=call["id"]` to
follow one process independently of its links.

Use `read` with the same selection to see the application events behind
the summaries. For example, to open the recorded tool results, use
`history.read(commit=report["commit"], at=report["head"], kinds="ToolFinished")`.
To follow your most recent session, use `history.read(session=1)`.
Both `read` and `reactions` accept a session number from `itl sessions`
at the selected head or a stable session ID. Choose one of `session`,
`commit` or `focus` per call.

Session and commit traces follow references forward in journal order.
A shared result keeps its other input IDs. Use `history.read(focus=result_id)`
to trace back through those inputs as well.

For a saved journal, pass a full commit
ID to `history.contributions(commit, offline=copy)` and use `offline=copy` in
the reaction lookup as well. Both methods accept `at=revision`.

## Pin a commit report

`Events().provenance("HEAD", tools=True)` returns the private [v2 report](../cli/README.md#pin-and-replay-a-commit-report)
with recorded tool starts. Save it as JSON outside the checkout. Use
`Events().provenance(report["commit"], as_of=path)` to check and replay it from the same repository.
The report has separate source positions, including shared work and writer records.
For [ordinary Git commits](../cli/README.md#trace-an-ordinary-git-commit), check
`report["coverage"]["maker"]` and `report["origins"]`. Follow `report["predecessors"]` by
commit ID to inspect a rewrite’s earlier evidence separately.
Read `report["coverage"]["review"]` alongside `report["reviews"]`. The
[collaboration fields](../cli/README.md#see-who-reviewed-a-change) include later reviews, uncovered
work, delivered decisions and the evidence behind each preparation. A later withdrawal can prevent replay.
The client never runs a handler for either read.

Use `Events().job_provenance(job_id)` for [worker submission receipts](../cli/README.md#trace-an-opencode-or-pi-action).
The same job ID and `as_of=path` replay a saved job report. A worker's `attempt`
in the caller is distinct from the physical submission attempt on the row.

## Follow mixed event inputs

An event can cite a command and another event together. Use
[`history.inputs(ident)`](../cli/README.md#follow-mixed-event-inputs)
to tell them apart. Pass just the application IDs to `lookup`.
For example, given the ID of a plan check from the
[local factory](../../../llm-dlc/factory-events.md#follow-a-plan-check-from-a-commit),
open its registration, the checking process and the selected context.

```python
from itl_events import Events

def show_inputs(history, ident, *, offline=None):
    report = history.inputs(ident, offline=offline)
    saved = dict(at=report["head"], offline=offline)
    ids = [ref["id"] for ref in report["inputs"] if ref["type"] == "event"]
    events = history.lookup(ids, **saved) if ids else {}
    for ref in report["inputs"]:
        key = ref["id"]
        if ref["type"] == "event":
            print(key, events[key]["kind"])
        elif ref["type"] == "invocation":
            step, = history.tools(key, **saved)["invocations"]
            print(key, ref["session"], step["outcome"])
        else:
            print(key, ref["type"])

# show_inputs(Events(), plan_check_id, offline=copy)
```

The example uses one bounded lookup. For large input lists, pass smaller
groups with the same head. The report keeps a repeated input in each of
its original positions. Reading it never starts a handler.

## Check a reaction without running it

If you don't know the handler name, run [`itl events reactions`](../cli/README.md#find-what-ran-automatically).
Add `--from ID` to select triggers at or downstream of an application event or invocation.
In Python, `history.reactions(focus=ident)` returns those summaries in request order.
Use `history.reactions(session=session_id)` for the same scope as `itl show`,
including invocations in that session and picks they won. With
`focus=session_id`, only events citing the session itself and their descendants qualify.
Omit all selectors to see all recorded requests. Each summary includes the handler name
and the IDs you need to open the underlying events. Use a trigger as the starting
point. Starting at its request would skip the trigger itself.

Use the triggering ID and the handler name. For the first example above,
open a fresh client with no subscriptions.

```python
history = Events()
record = history.reaction(edition, "count")
if record is None:
    print("No request recorded")
elif record["outcome"] is None:
    print("No outcome recorded for", record["request"]["id"])
else:
    result = record["outcome"]
    print(result["kind"], result["data"])
```

The result is a `Completed` or `Failed` event. A request alone leaves the
external effect unknown. A missing triggering event or another record occupying
an expected request or outcome ID raises `ValueError`. Pass the ID returned by
`emit`, since the request's own ID identifies its response with this handler.
The client checks event types, versions, handler name and exact inputs.
These checks establish the links in the history. The application still
owns the meaning of the result and verification at the destination.

For your own projections, `history.lookup(ids)` returns a dictionary by event ID
in journal order. Both methods accept `offline=copy`. A lookup checks a single
journal head and opens only the packs containing selected events. Missing IDs
are absent from the dictionary. Duplicate IDs select one event. Malformed IDs,
standard observations and damaged selected packs fail the entire lookup.

The CLI equivalent, `itl events lookup [--offline DIRECTORY]`, takes a JSON
array of up to 4,096 IDs on standard input and prints a JSON array of events.
Keep the input within 1 MiB and the result within 16 MiB. For larger sets,
use separate lookups on a snapshot or [page through the history](#resume-a-projection).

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
Both `append` and `emit_many` accept a generator. They copy each event as
it arrives, so the producer can reuse a dictionary after each `yield`.
The client stops at the first row that exceeds the group's count or byte
limit and submits nothing. Use [`append_batches`](#import-a-long-history)
for imports that can span several groups.

Subscriptions are fixed before iteration begins. A generator or callback
can install one for the next call.
Use separate subscriptions for independent work.

### Group the results of independent handlers

By default ITL saves each outcome and runs its follow-ups before calling
the next handler. For a large build with independent pages you can use
`history.emit_many([build, *pages], reaction_batch_size=16)` instead.
This groups up to 16 requests in one write, runs the handlers in order
and saves their outcomes together. The same limit applies to follow-ups.
Choose a whole number from 1 to 256. A limit of 1 requests one action at a time.

Use this option when a handler can run without seeing another handler's
outcome. ITL freezes each result as the handler returns. Large results can
close a group early. Follow-ups start only after the parent results are
recorded. If ITL rejects a group's data before committing, the client
separates the results to identify the invalid ones without running handlers
again.

An interruption can leave several actions without recorded outcomes.
Some may have run. Use each request ID to check the destination.
An unknown write outcome stops dispatch, including follow-ups. Repeating
the original edit still starts no work.

## Run a step after a successful handler

Save this as `build.py` beside the exported client. Run it from a trusted
worktree with `itl run --events -- python3 build.py`, then open `itl show`.
Each invocation represents one build. The document stays in the program.

```python
from itl_events import Events, event

history, start = Events.launched()
text = "A short local guide"

def count(row, request):
    return {"words": len(text.split())}

def reading_time(completed, request):
    words = completed["data"]["words"]
    return {"minutes": (words + 199) // 200, "wordsPerMinute": 200}

step = history.subscribe("docs", "GuideBuilt", "count", count)
step.then("reading-time", reading_time)
build = event("docs", start, "GuideBuilt", {"page": "guide"}, inputs=[start])
trigger = history.emit(build)
for item in history.reactions(focus=trigger):
    print(item["handler"], item["status"], item["outcome"])
```

`then` returns the new step. Chain another call on it for a third stage,
or call `step.then` again with another name for an independent branch.
Reusing a name under the same parent replaces that step and its children
for future emits. A follow-up receives the previous `Completed` event,
including the returned data and the previous request ID in `key`. Its
second argument is its own newly recorded request ID.

The follow-up runs only when this client records a fresh completion for
that specific subscription. Failure stops that branch. An identical result
already recorded by someone else, importing a completion or directly emitting
a lookalike event cannot start the follow-up. An interruption can leave a
completed parent with no follow-up request. Each emit uses the handlers
installed at its start. The client saves no executable configuration.

## Import a long history

Use `history.append_batches(rows, final=...)` for ordered imports that can
span several commits to the journal. For example, import the results of a
documentation build that already ran. This fixture generates its page list
locally.

```python
from itl_events import Events, event, identity

history = Events()
source = "manual/build-7"
count = 4100

def pages():
    previous = []
    for number in range(1, count + 1):
        key = str(number)
        yield event(source, key, "PageRendered", {"page": number}, inputs=previous)
        previous = [identity(source, key)]

complete = event(source, "index", "IndexComplete", {"pages": count},
                 inputs=[identity(source, str(count))])
print(len(history.append_batches(pages(), final=[complete])))
```

Expect 4,101 new events on the first run and zero on the next. The client
freezes each row as it arrives and splits by event count and UTF-8 byte size.
It reads `final` first and keeps those rows together in the last append.
Each event must still fit a single payload. Imports never run subscriptions.

An interruption can leave pages visible before the index is complete.
Make the reader wait for `IndexComplete` and check the chain of inputs.
Retry the same stream with unchanged keys and content to finish it. Other
writers can append between batches. Use `append` when the whole operation
must commit together.

## Add many events one at a time

An append starts a program, and that takes longer than the append itself. A program that reports what happens as it
happens can keep one `itl` open:

```python
from itl_events import Events, event

with Events().writer() as append:
    for number in range(1000):
        append([event("manual/watch-3", str(number), "Seen", {"number": number})])
```

`append` takes and returns the same as `history.append`, and raises the same exceptions. Each group is committed when the
call returns, and other programs can write in between. Use one writer per thread. With an older `itl` each call starts a
program as before. Other languages can run `itl events append --stream`: it reads one JSON array per line and answers each
with one line, `{"added": [...]}` or `{"error": "...", "status": 5}` with the exit status that a single append would have.
It writes lines together that arrive together. A line over 8 MiB, excluding the newline, ends the stream
with exit 3. Earlier batches keep their replies. The oversized line and later lines receive no reply and
make no changes. An ordinary JSON error within that limit still gets a reply and the stream continues.

### Add many events in one go

For an import, write the batches to a file, one JSON array per line, and give all of it to one `itl`:

```sh
itl events append --stream < batches.jsonl > answers.jsonl
```

Each line is a group of its own. If this stops halfway, send everything again: `added` is empty for what was there already.
In the [second format](../local/README.md#the-second-format), 100,000 events of 1.4 KB took about one second with 100 or
more per line, and about four with one per line. That was on a machine with 30 processors and a fast disk. Histories of
several worktrees can take one import each at the same time, until the disk is the limit.

## Resume a projection

A dashboard can keep its own state and resume after the last group it processed.
For example, count recorded builds from one source. The same code rebuilds an
empty index and catches up later. It never invokes subscribers.

```python
from itl_events import Events

def update(history, count=0, cursor=None):
    for page in history.pages(cursor, sources="docs"):
        for row in page["events"]:
            if (row["kind"], row["version"]) == ("PageBuilt", 1):
                count += 1
        cursor = page["through"]
    return count, cursor

history = Events()
count, cursor = update(history)
print(count, cursor)
# Another process can record more events here.
count, cursor = update(history, count, cursor)
```

Save the count and cursor together. If writing your projection fails,
keep the previous pair. The next call can read those changes again.
Use `history.changes(cursor, groups=1)` to read a single page, or
`history.pages(at=revision, offline=copy)` to reproduce a view at an earlier revision.
To resume an interrupted traversal with the same endpoint, pass its last
`through` as the cursor and its original `head` as `at`.

All three readers, `read`, `pages` and `changes`, accept `sources` for exact names and `source_prefixes` for
literal prefixes. Supply a string or a nonempty iterable of strings.
For example, `history.pages(sources="docs", source_prefixes="manual/")`
includes `docs` and `manual/build-7` but excludes `docs-old`. An event matching
several selectors appears once. Filters leave input IDs intact. Use
`lookup` at the page's `head` to open a referenced event from another source.

Use `kinds` to select one or more exact event kinds within those sources.
For example, `history.read(source_prefixes="reaction/", kinds=["Completed", "Failed"])`
returns recorded outcomes in journal order. The application still checks
the version and meaning of each event. To include only outcomes connected
to one edit, pass `focus=edition` too. The trace follows links through
every intermediate request, even when neither the edit nor the request
appears in the result. Filtering a focused read requires a CLI with
`itl events --from ID --kind NAME`.

Keep the same filters when resuming a count. Even a page with no matches
can advance the cursor. Rebuild from the beginning to include earlier
matches when adding a source. The CLI still checks all payloads in each
page and sends only matching rows. A filtered `read` without a scope collects
all matching pages before returning. The Python client filters pages locally
with older versions of `events changes` that lack the requested filters.

If the whole view fits in memory, use `history.read(at=revision)` to load
it in one call. Pass the same `at` to `read(focus=ident)`, `inspect(ident)`,
`lookup(ids)` or `reaction(trigger, name)`. A request may still have no
outcome at that revision. A later ID is absent in a lookup and unknown to
inspection or tracing. Each method also accepts `offline=copy`.

From a shell, `itl events changes` returns a JSON object. Use `--after HEAD`,
`--at HEAD`, `--groups N` and `--offline DIRECTORY` as needed.
Like a live `itl events` view, it tries to write queued agent events before
choosing the head for the first page. A pinned or offline read leaves the queue alone.
Repeat `--source NAME` or `--source-prefix TEXT` to include more sources.
Repeat `--kind NAME` to include more kinds.
Add `--stream` to get every page as a separate line of JSON. For example,
`itl events changes --stream --groups 1` shows each append separately.
Check the exit status and require a final complete line with `through` equal to `head`.

* `head` pins the selected journal revision. By default the first page selects
  the current head. The Python iterator holds that target through its last page,
  even as other programs append. Both boundaries use the full 64-digit journal
  revision printed by `itl impact --head`. Unknown or reversed boundaries fail.
* `through` is the last complete group returned. Stop when it equals `head`.
  Before the first recording both are null. An empty page can still advance
  over standard records such as an invocation start.
* `events` contains the same application rows as `read()`, including the
  original offsets and references to earlier inputs. A page covers at most
  32 committed groups by default. It never splits an append. Each process
  verifies the journal and loads only the payloads in the selected range.
  For a full integrity check including older payloads use `itl replay`.

`history.pages()` uses one process for the traversal. ITL releases the
journal lock before writing the first page. Each page is checked in full
before output. If a later attachment is missing or damaged, the iterator
raises an error and you can keep the previous complete pages. To stop
early, call `close()` on the iterator or use `contextlib.closing`.
With a CLI that predates `--stream`, the client can still use the older
single-page command once per page.

## Build a check from one recorded turn

For a quick read, [open the tool summary](../cli/README.md#resume-work-after-a-tool-failure)
with `itl show INVOCATION --tool-summary`. It links to the same events and full structured reading.

A client can report a completed turn even when a tool failed. Say you want
a local list of failures to review before landing a fix. Run the
[offline fixture](../cli/README.md#record-tools-while-a-command-runs) in a
worktree with a commit. Export the client with `itl python --events .`.
Use a new directory if you already exported an older version. The command
leaves existing files alone. Save this as `triage.py` beside the new module
and run `python3 triage.py INVOCATION`
with the ID printed by `itl run`.

```python
import sys
from itl_events import Events, event

history = Events()
step = sys.argv[1]
report = history.tools(step)
observed = [turn for process in report["invocations"] if process["id"] == step
            for turn in process["turns"] if turn["basis"] == "stdout"]
if not observed:
    raise SystemExit("Choose an invocation with observed tool output")
failed = [call for call in observed[0]["tools"] if call["status"] == "failed"]
failures = {call["finish"]: call["tool"]
            for call in sorted(failed, key=lambda call: call["finish_offset"])}
if not failures:
    raise SystemExit("No reported tool failures")

def checklist(row, request):
    by_tool = {}
    for key in row["inputs"]:
        by_tool.setdefault(failures[key], []).append(key)
    return {"byTool": by_tool}

history.subscribe("review", "FailuresSelected", "checklist", checklist)
selection = event("review", step, "FailuresSelected", {}, inputs=list(failures))
trigger = history.emit(selection)
receipt = history.reaction(trigger, "checklist")
result = receipt and receipt["outcome"]
if result and result["kind"] == "Completed":
    for tool, items in result["data"]["byTool"].items():
        if not items or any(failures.get(item) != tool for item in items):
            raise SystemExit("Unexpected checklist entry")
        print(tool, len(items))
        for item in items:
            print("itl events inspect", item)
else:
    print("No completed checklist for", trigger)
```

The script selects only explicit failures observed on this invocation's
stdout. It skips declared imports and tools from other invocations. It keeps
the checklist inputs in journal order even if calls finish in reverse.
The [tool report](../cli/README.md#read-recorded-tools-in-a-program)
also accepts a session ID, a session number, or no argument for the latest
session. Use `history.tools(step, offline=copy, at=revision)` to read a saved
turn. Pass its `head` to `history.lookup(ids, offline=copy, at=report["head"])`
to open the selected starts and finishes at the same revision.

The installed
callback runs when the program explicitly emits a new `FailuresSelected` event.
Running the script again reads the existing checklist. Follow its links back to the original
tools or run `itl events reactions --from INVOCATION`. Replace the callback
with your own review policy. Never execute a command from a tool payload.

To see attempts, usage and missing ends across different clients, [record agent turns](turns.md).

## Connect a command to its session

Save this beside the exported client as `guide.py` and run `itl run --events -- python3 guide.py`.

```python
from itl_events import Events, event

history, start = Events.launched()
history.append([event("docs", start, "GuideChecked", {"pages": 2}, inputs=[start])])
print(history.read(focus=start))
```

Only opt in for a trusted program. The wrapper sets `ITL_EVENT_CLI`, `ITL_EVENT_INVOCATION`
and `ITL_EVENT_START` (the journal revision that recorded the start)
for the child and its descendants after recording the start. Use a trusted launcher environment.
The identifier lets a program declare a relationship in this worktree. It grants no permissions.
The Python client uses the current worktree by default. Supply `root=` if the program changed directories.
Use `itl show` to find direct references. Follow inputs and results with `itl events --from ID`
or `history.read(focus=ident, offline=copy)`. Both follow declared inputs and any agent session or tool call
that ITL can identify in the selected history. Use `history.inputs(ident)` for just the declared references.
Reusing an input does not make every result of that input part of this event's history.

Every append from `Events.launched()`, including a handler request or result,
checks that the target journal has the exact start group. Intervening writes are fine.
Other languages can pass `--launch "$ITL_EVENT_INVOCATION" "$ITL_EVENT_START"`
to `itl events append`. A missing or different launch exits 4 before the batch
commits. Python raises `LaunchUnavailable`, a `ValueError`. A prior batch or
handler may already have run. Never repeat an external action on this basis.
The guard applies to writes. Reads still use the location you select.
Plain `Events()` ignores the launch environment. With an older launcher that
provides no start revision, `Events.launched()` retains the earlier ID-only behavior.

A program that a [recorded agent](../cli/README.md#what-an-agent-runs) runs needs none of this to be found again.
Every append notes the agent's session, also from plain `Events()`.

## Check a conflicting import

An unchanged retry adds nothing. Reusing a source and key with different
content, inputs or version refuses the entire append. Catch
`OccurrenceConflict` (a `ValueError`) to identify one conflicting ID.

```python
from itl_events import OccurrenceConflict

try:
    history.append(rows)
except OccurrenceConflict as error:
    print("Check occurrence", error.ident)
    raise
```

Check the proposed rows for duplicate keys. Use `itl events inspect ID`
to open a prior application event if one exists. A conflict within the
new group can leave no stored event at that ID. A standard observation
can also occupy the ID. Give a genuinely new attempt its own key.
Keep the original key and content when retrying the same occurrence.

The refusal covers one append. Earlier batches or a handler that produced
a conflicting outcome may already have run. Check those separately before
repeating work. A timeout leaves the write itself uncertain.

## Limit how long an observer waits

Use `Events(timeout=5)` or `Events.launched(timeout=5)` to limit each CLI
call to five seconds. The default is no timeout. The limit applies separately
to each read or append. For `pages()` it covers the wait for each page,
excluding time you spend processing it. Handlers and the program you are observing run on
their own schedules.

Catch `TimeoutError` if the application can continue with a gap in history.
An append may already have committed before its reply was lost. Check the
occurrence with `lookup` and any request with `reaction` after the journal
is available again. A timeout stops dispatch on that write. If a handler
ran, its external effect may be complete even when the outcome is missing.
Check the destination before taking further action. Reading history and
reimporting the same observations leave handlers idle.

The next command finishes an append that was interrupted, whether it reads or writes. Where it
may not write, a read reports **unfinished append**. Then call `history.append([])` in the
original worktree, or run `echo '[]' | itl events append` there. This works even on
a branch with no commit. The empty result counts only new submissions.
Read the occurrence again to see what committed. Recovery runs no handlers.
An empty `append_batches` skips the writer entirely. A journal with an unexplained
end still needs [inspection](../local/README.md#an-interrupted-append).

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
  To record which decision a pipeline used, put the ID returned by `itl pick` in
  `inputs`. Use that same ID in `history.read(focus=...)`. The [session view](../cli/README.md#record-a-domain-event)
  follows the decision to its original winner. The event retains the pick ID.
  The worktree writer checks prior inputs, rejects conflicting retries and returns only newly added IDs.
  A group permits up to 4,095 events, 8 MiB of input and 1 MiB per encoded payload.
* Version 1 of the local envelope stores the event with its first recording time in milliseconds.
  Standard extension topic 0x49544c0a binds general appends and declared imports to a shared Git observation.
  [`itl run --tools`](../cli/README.md#record-tools-while-a-command-runs) binds its observations
  to its own invocation instead. On those rows the reader includes a top-level `stdout`
  field with that invocation ID. This covers `TurnObserved`, its tool events and
  `ToolCaptureFailed`. A caller cannot set this field through `append`.
  Events appended together share a private JSON array of entries up to 1 MiB including framing.
  Each observation keeps its own ID and journal offset. The reader also accepts the original single-entry object.
  Use the current binary for packed files. Earlier application readers can refuse arrays.
  That anchor does not assert contribution. Older standard readers retain opaque commitments.
  `itl events --json` checks payloads and adds the ID, recording time and journal offset.
  If a recorded agent ran the program, `session` names its session and `call` the event that started the
  tool call, as far as the client names it. ITL notes both beside the event, so a retry from elsewhere still
  matches. The call can come after the event or be missing. A caller cannot set either through `append`.
  If adding the note would exceed the payload limit, ITL keeps the event without the note.
  A first batch of 4,095 new events and the Git anchor can fill the group before ITL registers the session.
  In that case, lookup by session becomes available once a later write registers the session. Until then,
  use `history.inspect(ident)` to see the session on an individual event.
  Use offsets for arrival order and inputs for declared dependencies. Treat source names as claims.
  `itl events --json --offline DIRECTORY` reads the same events from a private snapshot.
* Only a new event passed to `emit` or `emit_many` on this configured Python object can start a chain.
  Subscriptions match source, kind and version. Source and kind must be nonblank
  strings of up to 1,024 UTF-8 bytes without control characters. Use an integer
  version from 1 through 4,294,967,295. Invalid settings such as `version=True`
  raise `ValueError` and leave any existing handler installed. A request is committed first.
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
