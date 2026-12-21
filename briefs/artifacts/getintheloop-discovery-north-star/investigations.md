# Investigations to try

These are real footholds in the source at [10a33036](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/loops/README.md). They are separate from the illustrative cases in [cases.json](cases.json). Start with the action, rewind to what could be observed then and follow the consequences forward. Preserve the distinction between a project document, an execution receipt, a directly captured request and a reviewer's reconstruction.

## 1 · An agent took another route

**Decision.** Should we extend the resolver, improve how people and agents discover its features, preserve an escape route, or investigate a new product capability?

The Java factory records several different situations that a search for “missing jar” could conflate.

| Evidence | What a reviewer should be able to inspect |
|---|---|
| [Tika #3543 changed a MIME resource](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/jobs/README.md#L944-L950) | The first replay retained neither the affected module's jar nor its scope. The documented rule now recognizes a packaged resource change. Resolve the operation and template version at the time. |
| [Dependencies supplied by a host](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/jobs/README.md#L977-L995) | A parser's runtime scope can correctly exclude `tika-core`. Inspect the requested modules, their order, the scope actually retained and whether a host supplied the sibling. |
| [A manually assembled list](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/jobs/classpath.py#L4-L33) | Six caller observations threw an error despite a required jar existing in the bundle. Distinguish bundle contents from the list the caller actually received. |
| [An explicit variation](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/jobs/test_classpath.py#L83-L155) | A case can ask a different question by declaring a substitution. A recorded reason tells us what someone said the change was for. Check the actual configuration and the ensuing observation separately. |
| [A local setting that might become a profile](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/jobs/README.md#L996-L1005) | Track the case setting and reason, a proposal, its independent review and any later use. Preserve a rejected proposal or an unresolved one. |

A useful investigation can start from the same symptom and retrieve all these routes, without forcing a category. Ask which version could express the required operation on that receipt. Was the relevant option listed, returned by help, explicitly suggested, included in a request, tried, rejected or applied? Leave unobserved steps open. An alternative command alone cannot establish that the agent knew or overlooked an option.

**Ask for a disconfirming case.** An apparent coverage gap might disappear when the caller's module list is corrected. A passing fallback might change the question under test. A failed experiment might supply the only input to a subsequent feature proposal. A later reuse offers a lead. A reviewer still needs to decide how much credit the original exploration deserves.

To find a product opportunity, start at a later change to the resolver, a build profile or a domain interface and trace back to prior cases it cites. Reverse the query to find similar unadopted cases, including attempts that never reached a check. Keep direct citations, matching bytes, similar terms and mere chronology distinguishable. Report the observation cutoff so “no recorded follow-up yet” cannot become “no value.”

## 2 · A memory preserved the fact and lost the condition

[Commons Pool #452](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/llm-dlc/loops/getintheloop-causal-graph-north-star-results.md#L821-L838) records a counterexample in earlier diagnostic runs. The registered primary search left the question open. A later primary search refuted it. The earlier sighting and eligibility for a verdict are different questions.

Try these deliberately invented summaries of that history.

> We found the counterexample.

> A diagnostic found the counterexample. Check the registered search before changing the verdict.

Ask a fresh worker what evidence would justify the next action. Show which summary reached it, whether an original record was independently retrieved and which check it chose. A worker could arrive at the right answer after receiving the shorter version. It could also make a mistake with the longer version.

**Challenge each link independently.** Write a memory without retrieving it. Retrieve it but omit it from the captured request. Include a summary alongside an original excerpt. Replace a visible compaction with an opaque reference. Withhold the registration. In each case the reviewer should see what remains observable and which stronger claim lost its basis. Avoid assigning every ancestor of the summary to the new request as a read.

When a source changes, compare the old summary held fixed with a branch that would regenerate it. Even identical regenerated words cannot renew an expired measurement. Keep a later correction addressable without editing the earlier account.

## 3 · A proposed partition has a measurable cost

In the [Pulsar study](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/llm-dlc/loops/getintheloop-causal-graph-north-star-results.md#L717-L746), three fresh starts at positions 11, 15 and 18 isolated nine citations from ten outside edits under the recorded graph. Adopting those starts itself reopened 98 linked questions and reached eight jobs. The [handoff reconstruction](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/llm-dlc/loops/getintheloop-causal-graph-north-star-results.md#L655-L669) reproduced nine established rows using a narrower packet and worker data, leaving four open questions outside that rule.

Ask which earlier results a new worker might need to retrieve, which assumptions cross the proposed boundary and who would verify a replacement. Let the reviewer vary the protected set. A deterministic reconstruction of rows cannot tell us how a new agent would explore or which evidence it would choose.

## 4 · Carry the same question to a different loop

Use the [scripted Pelican cover choice](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/loops/pelican-swarm-benchmark/README.md#L7-L23). The runner-up cover with an unchanged title preserves the inputs of all twelve spreads under its rule. A retitle changes the opening and closing dependencies. Neither branch supplies reader preference.

A reviewer may care about preserving the title. Another may want to explore the new direction. Let both ask what remains usable, cite the same evidence and propose different follow-ups. This should take application code or a short script using the public interface. A creative workflow should have no need to invent a proof verdict or an overall quality score.
