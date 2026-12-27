# Judge what a proof found

A proof can refute a claim, or confirm a defect it predicted. Somebody then has to say what that is worth: a report, a
question or nothing. Do it in the session that ran the proof, before it ends, because you know the program best.

1. [Could it be a security problem?](#first-ask-whether-it-could-be-a-security-problem) If you can't rule it out, stop the case.
2. [Does it still happen in the newest release?](#then-ask-the-newest-release) `python3 factory result check "$case"`
3. [What is it?](#then-judge-it) `python3 factory result judge "$case"`
4. [Can a small program show it?](#show-it-with-a-program) Only for a report or a question.

What you [noticed beside the claims](#what-you-noticed-beside-the-claims) takes the same way.

The landing records the judgment. Only the user files a report. `python3 factory upstream` lists what is ready for them and
what still needs an agent.

## First ask whether it could be a security problem

Could somebody use the result to harm people who use the project? Think of input from outside that skips a check,
reads or writes what it shouldn't, mixes up users, or makes the program hang or run out of memory.

- **No.** Write `"attack": "no: REASON"`, for a predicted defect in `plan.json` and for any other result in its judgment.
- **You can't rule it out.** Write nothing about it, stop the case and go on with the others.

```sh
python3 factory result hold "$case" --why "what somebody could do, and how"
```

Then look up what the project's own security policy says, usually `SECURITY.md`, at the version you tested. Run the same
command again with what you found. It adds your text to the reason, with your session and the time:

- **Is this in scope?** Give the sentence that puts it in or out of scope, and its link.
- **How does the project want reports?** Say so if it refuses reports written by AI. Some projects ban the sender, and that
  would be the user.
- **Or write** `no policy found`.

The policy helps the user decide. It is never a reason not to hold: if in doubt, hold first. Open only the policy file, in a
local copy of the source if there is one. Never search the web for the finding itself.

While a case waits it can't land, nothing its jobs measured is pushed, and no session log is uploaded. The command
answers with a number such as `H1`. Say no more than that in commits, notes and messages. The reason stays on this
machine. Only the user reads it and decides, in their private terminal, with [`held_results.py`](tools/held_results.py):
`show` lists what waits. At the `show H1` prompt, press Enter alone to read the reason. Any other answer cancels.

- **Every session that saw the case runs the command.** Use the original case path even after its files have left the
  workspace. The session joins the hold and its log stays here too. Repeating a note adds the session only.
- **A hold covers all that lies below the case,** its assessments and the caller's input included, in every commit that
  would go out, even if a later one takes the file away. Only its registration can go on with the brief:
  its own `comparison.json`, `routing.json` and `handoff.json`.
- **The results of other jobs go on.** A collect leaves out each job that would bring a held file, together with its row in the
  day's index and its line in the commit message. If its files are in the main checkout already, the next collect takes them out
  again and keeps a copy, so leave them there. Once the user clears the case, its result is collected like any other,
  also if its collection [was replaced on the line](specification.md#isolate-a-kept-collection-before-a-checkpoint) before.
- **A job's own folder goes only as a whole.** Whoever holds a file in it holds the folder. If the user keeps it, `--may-go` has to
  name everything in it before its result is collected.
- **A case the user keeps stays private.** They can name parts that may be published all the same, such as `runs`.
  Check those files and their history first. Collected outputs can include claim text, arguments and source
  files. Permission covers the named paths across outgoing commits and can also release the job's result record.

### Before the next push

Start with `python3 factory redaction list`, then `python3 factory redaction impact` for a new local comparison.
A waiting hold pauses every public log upload for this repository. A kept hold covers its registered sessions,
including sessions shared with a cleared hold. Private archive transfers and the runner operate independently.

Use only the number in messages. In your own private terminal, `python3 llm-dlc/tools/held_results.py show H7 --impact`
asks before showing paths, exceptions, job records and participants. Check for missing reviewers, helpers and
watchers. Press Enter separately for the reason. A held ancestor still blocks a later revision that removed the file.
Wait for the person’s decision or consider the earlier candidate with a full checkpoint check.

A review item such as `R12` is separate from a hold. Its [local inventory](loops/itl-redaction-implementation-brief-results.md)
may omit older logs, published copies and missing evidence. Only a person in a private terminal can inspect by
session with `python3 llm-dlc/tools/sync.py review inspect --session`. Add `--digest SHA` for one exact snapshot.

For the person, `python3 llm-dlc/tools/held_results.py history H7` shows the recorded settings.
`python3 llm-dlc/tools/held_results.py restore H7 C2` proposes the settings just before C2. Check the
registered sessions, outgoing job records and outstanding transfers. An omitted exception can close an
earlier permission. A directory exception includes earlier versions and future files. Omit `--why` when
using `keep` or `clear` to type the reason privately. Restore always asks for a new reason.
Type `yes` only for the preview you intend. A change cannot recall a publication or withdrawal.

What a job returned is on the line as soon as the job has finished, often before anyone has judged it. So a push asks the
same question, and waits until somebody has answered for each claim that a job found false on the project's current code,
or not as predicted. Do it as soon as you see the result.

- **In a case, judge it.** `python3 factory result judge` passes each `attack` answer on, even while the release check is
  still running. If it names something that no judgment covers, answer for that yourself.
- **An experiment or an example has no judgment,** so answer yourself. The first line lists what is open, the second one
  answers. `NAME` is the experiment's folder in `verification/experiments`. For an example or a case give the whole folder.

```sh
python3 factory result answer NAME
python3 factory result answer NAME CLAIM... --why "no: the caller gets its own data back"
```

- **Claims that are false on purpose need an answer too,** such as `"no: we made this one false"`. What a brief calls
  negative can still say something true about the project.
- **An answer holds in later jobs until the claim changes:** its entry in a plan or a registration, a question's input, or
  the code or model that was there. A claim without an entry is asked about again at each commit. If your own claim was
  wrong, say so. The repaired one gets its own question. A push doesn't see a change in a Python script, so give the claim
  a new name then. Answers stay on this machine, beside the held cases.
- **If you can't rule it out,** stop the case, or an experiment's run: `python3 factory result hold
  verification/experiments/NAME/runs/RUN --why TEXT`. If the job did not pass, stop its own folder in
  `verification/results/`. Once a person has let it go, answer with `"no: a person looked at it, H1"`.
- **Write results so that a push can read them,** in an experiment and in a case's own script: `.json` or `.jsonl` files with
  an `id` for each claim, the `side` (`parent` for the code before the change) and a `verdict` of `established`, `refuted` or
  `open`. In other forms it finds words such as `refuted`, `violation` and `counterexample`, and numbers of failures or
  mismatches. It takes the status `failed` for a job's. A file that names no claim is listed as the claim it is called after
  or by its own name, and an experiment's proof without any verdict by its job. A predicted defect that did happen counts
  as well.

## Say three things before the proof

A claim that predicts a defect (`Remaining defect`) answers three questions in `plan.json`. No job runs without them.
`project_plan.py check` asks for what is missing.

```json
"promise": {"says": "Returns the configuration of all loggers", "url": "https://docs.example.org/logging", "from": "documentation"},
"notice": {"who": "Whoever lists the loggers after one was garbage collected", "effect": "exception", "input": "unusual"},
"attack": "no: the caller only gets an exception, and nothing from outside reaches this call"
```

- **Who promised otherwise?** Give the sentence, its link and where it stands: `specification`, `documentation`, `test` or
  `change` (the pull request's own description or discussion). If nobody did, write `"none: REASON"`. Then it is a question, not a defect.
- **Who would notice, and what?** Data that is lost or wrong (`data`), a `hang` or leak, an `exception` nobody expects,
  or a wrong `message`. With `ordinary`, `unusual` or `contrived` input.
- **Could somebody use it to harm people?** The question above.

A result nobody predicted gets the same answers when it is judged.

## Then ask the newest release

A maintainer first wants to know whether it still happens. Run the case's own program on the newest published JARs:

```sh
python3 factory result check "$case"          # one job. Several cases can share it
python3 factory result check OWNER/NAME       # all cases of a project that wait for it
```

Ask once the case's own job has returned. A held case stops the request before it creates a job. Repeated
paths in one request run once. Commit the job like any other. Its [readiness](../jobs/README.md#setup-a-running-case-asks-for)
picks the releases and fetches their JARs before it starts. The job leaves `runs/JOB/release.json` in the case:
which release, how its class path was put together, what the program said there and what that means for each claim.

- **The controls decide whether it can be compared.** Stable controls have to behave as they did in the case.
  Each claim also needs its own named control to match the merged side, even when it changed between revisions.
  The check follows the measurement cited by the review. An interrupted attempt or a later repeat can cite a different job.
- **The pull request's own claim says whether the release has the change yet.** A defect the change brings in can still be
  stopped before it is released.
- **Dependencies stay as they were tested,** except snapshots, which become the newest release of their line. If the
  newest release can't be compared, the newest one of the tested line is tried.
- A project whose build doesn't name its Maven group has it in [`upstream-projects.json`](../verification/upstream-projects.json).

## Then judge it

```sh
python3 factory result judge "$case"          # a named assessment has its own folder
```

It shows what each result did before and after the change, and asks for what is missing. Write the answers to
`judgments.json` in the case, ask again until nothing is missing, and commit the file with the case. It is public once it
has landed, so write nothing in it that you wouldn't tell the project.

```json
{"schema": "judgments/v1", "results": [{
  "claim": "q6", "outcome": "report",
  "title": "Listing the loggers throws NullPointerException after one was garbage collected",
  "why": "The list looks up every name and no longer expects a null. Before the change the lookup created a missing logger.",
  "against": "The change was about the single lookup, and there a null is what the issue asked for.",
  "cause": "https://github.com/OWNER/NAME/blob/COMMIT/PATH/JavaLoggingSystem.java#L144",
  "upstream": {"on": "2026-12-22", "for": "getLoggerConfigurations, garbage collected", "issues": [], "fixes": []}
}]}
```

- **Look at the control first.** If it failed, your own setup is the likelier cause (`own-setup`).
- **Different is not wrong.** Read what was promised, and give the strongest reason why it is no bug.
- **Follow the call outwards.** Who can supply this input through a supported call? If nobody is worse off, it is `harmless`.
- **Read the discussion of the pull request first,** also what was written after the merge. The maintainers often name
  the result there, explain it (`intended`) or take the change back (`repaired`).
- **Search before you report.** Look through open and closed issues, pull requests and release notes for the symptom and
  for the input. Link only what is exactly this. If somebody was faster, no release check is needed. If the tracker
  can't be searched, the outcome is `open`.
- **Then open the file on the project's main branch.** A repair that isn't released yet, or a new sentence that explains
  the behaviour, shows up neither in a search nor in the release check. Of the first 39 results that looked worth
  telling, this took out four. `cause` is the line as it stands there today, as a permanent link.
  For GitHub, copy a link to the line in the project's file at a commit. The check can recognize a commit link.
  Only reading the current source tells you whether the line still applies.
- **One cause, one report.** Name the first result of a cause in `sameAs` of the others.
- **Don't start a proof for it.** If it takes one, the outcome is `open`, and `next` says which.

Give each claim one entry. The command marks each complete entry with `seen`, a short digest of the observations
it checked. The landing records only entries with a matching mark. A checkpoint also requires that mark
when a short judgment supplies the safety answer. A reviewer and date on the file do not cover
new answers added later. If a mark is stale, inspect the new observations, update the answer and remove its
`seen` field before running the command again.

The landing fills in the rest from the case and adds each checked judgment to [the list](../verification/review-candidates.md).
If a later job or release says something else, `result judge` asks again.

## Show it with a program

A maintainer wants to see it happen. Write one Java file without a package, `report/NAME.java` in the case, and name it in
the judgment: `"program": "report/NAME.java"`. Ten lines are often enough.
Next to it, `"shows"` quotes a piece of its output that only the defect prints. No result is offered to the user before
the program has printed that, so make sure the right output doesn't contain it too.
The judgment records the exact text. If the report covers several calls, include what distinguishes each one in the
primary answer. A nonzero exit can show an expected exception. A failed build or an incomplete record cannot.
If the controls leave the comparison inconclusive, the program can show the defect independently. Its source must
match the copy that produced the output.

- **It needs the published JARs and nothing else.** Start from the case's caller and leave out what the defect doesn't need.
- **A case without a Java caller has no such program,** for example one about a build tool. Then `"steps"` tells in Markdown
  what to do and what happens, and `"release"` what is known about the newest one.
  The report shows the release note before the steps. Mention any difference between what was tested and the example.
  Use `"steps"` alone in place of `"program"`. The recorded judgment identifies the complete instructions even when
  its summary omits markup or shortens them.
- **It prints what happens.** What should happen stands in the promise.
- **A program that shows a hang stops by itself.** After a minute it counts as failed.

`result check` runs it on the newest release, and on the JARs of the merge, because the release may not have the change
yet. If you know early that a result is worth telling, write the program first. Then one job does both.
Use a regular source file inside `report/`. If you edit it, rerun the check so the displayed text matches the
measured program.
If a new program takes an open question further, the project list asks for its release check and then a judgment.
The earlier decision stands until the new judgment lands. A filing choice or a safety hold still takes precedence.

## What you noticed beside the claims

A proof often shows more than its claims ask, and some of it you only read. If the project should hear about it, write it
into the same `judgments.json`:

```json
"noticed": [{"name": "keep-alive", "outcome": "report", "title": "...", "program": "report/KeepAlive.java", "shows": "..."}]
```

- **It has a name in place of a claim, and gives the same answers,** the one about harm first. `result judge` asks for
  what is missing.
- **It needs a program,** or `steps` where Java can't show it. `result check` runs it with the others. Something you only
  read can stand without one. The list then says that the program is missing.
- **No landing has to record it.** The list reads it from the file. Once the user has decided, `told` holds the link of the
  report, or `"no: REASON"`.

Where no case has the JARs, the file lies in `verification/noticed/OWNER/REPOSITORY`. There each thing has the `url` of
the pull request where it was noticed, and the file says what the programs run on, the project's own JAR first. A JAR
without a version stands for its newest release:

```json
"about": {"jdk": "21.0.13.0+9-tem", "jars": ["org.apache.avro:avro", "org.slf4j:slf4j-api:2.0.17"]}
```

`result judge` and `result check` take that folder like a case. Put only `noticed` items there. The project in each
link must match the folder. A release check records the JDK and the ordered list of JARs. Changing either calls for
a new check, even when the program itself has not changed.

## Filing stays the user's

```sh
python3 factory upstream                # what is ready for the user, the strongest first, and what waits for an agent
python3 factory upstream PROJECT        # its results one by one, each with its next step
python3 factory upstream show ID        # the text, and the project's form with the text filled in
```

The list omits held cases. A report needs the recorded judgment and the matching program output. If the
answers change, review them again and let the new judgment land before using the draft. For a GitHub source link,
`upstream show` reads that file at the cited commit and at the current default branch. It compares the cited lines
and their immediate context. A match says nothing about changes elsewhere in the project. The same message appears
in `onMain` with `--json`. No command files anything. The user reports a result or decides against it, and notes
that at their own terminal:

```sh
python3 llm-dlc/tools/review_candidates.py choice ID reported --issue URL --why TEXT    # or declined, handled, pending
```

## Older proofs and examples

They have no `judgments.json`. If one of them shows something worth telling, write it
[beside the claims](#what-you-noticed-beside-the-claims) in the folder of its project.

Only a statement about the old result itself still takes [the whole record](tools/finding_reports.py). `inspect` shows what
is known about it. For a file, give its full revision and the claim. Shape the record like one of the
[first judgments](../verification/experiments/finding-confirmation/pilot.json), add `attack`, and check it with `preview`.

```sh
python3 llm-dlc/tools/review_candidates.py inspect ID               # or --rev COMMIT --source PATH --claim CLAIM
python3 llm-dlc/tools/review_candidates.py preview FILE --output NEW_FOLDER_OUTSIDE_THE_CHECKOUT
python3 llm-dlc/tools/review_candidates.py record NEW_FOLDER_OUTSIDE_THE_CHECKOUT/request.json
```

`record` changes the line. It can be repeated after an interruption, and it refuses a request whose evidence has changed.

An existing confirmation stays current when the only difference is how the
reader interprets an unchanged fix. If `conclusion` was absent, the earlier
reader returned `other` where the current reader recognizes the answer in
`outcome`. The check reconstructs the earlier reading, including any reason
inherited from a previous review, and verifies the complete saved evidence.
The claim, its answers and all supporting files must still match. A change
to any of them or any other change in interpretation needs a new confirmation.
New proposals always use the current reading.
