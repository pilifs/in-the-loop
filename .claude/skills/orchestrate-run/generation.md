# A generation phase

A page of the [`orchestrate-run`](SKILL.md) skill: read it in full before you start or judge a generation run, and
again after a compaction. What [`SKILL.md`](SKILL.md) says of every run holds here too.

When the user gives a **list of pull requests** instead of a brief, a **brief author** writes the brief first. The
brief is then queued right after its list, and goes through a setup phase and a domain run exactly as any other, before
the next list is generated (the user, 2026-11-25: a list proved before the next is written lets the later runs learn
from the earlier ones; `generatedBrief=end` queues it at the end instead, as until then). The three phases each keep a
session of their own, and you orchestrate all three:

| Phase | Agent (default) | Session |
|---|---|---|
| Generation: `single_run.py generate` | Codex Astra 6.2 at ultra effort, compacting at 600k tokens | the brief author's, continued by every generation (`generateSession=previous`), never the domain runs' |
| Setup: `single_run.py setup` | Claude Opus 5.5 at high | a new one for each brief |
| Verification: `single_run.py start` | Codex Astra 6.2 at max | the domain runs', continued by every domain run of the same kind and client |

These are the settings of the `pull-requests` kind, kept in `llm-dlc/loops/brief-kinds.json`
(`brief_queue.py defaults` shows them; [queue.md](queue.md), *The settings of a kind*). A list's own settings
stand over them.

The author's instructions and the brief's format are the user's handoff, `llm-dlc/loops/brief-generation-handoff.md`
(theirs, unchanged), wrapped by the two texts of `llm-dlc/loops/brief-generation-template.md`:

```bash
python3 llm-dlc/tools/single_run.py generate NAME-generate --input LIST.md --output llm-dlc/loops/NAME-brief.md \
  --workspace WORKSPACE
```

The brief author researches and writes; it builds nothing and submits no job. It keeps a record
(`llm-dlc/loops/NAME-brief-generation.md`) of which pull requests are written, and commits the brief and the record
each cycle. A list of twenty pull requests can take several cycles.

Both texts give the author **four rules for each case**, beside the handoff (VF-075, 2026-11-27):
- a claim row with the role `Variation`, which repeats the case's main observation with exactly one input changed (the
  reversal, where the behaviour depends on order) and says what each revision should do;
- the order stated and checked wherever the code under change produces one, never "either order" there;
- the cheapest observation that shows the change: a public call before a database, a broker, a server or a child
  process, with the reason in the technical notes when a heavier one is needed;
- a claim row with the role `Remaining defect` wherever the landed code still looks wrong to the author, or newly
  wrong where the parent was right, with what each revision should do. A review heads with what these rows observed,
  and each reaches the register's candidates by itself (`verification/review-candidates.md`).

With "The brief is complete" the author gives its own counts of these, and writes them into the record.

Both texts also have the author **look up the earlier work** on each repository of the list before it writes a case
(VF-097 item 6, 2026-12-03: a brief written to measure reuse within a project gave Commons IO #874 and #905 separate
fixtures, and pointed at none of the committed evidence on its repositories):

```bash
python3 llm-dlc/tools/earlier_work.py LIST.md --pins PINS.json --output llm-dlc/loops/NAME-brief.earlier-work.json
```

The lookup is deterministic and takes seconds. It reads this checkout and, read-only, the machine's bare mirrors;
it fetches nothing. For each repository it lists the catalog examples, the records under `verification/projects/`,
the setups with what came ready or was withheld, the results pages, and the entries of
`verification/projects/earlier-evidence.json` (evidence whose files name no repository: add an entry in the commit
that adds such evidence). Under `sharedFixtures` it proposes, each with an id (`EW-1`), which of the list's cases
change the same file, the same test class or the same package, and which earlier record a case could start from.
Without `--pins` it takes the revisions on record for a pull request, and where neither is there, or the mirror lacks
a revision, it says so and proposes only that the cases are of one repository. You can run it yourself on any list,
without `--output`, to read its page.

From it the author writes three things:
- in each case section, the earlier evidence that bears on the case, by path, or that none does;
- one fixture where the lookup proposes one and the cases allow it, with what each case adds and the proposal's id,
  or the id and the reason it was not followed;
- the lookup's `askTheRunToRecord` sentence, so that the run's results say what was reused, from which path and at
  which revision.

**Judge its cycles as any run's:**
- continue while pull requests are left to write;
- stop when it says "The brief is complete" and the record agrees, or when what is left needs the user (a private
  repository, say).

`brief_queue.py`'s `brief` step then checks that the landed brief names every pull request of the list. When one
is missing, it says so and the landing is undone in the queue's record: continue the run
(`single_run.py generate NAME-generate`), and `next --finished` lands it again. A filter stop or a lost session is
handled as for a domain run ([`queue.md`](queue.md), "When a client refuses a session"), with a new name and
`brief_queue.py set NAME run=NEWNAME`. Record a new author's session with
`brief_queue.py defaults --last-generate-session ID`.

The same step counts what the brief shows of the four case rules: the cases with a `Variation` row and those
without, the `Remaining defect` rows, and the cases whose words leave an order open. The count is `caseRules` in the
output of `next`, with a line for the user, and it is in the queue's log. It refuses nothing, and the brief's setup
phase starts as before: pass the line on to the user with the author's own counts, since whether a row keeps its rule
takes reading the case, and the user compares the brief themselves. `brief_queue.py rules FILE` counts any brief the
same way.

The same step counts what the brief names of the lookup, when `NAME-brief.earlier-work.json` is beside it:
`earlierWork` in the output of `next` and in the queue's log, with a line for the user. It gives the proposals named
by id out of those made (and the ids not named), the earlier records that bear on a case and are named by path, the
evidence paths named, and whether the brief asks the run to record what it reused. It refuses nothing either. Read it
as you read the count of the rules: a proposal's id in the brief says the author saw it, not that the fixture is
shared well, and a `same-package` proposal that was declined with a reason is a good answer. When a brief names none
of several proposals, or does not ask the run to record its reuse, say so to the user with the line: whether the brief
is amended before its setup phase is theirs to decide. A brief with no lookup beside it (the author did not run it)
has no `earlierWork`: say that too.
