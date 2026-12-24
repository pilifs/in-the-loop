> **Retired (2026-12-23, change `olstyspq`):** this page names `domain-prompt-project.md`, which is no longer in the repository. See [`llm-dlc/retired.md#project-prompt`](../retired.md#project-prompt) for what replaced it and the last commit that has it.

# Bring what a review finds wrong to the front: results

The brief is [`in-the-loop-review-defect-register-brief.md`](in-the-loop-review-defect-register-brief.md). One agent worked on it on 2026-12-04 in the workspace `in-the-loop-foundation-domain-streams`, on `nzytnpqw` (`16835189`, `develop` after the operations brief landed). It had no setup phase and queued no job: its tests are unit tier but for three landings in a throwaway jj repository, and the replays read records that are already on this machine. Two readers who had seen none of the work reviewed it before it was committed, and a third reran their probes on the fixed code.

The finding that records this run is [`VF-117`](../../verification/findings.md), numbered when this lands. [VF-113](../../verification/findings.md#vf-113-remaining-defect-claims-in-published-reviews-are-not-triaged) has where the triage stands.

## Stopping point

The work is done when all of this holds, and each line can be checked from this page:

- a review's first lines are generated from its claims and their observations, in the brief's order, with a test of the wording (*What was built*, 1);
- every finding is a register candidate by itself, publication is idempotent, and a candidate the register holds is recognised (2);
- a classification has a place that publication never writes, an unclassified candidate stays visible, and a regression candidate on a merged revision is listed above the rest (3);
- the planner's texts ask for a remaining defect where the code gives reason for one, lightly (4);
- the three replays of the brief's *Acceptance* ran on this machine's records, read-only for the batch `ad6115c7…`, and this page has what they found and how many candidates VF-113 still has to classify (*The replays*);
- the documents the brief names say what a review and the register now mean.

**Reached, on 2026-12-04**, with two things said plainly. Publication has not run live: it is tested with its collection stood in, and the landing's rendering, its commit and the merge of two renderings in a throwaway jj repository with `sync.py` stood in. And the triage is barely begun: 61 of the 74 candidates that hold an observation or a question are unclassified, because telling a regression from an intended change takes the project's own documents and a reproduction on a release, which is VF-113's work and not this brief's.

## What was built

**1. The headline states what the review found** ([`review_findings.py`](../tools/review_findings.py), `test_review_findings.py`). After the summary a review has a section *What this review found*, generated from the claims and never written by hand:

- **Changed by the merge, and registered as a defect**: each `Remaining defect` claim whose two revisions gave different observations, with the claim's statement and what the parent and the merge each did.
- **Not as predicted on the merge**: each other claim whose fix side did not bear out its prediction while the parent bore out its own.
- **Left in place by the pull request**: each `Remaining defect` claim both revisions observed the same.
- **Registered as a defect, and observed on one revision only**, and **registered as a defect, and not observed as predicted**: a claim a revision did not bear out is never headed as a defect that was seen.
- **Not as predicted on either revision**, with a sentence pointing at the harness when a control is among them.

Then the pull request's own question as the comparison it is. The eight combinations of a prediction that is one property or a change, a parent that held or failed, and a fix side that held or failed each have their sentence; the one the brief names is "the bug reproduced on the parent, and the fix holds on the merge". An open side says "open on", an open pull request's fix side is "the submitted revision", a side that threw where a value was predicted is said as that and not as the bug or the fix, and a prediction that matched while its verdict is not established says so. What a claim covers and what stays open are unchanged, and `primaryOutcome` in `review.json` keeps its word for the tools that count it.

The page does not call a differing claim a regression. The plan registered it as a defect and both revisions were observed; whether the difference is the defect is a classification, so the page says "read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left", and links the candidate. Logback #1077's `q5` is the case: its observation is `…|false|miss` on the parent and `…|false|1,7` on the merge, the registered defect is the `false` that stays, and the part that differs is the fix.

**2. Each finding is a register candidate by itself** ([`review_candidates.py`](../tools/review_candidates.py), `test_review_candidates.py`). Publication writes `findings` into `review.json`: each `Remaining defect` claim, each claim the fix side did not bear out, each maintainer question, with the claim, both observations, the evidence and an id (`RC-` and ten hex digits, from the pull request, the two revisions, the kind and the claim). The id is the same on every publication and in a later assessment that keeps the claim.

The form chosen is a generated page, [`verification/review-candidates.md`](../../verification/review-candidates.md), and not a section of VF-065. A phase of the Proof Workflow may land only its own comparison's folder, so a publication cannot write a shared page, and two cases landing at once would meet in it. The page is rendered from every published review by each landing (`landing.py`), in a commit of its own when it changed, and VF-065 points at it. A landing treats it as generated: an uncommitted copy is dropped, and where a run's line and the watcher's both rendered it the merge keeps the line's and the landing renders the merged records. The register stays written by hand, and the user's: a candidate becomes an entry there once it is confirmed, and an entry that cites the candidate's id, or `classify ID --entry N`, marks it as registered so that it is listed with its entry and not again.

**3. Classification has a place to live**: `verification/review-candidates.json`, written by `python3 llm-dlc/tools/review_candidates.py classify ID --as KIND --why TEXT [--evidence LINK] [--entry N]` and by no publication. KIND is one of the brief's five (`regression`, `left-in-place`, `artefact`, `intended`, `question`). Each decision keeps who made it, when, why, the evidence and the digest of the observations it was made for; a candidate whose observations have changed since is asked again, with the earlier decision beside the question. The page lists regression candidates on a merged revision first (classified a regression and not yet in the register, then changed by the merge and unclassified), then everything nobody has decided, then what is classified, then what the register holds, then the predictions nothing observed.

**4. The plan asks for it, lightly.** The brief author's fourth rule already asked for a `Remaining defect` row "where the landed code still looks wrong", and the plans show it works: 71 rows in 49 reviews. It now also names a defect that is newly wrong where the parent was right, asks what each revision should do, and says to predict only what the code gives reason to. The Proof Workflow's own prompt ([`domain-prompt-project.md`](domain-prompt-project.md)) said nothing of it and now has one sentence each for the claim and for a maintainer question. Both texts of each template carry it (`test_single_run.py`'s `CASE_RULES`, `ThePlanAsksForIt`).

**Earlier reviews.** The brief allows new headlines on earlier campaigns' reviews "only where re-rendering changes nothing but the headline and its links". Rendering a record again with today's renderer does not meet that for 53 of them: an earlier renderer worded later lines differently ("The original JVM returned" where today's says "observation was"). So `review_candidates.py rerender` does not render again. It puts the first lines into the published page and changes nothing else, and refuses a page that does not begin as its record says. 152 pages outside the held batch were given their first lines that way. It never rewrites a comparison of a batch that is held, which it reads from the hold's own record, and it refuses to put scratch pages into the checkout. For the 99 of them that today's renderer still reproduces, the result is byte for byte what rendering again gives, which is the check that only the first lines differ.

## The replays

[`verification/experiments/review-defect-register/replay.py`](../../verification/experiments/review-defect-register/replay.py) reads the records and writes only its own `results/`. All of its checks hold.

**The 49 reviews** (`results/candidates.json`). Listing the candidates from the reviews of comparisons submitted since 2026-11-26:

| | Listed | VF-113, by hand |
|---|---:|---:|
| `Remaining defect` claims | 71 | 71 |
| pull requests that hold one | 49 | 49 |
| differing between parent and merge | 29 | 29 |
| the same on both revisions | 36 | 36 |
| of another shape (no JVM observed them) | 6 | 6 |

It also gives Maven #12744's and Commons Imaging #551's questions, and Micronaut #14581's failure on its merged revision (three claims of its first assessment, the control among them, all throwing `RuntimeException` on both revisions; the newest assessment of the pair no longer shows it, and the list says so). VF-065's entries 30–32 are recognised as registered: nine candidates (Jackson Core #1818 `q5`–`q7`, #1693 `q7`–`q10`, #1695 `q5` and `q6`).

Three things were on no list before: Resilience4j #2507's question (is repeated `build()` on a configured `ThreadPoolBulkheadConfig.Builder` supported), JUnit #6281's `q1` and `q2` (the merge recorded `[A-in, A-out]` where the plan predicted `[A-in, A-out, after]`, while the parent behaved as predicted), and Commons CLI #443's `all-padding` (an open pull request whose property the JVM refuted at five inputs on the parent and three on the submitted revision). 80 candidates in all, from 53 reviews.

**Headlines** (`results/headlines.json`).

- Jackson Core #1818 heads with "Changed by the merge, and registered as a defect — 2": `q6`, parent `true,9007199254740993`, merge `true,9007199254740992`; `q7`, parent `true,overflow`, merge `true,9223372036854775807`. Then `q5`, left in place, then "Primary intent — the change was observed as predicted, on the parent and on the merge". This is its published page now.
- Jackson Core #1693, a review of the held batch, heads with `q8`: "The landing loses the recycler return that the parent performed", parent `…pool=1`, merge `…pool=0`. Rendered into scratch only: the replay holds each of the batch's 21 published review files to the digest it had on the line before this work.
- Commons Codec #455 reads "Primary intent — the bug reproduced on the parent, and the fix holds on the merge". So do its other assessment and Commons Numbers #225: no review that read "refuted" still does.

**Idempotence** (`results/idempotence.json`). In a copy of the 165 records, each given its findings as a publication writes them: the same 80 candidates before, after one publication and after two; the same bytes the second time; the findings stored in each record the ones the list takes from its claims, and the list read from the stored findings alone the same; a classification made in between kept with every decision on file; the decisions file untouched by publication. In `test_review_candidates.py`, `project_review.publish` itself, with its collection stood in, writes the same record and page twice.

**How many candidates VF-113 still has to classify: 61.**

| | Candidates |
|---|---:|
| Regression candidates on a merged revision: 23 differing `Remaining defect` claims, and JUnit #6281's two | 25 |
| `Remaining defect` claims the same on both revisions | 32 |
| Commons CLI #443's `all-padding` | 1 |
| Maintainer questions | 3 |
| **To classify** | **61** |
| In the register, by entries 30–32 (seven with the entry's classification, two with none: the entry leaves their intent open) | 9 |
| Classified an artefact (Micronaut #14581) | 3 |
| Classified left in place (Logback #1077 `q5`) | 1 |
| Registered predictions nothing observed: nothing to classify yet | 6 |
| **Candidates** | **80** |

## The twelve

Nothing of the batch `ad6115c77bb86fd11ec80cfede8f40e28d18c2b85136911bbda5c0925ae451c4` was republished, reopened, rerun or relanded, and none of its files changed. Its twelve comparisons are listed in [`held-batch.json`](../../verification/experiments/review-defect-register/held-batch.json), read from the queue's own record of the batch. Eight of them have a published review; four have none or a source-scope review with nothing to add.

- Their findings are on the list, read from their records: Jackson Core #1693's four and #1698's two, Commons Collections #731's one, Commons Imaging #551's three and its question, #558's one, jsoup #2615's two, Resilience4j #2507's one and its question.
- Their eight pages keep their old first lines. The new ones exist in scratch only (`rerender --scratch DIR`, and the replay).
- Recording that Jackson Core #1693's four candidates are entries 31 and 32 of VF-065 wrote the decisions file and the generated page, and nothing in the batch's folders.

## The review

Two readers who had seen none of the work reviewed it before it was committed, one on the derivation and wording, one on the list, the landing, the replay and the documents. Each had the brief and the diff, and ran probes on made-up checkouts. They reported 5 high, 10 medium and 16 low. Neither found a record corrupted: the 152 pages differ from the line's only in their first lines, no `review.json` changed, and all 409 files under the batch's twelve folders equal the line's.

What they found, and what was done:

- **A run that classified in its own workspace could not land** once the line had rendered the page again: the generated page conflicted with itself. A landing now treats the page as generated.
- **`rerender --scratch DIR` with DIR the checkout overwrote published pages, the held ones included, without `--write`.** Refused now.
- **A held folder spelled with a trailing slash or `./` was not held, and a bare `rerender --write` rewrote the held batch.** Folders are normalised, a name that is no comparison's folder is refused, and a held batch's comparisons are left without anyone naming them. Nothing had been rewritten: the file used was spelled correctly.
- **A registered defect the JVM did not bear out was headed "left in place … observed"**, or "changed by the merge" when the merge had removed it. It has a group of its own now. No real record has the shape.
- **"The bug reproduced on the parent" and "the change does not fix it" were said of a fixture that threw.** A side that threw where a value was predicted is said as that.
- **"The harness is the likelier cause" was said of a control that failed on the merge alone**, which is the change reaching the control.
- **"Each was predicted before the original JVM observed it"** was said even of a plan revised after its results. Removed.
- **The replay had two checks that could not fail.** Its idempotence now compares what a record stores with what the list reads, and the batch's pages are held to recorded digests. No test loads the replay: it is an experiment, and its checks are its own.
- **One record of an unexpected shape stopped the whole list, and some shapes made a landing raise.** Such a record is named on the page and skipped.
- **A page whose commit failed was never committed again**, and "not committed" was said of a commit that stood with a failed check. Both fixed.
- **Every date said 2026-12-05.** The machine's day was 2026-12-04.
- Smaller: a classification the tool does not know dropped its candidate from the page; a numbered note under *Candidates to sort* was read as a register entry; `classify` took any date, any evidence and a reason of several lines; two decisions said more than their register entry does (`q9` and `q10` of Jackson Core #1693 are now recorded as in entry 32, with no classification).

Left as they are, in the finding's *Left open*: the decisions file has no lock; ties between two reviews of one pair; a classification follows a claim's id.

**The second round.** A third reader, who had seen none of the work either, reran every probe of the first two on the fixed code, wrote probes of what the fixes might have broken (nine landings in throwaway repositories, the hold, the new wording, the replay) and held the documents against the code. Of the 31 first-round defects it found 15 fixed, 12 fixed in part and 4 not fixed, those four low and each in the finding's *Left open*; all five high ones are fixed. It found no new high defect, 2 medium and 7 low, and ten statements in the documents that the code did not bear out. It confirmed again that the 152 pages differ from the line's only in their first lines, that all 409 files of the held batch are as they were, and the counts (80, 71 / 29 / 36 / 6, 61).

What was done about it:

- **A workspace that left only the generated page uncommitted was told it had nothing uncommitted, and its landing was then refused** (`render` by hand, or `classify --no-commit`). In an unattended queue the ask-again check would have said the landing goes through, each time. The landing no longer counts that copy as the run's unfinished work; uncommitted decisions still stop it (`test_landing.py`).
- **The hold failed open.** With a conflict in `dead-letter-holds.json`, a missing queue log, or a log that spelled a folder with `./`, a bare `rerender --write` held nothing and said nothing. It now refuses to rewrite anything while the hold's record cannot be read or names a batch the log gives no comparison of, and reads the log's folders however they are spelled.
- **Three record shapes still ended `list` and `render` in a traceback** (revisions or a comparison that are no table, a decision whose register entry or classification is no such thing). Named and passed over now, by `rerender` too.
- **"Committed" was said where `sync.py` had made no commit** because nothing was owed. Read as that now.
- **A page with a link to a previous assessment could get a second intent line.** The link stays before the question, as the renderer puts it.
- **Wording edges**, none in a published record: a side the record says failed with no value kept was headed "observed on one revision only"; "the bug reproduced" was said where the parent threw another exception than the one predicted; a statement with no full stop ran into the next sentence; a long list of violating inputs was unbounded.
- **`classify`** now takes only a real day, an https address or a path inside the repository, and refuses a reason given with no classification.
- **Tests that passed on wrong code**: eleven of the first reader's mutants and three of the second's still passed. Each is caught now, and so is every mutant of the fixes.
- **The documents**: the ten statements are corrected, the count of low defects among them (16, not 15).

The fixes of this round were tested, with the replay and the wider test selection run again, and not reviewed a third time. What the round found and nothing was done about is in *Left*: the page a landing commits is rendered from the files on disk; four edges of the wording on shapes no published record has; and the four low defects of the first round.

## For the user

1. **The held batch's eight pages** get their first lines with `python3 llm-dlc/tools/review_candidates.py rerender --write`, once `java-pr-proof-transfer-20` has frozen its ledger and the batch's hold is ended. Until then the command leaves them, whoever runs it, and it refuses to rewrite any page if the hold's record cannot be read. It commits nothing itself.
2. **JUnit #6281 may be a real finding.** Its merge did not record `after` in either order, where the plan's reading of the pull request predicted it. It is among the first on the list, and nobody has looked at it.
3. **Three maintainer questions** are now in one place, under *Questions for the maintainers* on the page: Maven #12744, Commons Imaging #551, Resilience4j #2507.
4. **Classifying** is `review_candidates.py classify`, from any session, yours included; it commits the decisions and the page. Filing stays yours.
5. **Entry 32's two candidates** (Jackson Core #1693 `q9`, `q10`) are recorded as registered with no classification, because the entry says their intent is to be checked first. `classify RC-2459a9c1ba RC-374d74c99e --as KIND --why TEXT` records it when you have.
6. **No wording is proposed for `CLAUDE.md`.** The rule an agent needs is in the operating notes (*What a review found reaches the register's candidates by itself*).

## Left

The finding's *Left open* has these with their reasons:

- 61 candidates unclassified (VF-113).
- The held batch's eight pages (item 1 above).
- A review's page links a candidate's classification and does not show it, so a claim classified an artefact or left in place still heads its review until the plan changes.
- A differing observation is a whole string that differs: the first lines cannot tell the defect from a fix carried in the same string.
- Not read as findings: a linked caller's narrower questions, a bytecode inspection, a protocol model; a fix side open for an operational failure.
- One candidate a claim: Micronaut's one failure is three candidates.
- Publication has not run live; the landing has run only in a throwaway repository.
- Two lines that classify at once meet in the decisions file as text, and the file has no lock.
- `rerender` gives a page its first lines once. A page that already has first lines of an earlier wording is refused, and gets today's at its next publication.
- The page a landing commits is rendered from the files on disk: another session's uncommitted review or decision in the same checkout is rendered into it until that session commits.
- Edges of the wording on shapes no published record has: a property-style `Remaining defect` refuted on both revisions; a predicted regression that showed with another value than predicted.

## Reproduce

```sh
cd llm-dlc/tools && python3 -m unittest test_review_findings test_review_candidates test_landing.ASubmissionsOwnReviews
python3 verification/experiments/review-defect-register/replay.py     # exits 0 when every check holds; scratch pages go under ~/.cache/in-the-loop/
python3 llm-dlc/tools/review_candidates.py list --open                 # what nobody has classified
python3 llm-dlc/tools/review_candidates.py render --check              # is the page up to date
python3 llm-dlc/tools/review_candidates.py rerender                    # a dry run: which pages would still change, and which are held
```
