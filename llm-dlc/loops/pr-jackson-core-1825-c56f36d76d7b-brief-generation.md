# Generation record — Jackson Core #1825, pool-link-coverage-3

| Input position | Pull request | State | Deliverable |
|---|---|---|---|
| 1 | [fasterxml/jackson-core#1825](https://github.com/fasterxml/jackson-core/pull/1825) | written | [Brief](pr-jackson-core-1825-c56f36d76d7b-brief.md) · [Java plan](../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/plan.json) · [model registration](../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/protocol-question.json) |

### Checks during authoring

- Read the handoff, comparison-local URL list, comparison and frozen decision. Classified the ordered one-record JSON array (`url`, `before`, `after`) and used that same array with `earlier_work.py`. The [routing index](pr-jackson-core-1825-c56f36d76d7b-brief.routing.json) reproduces all three frozen subjects, four paths and decision `956d6d794c7684c9b2460e05f0e5527b551b95e78b6349eedf32bd8f8a7e06e4`. The [lookup](pr-jackson-core-1825-c56f36d76d7b-brief.earlier-work.json) returned one repository, 26 evidence paths and one fixture proposal, EW-1.
- Confirmed the landing against the local bare mirror and GitHub's public PR and Git commit records. The PR page snapshot still displayed “Open”. The PR API reported `merged=true` on 2026-11-23, parent/target `a32eb36d3241d012afadad84e6dc083d2a92549f`, submitted head `36e48464c7467ec12f67c2cc5a62e663b9b11f30` and landing `c89e614a44f956ca870b391eadf5072185860074`. The head object was absent locally. Its immutable Git record and the local landing name the same tree, `54a860494bde1a431f1a4f4c2c4cc0705fcd29d8`. The landing has the named parent. All submitted changes are covered. [PR API](https://api.github.com/repos/FasterXML/jackson-core/pulls/1825) · [Submitted commit object](https://api.github.com/repos/FasterXML/jackson-core/git/commits/36e48464c7467ec12f67c2cc5a62e663b9b11f30)
- Read the aggregate diff (85 insertions, 9 deletions), pinned lifecycle contract, both implementations, test, POM and release instructions. The parent checks before storing and reads before clearing. The fix uses CAS, exchange and a volatile read. On the exact default constructor the pool cell is 32 of 73. The valid buffer lanes start at 33 and 37. The release-note correction is renewed against the frozen decision on the prior plan's packaging evidence.
- Read #1824 and #1825, EW-1's #1695 caller, #1693's recording pool, the reused setup, previous review/plan, original observations, exchange receipt/disassembly and upstream logs. Six finite pairs and one fix-only serial proof were already qualified. The parent transplant reported 2,571 release and 7 link oracle violations. Original runs passed 11 tests on the parent and 13 on the fix. The two candidate IDs in the register distinguish the observed null-precedence change from the maintainer question. These are historical outcomes.
- Traced the Q1 cut on paper. Once L saves A, the parent still holds A in the cell while the fix has cleared it. Interposing a successful B install on the fix makes A's own entry see `true`. Moving that install after A returns makes A see `false` on both. Substituting the identical A makes separate installation identity essential. These are predictions for specified schedules.
- Matched the five model controls (missing actor, missing throw, wrong successor, copy and replay) to the example 650 receipt. Its 160 semantic states and 656 labelled transitions belong to its model run. Checked the nine registered input digests, byte-identical case-local module/configuration, setup JDK and TLC identities, arguments, six state checks and model subject/parent-claim bindings. The project observations above come from source and receipt inspection.

### Questions left open

The first missing implementation receipt would cover R's successful same-pool CAS with L paused between capturing the exchange result and entering the callback. Later proof must account for both actors, both exits, all admitted writers and installation identity across the original edges. Outside that domain, Java weak-memory behavior, arbitrary callbacks and progress remain open. The maintainer question for occupied `withPool(null)` is unresolved. Downstream packaging of the notes is unknown.

### Final check

The single input has one case section. All eight Java rows bind to the routed runtime subject and have a concrete observation, falsifier and independent control. Checked the case against the repository’s plan validator, immutable pins, setup path, historical sources and all relative links. EW-1 is accepted, each source fixture is named with its revision and the results instruction matches the lookup word for word. The separate abstract registration binds Q1, Q5 and Q8 with empty `implementationSides`.

| Case-rule count | Total | What was counted |
|---|---:|---|
| Variation rows | 1 | Q2 reverses X and Y. |
| Reversals among variations | 1 | Only their order changes. |
| Orders left open | 1 | Only cross-actor scheduling in Q8's all-prefix domain. Zero in the enumerated histories. |
| Java observations needing more than public calls | 3 | Q1 and Q5 require an original instruction-level scheduling point. Q8 requires checked two-actor correspondence. The abstract model is registered separately. |
| Remaining defect rows | 1 | Q6 carries the previously observed handler difference. |

The repository’s changed-test selector ran four Python test files covering the queue, project intake, wave operations and workspaces. All 149 tests passed.

The brief is complete for 1 pull request.
