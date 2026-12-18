# Investigate a decision

[Compare two attempts](../cli/README.md#why-did-todays-run-differ) first. Then use Python 3.11+
and the same binary to follow a decision to its sources. In a new private directory run

```sh
itl python .
itl python --inference .
itl demo case
head=$(python3 itl_inference.py history.jsonl --local --offline case/history)
python3 itl_inference.py history.jsonl --pin "$head" --trace 00000000000000000000000000000004
python3 itl_inference.py history.jsonl --pin "$head" --search attempt capture eq '"unavailable"'
```

For your own sessions, run the capture command inside the worktree with a new output path and omit
`--offline case/history`. Supply `--at HEAD` for an earlier journal head. The wrapper can show declared
context, file inputs and a result without knowing a single word of a provider request.
Use `--show ID` for a single row, `--compare ID ID` for fields and ordered links,
`--edit ID ID ID` for three simultaneous changes and `--hold ID` to keep a particular representation fixed.
The two pins serve different purposes. The journal head identifies what the wrapper stored.
The inventory hash identifies what this reader exported.

## Ask a different question

An application can append observations while a search is open. The reader validates each reference against
an earlier occurrence. Give a correction a new ID and link to the earlier row. Keep its observation time
separate from the time it describes. Preserve the original when an explanation changes.

```python
from itl_inference import Ledger, pin

h = Ledger()
h.add("rule", "document", "local fixture", facts={"text": "Check the registration first."})
h.add("short", "memory", "summary tool v1", facts={"text": "Check the registration"},
      links=[("span", "rule", "preserved prefix", [0, 0, 22])], mode="derived")
watch = h.search("attempt", "model", "eq", "one")
before = watch.answer()
h.add("try", "attempt", "fixture request", facts={"model": "one", "capture": "complete"},
      links=[("included", "short", "request item 0")])
after = watch.answer()
print(after, h.trace("try"))
with h.native() as engine:
    print(engine.plan(["rule"]))
    print(engine.plan(["rule"], hold=["short"]))
with h.history(["try"]) as graph:
    print(graph.fork(["rule"]).verify().status("try"))
```

A span compares nonempty UTF-8 bytes at source offset, destination offset and length. Equality says
nothing about meaning. The direct inclusion here is only `short`. The path also shows `rule`.
Record a span only if both texts may travel with the review. Otherwise use a declared source link.
Represent each context revision explicitly and give each attempt, retry, result, action and check its own
occurrence where separately observed. The same representation may arrive more than once.
Use an ordered list of links with the evidence for each route.

| Link | What the observer claims |
|---|---|
| available, selected | Stored or retrieved. Neither implies delivery. |
| included | Direct item in a captured request, in order. A reference can be the entire item. |
| from, span | A transformation names a source or retains checked bytes. |
| uses | A recorded dependency, including a local declaration. |
| previous, retry, references, cites | A relationship worth following, without a refresh dependency. |

An attempt's `facts.capture` is complete, partial, reference, prepared or unavailable. Empty inclusion
under partial capture only describes the observed portion. Prepared and unavailable return null.
`trace` follows included, from, span and uses. Inspect each linked row's basis. Its `later` list
contains direct subsequent links in this inventory, even citations and rejected retries.
Use `Ledger.rows()` for other joins, filters and domain checks. Code comes from the reader.
Nothing in the inventory chooses a command, file to open, module, model or evaluator.

Native refresh follows those four dependency types. A derived calculation can be reconsidered,
an external step requires new work, an opaque step lacks a recipe and a gap lacks evidence.
The default is external. A join on a reachable path can still need another parent's return.
The plan lists the first stops along each path and performs no work. Holding a representation cuts
that path under an explicit assumption. The ordinary History projection follows dependencies beyond
such stops for [downstream impact and selective sharing](README.md#send-one-question-without-sending-your-history).
It treats each row as one unit, including an invocation's outcome. Use History.local for
time-sensitive picks and file substitution on a journal.

## Challenge a selection

```python
from io import BytesIO

packet = h.review(after["question"], reviewer="editor", cites=[["short", "text"]],
                  interpretation="The missing condition may matter.",
                  challenge="The worker might have retrieved the original.",
                  experiment="Keep the task fixed and vary access to the original.")
peer = Ledger.read(BytesIO(h.export()), expected=h.revision)
print(peer.verify(packet, expected=pin(packet))["answer"])
print(peer.search("memory", "text", "contains", "first").answer())
```

Share **only permitted inventories**. They contain all rows, including exclusions, sources and text.
Pass both SHA-256 pins independently. A pin checks bytes, never authorship or truth.
A return binds a reviewer, question, selection, field citations, paths, objection and experiment.
Use `--verify RETURN SHA256` beside the inventory, or write another return using `review`.
Only if advice is reused, call `h.advice(packet, expected=pin(packet))` at the reviewed head
and record the resulting ID as an input of that later attempt.

Each `itl-selection/v1` partitions the named kind through the indicated observation count.
`eq` compares typed JSON values, `ge` compares numbers, and `contains` searches literal text.
Absent and null fields, declared gaps and unsuitable operands stay unknown. A live search tests only
the appended suffix on update. Materializing an answer copies its groups. Earlier returned answers
remain independent. Store a prefix with `h.write(stream)` and its revision to reopen that head.
The reader expects canonical JSON lines in order and retains one copy of each line in memory.
For very large histories split at independent sessions or use a bounded window with explicit missing inputs.

## Compare matched cases

To ask whether the same reviewer requested a different record after the menu changed,
use the [Pool trial](../../loops/java-formal-verification/pool-trial.md) inventory and run

```sh
python3 itl_inference.py "$history" --pin "$head" --pairs \
  '{"kind":"attempt","by":["item","model"],"arm":"view","left":"plain","right":"domain","measure":"route","where":{"stage":"ask"}}'
```

In Python use `h.pairs(**question)` with the same fields. Pass that question to `h.review` to bind
an assessment to the results. The calculation uses the stated key, with typed JSON equality.
Choose the key carefully. Identical labels from different jobs need not describe the same case.
Only a pair with one record on each side and two known measurements can be `same` or `changed`.
Missing sides, missing measurements and duplicate observations stay `unresolved` with their IDs.
Definite mismatches go to `excluded` and gaps in filters or keys to `unknown`. The population
is the named kind. A case absent from both arms needs an independent roster to be detected.
This is a new grouping at each head. It makes no assumption that the setting caused a difference.
