# Bring what a review finds wrong to the front

## Outcome

A Proof Workflow review often finds more than the PR's own question. Its `Remaining defect` claims register predictions of what is still wrong, or newly wrong, and replay them on the original JVM at both revisions. These findings are the most valuable thing a review can give a maintainer, and today nobody sees them:
- **The headline hides them.** Jackson Core #1818's review says "covered". Its body shows two regressions introduced by the merge. After an exact decimal read, `getLongValue()` turns 9007199254740993 into 9007199254740992, and turns 2⁶³ into `Long.MAX_VALUE` where the parent signalled overflow. Jackson Core #1693's review also says "covered", while its merge loses a pooled recycler.
- **The register never hears of them.** The user keeps upstream defects in VF-065, to confirm and file. It gained no entry between 2026-11-26 and 2026-12-04. In that time, 49 published reviews held 71 `Remaining defect` claims: 29 differ between parent and merge, and 36 are the same on both. Entries 30–32 were added by hand once the user asked. VF-113 is the triage of the rest.
- **A correct fix can read as a failure.** Commons Codec #455's and Commons Numbers #225's reviews head with "Primary intent — refuted". In each, the bug reproduced on the parent and the fix held on the merge. A maintainer would read the headline as the PR failing.
- **Questions for maintainers are scattered.** Maven #12744's review asks whether a nonmatching profile should survive publication, since the PR description and the merged code disagree. Commons Imaging #551's asks whether a 24-byte allowance counts toward a limit. Both wait in their own pages, on no list anyone reads.

After this brief, a reader of any review sees what it found wrong in the first lines. Every such finding also reaches one list the user reads, without anyone looking for it.

## Order and scope

This runs after `in-the-loop-proof-workflow-operations` and before `java-pr-proof-transfer-20`, whose study has yet to freeze the ledger of its twelve first attempts. As the operations brief says:
- **Don't republish, reopen, rerun or reland any entry of the batch `ad6115c77bb86fd11ec80cfede8f40e28d18c2b85136911bbda5c0925ae451c4`.** Its records, Jackson Core #1693's review included, may be read and listed, never rewritten.
- Show new headlines on the batch's reviews only in a dry run or a scratch rendering. Apply them to reviews published from now on, and to earlier campaigns' reviews only where re-rendering changes nothing but the headline and its links.

Leave these to their owners:
- the queue, landings and phase agreement (the operations brief);
- the publisher's evidence rules and runner compatibility (`pr-consumer-evidence`);
- the classification of the 71 claims, a judgment that VF-113 owns. This brief builds the list that triage works from, and may begin it, regressions first, recording each result in VF-113.
- **Nothing goes outside the repository.** An agent prepares a report and its reproduction, and the user files it or decides not to.

## The work

Aim for the version a maintainer would thank us for. The points below are where to start, not a specification. Update `ARCHITECTURE.md`, `llm-dlc/project-proof.md` and the specification wherever what a review or the register means changes.

1. **The headline states what the review found, in order of what matters to a maintainer:**
   - first, any regression the merge introduced, with its observed values on both revisions;
   - then any defect the PR left in place;
   - then the PR's own question, worded as the comparison it is. For example, "the bug reproduced on the parent, and the fix holds on the merge", never a bare "refuted" when the fix held.

   Keep what a claim covers and what stays open as it is. Make the wording testable: the headline is generated from the claims and their observations, never written by hand.
2. **Each finding becomes a register candidate by itself.** These count as findings:
   - each `Remaining defect` claim that the JVM observed;
   - each failure on the merged revision with no matching prediction;
   - each maintainer question.

   Publication writes a candidate with the case, both revisions, the claim, the observed values and the evidence link. Repeated publication is idempotent. A candidate already in VF-065, such as entries 30–32, is recognised, not duplicated. The user's register stays the user's: candidates land where VF-065 can point at them and the user can sort them, and nothing is filed outward. Choose the form, a generated page or a section of the register, from what a reader needs.
3. **Classification has a place to live.** Each candidate records its classification once someone has made it:
   - a regression introduced by the merge;
   - a defect the PR left in place;
   - a harness or fixture artefact;
   - intended behaviour;
   - a question for the maintainers.

   An unclassified candidate stays visible until someone has decided. A regression candidate on a merged revision is called out above the rest.
4. **The plan asks for it.** If the generate and domain prompts don't already lead a planner to register remaining defects where the PR's area suggests one, say so in the templates. Do this lightly, since a plan that invents defects is worse than one that misses them.

## Acceptance

Each change gets the cheapest test that fails on today's code, tagged in `lib/tests/costs.json`. Then replay these on the records already on this machine, read-only for the batch above:
- **The 49 reviews:** listing the candidates from the published reviews since 2026-11-26 gives the 71 `Remaining defect` claims (29 differing, 36 on both revisions, 6 of another shape). It also gives Maven #12744's and Commons Imaging #551's questions, and Micronaut #14581's unexplained failure on its merged revision. VF-065's entries 30–32 are recognised as registered.
- **Headlines:** a scratch rendering of Jackson Core #1818 heads with its two regressions and their values. Jackson Core #1693's heads with the lost recycler. Commons Codec #455's no longer reads as the PR failing.
- **Idempotence:** publishing a review twice yields one candidate set. A claim classified in VF-113 keeps its classification across republication.

Report what the replays found, and how many candidates VF-113 still has to classify.

## No setup phase

Queue this without a setup phase. The work is in this repository's publication and review tooling, and its replays use the records already on this machine.
