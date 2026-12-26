# Checker answers and the controls that a JVM decides

PRF and pr-r · merge-q35 · 26 December 2026 · starting revision `665fa90888f3b13f694a6924a3682932875df764`

Part J of the escaped defects. Four older faults of the Java checker had no record of what guards them, or an
incomplete one. Each has one now, with a guard that fails where the fault is and a control that a JVM decides.
No source of the checker changed. Two guards turned out weaker than they looked:

- The resource test of VF-062 [had not asked the checker anything](#a-guard-that-did-not-run) on a machine
  whose default Java is 25. It runs now.
- The loop test of VF-011 [would have passed with the old count put back](#an-inner-loops-count). Its new cases
  notice it.

Every run below used classes that the tests compile themselves. An older revision was laid out in a scratch
folder from Git, with the named test files put over it, and one test was run there. A deliberate change was made
in a scratch copy of this round's `lib/`, built under the build limits and run under `lib/tools/experiment.py`.
No job was started, no sealed case was asked again and no saved verdict was taken as evidence. Times are those
that `cargo test` printed for the one test on this machine.

## Names the program can read

[VF-062](../../verification/findings.md#vf-062-the-checkers-beforeafter-renaming-was-visible-to-the-program-in-both-directions) was raised on 24 November from a queued run of the
[Beyond JBMC campaign](beyond-jbmc-java-change-verification-campaign-results.md#class-names-after-the-freeze).
The comparison of two versions moves the older one into a package of its own, and that name reached the
program. Who introduced it, and which revision first gave a wrong answer, is not known. `49fea1f23f60`
corrected it. Record `esc-5343bdcf2594410eb2651e24487e1f99`, counted as an escape found in use. Both directions
have one cause and one record.

The guard is `lib/tests/dependencies.rs::ordinary_equivalence_observes_original_binary_names_in_proofs_and_replayed_witnesses`.

| Revision | Test | Result |
| --- | --- | --- |
| `9afcacf047fd`, before the correction | as committed with the correction | failed: the build that prints the original names was refuted at `observe(false)`, with `before.before.library.Named` for the older version |
| `9afcacf047fd` | the same without that first assertion | failed: the build that prints the renamed names was `verified` |
| `49fea1f23f60`, the correction | as committed | passed, twice (17.7 s and 14.5 s) |

The test had no oracle of its own: it compared the checker's witness with strings written in the test. It now
runs each of the three builds alone on a JVM, where nothing is renamed. The original and the equal build print
`before.library.Named` and `[[Lbefore.library.Named$Token;`. The changed build prints the two `before.before.`
names, so it differs at both inputs. The witness of the refutation, when first found and when stored, must hold
the two strings that the JVM printed at its input.

There is no deliberate change for this guard on today's tree. The correction is spread over the checker, the
interpreter and the stored witnesses, and the run on the older revision shows both directions.

## Stored answers and the providers

The same finding names a stored proof that outlived a change: after a class was added to one version only, the
JVMs answered false and true, and the cache gave the earlier proof of equality again. `dec29e80c1d8` bound what a
lookup by name can find into the key. Record `esc-c3b3508ac55b4eba80687b7abd7e3c08`, counted as an escape found
in use, separate from the names.

The guard is `lib/tests/dependencies.rs::a_cached_class_lookup_cannot_hide_a_newly_available_class`.

| Revision | Test | Result |
| --- | --- | --- |
| `49fea1f23f60`, before the correction | as committed with the correction | failed: after the resource JAR was edited, the stored proof was given again |
| `49fea1f23f60` | the same without that assertion | failed: after the class was added, `verified`, "reused from the proof cache: an exact hit" |
| `dec29e80c1d8`, the correction | as committed | passed (13.9 s) |

Added to the test: asked again after the class was added, the stored answer is the refutation just found, with
the JVMs' `false` and `true`. With a second provider in front of the first, both JVMs answer as before and so
does the checker, once found and once stored. Whether the first of those two is found anew is left open, since
neither provider holds the class.

A new test, `a_cached_answer_does_not_outlive_a_change_in_the_order_of_two_providers`, has a change of order
that the program sees. Two JARs hold a class of one name whose method returns 1 or 2. In the same order on both
sides the versions are proved equal, and the proof is stored. With the order swapped on one side the JVM prints
1 and 2, the stored proof is not given again, and the refutation carries 1 and 2, found and then stored. The old
key was not shown to miss this case: the test needs an option that the older revision lacks. A deliberate change
that links the older version against the newer one's providers makes the test fail (see the table under
[resources](#resources-of-each-version)).

A third case was tried and left out: a class in a JAR that is looked up by name and whose initializer writes a
static field. The checker refused it in all four askings, so there was nothing to compare.

## Resources of each version

On 25 November the campaign found
[a further error](beyond-jbmc-java-change-verification-campaign-results.md#original-loader-identity-in-strict-native-equivalence):
two versions that read a resource byte of 65 and of 66 were proved equal, and on a reader that makes them equal
a difference was reported and confirmed on a JVM. Both versions had one loader and one class path for resources.
This came after the names were corrected and has another cause, so it has a record of its own,
`esc-061fb25bf3c045bf973b3fb7bae716d4`, counted as an escape found in use. The finding names `689388178a8d` as
the correction. That commit is not on the line. `eb98793d52e8` is, and it is the same change (equal patch IDs).

The guard is `lib/tests/dependencies.rs::original_loaders_keep_resource_bytes_and_cache_keys_separate`. All runs
on older revisions had Temurin 21.0.13+9 as `java` and as `JAVA_HOME`.

| Revision | Test | Result |
| --- | --- | --- |
| `061548c97994`, before the correction | as committed with the correction | failed: the checker refused `ClassLoader.getResources`, so not with the recorded false proof |
| `061548c97994` | the same with the plain key `META-INF/paint` of the campaign's made-up reader | failed: equal bytes `verified`, then 65 and 66 `verified` from the stored proof |
| `eb98793d52e8`, the correction | as committed | passed (14.1 s) |
| `eb98793d52e8` | with the plain key | passed (17.6 s) |

So the committed test failed before the correction, but for a reason beside the fault: its key lies in a folder
and has a nested name, which the older checker did not model at all. The test now asks both keys. For each,
equal bytes are proved equal and the proof is stored, a changed byte is refuted with 65 and 66 and never from
the stored proof, and each JVM prints its own byte. The refutation is asked twice. The first version of that
check expected the second answer to come from the cache and failed: a refutation that only a JVM can repeat is
not stored, and the checker says so. Both answers are found anew, which the test now states.

Deliberate changes to this round's tree, under the default Java 25:

| Change | Noticed by | Not noticed by |
| --- | --- | --- |
| one class path for both versions (`before_entries` gives the newer version's) | the resource test: 65 and 66 `verified` | the order test, the names test, the lookup test |
| the older version is linked against the newer version's providers | the order test: the swapped order is `verified` | the resource test, the names test, the lookup test |

### A guard that did not run

The resource test began by comparing the default Java with Temurin 21.0.13+9, the one image the JAR handler is
modelled for, and returned where they differ. This machine's default is Temurin 25.0.5+8. So every quick run
here reported the test as passed, and it had asked nothing. Its recorded time of 1.5 s is from runs under the
image.

| What was run at `665fa90888f3` | Result |
| --- | --- |
| the test, default Java 25 | passed, without a call of the checker |
| the test, Java 21 first on the path only | failed: the checker refused the call and named `jdk-25.0.5`, which it reads from `JAVA_HOME` |
| the test, Java 21 on the path and as `JAVA_HOME` | passed (42 s in the unoptimised profile) |

The second row is half an environment and not a fault of the checker. The test now starts itself once more,
alone, in a process whose Java is the image from the SDKMAN folder, as
[`appendable_and_linebreaks.rs`](../../lib/tests/appendable_and_linebreaks.rs) does for its own checks, and
takes that run's answer. Where the image is missing it fails, unless `JVMCONTRACT_SKIP_MISSING_TOOLS` is 1, and
then it says that it skipped. Under the default Java 25 it takes 6.7 s in the profile of the quick tests, with
both keys, and it fails there with one class path for both versions (first row of the table above). Record
`esc-1774fe349dca4d4481cd7a93d0ac09cd`, an escape found in this round's review of the evidence.

**Not repaired, outside this round:** `lib/tests/claims.rs::class_lookup_folds_and_local_resource_order_match_the_launch`
returns in the same way before it asks the checker. Four more tests in that file leave out a part on another
Java (`spring_cache_entries_writers_and_zones_follow_the_original_jvm`,
`fresh_thread_local_and_declared_member_metadata_match_the_selected_jvm`,
`decimal_text_rounds_at_its_width_and_preserves_the_unscaled_integer`,
`byte_decimals_keep_the_signed_magnitude_and_scale_of_the_selected_window`). The record holds this as its open
part.

## A new boolean array

A `boolean[]` made by a method was decoded as a `byte[]`. proof-01 found it on 24 December while comparing
random methods with a JVM, on the checker of develop at `6bb6986574f5`, and corrected it with `4eb86b6eeee1`
([its page](proof-01-arithmetic-results.md#ten-wrong-rules-and-how-they-were-found)). The review of proof-03
found it again a day later and corrected it with `9871ab90a1b8`
([VF-163](../../verification/findings.md#vf-163-a-boolean-array-could-pass-for-a-byte-array)). Both corrections are on the line and make the same change to
the decoder, which is there once. The record `esc-06ee01ca1161432097de61a078f90a30` was proof-03's. It now also
has proof-01's sighting, proof-01's corpus case as a guard, and what the guards were shown to notice. Its
classification, an older fault met during a review, is unchanged: whether it counts as an escape of the work
that wrote the decoder is the user's decision.

| Revision | Test | Result |
| --- | --- | --- |
| `5c36b9f0f140`, before proof-03's correction | `claims.rs::boolean_allocations_keep_their_class_through_casts_and_slices` as committed in `8a5f4e1f3839` | failed: `boolIsByte` was `verified` |
| `8a5f4e1f3839` | as committed | passed (2.4 s) |
| `f2a3b5ae63de`, before proof-01's correction | `conformance.rs::the_corpus_agrees_with_the_jvm_on_the_tools_own_checker` with the case `flags` of `4eb86b6eeee1` | failed: 17 disagreements, all on `flags`. The interpreter threw `ClassCastException` where the JVM returns 7 and 6, and the checker reported violations that the JVM does not reproduce |
| `4eb86b6eeee1` | as committed | passed (144 s in the unoptimised profile) |

The corpus case clones a `boolean[]`, copies it with `System.arraycopy` and asks for its class both ways, at 1
and at 0. What it lacked was the same for a `byte[]`. The claims fixture `Flags` now has that twin. On a JVM, for
`Integer.MIN_VALUE`, −1, 0, 1 and `Integer.MAX_VALUE`, the boolean array gives 7 or 6 and the byte array 11 or
10. The checker proves both for every `n`, proves that a new `byte[]` is a `byte[]`, and refutes that the two
arrays count as one.

With the decoder of before 24 December put back in a copy of this round's tree, the decoder's unit test fails
(`NewArray(Byte)` where `NewArray(Boolean)` is expected) and the claims test fails at `boolIsByte`, which is
`verified`. The corpus test was not run on that copy. Its run on the older revision is in the table above.

## An inner loop's count

[VF-011](../../verification/findings.md#vf-011-the-own-checker-counts-a-loops-unwinding-over-the-whole-path-so-example-052-is-left-to-jbmc), 7 November: the checker counted the rounds of a loop over the
whole path, so an inner loop used up the bound across its entries and example 052 got no verdict. `66a34ffd1005`
counts per entry. The finding names `c6f34f8cb771`, which is not on the line and is the same change (equal patch
IDs). No answer was wrong, since a path cut short gives no verdict, and the count over the path was the first
version's design (`d2a7f4f03af3`). Record `esc-05b817e7e264445c96a33524d1917b96` therefore says new requirement
and is not counted as an escape.

The guard is `lib/src/lib.rs::bmc::tests::an_inner_loop_is_unwound_per_entry_of_it`. At `66a34ffd1005` it and
its two neighbours pass. The revision before was not run: the test lives in the file that the correction
changed. Two deliberate changes to this round's tree took its place.

| Change | The test as it was on the line | The test of this round |
| --- | --- | --- |
| the counts of inner loops are kept over the path, as before VF-011 | passed | fails at the first case: four entries of 3 rounds, bound 4, by the count alone |
| a loop is counted on its first entry only | passed | fails at the entry of 5 rounds after one of 3 |

The first row is the weakness. Since a loop past the bound can be covered by an invariant, the two cases that
were written to need the count per entry were decided without it. They are now also asked with invariants
switched off. The new cases, all with a bound of 4:

- one entry of 5 rounds alone is not fully unwound;
- entries of 3 and of 5 rounds are not fully unwound;
- entries of 3 and of 4 rounds are verified with the sum 7, and the sum 8 is refuted.

Example 052 itself is a proof for the queue and was not run.

## What ran

- **Quick tests.** `python3 lib/tools/test_costs.py run --changed` on the finished tree passed at its first
  run: 83 targets, 1,308 tests, 213 saved replays agree. The seven tests of `lib/tests/dependencies.rs` took
  8.6 s together under the default Java 25, the resource test among them. The run and the receipt of each guard
  are named in the handoff, for the committed revision.
- **By hand, one test at a time:** the runs on older revisions and the deliberate changes in the tables above,
  and the three runs of the resource test at the starting revision.
- **During the work** one new assertion of mine failed and was wrong: the second refutation of the changed
  byte does not come from the cache. A first version of the later-entry case of the loop test had 4 and 7
  rounds where its comment said 3 and 5. It passed for the right reason, and the bytecode now matches the
  comment. A build of two test targets at once did not fit in the 4 GiB limit and was repeated one target after
  the other.
- **Not run:** the slower tests, the proof tier, example 052, any job. No sealed case and no real project.

## What is open

- The four parts in `claims.rs` and the one test there that returns early (above). The user decides.
- Whether the boolean array counts as an escape of the work that wrote the decoder.
- Proofs elsewhere that clone, cast, test or copy a `boolean[]` are still to be asked again, as VF-163 says.
- The slower tests and the proof tier have not run on this revision.
