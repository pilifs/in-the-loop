# The last three test files that left out questions for one Java

Round `lab-13`, 27 December 2026, on `889c62c7d877`. Only tests changed, no code of the checker. The round finishes
[the record of the silent tests](../regressions/esc-1774fe349dca4d4481cd7a93d0ac09cd.json), after
[round lab-12](java-21-tests-lab-12-results.md) had done so for [claims.rs](../../lib/tests/claims.rs) in `c5dcc0e42266`. The record now names this round's commit as the fix.

## What changed

Some of the checker's models hold for one JDK image alone. The default Java of this machine is Temurin 25.0.5+8, so a test
with such a question has to start itself once more under the image. [`temurin_21::here`](../../lib/tests/temurin_21/mod.rs)
does that for Temurin 21.0.13+9. `temurin_21::JAVA_8.here` now does the same for Temurin 8u512, which is installed here.

- [legacy_text.rs](../../lib/tests/legacy_text.rs) had one test for three Javas. It now has one for each. Three questions
  are asked under Java 21 and four under Java 8, all of which nothing asked on this machine before. The two questions that
  the checker must refuse now also say for which call.
- [cold_factory_lookup.rs](../../lib/tests/cold_factory_lookup.rs) returned without a word where Java 21 was missing. The
  whole test now runs under Java 21. Its part about stored proofs ran under the default Java before.
- The time stamp tests in [arithmetic.rs](../../lib/tests/arithmetic.rs) took the default Java where Java 21 was missing,
  and passed when the checker refused. They now need the image.
- The record didn't name one more silent end in `arithmetic.rs`. The test of dates and zone offsets returned early under
  Java 25 and left out all five claims about zone offsets. They are now a test of their own under Java 21.

All of these questions got the expected answer at the first run, so no new fault of the checker came up.

## Each test under a planted fault

The old and the new tests ran by name against one scratch copy of the checker, with Java 25 as the default. Each fault was
switched on alone. Without a fault every new test passes. With its fault each one fails, in the process under its own Java.

| Planted fault | Java | New test | Old test |
|---|---|---|---|
| a tilde isn't escaped in a form | 8 | fails | passes |
| a replacement that finds nothing gives a new text | 8 | fails | passes |
| `Arrays.asList(null)` throws nothing | 8 | fails | passes |
| an exchange in an atomic array leaves the old reference | 21 | fails | passes |
| zone offsets are kept for each half hour, not each quarter | 21 | fails | passes |
| a public field of an interface isn't found | 21 | fails | fails, but passes without the image |
| a cycle of a time stamp has one value too many | 21 | fails | fails, but passes without the image |

The last row is `a_timestamp_is_a_day_and_a_time_of_it_in_any_zone`. The other time stamp test,
`a_day_may_be_an_int_or_in_a_box`, noticed this fault under both Javas before and still does.

## Tests that left questions out, again

Each of the three files has a control that starts its real tests with a stand-in as the only Java. Each test must fail and
name the image that it needs. With `JVMCONTRACT_SKIP_MISSING_TOOLS=1` it must say on the terminal that it was skipped.

All three controls fail for each of five faults in the test code: a test that returns early under another Java, a skip that
isn't said, a skip that only the test harness hears, a skip that nobody asked for, and a test that asks the default Java
instead.

The reviewer found the third of these. The first draft of the controls started the tests with `--nocapture`, which shows
what an ordinary run hides, so they passed with a skip that nobody would have seen. That is how the time stamp tests had
said it before. The control in `claims.rs` from round lab-12 had the same hole. Both now start the tests as an ordinary run
does, and that control fails for the same five faults and for the four others that round lab-12 had tried.

A control sees only the tests that it names, so a new test with such a question has to be added to its list.

## Not covered

- The JBMC tests in [heap.rs](../../lib/tests/heap.rs) still return at once where JBMC is missing, as the
  [guide](../../lib/README.md) says.
- The slower tests haven't run.
