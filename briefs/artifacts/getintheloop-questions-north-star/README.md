# Start with a decision somebody has to make

A colleague asks which evidence to recover first. The answer depends on the questions they need to support. Pick one receipt, show someone the cases it affects and let them change the rule. Then ask whether the same product helps an editor who is missing one vote.

The accompanying product brief sets the direction. These materials supply evidence and challenges. All examples use public or synthetic inputs. You can choose the implementation.

| When | Open | What to do |
|---|---|---|
| Getting oriented | [The existing foundation](foundation.md) | Start with the shipped commands. Identify where a user has to leave the catalog and how they would come back. |
| Working through a real case | [Two investigations](investigations.md) | Test changes in standards and changes in evidence separately. Follow one case to its sources. |
| Checking a result | [Reference calculation](checks/reference.py) | Reproduce the two studies without depending on the new implementation. Compare case identities and reasons. |
| Testing transfer | [Fresh reader exercise](transfer.md) and [sample evidence](labels.json) | Give the participant the task and evidence before giving them the review notes. See whether the product works elsewhere. |
| Deciding what to improve next | [Review and exit checks](review.md) | Record where a person or agent got stuck and what changed in the shipped experience. |

## Reproduce the reference cases

Use a trusted source checkout of [the inspected revision](https://github.com/pilifs/in-the-loop/tree/970785e0e054bdafb9366d28efcc34f7bc2bc0d7) or a compatible successor with the same data. Run from the checkout root after intake. When previewing, set `kit` to the extracted companion directory instead.

```sh
kit=briefs/artifacts/getintheloop-questions-north-star
python3 -I -S -B .itl/tests/verify_fixtures.py
python3 -I -S -B "$kit/checks/reference.py" .
python3 -I -S -B "$kit/checks/reference.py" . --only java --json
python3 -I -S -B "$kit/checks/reference.py" . --only pelican --json
```

The reference calculation uses Python 3.11+ and the standard library. The Java part imports trusted code from the checkout, calls the existing historical reader and temporarily changes receipt availability in memory. The Pelican part reads the pinned fixture and public CSV directly. No source files are edited. Output goes to standard output. The JSON includes full case identities. It is a development control, never a dependency of an installed question.

If the inputs have moved, keep the historic test reproducible at its original revision. Make subsequent evidence a separate comparison. A different pin is a useful signal. Do not update expected counts simply to make a check pass.

Use the repository's ordinary product review and delivery procedures. These materials have no runtime authority. The experiments need no live trials, new model calls, JVM executions or delivery to an external destination.
