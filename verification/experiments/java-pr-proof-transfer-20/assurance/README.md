# Independent array rules and evaluator variants

This directory contains a case-specific evaluator for the JDK-flavor Guava `Ints` range overload, the Commons Lang `int[][]` concat overload and the Commons Collections iterator regression. Its inputs are the neutral positions 14, 15 and 20. The rules and observers were derived from those pins, the upstream diffs and the setup JARs before reading any producer caller. The JVM measurements and the full checker run belong to the study jobs.

## Run on original artifacts

```sh
python3 assure.py --case 20 --side fix --jar "$ORIGINAL_JAR" --out "$RESULT"
```

Use `--case 14|15|20` and `--side parent|fix`. The files `assure.py`, `rules.py`, `pins.json` and `variants.json` go in one directory. `--javap` selects a JDK disassembler. Each side binds to its readiness receipt by the whole archive digest or the canonical digest and count of all entries. The JSON contains the actual binding, full class digests, normalized method digests, JDK disassembler version and binary digest, rule assumptions, accepted scope and false-certificate results. An unrecognized body, handler, versioned class or input archive leaves the outcome open.

### Guava #8850

For non-null `int[]` arguments and `0 <= from <= end <= A.length`, the statement returns the least candidate at which all target elements match. It returns `-1` when there is no candidate. Input arrays may alias. The checker matches every instruction, branch destination and exception handler of the array-target implementation and the precondition methods. On the valid path the guard helpers return directly. The two-argument overload delegates to the same code with the full range. The parent has the old full-array implementation and lacks the four-argument array-target overload.

The loop invariant has two parts. All positions before candidate `i` in the range have an identified mismatching element. Within `i`, each target element before `j` has already compared equal. A mismatch advances the candidate. Equality advances the target index. Exhausting the target returns `i`. Exhausting all candidates returns `-1`. The empty target returns `from` before the upper bound is formed. On the guarded paths the array loads are read-only.

For a nonempty target of length `t`, the actual guard is `i < end - t + 1`. Both intermediate signed computations fit even when the target is longer than the range. Within the body `i+t <= end` and `j < t` imply `i+j < end <= A.length`. The checker verifies explicit affine identities for these bounds, each counter increment and the decreases of `end-t+1-i` and `t-j`. The proof uses a reviewed induction rule specialized to these complete bytecode sequences. The matches and affine identities are checked mechanically. The induction rule and JVM semantics are trusted. Resource failures, invalid arguments and concurrent writes are outside the normal-exit statement.

The scalar four-argument overload has a distinct descriptor and a single-element comparison. Its own bytecode is checked and its body is rejected if submitted for the vector claim. A decoded upper-bound mutation also fails. The separately compiled source variant omits the last candidate. Its only matching block on `[99,7,8]` over `[1,3)` begins at 1.

### Commons Lang #1519

For a non-null outer array, a total length of at most 2,147,483,639 and successful allocation, the first pass sums input lengths with a checked helper. The helper returns zero for null rows, otherwise calls reflective array length, delegates the addition to `Math.addExact` and checks the cap. The checker validates both Java helpers and the arithmetic exception handler. Allocation produces a fresh result even when an input has length zero.

The second pass iterates over the same outer reference slots. For a row of length `l > 0` after a prefix of length `p`, the exact call is `System.arraycopy(row, 0, result, p, l)`. Source and destination are `int[]`, the source interval is `[0,l)`, and `0 <= p <= p+l <= total` bounds the destination interval. Matching the fresh allocation excludes source–destination aliasing in concat. Repeated input references remain admissible. Only that interval may change, so the already copied prefix and all inputs retain their values. The position advances by `l`. The outer index advances on every iteration, including null and empty rows.

This is a conditional family rule under the specified JDK helper behavior. The evaluator separately exercises the running JVM's native arraycopy contract over all ordered pairs of binary-valued `int[]` arrays of lengths 0–3, every source offset, destination offset and valid count. It also covers a shared array at every pair of offsets, including overlap. The oracle reads each expected cell from pre-state snapshots and checks every resulting cell and each independent source. There are 4,021 distinct-array calls and 307 shared-array calls. A deliberately displaced write must be rejected by that same oracle. The JVM output identifies the JDK class and Linux VM libraries used. This finite enumeration measures the helper on that domain. The arbitrary-length concat result continues to depend on the general JDK contract. The parent lacks the registered concat overload.

### Commons Collections #716

On an exact TreeList whose iterator is initially valid, the checker follows `add` and `remove` through the index guard, the modification-count read and write, and the indexed iterator's saved-count comparison at the beginning of `next()`. On the parent both edit methods increment before the guard. Both guard first on the fix. This is evidence for the rejected-edit path. The complete iterator traversal and unrelated AVL update paths have separate scope.

## Run the registered evaluator variants

Each recipe in `variants.json` operates on the landed source SHA-256 in `pins.json`. Its method declaration and its replacement region within that method must each be unique. `patch_variant.py` writes a separate, patched source file. Compile that source into its own output directory using the bound JAR and its receipt runtime dependencies. The original classes here have major version 52.

```sh
python3 patch_variant.py "$VARIANT" --source "$ORIGINAL_SOURCE" --out "$VARIANT_SOURCE"
javac --release 8 -proc:none -cp "$BOUND_CLASSPATH" -d "$OVERLAY" "$VARIANT_SOURCE"
javac --release 11 -d "$EVALUATOR" SeedObservers.java
java -cp "$EVALUATOR:$BOUND_CLASSPATH" SeedObservers "$VARIANT" original
java -cp "$EVALUATOR:$OVERLAY:$BOUND_CLASSPATH" SeedObservers "$VARIANT" mutant
python3 assure.py --case "$POSITION" --side fix --jar "$ORIGINAL_JAR" --seed "$VARIANT" --classes "$OVERLAY" --out "$SEEDED_RESULT"
java -cp "$EVALUATOR" SeedObservers arraycopy-bounded
```

The optional seeded static check first identifies the semantic change in the compiled class. It then requires rejection by the original bytecode rule. The JVM observers require the exact registered value, preservation observation and weak/strong outcomes. `original` denotes the intact landed JAR. For position 14, `SeedObservers p14-early-modcount parent` also checks the original parent on both failed edits.

| Seed | Weak observation shared with the landed code | Strong observation that distinguishes the seed |
| --- | --- | --- |
| `p14-early-modcount` | Failed indexed add, same list size and values | The saved iterator throws ConcurrentModificationException on `next()`. The landed one yields 11. A newly saved iterator still survives an invalid remove on either. |
| `p15-shift-second` | Fresh length-three result, unchanged inputs | The landed result is `[11,22,33]`. The displaced write gives `[11,33,0]`. |
| `p15-empty-alias` | Correct `[11,22]` for an empty suffix | Writing 91 into the result changes the first input in the seeded version. The landed result is fresh and the input retains 11. |
| `p20-omit-last` | A reported nonnegative index identifies a real match. The earlier repeated match and empty-target controls agree. | The final legal candidate at index 1 matches. The seed returns `-1`. |

All four are deliberate evaluator variants. A witness on one of these variants is evidence about the observer and the modified class.
