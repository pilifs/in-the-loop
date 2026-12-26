# Tests for Java 21 that passed without asking

Round `lab-12`, 26 December 2026, on `35a039f0d151`. Only tests changed, no code of the checker. The round finishes
[the record of the silent tests](../regressions/esc-1774fe349dca4d4481cd7a93d0ac09cd.json) for
[claims.rs](../../lib/tests/claims.rs) and found [a claim that the checker refuses](../regressions/esc-7e8672444dff4391b6a8ec2060fc3ec5.json).

## What changed

Many of the checker's models hold for one image alone, Temurin 21.0.13+9. The default Java of this machine is Temurin
25.0.5+8. Five tests in `claims.rs` noticed that and left all or part of their questions out, and passed.

They now call [`temurin_21::here`](../../lib/tests/temurin_21/mod.rs). It is the way that the test in
[dependencies.rs](../../lib/tests/dependencies.rs) found on the same day, moved to one place that both files use. With
another default Java the test runs once more, alone, under the image, and takes that run's answer. What four of the five
ask under the default Java is still asked too.

- Without the image a test fails. With `JVMCONTRACT_SKIP_MISSING_TOOLS=1` it says on the terminal what was skipped.
- Java 21 counts as present only if `java` ends well and `javac` and `jar` run. Otherwise a test with the switch on and
  no working `javac` still passed without a word, which the reviewer found in the first draft.
- Where Java 21 is present, a test that finds no compiled fixtures fails. The reviewer found this second silent end too.
- The process that is started may skip nothing, because what it says is heard only when it fails. It keeps its files in a
  folder of its own.

## Each test under a planted fault

Each test ran by name, with Java 25 as the default and one fault for each in a scratch copy of the checker. All five
failed in the process under Java 21, at the claim that the fault concerns.

| Test | Planted fault | Claim that failed |
|---|---|---|
| `class_lookup_folds_and_local_resource_order_match_the_launch` | JARs are read in reverse order | `resources` |
| `spring_cache_entries_writers_and_zones_follow_the_original_jvm` | a time zone loses the caller's name for it | `zones` |
| `fresh_thread_local_and_declared_member_metadata_match_the_selected_jvm` | `getMethod` finds a static method | `metadata` |
| `decimal_text_rounds_at_its_width_and_preserves_the_unscaled_integer` | the second power of ten is 11 | `coefficient` |
| `byte_decimals_keep_the_signed_magnitude_and_scale_of_the_selected_window` | `BigInteger.TWO` is 3 | `small` |

The first of them ran twice. The first time it stopped before its planted fault, at [the refused claim](#the-refused-claim).
These runs were made with earlier drafts of the tests. Later changes made the checks before and after the questions
stricter and left the questions alone.

The control `a_question_for_java_21_never_goes_unasked_without_a_word` asks a made-up question eleven times, with stand-ins
for every Java. It fails for each of seven faults in the test code: the early return, no look at `javac` and `jar`, no look at
how `java` ended, no look at the fixtures, a skip that isn't said, an answer that isn't looked at, and a process that keeps
the default Java.

## The refused claim

Under Java 21 the checker refuses `claims.ClassTableChecks#lookups`: a table of classes, filled by a loop over another
table's entries, as Spring has it. The test has expected a proof since `ce2153f663` of 23 November, and the method returns
true on the JVM. So this is a true claim that isn't proved, and no wrong proof.

- The one gap is `java.util.Map.entrySet()` in `ClassTableChecks$Tables.<clinit>`, line 34.
- The rule for this loop, `inverse_fold` in [class_tables.rs](../../lib/src/bmc/class_tables.rs), hasn't changed since
  `ce2153f663`. Why it doesn't apply isn't known.
- 37 builds of the checker from 23 December on refuse the claim too. When that began isn't known.

The test expects exactly this gap at this place for now. The rule for it was tried on real answers of the checker: it
rejects a proof, a counterexample, a refusal without a gap and the same gap in another class. The reviewer tried it on
made-up answers, also a refusal that carries a proof or a counterexample and a gap that was assumed. Once the checker proves the
claim again, the test fails, and `lookups` goes back to the claims that must be proved.

`exportedOrder` is refused at the same place today, before its own call of `entrySet()`. Its test expects a refusal, so it
passes, but not yet for its own reason.

## Not changed

- `selected_jvm_and_native_agree_on_surrogate_groups_and_legacy_text` in [legacy_text.rs](../../lib/tests/legacy_text.rs)
  leaves out three questions unless the default is Java 21.0.13, and four unless it is Java 8u512. Nothing asks
  them on this machine.
- [cold_factory_lookup.rs](../../lib/tests/cold_factory_lookup.rs) returns without a word where Java 21 is missing.
- The time stamp tests in [arithmetic.rs](../../lib/tests/arithmetic.rs) use the default Java where Java 21 is missing, and the
  test harness hides the line that says so. The image is on this machine, so both files ask their questions here.
