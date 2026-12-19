# Build from the foundation that shipped

The reference is [develop at 970785e0e054](https://github.com/pilifs/in-the-loop/commit/970785e0e054bdafb9366d28efcc34f7bc2bc0d7). Inspect the current checkout for further developments. Preserve user-visible behavior and checked results while choosing the simplest implementation.

## Try the starting experience

With the matching installed binary, Git and Python 3.11+, run these from an ordinary subdirectory of the worktree.

```sh
itl questions list --project java
itl questions inspect
itl ask global/overview --all
itl ask global/trace --project java --id 0-1-status --against 0-1-selected
itl ask java/review --measure seen --json
itl ask pelican/review --measure manuscript --json
```

| Control | What must survive |
|---|---|
| Global discovery | One root. Shared questions plus the selected project's questions. Bare `review` cannot choose a project. The shared overview reports separate 345 and 162 record inventories. |
| Java trace | Seven observations and the added input `status/diagnostic-54`. Prepared text is the limit of that evidence. |
| Java comparison | The default recommendation changes in six cases. The report of a violation changes in one different case. The same 14 remain unresolved out of 36 planned. The unchanged repeat disagrees on the recommendation at `2-4-ask`. |
| Pelican comparison | Across 54 observed crews, the opening winner changes in 23 cases by slot and 27 by manuscript. Among the eight crews with a changed nominee list, the counts are two and six. |
| Inspect, copy, diff, save, verify | Local trials stay private. Reopen an old answer using an independent answer pin and the matching inventory. A verified replay still leaves original-source verification and interpretation separate. |

For a novice, start with one changed case and one concrete next action. For a strong agent, expose the checked items, worked Python query, loaded implementation and direct path to experiment. A reader who starts with the existing binary-only demonstration should still have that option.

## Where another question becomes difficult

| Current behavior | Product opportunity |
|---|---|
| [Manifest and bindings](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/engine/python/itl_catalog.py#L46-L85) describe one fixture or private source per project. | Let `java/review` keep Pool while a second question uses receipt evidence. Avoid a new project per dataset or a huge unrelated union. Record which source each question actually selected, including the legacy default. |
| [Question validation and evaluation](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/engine/python/itl_questions.py) support overview, trace and ordered comparisons. A comparison has one case key and a list of measures. | Make a domain-specific question discoverable and challengeable without requiring every new method to become a release of the engine. Explore whether a projected fact, small declaration or supported operation suffices. |
| [The requirements reader](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/engine/python/itl_inference.py#L1491-L1577) already tracks sets of required input IDs, readiness, absent inputs, unknowns and exclusions. | Try it before building another evaluator. An empty program of work can be outside a review's scope. A missing item in an eligible group can instead make that review incomplete. Some conclusions have several sufficient sets of evidence. Preserve the domain's meaning. |
| [Saved answers](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/engine/python/itl_catalog.py#L246-L302) can be replayed with supplied evidence. | Let a recipient compare two answers, see what was held fixed, locate the first meaningful difference and inspect the supporting records. Make it possible to challenge a prior interpretation without rewriting the prior answer. |
| [The worktree guide](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/.itl/README.md) already demonstrates editable Python and private question copies. | Close the gap between “I can calculate this” and “another reader can find, review and maintain it”. Include an explicit way back from private code. |

## Where a discovery can live

| Place | A good reason to keep it there |
|---|---|
| Private scratchpad | An agent is trying a different threshold, policy, cohort or implementation. Load it deliberately. Show the clean comparison. |
| Project or shared directory under `.itl/` | A team wants to depend on this question. Include its data requirements, checks, examples and an honest account of what the result establishes. Keep global visibility independent of input selection. |
| Supported Python engine | Different applications benefit from the same operation. Make it readable, tested and composable, including for users who call the API outside the standard layout. |
| Rust engine | Stable semantics and a demonstrated durability, binary-only or performance need justify the move. Compare against an independent calculation and include conversion, export and verification costs. |

Promotion is optional. A useful application can stay entirely in Python. Keep project scripts inert during discovery, inspection and ordinary answer verification. One possible design is an explicitly run projector producing pinned evidence that a clean installed question can read. Another can work if a recipient can tell exactly where reproducibility ends.

Respect the existing [embedded Python boundary](https://github.com/pilifs/in-the-loop/blob/970785e0e054bdafb9366d28efcc34f7bc2bc0d7/engine/cli/src/catalog.rs), checked private rebinding, explicit order, incomplete preview states and repeated citation membership. Avoid changing the historical representation just to reduce overhead. Retain a simple path to the first answer at every stage.
