# How would we know a partition helps?

Start with a decision that has to be made repeatedly. For instance, can a fresh reviewer tell whether an earlier observation can support this verdict? A good domain representation might prompt the reviewer to look for the governing rule even when the task never mentions it.

## First ask the question without teaching the answer

Give a worker a realistic task in its usual language. Preserve the exact starting point. Include unsuccessful, interrupted and unresolved attempts in the inventory. Describe which files, tools and examples were available, which were pushed into the initial context, which were actually returned after a request, and where access or capture is uncertain.

Walk backward from a concrete action to its recorded inputs. Walk forward from a concept or artifact to other actions and independent checks. Include searches that returned nothing, rejected approaches, and long investigations that ended without edits. A direct reference, a matched string and an agent's later explanation support different claims.

A reviewer may nominate “the first useful observation.” Give them the earlier alternatives, the timestamps and the next actions so another reviewer can dispute that choice. Record the author and definition when computing time to that observation. Preserve the original timing data if they change their mind.

## Compare explanations before changing the repository

| Question | Change one thing where possible | What to inspect |
|---|---|---|
| Does the work rely on inherited context? | Compare continuation with a fresh start. Keep persistent memory visible as a separate variable. | Which sources were supplied again, retrieved, missed or replaced? |
| Is the boundary missing an interface? | Give the fresh worker versioned references and a way to retrieve the relevant evidence. | Does it ask the parent for help? Can it verify the handoff independently? |
| Does the domain vocabulary suggest a new move? | Offer the same underlying evidence through different names, schemas or examples. Hold explicit instructions constant. | Does a worker independently seek the applicable condition on a new task? Which condition does it check? |
| Is deterministic capability missing? | Compare versions of the resolver on the same pinned inputs. Keep the alternate path available. | Compare supported operations, receipts, retained exceptions and later feature proposals. |
| Can the factory grow? | Vary simultaneous work while holding the workload mix and constraints visible. | Compare elapsed time, blocked work, repeated setup, conflicting writes, handoffs, checked results and rework. |

Use the fewest comparisons that could change the decision. The table is a menu. Different code organization, context, knowledge access, authority and verification boundaries can be tested separately. A directory move is often unnecessary to test the proposed interface.

## A test for implicit direction

Choose a routine case, an unfamiliar exception and a superficially similar case where the usual behavior remains correct. Freeze the cases before inspecting answers. Withhold the reference solution and incidental hints, including any prior answer in persistent memory. If isolation cannot be established, record that limitation.

For the diagnostic example, one variant exposes generic results. Another exposes the concepts of *observed behavior*, *registration* and *admissible evidence* through its normal interface. A third can give the instruction explicitly to separate the effect of a direction from that of a representation. Keep the information available for inspection equivalent where possible. Do not include the intended decision in the task.

Compare the questions the workers actually asked, checks they selected, assumptions they disclosed and artifacts they produced. Retain unexpected solutions and any follow-up evidence. A click on a labeled field cannot prove understanding. A change in behavior on the held-out exception is evidence a reviewer can weigh.

## Make the comparison contestable

- Pin task selection, source revisions, environment, starting knowledge, tools, model settings, constraints and observation window. Record which changed, which were uncontrolled and what could not be captured.
- Preserve identical starting conditions where meaningful. For fresh trials, interleave variants and repeat across task families or seeds within the authorized budget. Keep shared caches, prior answers and cross-worker memory visible as possible confounders.
- Keep the baseline, including the option to make no change. A graph calculation can identify a dependency that would be cut. Only an observed trial can show which route a worker actually took afterward.
- Let each reviewer name the outcomes and tradeoffs they care about. Attach the evidence for and against their proposal, an alternative and what would change their mind. Keep judgments separate from approval and execution.
- Return an inspectable comparison with exact case identities, contrary cases, omitted inputs, unobserved behavior and later developments. Distinguish original evidence from a subsequent assessment of it. A second reader can rerun the mechanics without adopting the first reader's preferences.

For long-running work, preserve a short record of the question, inputs, live hypotheses, evidence discovered since the last handoff and the next discriminating test. Treat this very handoff as a transformation another worker should be able to inspect.
