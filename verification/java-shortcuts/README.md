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
