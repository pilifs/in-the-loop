<!-- The template of a family's fork record (`llm-dlc/loops/forks/FAMILY.md`), read by `llm-dlc/tools/fork_record.py`.
It has three parts, each between its own pair of marker lines: `record` (a new record), `entry` (one past fork
session) and `story` (the headings a fork writes a case turn's story under). Edit this page to change what new
records, entries and stories look like. A record that exists is not rewritten from it: the tooling changes only
what stands between `facts` markers, and adds a story once. `{family}`, `{session}` and `{title}` are filled in. -->

<!-- template: record -->
# Fork record: {family}

Every new fork of this family's parent session is told to read this page before its first case. It is guidance,
not a script: a fork chooses its own approach. Before a fork solves a major snag, it checks here whether an
earlier fork met the same one.

Who writes what:

- **The tooling** (`llm-dlc/tools/fork_record.py`, called by the brief queue) writes what stands between a
  `facts` marker and its end, from the records, and rewrites it whenever the records change. Don't edit there: an
  edit is undone.
- **A fork** writes the story of each of its case turns in its own case folder (`CASE/fork-story.md`). The
  tooling adds that story to the fork's entry once, when the turn has landed.
- **The parent** keeps its own section, and curates each entry when the entry's round is back: it checks the story
  against the records, corrects and trims it, and marks what is settled. An entry stays near 40 lines outside its
  facts; the detail lives in the files it points to.

<!-- facts family -->
<!-- /facts family -->

## The parent's section

### What the brief is after

*(the parent writes this)*

### What is settled

*(results and decisions a fork can build on without checking again, each with the record that shows it)*

### Conventions

*(names, layouts and habits the family's cases share)*

### Where things are

*(scripts, harnesses, hint files and models, by path)*

## Past fork sessions

One entry for each session that worked this family's cases, oldest first.

<!-- entries -->
<!-- /entries -->
<!-- /template: record -->

<!-- template: entry -->
<!-- entry {session} -->
### {title}

<!-- facts {session} -->
<!-- /facts {session} -->

<!-- /entry {session} -->
<!-- /template: entry -->

<!-- template: story -->
## What I set out to do, the approach I took, and what worked

## Major snags

For each: what it was, how it was solved or not, roughly what it cost, and where it is in the log (the snapshot,
and something searchable such as a commit id or a heading).

## What to reuse

Scripts, harnesses, hint files and models, each by its path.

## What I would tell the next fork, and open questions
<!-- /template: story -->
