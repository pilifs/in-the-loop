# The recheck of older proofs: an example's scripts in one run

Round prf-4, 27 December 2026. Portion 8b of the [recheck](../../verification/findings.md#vf-055-the-native-checker-chose-the-declaration-order-interface-default-accepting-a-result-the-jvm-refutes)
ran the experiment scripts of six examples again. Five passed. The job of row 370 failed, and one of its 38
statements was never asked. The fault was in the recheck tool, `verification/experiments/older-proofs-again/again.py`,
and not in the checker or in the script. This page has the first failure, the repair and what checks it.

## The first failure

Job `20261225-230500-older-experiment-sta-370-ca526b91` on `93f934a892f7`, example `370-spring-role-hierarchy`,
three scripts in this order: `fluent_lines.py`, `fluent_witness.py`, `role_edge.py`.

- 37 of 38 statements came back "verified", as stored.
- `fluent_witness.py` raised "incomplete or differently scoped witness proof" after the proof of `names`. It never
  asked `decision`, so `fluent-counterexample/decision.stdout` has no new output.

`fluent_witness.py` holds each of its proofs to the assumptions in `records/fluent-lines/measurement.json`, the
file that `fluent_lines.py` writes just before it. A script that takes no output folder writes where the stored
outputs are. So the tool moved the stored folder aside before each such script, and **put it back right after
that script**. The second script therefore read the measurement of 23 November and not the one of this run.

The two differ in one sentence. Since `eb98793d52` of 24 November the checker states its class-path assumption
with four more words at the start: "within each original deployment the classes of the check's class path are
loaded by one class loader, …". The job's own new `fluent-lines/measurement.json` states exactly the assumptions
of the new proof of `names`. With that file in place the script's check would have held.

A second thing showed at the same time. All 37 new outputs of row 370 state the longer sentence, and the tool's
comparison said "same" for each, because it looked at the target, the domain, the assumption of the question, the
assertion and the verdict, and not at what a proof assumes. Two people found the difference by hand.

## What the repair does

1. **A later script sees the new files of the one before it.** The new files of every script that writes in place
   stay there until all scripts of the example have run. Only then they go to `results/experiments/` and the
   stored ones come back.
2. **The stored files come back whatever ends the run:** a script that fails, an error in the tool, or a stop from
   outside (SIGTERM, as a time limit sends it), which now ends the tool as an exit does. A kill that can't be caught
   still leaves the stored files aside, and the next run of the example puts them back first, as before.
3. **What a proof assumes is compared.** Each new output's stated assumptions (kind, basis and words) are held
   against the stored ones, check by check. Their order doesn't count, because the assumptions of a proof hold
   together and the checker sorts some of them by their words. How often one is stated does count. The report
   gets two lists of its own:
   - `otherAssumptions`: outputs proved under another assumption than stored. That fails the run, with its own
     line, because the same verdict under another assumption is another answer.
   - `rewordedAssumptions`: outputs that state a sentence in words that are known to say the same. That is printed
     and is no difference. The table `REWORDED` in the tool holds one entry, the sentence of `eb98793d52`.

   The list `changed` means what it meant: a verdict or a question that differs, or an output that is missing.

Why the one rewording counts as the same: the checker has kept one class loader for each of the two deployments
it compares since that commit. A proof over one class path has one deployment, so the sentence says what it said.
A comparison of two versions assumes less under the newer sentence than under the old one. All 37 outputs of row
370 are proofs over one class path.

`fluent_witness.py` is unchanged.

## The new comparison on the real outputs

Without a run of the checker: the stored outputs of the seven rows of `older-experiment-statements`, and the new
outputs that their jobs of 27 December left, held against each other by the repaired `compare_outputs`.

| Row | Outputs | Verdict line | Assumptions |
|---|---|---|---|
| 308 | 1 | same | same |
| 362 | 8 | same | same |
| 365 | 4 | same | same |
| 366 | 14 | same | same |
| 370 | 37 | same | reworded only, all since `eb98793d52` |
| 370 | 1 (`decision`) | no new output | nothing to compare |
| 371 | 4 | same | same |
| 373 | 2 | same | same |

That is what the two counts by hand found for portions 8a and 8b.

## Each test under a planted fault

Two new tests in `test_again.py`, each run against the tool with one fault planted, and the older test of the
experiments beside them.

| Planted fault | Order of the scripts | Assumptions | Older test |
|---|---|---|---|
| the stored files go back after each script, as before the repair | fails | passes | passes |
| nothing is put back when the run ends by an error or a stop | fails | passes | passes |
| a stop from outside is not taken | fails | passes | passes |
| only what a finished move was noted for goes back | fails | passes | passes |
| another assumption doesn't fail the run | passes | fails | passes |
| any other wording passes for the known one | passes | fails | passes |
| a rewording counts as a changed verdict | passes | fails | passes |
| the known rewording is not named | passes | fails | passes |
| a stored sentence in today's words is turned back too | passes | fails | passes |
| the order of the assumptions counts, and a difference can be shown empty | passes | fails | passes |

The older test passes under every one of them, which is how the fault got through: its two made-up scripts never
read each other's files, and its outputs state no assumptions.

## What the review found in the first version

pr-r reviewed `7d5b2c037410` and found three things, each now with a case in the tests and a fault in the table.

- **An output held against itself could differ.** A stored proof that already states the sentence in today's
  words had it turned back into November's, so two identical outputs showed a made-up difference. The next
  recheck would have met that, since today's outputs become the stored ones. Now only a sentence that the stored
  proof doesn't state as it is counts as the known other wording.
- **A difference could be shown with nothing in it**, for the same assumptions in another order or one stated
  twice. Another order is no difference now, and whatever differs is always shown.
- **A stop right after the stored files went aside** and before the tool noted the move left them aside. The tool
  no longer keeps a note: at the end it puts back whatever is aside.

## What stays open

- **Row 370 has not run again.** `decision` is noted as not asked. A new job for the row is a separate step that
  waits for the user's word. Nothing was submitted or released for this repair.
- **The mirror rows don't get the repair.** They run on `ef378de5ff67`, and none of them is an experiment row.
- **A kill that can't be caught** is handled only at the next run of the same example in the same checkout. In a
  job that doesn't matter, because a job works on its own copy.
- No slow test and no proof-tier test ran for this.
