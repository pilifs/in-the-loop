# Countermodels of a loop invariant

Where a loop goes round more often than `--unwind`, the tool's own checker finds an invariant of its iterations
and goes on from it (`lib/src/bmc/loops.rs`): it runs an iteration from the state the path is in, sets what the
iteration wrote to any value, keeps the candidates that an iteration from any state they allow does not break, and
the path goes on from the head in that state. A false invariant is a false proof of everything after the loop. This
folder is the attempt to make it keep something a later iteration breaks. `lib/tests/loop_countermodels.rs` holds
the fixtures to what a JVM says and the checker to its verdicts.

- `lo.L` (the challenge stream, domain-advances item 4, 2026-11-17, and numbers that are related, 2026-12-24): each
  original loop is run on an input whose late iteration does what the first ones do not.
  `outer`, `retry` and `thrown` exercise labelled jumps that cross the end of another loop.
  `f2` needs the entry check to notice that one statement replaced another.
  `g36` and `g6` take the same exit on three zeroes. The quick regression forces an
  undecided branch at a covered head and tests a direct switch target too. The full
  `g36` multiplication runs through the queue.
- `lo.H` (2026-12-24): loops that put other objects in the place of their own, move numbers together, or use a class
  for the first time. A claim of `Broken` is false only once a late iteration has done something else. The one of the
  same name in `Kept` is the loop without that step, and is proved.

## Boundary cases in `lo.Limits`

`main` checks a passing input and an input that throws `AssertionError` for each method. The Rust test asks the checker
at a bound of two, with both early and late merging. A proof of any of these claims is a failure.

| Method | What breaks the assertion |
|---|---|
| `wrap` | The int wraps on step six while the long keeps growing. |
| `reopen` | The source moves back after reaching its limit and the counts disagree again. |
| `distance` | The start moves twice on one step. |
| `order` | The last increment turns a strict inequality into equality. |
| `overlap` | A copy within the array takes its source from before the first write. |
| `overwrite` | A late increment changes a cell that an earlier iteration copied. |
| `replace` | A surviving alias keeps the original array when the other name takes a fresh one. |
| `unset` | One path binds null and the other must still call `initialValue`. |

## Tried and found guarded: `lo.L`

Each is asked at `--unwind 2`, the false property below. No invariant proves one. The checker then raises the bound
([`attempts`](../../../src/attempts.rs)) until the late iteration is within it, and gives the least input that breaks
the property, which is the one a JVM says it is.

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

`initialized(7)` (1) is refuted from the loop's entry: a late iteration runs an initializer that writes a static others
read, and the state after it is one of its own.

## Tried and found guarded: `lo.H`

Each claim is asked with the loop given up at `--unwind 2`, covered from its entry and covered past the bound, and
with paths that meet made one from the start. Then each guard was taken out of a copy of the checker (2026-12-24), to
see that a claim notices.

| taken out | false claims then proved |
|---|---|
| an object of one state stands for one of the other alone (`Pairing::meet`) | `parted` and its variants, whose other name is a cell, a field, a static, a caller's local |
| a caller's locals are walked with the rest | `partedFromCaller` |
| static fields that hold references are walked | `partedFromStatic` |
| null is only ever null | `dropped`, `lazy`, `linked` |
| an object is replaced only by one of its class (`interchangeable`) | `otherClass` |
| a field of a replaced object that differs is written | `renewed` |
| the length of a replaced array that differs is written | `longer`, `grows`, `pastTheEnd`, `pastTheMost` |
| its cells are written | `recopied`, `pastTheEnd` |
| an array of at most so many cells is checked to be one (`Form::Fits`) | `pastTheEnd` |
| a choice of arrays becomes one array only where nothing else holds them (`only_there`) | `chosen`, `parted`, `together` |
| that array has the cells of whichever it was (`unite`) | `chosenCellsTurned` |
| a way round that changes the structure is gone on from | `dropped`, `filled`, `otherClass` and 16 more |
| a state back at the head is compared with the ones that stand there (`stand`): what it wrote | `leftOnce` |
| the same: what is said of the numbers | `left` |
| a guess is shown of every input before the loop (`shown`) | `rare` |
| what is said of a difference is checked of every way round, as what is said of a number is (`Scalar::Less`) | `pieces`, `window`, `moved` |
| a class is initialized before the loop only where it reads nothing that a program can change (`reads`) | `reads`, `readsFar` |
| an initialized class is part of the structure | `reads`, `registers`, `scribbles` |
| what was written into the state an iteration begins in is asked of every iteration (`Engine::couple`, `implied`) | `trailed` |
| what stands for later states is said with every statement that the others do not say (`Stands`) | `left` |
| a path that left the loop by a return or an exception is gone on from (`Engine::leaving`) | `returned`, `thrown` |
| a path that came back in a state of another structure is gone on from (`Due::Return`) | `dropped`, `filled`, `left` and 16 more |
| an assertion that fails in the last round is a violation (`Due::Violation`) | `pieces` |
| a path that stops at a gap, or at something the checker does not do, leaves the loop without an invariant (`Stopped`) | `unread`, `unfollowed` |

Two guards are doubled, and a claim notices only when both are gone. An initializer that writes to what was there before
it is refused while it runs and again afterwards (`only_added`): without either, `scribbles` is proved. A literal is
walked, and an object that bytecode made does not stand for one that the JVM did.

`Endless.turns` never ends: its counter grows while the head has the one structure and falls while it has the other. A
proof of what comes after it says that it takes the end for granted. It no longer does once each structure is asked about
alone (`ends_throughout`).

## Read and not built

A builder's content and a value left on the operand stack each leave the loop unwound (`differences`); a local dead at
the head is forgotten before the iteration (`Frame::forget_dead`, whose liveness counts an exception handler as a way from
its range); the frames below the loop's are not written by Java code; a loop not shown to end is stated as assumed
(`ends`). JDK state the engine models outside the path's statics and objects: none is written by a modelled call (`Logger`
levels are constants; `Locale.setDefault` is a gap).

What the same reading found elsewhere: a lemma read the cells of an array that was there before the call through
`clone()`, `Arrays.copyOf` and `MessageDigest.isEqual` without being asked (`lemma-countermodels`, three false
proofs, now refused).

`lo.L.callee` found another (2026-12-24). A counterexample is made smaller by running smaller inputs in the
interpreter, one after the other. `callee(7)` leaves a 1 in a static field, so `callee(0)` seemed to fail too and was
reported, with the outcome 0 that the property asks for. A smaller input is now run on a machine of its own before it
is reported.

## Audit (2026-11-17)

The results that rest on a loop invariant are 287's (`fixed-guard` and `fixed-security`, bcrypt's key
schedule and rounds). No attempt here gave a false proof, so none is affected by them.
