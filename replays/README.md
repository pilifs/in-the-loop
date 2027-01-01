# Replays

**Given the same facts, would today's code make the same decision?**

Real runs leave a record of what the tools knew and what they decided. We
keep small examples here so that a change to a rule can be checked against
past work on every commit. We can check [whether a job delivered what it
promised](jobs/component.py) without running it again, or how the writer
would handle a revision without moving the line.

## Try one

From the repository root, run

```sh
python3 lib/tools/replay.py run moves
```

The [moves component](moves/component.py) passes two facts about Git
ancestry to the [writer's decision function](../factory/landing/landing.py).
Each row is a saved case.

| Relationship to the current tip | `already` | `forward` | Expected answer |
| --- | --- | --- | --- |
| [The revisions are identical](moves/17b0931e42.json) | true | true | `already` |
| [The incoming revision is ahead](moves/7450008be2.json) | false | true | `forward` |
| [The two lines diverged](moves/860fe517e2.json) | false | false | `merge` |

The first row catches a subtle mistake. When the revisions are identical,
both ancestry checks succeed. If a refactor checks `forward` first, the
writer stops recognising work it has already landed. Two booleans are
enough to expose the change on any checkout, even without the original
writer ledger.

## Reading history across workspaces

The [job start replay](starts/component.py) needs the runner's attempt records beside the shared
jj store. A private checkout has the same decisions but usually lacks the jobs' completion times.
Missing history leaves this comparison open. The [movement replay](moves/component.py) checks the
selected revision before a merge. For linear Pairs landings it verifies the writer's replay receipt
against that revision and the original request. A single parent alone cannot establish this.

## What we keep

Each folder covers one component. Its `component.py` separates reading
records (`history`) from deciding on plain data (`answer`). The
[replay tool](../lib/tools/replay.py) can select records that exercise
branches missing from the saved cases and trim away irrelevant input.

- A case holds an `id`, an `input` and an `answer`. When a different answer
  is right today, `now.answer` and `now.why` preserve the correction alongside
  the original.
- A `made-up-*.json` case covers a situation no run has recorded yet. Its
  `why` explains how we know the expected answer.
- `known.json` ties a reason to an exact difference in a historical record.
  A different change to that record raises a fresh warning.

**Saved cases are public.** Keep private history on the machine that
recorded it. Where records contain people's or agents' words, the component
uses `public` to remove them. A shortened case establishes the answer for
that input alone.

## When an answer changes

Run `python3 lib/tools/replay.py run` for all saved cases. The precommit
check also runs replays. **The tool can exit zero even when answers differ.**
Read the named case and decide which answer is right. A real run can
preserve a bug as faithfully as it preserves the intended behaviour.

- If the code regressed, fix it. If a real run exposed a new bug, save the
  record with the correct expected answer so the replay demonstrates the fix.
- If the rule changed deliberately, keep the reason with the new answer.
  See [how to save, accept and review cases](../lib/README.md#replays).
- Keep tests for effects the decision alone cannot establish, such as two
  writers racing or a process crashing midway through a write. Before
  [replacing a test](../lib/README.md#replace-a-test-by-a-replay), check
  which mistakes only that test catches.
