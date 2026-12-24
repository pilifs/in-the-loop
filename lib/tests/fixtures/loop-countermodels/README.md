# Countermodels of a loop invariant

Past `--unwind` iterations the tool's own checker finds an invariant of a loop's further iterations and goes on
from it (`lib/src/bmc/loops.rs`): it runs an iteration from the state the path is in, sets what the iteration
wrote to any value, keeps the candidates (bounds, low bits, not negative, an index into an array, a distance or an
order between two numbers) that an iteration
from any state they allow does not break, and the path goes on from the head in that state. A false invariant is a
false proof of everything after the loop. This folder is the challenge stream's attempt to make it keep something
a later iteration breaks (domain-advances, item 4, 2026-11-17). `lo.L.main` runs each loop on the least input whose
late iteration does what the first ones do not, and `lib/tests/loop_countermodels.rs` holds the fixture to what a
JVM says and the checker to its verdicts.

## Tried and found guarded

Each at `--unwind 2`, the false property below: none was proved. Past the bound the checker's witness does not
reproduce, which is no verdict with the loop named, and at `--unwind 7` `late` is refuted.

| entry point (JVM) | what changes late | false property | guarded by |
|---|---|---|---|
| `late(6)` (1) | a local written only once another reaches 5 | `result == 0` | the iteration is run again from the state with what it wrote set to any value, until it writes nothing new (`covered`, `grew`): once `phase` is any value the branch that writes `flag` is taken, and the candidates `phase <= 2` and the like are dropped by Houdini's rounds before they are relied on |
| `callee(7)` (1) | two statics a callee writes, the second once the first reaches 6 | `result == 0` | what is written is read off the states, not off the code (`differences`): a static written in a callee is a static of the state back at the head |
| `aliased(5)` (9) | an array read through one local and written through another | `result == 0` | an array is a place by its allocation (`Place::Cells`, `by_allocation`), whichever name reaches it |
| `twoCells(4)` (102) | a cell written once its difference with another reaches 3 | `result < 100` | no relation is stated between two cells: two written are each any value the candidates allow |
| `boxed(6)` (7) | a field of an object reached through a local and an array's cell | `result == 0` | a field is a place by its object's allocation (`Place::Field`) |
| `nested(5, 5)` (1) | a local written in the fifth round of an inner and an outer loop | `result == 0` | the inner loop is covered inside the outer one's iteration, its writes are any value back at the outer head |
| `large(4)` (4) | 100 cells written at a computed index | `result <= 3` | past a summarized loop the cells of a table of more than 64 are any values (`Obj::unknown`), and every reader of an array's cells in bulk takes such an array for none (`Obj::as_array`) |
| `apart(6)` (1) | two counters that move together until one moves twice | `result == 0` | the distance between two numbers is a candidate like any other: an iteration from any state it allows is one where the first is 6 |
| `wraps(4)` (1) | an int and the long that counts with it, once the int wraps | `result == 0` | the int is widened as the JVM widens it (`Engine::alike`), so the distance is kept only where an iteration can't wrap. Each number's distance to the loop's own counter is kept, so past the bound the least `n` that wraps is found and replayed: this one is refuted, not left open |
| `overtakes(6)` (1) | a counter behind another and faster | `result == 0` | an order between two numbers is dropped by an iteration from a state in which they are level |
| `excused(7, 3)` (1) | a count that is a position or the position has met its end, until a late step sets the position back | `result == 0` | a relation stated with what a sample has instead of it (`excuses`) is a candidate like any other: an iteration from any state it allows is one where the step that sets back is next |
| `latched(7, 9)` (1) | a flag set where a position has met its end, and by a late step without that | `result == 0` | the same, of a flag: that it is set only with its reason is dropped by the iteration that sets it with none |
| `joined(5, 0)` (2) | paths that reach the head with their counters none or one apart, joined to be summarized once | `result <= 1` | a distance is stated only where every input the joined path keeps has it, and shown of all of them (`shown`) |
| `written(6, 0)` (2) | a field one of the joined paths has written and the others have not | `result <= 1` | the others hold Java's default, written out before the join only for an object whose every write is known (`written_whole`) |

Left unwound, with the class named: `initialized(7)` (1), whose late iteration runs an initializer that writes a static
others read. Only a class with nothing to run is taken to have been met before the loop (`initialise_alike`).

Read and not built, with why: a reference an iteration changes, a builder's content and
a value left on the operand stack each leave the loop unwound (`differences`); an object the iteration makes is
reached only through a reference it changes; a local dead at the head is forgotten before the iteration
(`Frame::forget_dead`, whose liveness counts an exception handler as a way from its range); the frames below the
loop's are not written by Java code; the candidates kept are shown of every input that reaches the head (`shown`),
and a loop not shown to end is stated as assumed (`ends`). JDK state the engine models outside the path's statics
and objects: none is written by a modelled call (`Logger` levels are constants; `Locale.setDefault` is a gap).

What the same reading found elsewhere: a lemma read the cells of an array that was there before the call through
`clone()`, `Arrays.copyOf` and `MessageDigest.isEqual` without being asked (`lemma-countermodels`, three false
proofs, now refused).

## Audit (2026-11-17)

The results that rest on a loop invariant are 287's (`fixed-guard` and `fixed-security`, bcrypt's key
schedule and rounds). No attempt here gave a false proof, so none is affected by them.
