# Read a synthetic Pairs briefing

This is a local rehearsal of the [v1 contract](contracts/pairs_briefing_v1/README.md).
Use invented data only. No command here connects to the web viewer, enrolls anyone,
sends a request or opens an operational source. Nothing in this fixture authorizes a
decision. The old board and `store now` remain separate.

For the separate disposable socket, invented operator sessions and one scripted
review at a time, see [Rehearse briefing requests](pair-briefing-requests.md).

## Try one pair

From the checkout root, choose a fresh fixture name. The following example uses
`tiles`. Times are absolute UTC milliseconds. The example inputs expire in 2100.
Use Python 3.11+ with jsonschema 4 for the pinned offline checker.

```sh
python3 factory pairs briefing init tiles
python3 factory pairs briefing observe tiles <<'JSON'
{"op":"observe","base":0,"source":"journal","after":0,"events":[
  {"seq":1,"subject":"ochre","kind":"assignment","status":"known","ref":"owners","until":4102444800000,
   "binding":{"worker":"first","reviewer":"second","round":"sample"}}
]}
JSON
python3 factory pairs briefing observe tiles <<'JSON'
{"op":"observe","base":1,"source":"watcher","after":0,"events":[
  {"seq":1,"subject":"general","kind":"watcher","ref":"schedule","status":"known","until":4102444800000}
]}
JSON
python3 factory pairs briefing record tiles <<'JSON'
{"op":"record","base":2,"author":"advisor","audience":"fixture","changes":[
  {"kind":"slot","key":"general","seats":[],"sources":["watcher"],"dependsOn":[],"ref":"calendar","until":4102444800000},
  {"kind":"slot","key":"ochre","sources":["journal"],"dependsOn":[],"ref":"roster","until":4102444800000,
   "seats":[{"role":"worker","owner":"first","name":"Wren","window":3},
            {"role":"reviewer","owner":"second","name":"Pine","window":null}]},
  {"kind":"review","key":"ochre","state":"working","summary":"A tile is under review.",
   "waitingFor":null,"ref":"sample","until":4102444800000}
]}
JSON
python3 factory pairs briefing read tiles --json
python3 factory pairs briefing observe tiles <<'JSON'
{"op":"observe","base":3,"source":"journal","after":1,"events":[
  {"seq":2,"subject":"ochre","kind":"report","role":"worker","ref":"progress","status":"known","until":4102444800000}
]}
JSON
python3 factory pairs briefing read tiles
python3 factory pairs briefing status tiles --json
```

The first reading has an unreviewed general row. The new report changes only the
pair and hides its summary. After an input or a successful replay, use the reported
revision as the next `base`. A conflict requires rereading the status. A read never
advances an input or renews a document. The text rendering is an overview. Use
`--json` for the checked wire document, including exact times and reasons.

## Maintain the register

Use `python3 factory pairs briefing record NAME` with one UTF-8 JSON object on stdin,
up to 64 KiB. Use the exact keys in the example. One transaction accepts 1 to 128
changes. The entire batch has one revision, observation time, fictional author
(`advisor` or `actions`) and audience (`fixture`). These labels do not authenticate
anyone. A key or private reference starts with a lowercase ASCII letter, then up to
31 lowercase letters, digits or hyphens. Text follows the frozen contract. Never put
private evidence, prompts or paths into text.

Each assertion has `kind`, a supersession `key`, a private evidence reference `ref`
and an expiry `until`. The writer dates it and binds it to the register revision
covering every source position accepted so far. The following fields complete it.

| Kind | Other fields and meaning |
|---|---|
| slot | `seats`, `sources`, `dependsOn` as above. Declare every required source, at least one. Include journal for a pair. The general row has no seats or journal. Replace the slot to change dependencies. |
| review | Key of the slot, `state`, `summary`, `waitingFor`. The last field is nullable except for waiting or decision. Use other and null on general. Unassigned needs an explicit idle binding. Optional `reviewBy` and `descriptive` control older context. |
| title, question, answer, recommendation, task, hold, later, note, headline | `subjects` (nonempty owners), `dependsOn` (including all owners), `title`, `body`, nullable `gate` and nullable `queueId`. A numbered task needs a queue observation on every owner. Answer supersedes the question at the same key and for the same subjects. A hold is reported work context only. |

A roster contains one general slot and at most 64 pairs. Use a distinct slot for
each concurrent assignment. Keep worker and reviewer ownership generations separate
from labels and window hints. A slot with an unknown or replaced owner loses the
unverified seat and cannot make a claim. The projection never routes to a window.

There can be 128 items, including at most one headline. A document over the contract's
262,144 bytes is unavailable as a whole, so keep the texts short.

Titles, answers and notes become notes, questions, recommendations and work holds become actions, later items
and tasks become upcoming unless a task has a Q label. Items do not command work.
The actions role may contribute questions, answers, holds or later items and
withdraw its own. An advisor must explicitly confirm a contribution before its text
can appear. Advisor items carry their own review. Updating an item also marks the
affected subjects for review. A batch may include their individual reviews.

By default a summary disappears when its review goes out of date. Only a purely
descriptive working, waiting or other summary may be marked `"descriptive":true`.
An optional `reviewBy` clock, no later than `until`, sets an earlier recheck time.
After a new report or recheck deadline the last eligible description can appear in
`earlier`. It never carries a recommendation, decision, capacity or state. Display it
separately with its review time and warning. A changed seat or slot, missing evidence,
withdrawal or the hard `until` deadline takes it away.

Two operations have no `until`. Confirm an unexpired item without changing its text
or expiry using `{"kind":"confirm","key":"date","ref":"checked"}`. Withdraw a slot,
review or item using `{"kind":"withdraw","target":"item","key":"date","ref":"removed"}`.
A slot withdrawal also retires its review. Update or remove references in the same
batch. Use a key once per target type in a batch. Withdrawal suppresses the old words
without erasing the private history. A register entry never records approval.

## Supply synthetic evidence

Use `observe NAME` as in the example. Each source owns a sequence. `after` is the last
accepted position of that source, initially zero. Give 1 to 128 consecutive events.
An exact repeat of the last batch on that source does not invalidate a review.
A new sequence number with identical content is a new occurrence. Gaps, overlaps,
out-of-date inputs and duplicate JSON keys are rejected. Explicitly report an input
that cannot be checked as missing or withheld. Failing to submit an observation is
not a report of its absence.

| Source | Allowed evidence kinds |
|---|---|
| journal | assignment, report, advice |
| writer, job, watcher, queue, group, metric | Same as the source |
| list | queue |

Every ordinary observation carries `seq`, `subject`, `kind`, `status`, `ref` and `until`. A known
assignment also has the exact `binding` fields above. A null round means explicitly
idle. A new binding observation can represent an owner change without a new report.
Report and advice require `role`. Only `{"seq":1,"kind":"heartbeat"}` has no other
fields. It advances its own source without invalidating a review.

To extend a still-known, unexpired fact without a new occurrence use
`{"kind":"renew","seq":3,"subject":"ochre","ref":"owners","until":4122444800000}`.
Use the same subject and reference on the owning source. An unchanged active
assignment can also extend a binding without changing the seat IDs or selection.
To end a fact use `{"kind":"retire","seq":4,"subject":"ochre","ref":"progress"}`.
Retirement invalidates affected reviews and frees a reference. It cannot remove a
refusal. A required source with no remaining evidence is missing.

Use a stable reference for each independently required fact. Two jobs need two
references. Keep at most 2,048 facts across 128 historical subjects. A known observation
replaces only its own reference. Missing or expired evidence marks that subject and
its dependents unknown. A withheld observation blocks the entire document, even
after expiry, until the same subject, source and reference supply known evidence again.
A report cannot restore or extend an assignment. No fixture adapter reaches the real
journal, writer, queue, signed lists, jobs or watcher. Their owners still control them.

## Read and recover

A fixture name follows the private key grammar. Each fixture has one private
operational SQLite database under
`~/.cache/in-the-loop/pairs-briefing-fixtures/NAME/in-the-loop/`. Only `init`
creates it. The existing store writer lock serializes updates in that fixture.
This is an isolated instance of the store. No new code runs in today's follower.
The register is authoritative only inside the rehearsal. A projection never decides
whether an external event was recorded.

Each accepted input reprojects the current facts. `ingest NAME` checks time again
without accepting any input. The projection checks dependencies over the previous
and new edges, with a visited set for cycles. A selected subject review cannot renew
the others. A current item needs a review covering its dependencies. A missing source
yields a gap, an absent roster yields empty arrays and partial coverage, and an
expired review is aged. An expired side note ages independently. If a question,
answer, hold or task expires, the linked work is uncertain until reconciled.
The latest warnings per kind and seat survive later arrivals, up to eight, with
assignment and group warnings first. No live cross-links are emitted.
The interpreter is unknown and `canRefresh` is always false.

`read NAME` returns a valid document for at most 60 seconds and never beyond an
input expiry. After expiry, ingest again. A failed read exits 3 with the contract's
withheld or unavailable answer. A private witness is checked on both sides of the
snapshot. An interruption keeps the read closed. Run `ingest NAME` first. It finishes
an input that was already committed, which would only conflict if repeated. If the
answer is still `interrupted`, the input was not accepted. Repeat it exactly, or
explicitly use `rebuild NAME` to abandon it and replay only the accepted register at
its original times into a new epoch. A database-only rollback or corrupted register cannot
be trusted for recovery. Use a fresh fixture in that case. Never restore the witness
and store together. This design does not defend against a program with access to
both private files. No live use or authority is granted.
