# Five JVM comparisons

These [synthetic classes](fixtures.py) and the [queue recorder](compare.py) isolate five
questions about which Java behavior a verification observes. They leave the checker
and its standard test inventory unchanged. A completed job means the comparison ran.
Read the recorded claims and the two independent executions before judging a verdict.

## Inspect without running a checker

From the checkout root, `python3 -B verification/java-shortcuts/compare.py --plan`
prints the commands. For the JVM alone, choose an unused destination under private
scratch. For example, use the following to build and run only the exception case.

```sh
D=$(mktemp -d "$HOME/.cache/in-the-loop/java-observation-XXXXXXXX")
TMPDIR="$D" python3 -B verification/java-shortcuts/fixtures.py bad "$D/witness"
```

The JDK must provide `java`, `javac` and `javap`. Each build compiles with parameter
names for Java 17 in an empty directory. The separate witness driver never enters the
checker inputs. Each invocation starts a fresh JVM. Only an explicitly named application
or JDK exception can count as an exceptional outcome. A failing process aborts the job.

| Input | Observation | What to check in addition to the verdict |
|---|---|---|
| `price`, 5 | `M.price(5).cents()` | Confirm the stated accessor, the identical-bytecode reason and the direct harness. |
| `setter`, 5 | `M.m(5)` and a fresh and a prelocked account | Check the frame proof, the caller's applied effect assumption, the direct caller and the two-field control separately. |
| `bad`, −1 and 2 | `M.m` returns or throws `obs.Bad` | Check exception identity in the relocated caller and shared helper. |
| `inverse`, 0 | Boolean returned by `M.m` | Check the sign of the input to the shared division. |
| `init`, 0 | Integer returned after `H.square` | Check both static initializers and the class initialization trace. |
| `jdk`, −1 and 2 | Same exception shape with `IllegalArgumentException` | Distinguish application class relocation from the JDK case. |

## Read the queued evidence

All inputs are Java `int` values, with no explicit precondition or parameter remapping.
Check each outcome's actual domain, observations, assumptions and bounds. Equivalence
uses JBMC with either ordinary sharing or `--no-shared-callees`. The setter uses native
properties with and without an effect lemma. The declared settings are strict gap handling,
unwind 16, maximum array length 8 and 75 seconds per checker request. Each invocation
has its own work directory, process and empty caches. No proof cache is supplied.

Batch `q126-java-shortcuts` runs each case twice. Trial `a` includes unchanged pairs
and simple changed controls where applicable. Trial `b` repeats the main comparisons
with fresh builds. The job-file commit selects the source. Verify the actual source,
library tree, tool digests, class digests and inputs in `q126/index.json` for both trials.
The index also names the digest of `q126/evidence.tar.gz`. It contains the source,
compiled classes, disassembly, JVM observations, checker JSON and text, exit diagnostics
and generated work including any shared classes. Text comes from the same JSON outcome.

Require branch evidence such as an identical-bytecode proof with no solver run,
a named shared helper and redirected calls, or a proved and applied contract. A refusal,
a timeout, a missing observation, a different premise or an unused branch leaves that
comparison open. The reporter still has to establish whether the observed JVM execution
contradicts the exact accepted claim and whether disabling the shortcut changes the answer.

## Regression checks for VF-216

The [repair checks](repair.py) use the five original programs and the JDK control.
The independent reviewer supplied [33 neighboring fixtures and five controls](neighbors.json).
Each entry preserves the Java source verbatim. Overlay `after` on `before` to get the
second build. The expected observations were fixed before running the repaired checker.
Each JVM must reproduce them before the queue driver asks any checker question.

Inspect `python3 -B verification/java-shortcuts/repair.py --plan` without running a proof.
Only the authorized batch runs these checks. The output path is unique to the group and
case under `verification/java-shortcuts/records/`. Every program has separate processes,
work and evidence. Only the cache test intentionally shares one proof cache between two
commands, first on an unchanged pair and then after the observer changes.

- For all five false claims the regression requires a refutation. A refusal leaves
  that test open for inspection. The JDK control must still be refuted. The unmodified
  equivalence controls and the limited fresh-account lemma must still verify.
- The additional cases require a refutation or an explicit refusal. A timeout,
  missing answer or inconsistent process status fails the check. For abstract objects,
  arrays and lists the two single-build equality observations check dispatch. They do
  not define cross-version equality. Read the actual statement before judging a verdict.
- The five positive controls check that ordinary integer, String and concrete field
  comparisons still work. The division and loop controls must retain a shared helper.
  The native cache controls require a reason for declining reuse on both calls.
- The [fast Rust checks](../../lib/src/shortcut_tests.rs) exercise planning, cache
  eligibility, the frame restriction and replay directly without a solver. These
  checks alone cannot establish a repaired proof verdict.

### Quick test failures at review

Review of `2c58fc3330d5` before integration found five stale expectations in the
existing Rust tool tests. The first handoff had exercised only the new Rust tests
alongside the quick Python selection. These failures concerned the route and the
reported observations. None changed a verdict.

| Test | Observed at review | Required check |
| --- | --- | --- |
| [Lengthy](../../lib/tests/claims.rs) | The interpreter reproduced a violation where the test required a JVM replay. | The conditional setter runs as written and the violation reproduces. |
| [Mutual](../../lib/tests/summaries.rs) | The proof succeeded with zero callee assumptions where the test expected one. | Neither method can rely on its partner in the cycle. |
| [Timer](../../lib/tests/dependencies.rs) | The exact rerun bypassed the cache even with the clock set to null. | Decline both shortcuts for the interface field. With primitive fields, allow an exact hit and miss on a constructor edit. |
| [Tag, two cases](../../lib/tests/interface_regression.rs) | Replay displayed the accessor values instead of the implementation fields. | Check both versions through `getKey()` and `getValue()` on ordinary and null requests. |

### Arrays of references

The `ret-array` comparison returned `q.Net[]`. On `9f8efd7c8378` the generated
comparison tried to compare references as primitives and stopped with exit 101.
On the base revision `5b7cc3e4df11`, [generation](../../lib/src/equivalence.rs)
already preceded the identical-method exit, so even an unchanged pair could reach
this branch.

The [array unit test](../../lib/src/harness/mod.rs) reproduced the panic on the
batch revision without starting a solver. With the correction it gets a named
refusal for `q.Net[]`, `String[]` and `int[][]` in the ordinary comparison harness.
Primitive arrays still generate a comparison. The [class-file test](../../lib/src/shortcut_tests.rs)
also checks the unchanged pair and an object with an array field.
The separate [paired check](../../lib/src/pairing.rs) still accepts `String[]` inputs.
The queue did not run the correction.

### Differences caused by class copies

The [VF-217 regression](../../lib/tests/conformance.rs) supplies a candidate at
zero through a stand-in for JBMC. It builds two versions of the same small Java
program, then compares the first build both with itself and with the second.
On `29a581df1acb` all six comparisons reported violations, even the three
identical pairs. An abstract class and an enum exposed a broken generated call.
The `Object` result exposed the difference between two copies of one class.

With the correction, all six end without a verdict and name the type. The same
test covers an enum in a record, a parameter and an interface, lists and an
Optional containing an application object, and a StringBuilder. An independent
write to an array or an input field still counts even if the result cannot be
compared. A null result versus an object, different Strings and numbers,
and an error thrown by the program still give reproduced differences. The error
message itself names a class in the previous build, so filtering on that text
would also lose a real difference.

The [unit tests](../../lib/src/equivalence.rs) check the descriptors in the
comparison and its probe, including parameters, setup calls, constructors,
fields and interface methods. They also cover missing runtime information and
containers. These tests check how a candidate is judged. No new solver result
is claimed for the queued programs.
