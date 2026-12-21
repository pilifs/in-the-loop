# Two investigations that put pressure on the design

A project can lose some evidence and still have a reason to make a narrower claim. Let a reviewer see both the missing record and the precise claim it affects. Each withdrawal below is a hypothetical view over intact evidence. Never delete a receipt, rewrite a pin or regrade a historical verdict.

## 1. Which Java questions need this receipt?

Start with [the Java reader](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/loops/java-formal-verification/protection.py) and its [cohort](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/loops/java-formal-verification/cohort.json). The cohort refers to the older source revision `ebf94a96cfab18021d36fa80e2e4c081254b45d7`. Keep that identity distinct from the version of the software reading it.

A reviewer wants to know whether a proposed switch in review method preserves support. Both readers cover six historical refutations on the full roster of thirteen. Two are shared, four disappear and four newly qualify. Three are outside both readings. Inspect the Maven cases to see why narrowing the roster to six changes the meaning of “complete”.

- **Budget** checks linked setup and measurement receipts against the frozen projection.
- **Attempt** follows the qualified citations, outputs, paired sides and applicable control and target receipts through [review_order.py](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/engine/python/review_order.py#L39-L137). A list of job names alone cannot establish eligibility.
- Keep the upstream project, PR, parent and fix revisions, optional assessment and local question ID. Commons Codec #455 has two distinct `uniform` questions. A workspace prefix should have no effect on either identity.

### A result a reviewer can challenge

Withhold `20261203-093000-verification-intake-commons-codec-455-la-71fbd946` in the derived calculation. Leave every input and the two reader definitions unchanged otherwise.

| Commons Codec #455 | Budget | Attempt |
|---|---|---|
| Base `uniform` | Covered becomes incomplete | Remains excluded |
| `strict-hex-1#uniform` | Covered becomes incomplete | Remains covered |
| `strict-hex-1#formal` | Remains excluded | Remains covered |

Budget falls to four, attempt stays at six. One question retains support through another reader, but whether that reader is an acceptable substitute is a separate decision. The historical verdicts and actual availability of the receipt have not changed.

Try the measurement ending `79c68804` instead. The named assessment's `uniform` loses both forms of support. Its `formal` loses attempt support. The base `uniform` retains budget support. Losing three reader answers affects two distinct questions.

### Challenge the full result

Form the union of all job IDs referenced by the two readers' per-question requirements. There are 17. The cohort's top-level `jobs` table alone has 11. Withhold each job once, restore the baseline between trials and compare exact identities against the reference.

| Budget losses | Attempt losses | Unique questions affected | Receipts with this effect |
|---:|---:|---:|---:|
| 1 | 0 | 1 | 8 |
| 0 | 1 | 1 | 6 |
| 1 | 2 | 2 | 2 |
| 2 | 0 | 2 | 1 |

Here “affected” means lost support under at least one of the two readers. A drop in both readers for one question still counts once. Show a user how to ask a different, defensible question, such as which questions lose **every** previously available form of support. Keep questions that were already uncovered visible.

Treat a corrupt source, a deliberate hypothetical omission and a policy exclusion as different explanations. A mismatch against an expected pin must fail that check. Never silently bless new bytes to create a neat incomplete result.

## 2. Is the Pelican opening winner still determined?

Take [Reserve's published rule](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/loops/pelican-swarm-benchmark/reserve-study/quick.py#L49-L89) and [the projected openings](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/.itl/projects/pelican/python/project_reserve.py). The existing fixture records the winner, nominees and three vote line numbers. Obtain the actual vote codes from the pinned public `reserve.csv`. The winner is a cross-check on the intact source. It cannot serve as an input to the test of what remains knowable after hiding a vote.

On `story-0423/repeat`, lines 1325, 1326 and 1564 record KEEP, TAKE and TAKE. Two KEEP votes choose the critic. Otherwise the defender wins. Hide 1325 and the remaining votes determine the defender. Hide 1326 and either writer could win. The full tally is incomplete in both trials.

Repeat for 54 crews across Plain, Repeat and Swap, hiding one vote at a time within each opening. Hold nominees and the voting rule fixed. Test both possible completions, KEEP and TAKE. All cited votes in this pinned population are binary. Preserve unknown or invalid codes as gaps in other inputs unless a domain rule explicitly establishes their meaning.

| Arm | Trials | Winner determined | Winner unresolved |
|---|---:|---:|---:|
| Plain | 162 | 120 | 42 |
| Repeat | 162 | 108 | 54 |
| Swap | 162 | 118 | 44 |
| Total | 486 | 346 | 140 |

The unit here is an opening and a hidden vote position. These are 486 sensitivity checks on 162 openings. They are not independent experiments on crews. No trial predicts how a person would have voted, a later debate outcome or a causal effect. A separate reader can reproduce the result by counting how often the two visible codes agree.

## What transfers

Both reviewers need an inventory, a roster, the question being asked, the evidence deliberately hidden, the policy that interprets the remaining observations, membership changes and a way to restore the baseline. The Java reader determines qualified evidence. Pelican supplies a voting rule. Let teams replace those parts without losing the ability to compare, inspect or verify the surrounding investigation.

Try one further challenge the reference calculation does not solve. Hold the amount of missing evidence fixed, change which item is missing and look for identical totals with different affected cases. Ask which specific record a reviewer would want to recover first and which policy makes it worth doing.
