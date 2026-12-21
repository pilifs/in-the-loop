# Does the memo tell the whole story?

A worker asks for a change on spread 9. A second worker wants those exact
words saved. A mediator picks 9 for protection. Should the author see the
original objection too?

## Try it without a model

From the repository root, with Python 3.11 or later, use a new directory.

```sh
study=loops/pelican-swarm-benchmark/board-study
python3 "$study/review.py" --story 618 --out "$HOME/pelican-board"
python3 "$study/challenge.py"
```

Open **board.html**. Select the first round and find **0618**. Follow
the original argument, the defense and the memo to the three edits.
**Brief** and **Echo** were given identical starting inputs. They kept
all twelve spreads’ words. **File** got the original dispute as well.
It changed only spread 9. The story's number stays the same across the
four studies. The recommended version can change.

Open **Could the writer meet both demands?** to compare compatible
requests on the same population. Try **0648** and **0147**. This time the two workers chose different
spreads. In 0648 only File changed the requested spread while protecting
the other one. In 0147 only File left every spread alone. Select a count
to find other examples. **Outside the board** lets you inspect the 800
stories missing from the experiment. All ten writing rooms started with
100 complete stories each. The [plan](board-study/plan.md) explains the
selection before the new edits. The [results](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md)
give the evidence and limits.

Try **0926** for the version both executives recommended. Even after five
additional rounds it has *ring* in the middle and at neither end. No edit
on the ballot in this branch passed the word rule for that story. A
rule that prefers passing edits would have had no alternative to select.

**Compare two reviewers** opens two independent readings. Follow a
citation or restore either reviewer's filters. Use **Ask a reviewer** to
download a question with a link to this inventory. A recipient can append
the fragment to their copy of the same page. The free-text search stays
local. A reviewer can also export an assessment draft. Compare two saved
drafts by running

```sh
python3 "$study/review.py" --drafts "$study/investigator.json" draft.json --out "$HOME/pelican-return"
```

The program recalculates both selections and verifies every citation.
**discussion.json** identifies exclusions, unknowns, changed membership,
sources and both assessment digests. Names are self-declared. The program
cannot authenticate a reviewer or validate an interpretation. Read free
text before sharing it.

## Replay three decisions

Open **Replay the worker rules** or run

```sh
python3 "$study/review.py" --prefer kept --extend both --cap 3 --out "$HOME/pelican-rules"
```

* Keep the blind choice, or prefer preserving the defended spread,
  changing the critic's spread or passing the literal check. Override
  only when the preferred measurement clearly favors the other edit.
* Either worker, both, the critic alone or the defender alone may extend
  the discussion after two rounds. Only an exact MORE counts.
* Stop after two to five rounds. All these policies shorten or retain the
  allowed discussion window.

**policies.json** reports 64 combinations and the requested replay in
detail. A different winning edit needs two new reactions. Shortening
a debate gives an earlier text, whose identity with the later text has
not been established. If both final versions are known but an input to
the match changed, ask for another ballot. An earlier missing response
on either side takes precedence. Echo never enters a ballot. Counts of
known results can shrink. No replacement response is synthesized.

## Follow the evidence

With a matching `itl` executable on PATH, run

```sh
python3 "$study/routes.py"
python3 engine/python/itl_inference.py "$HOME/pelican-board/history.jsonl" \
  --pin 4a789baf84d21dd84979f44ad458df6c85f80b9de7eddb5e1271bac63f679430 \
  --bypass post/stand1-617 post/digest1-617 prompt/brief1-617 \
  --bypass post/stand1-617 post/digest1-617 prompt/file1-617 \
  --bypass post/stand1-617 post/digest1-617 brief1-617
```

The history uses zero-based suffixes. The first request depends on the
defense through the mediator alone. The second has an additional direct
route. The **assessment** of the first edit also has a direct route,
since the checker needed the defense to tell which spread to compare.
Using that last path to claim the author saw the original defense would
be a mistake. Try `--show prompt/file1-617` for the ordered fields.
The [inference reader](../../engine/python/inference.md) also supports
graph cuts, missing observations and changing comparisons.

To try your own measure use `from review import load` in the study
directory. With `h, data = load()`, query the measured edits by story
and round. For example

```python
counts = h.watch_patterns(kind="retention", by=["story", "round"],
    arm="arm", arms=["brief", "echo", "file"], measure="addressed",
    where={"round": 1}).directions()
print(counts)
```

`addressed` means the words at the requested position changed. `kept`
means the defended position retained the same sequence of case-folded
word tokens. These measures ignore punctuation. They require two texts
with twelve nonempty parts and a readable position. If a spread moves,
its old and new positions can both count as changes. `relayed` compares
the mediator's and defender's numbers. It says nothing about whether an
argument survived. The separate `passed` check uses the [clinic](clinic.md)
word and spread rule. None of these measurements assesses literary quality.

## Private reproduction

Only the live command starts clients. Supply the [clinic](clinic.md)
directory, its verified lock digest, both parent directories and the
pinned kit. Use fresh scratch outside the checkout. The same transient
scope holds all workers. The maximum is 9,466 posts before retries,
10,412 client attempts in total. The client timeout is 90 seconds.
A retry adds an instruction to correct the response format. Filter on
`attempts` to examine this difference.

```sh
loop=loops/pelican-swarm-benchmark
python3 "$loop/board.py" plan
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- \
  timeout 3720 python3 "$loop/board.py" run --kit "$kit" --root "$root/live" \
    --parent "$clinic" --pin "$clinic_lock" --council "$council" --original "$rooms"
```

Use the printed board lock digest as `board_lock`. To check the complete
history and rebuild the portable tables without calling clients, run

```sh
python3 "$loop/board_review.py" "$root/live/board" --pin "$board_lock" --parent "$clinic" \
  --council "$council" --original "$rooms" --private --out "$root/checked"
```

Keep **private.html**, **attempts.jsonl**, run directories and raw
records private. The four public tables omit writing, reasons and
provider replies. The reader reconstructs roster, randomization, branches,
ballot positions and prompt dependencies from their shared schedule.
It checks the counts for consistency. Independent readers need the private
versions to remeasure words, verify actual input bytes and inspect specific
arguments. Even that capture ends at the client boundary.
