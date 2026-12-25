# A setup phase

A page of the [`orchestrate-run`](SKILL.md) skill: read it in full before you start or judge a setup run, and again
after a compaction. What [`SKILL.md`](SKILL.md) says of every run holds here too.

With `--setup`, or when the user asks for setup to be done first, a **setup agent** prepares what the brief needs
before the run you were asked for (the domain run) starts. Since 2026-11-28 it does so through the
[`/run-setup`](../run-setup/SKILL.md) skill, and does none of it in its own session: it writes one request (every
case with its pinned revisions, each task with the level it must be ready at, the tools, where to resolve from),
and the skill's jobs pin the inputs into an input lock, fetch and verify what each task's build asks for, and prove
each task with no network. The agent makes the judgment calls and records them. What comes out is the lock, a
readiness receipt for every task, and a setup record in five fixed sections, from which the domain agent starts.

The first setup phase was on 2026-11-22. Claude Opus 5.5 set up the Spring and Java data brief in two cycles, and
Codex Astra then scaffolded and scored the whole brief in its first cycle without fetching anything. Use one for a
brief that names upstream sources, releases or builds; work inside this repository needs none.

```bash
python3 llm-dlc/tools/single_run.py setup NAME-setup --brief FILE [--workspace WS] [--model ID] [--cycles N]
```

- **Its texts are the repository's,** [`llm-dlc/loops/setup-agent-template.md`](../../../llm-dlc/loops/setup-agent-template.md),
  with the brief and the record filled in. `setup` refuses texts of your own. They are no more yours to change
  than a user's are: a run the template no longer serves is ended, and the template is changed by a commit, as
  any other file is.
- **The agent is Claude Opus 5.6 at high effort** unless `--client`, `--model` or `--effort` say otherwise. Give it
  the workspace the domain run will use, so that what it commits is there.
- **Watch it as any run, with two more judgments.**
  - **It keeps to its role.** It commits its request, the manifests and jobs the skill writes, the lock, the
    record (`llm-dlc/loops/BRIEF-setup.md` by default, or `--record`) and nothing else of its own. If a commit of
    it touches `lib/`, `jobs/`, `examples/`, claims, sidecars or adapters, answer `stop`: it has drifted into the domain work, which the domain agent does. If another cycle repeats the same work, inspect its batch and outstanding inputs before continuing.
  - **It builds nothing inline.** A setup agent's cycle that ran `git clone`, a download, Gradle, Maven or a test
    in its own shell did the recipe itself (VF-072 item 6). Answer `stop`, say so in the reason, and start it
    again: the request it wrote is the place for that work.
- **Its jobs are yours to keep moving,** as any run's are. The pin job comes first; then one job a task, each
  waiting for a readiness you admit (`python3 jobs/pipeline.py resolve`, at each look, as
  [`/run-verification`](../run-verification/SKILL.md) says). The setup agent waits briefly for its own batch in the same cycle and reads results across workspaces.
  If a cycle ends with only job waits outstanding, answer `stop`. In the integration checkout run
  `python3 llm-dlc/tools/single_run.py jobs NAME-setup`. Once the rows settle, review any blockers, then
  use `python3 llm-dlc/tools/single_run.py start NAME-setup` in that same checkout. The writer reopens
  the private head even if collection advanced the line. A missing setup record means the phase is
  unfinished. Leave the private commits in place and omit `--leg-id` and `--start-revision` for an
  ordinary continuation. Check the completion receipt before intervening in a controller reservation.
- **What waits for the user** is the user's: a source fetched from outside the list and proposed for it, or one a
  task waits for under strict mode (`python3 jobs/pipeline.py sources` lists both), a stand-in the agent proposes for a repository that is gone, a
  signature that fails to verify. Relay it with the command that is theirs to run, and don't answer it yourself.
  So is a case withheld as `needs-network`. Ask before the brief starts: say which test it is and what it lacks, and
  whether the case can go on without it or should wait. A run with a network is no answer.
  Something refused (the classifier, a permission) is recorded by the agent and not worked round. A readiness
  that is withheld for want of an input no allowed source has stays withheld: it is a result, in the record.
- **For an early preparation**, follow the [named watcher handoff](queue.md#early-setup) after judging
  the same setup record. Leave acceptance, delivery and the later domain start to the queue.
- **For a standalone setup**, when it says setup is complete, answer `stop`. Then:
  - land it if it had a workspace;
  - read the `## Setup record` section of its record. It is written by `python3 jobs/setup.py record`, in five
    sections: what was asked; what is ready, at which level, by which receipt; what was withheld, and why; the
    judgment calls, and by whom; what a domain agent may and may not rely on. Send the agent back with `start` if
    a task the brief needs is neither ready nor accounted for, or a judgment call has no reason;
  - run `single_run.py notes NAME-setup`, which puts the section into the brief, and refuses a record that lacks
    one of the five. Add `--to FILE` for each other copy the domain agent reads, such as the user's original when
    the prompt names that one;
  - commit the copy in the checkout;
  - start the domain run with the user's texts, as step 1 of [`SKILL.md`](SKILL.md#1-start-it) says, in the same
    workspace.

  Tell the user in a few lines what is ready and at which level, what was withheld, and what waits for them.
- **Mid-proof, the domain agent uses the same skill.** A case that reaches a task its setup never made ready is a
  request the agent adds (`python3 jobs/setup.py add`), a job of its own that waits, and a resolution you admit:
  nothing of the run stops for it, and no failed job is spent finding out what is missing.
