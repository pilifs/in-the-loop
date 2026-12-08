# Test feedback measurements, December 7–8, 2026

The comparison uses the review VM and the local develop tree at `16cdfa0d4819`, which includes the brief’s `785f8f90` revision. The original full default run passed 173 groups with retries disabled in 12m42s, including a cold Cargo build. Rust’s 59 test targets took 152s after the build. The runtime suite took 121.3s and the pipeline suite 128.2s. These times overlap. On this base, the jsoup #2615 adapter selected three current suites (plan tasks, case helpers and case material), and its result JSON selected zero. The old and new selectors returned identical lists. The earlier study’s one-suite adapter count describes an earlier checkout. The new positive controls also exercise a failing newly added suite and a deleted import.
The runner stores lock wait, build and execution intervals, retry wall time, worker limits and sampled peak process-tree RSS per run. The feedback command separates changed selections, full suites, promotion receipt hits and controlled replays. The historical evidence does not supply a project-wide failure rate or a p95 for agent wait.

For comparison, the retained December 2 promotion attempt reported 171.1s for runtime, 116.6s for pipeline and 241.0s for the trace performance suite. It finished red at 107 of 112 groups. The VM’s 58-entry Rust scheduling cache from that day had conformance at 65.1s and integration at 33.8s. The Python scheduling cache was overwritten by partial runs, including a 73-file guard during this work. Scheduling updates now merge under a lock. Neither cache is a distribution. The retained whole-run ledger had 88 pass receipts, 15 mentioning recovery and none recording elapsed wait. Those pass-only receipts cannot establish a failure rate.

## Two application-core targets

Both executables used javac 25.0.5, 17 executed cases, six available CPUs, two executables and two harness threads per executable. A forwarding javac counted compilations of the family variants. Each warm run immediately followed its cold run. For the loaded pair, the default-tier Rust integration executable ran on the same six CPUs and was still active at the end of both measurements. Its memory is outside the measured pair. RSS is the maximum of process-tree samples, including shared pages. The original implementation rebuilt the class trees on every invocation.

| Implementation | Companion | Cache | Variant builds | Pair wall time | Sampled peak RSS |
| --- | --- | --- | ---: | ---: | ---: |
| Original | None | cold | 38 | 9.17s | 760 MiB |
| Original | None | warm | 38 | 8.86s | 794 MiB |
| Original | Integration tests | cold | 38 | 10.81s | 952 MiB |
| Original | Integration tests | warm | 38 | 11.22s | 806 MiB |
| Shared | None | cold | 19 | 9.52s | 728 MiB |
| Shared | None | warm | 0 | 6.74s | 218 MiB |
| Shared | Integration tests | cold | 19 | 11.11s | 860 MiB |
| Shared | Integration tests | warm | 0 | 7.56s | 401 MiB |

The first lazy implementation still repeated compiler identification per variant. It took 15.56s cold with the companion. Probing the JDK once per executable and compiling the explicit all-variant request with four workers brought cold wall time back near the original. The original and shared builders produced byte-identical contents for 97 class files across the 19 family/variant trees. A controlled compiler test exercised two simultaneous cold callers, an interrupted partial compilation, a warm hit and a changed source. The compile cache publishes after a successful compiler exit and verification of its class manifest. The two suites keep proof and test outputs private. The cache uses a POSIX file lock on this VM.

## Pipeline timeout and runtime preparation

The advancing-output and advancing-CPU controls took 17.51s together before the change. The replacements took 0.19s. They supply monotonic time and scripted observations to the same decision used by the job runner. Integration tests still run a stalled child and an active child past the hard ceiling, check signal handling and inspect the recorded output. Changing the stop reason in the integration test’s private checkout made the real timeout assertion fail. The Rust staging test also checks the remaining budget against elapsed time and prior stage consumption. The earlier seven-second floor had failed when legitimate scheduling left 6.783s from an eight-second budget.

An independent profile of `examples/tools/targets/test_runtime.py` recorded 88 calls to its runtime preparation path, with 109.8s inclusive. Preparing 57 local fixtures accounted for 94.9s. The 188 compile calls consumed 92.2s and 186 JAR assemblies consumed 16.7s. These inclusive times overlap. An isolated durations run took 123.9s; the pipeline binary provenance test took 15.8s and the calibration test 12.1s. Reusing identical Java preparation while keeping each assertion’s private work directory is the next experiment. Preserve the stale and failed preparation controls and the tests that require a genuine second preparation.

## Reliability controls

The mixed Rust reproduction had a failed assertion and a separate abnormal executable. The runner preserved the abnormal exit when the genuine retry passed and when the retry matched zero cases. A real libtest diagnostic also showed why matching needs its own test. The harness adds ` - should panic` to display names. All 324 names in the retained library run matched the enumerated identities after decoding that annotation. The Python ten-method control executed three and skipped seven on both attempts, preserved the first assertion, and could not satisfy a minimum of ten. Subtests and fixture errors remained visible in the raw measurements and the observation publisher.

The strict session-tools guard passed all 73 suites with zero monitored writes after isolating host paths and fixing the stand-in fixtures. External writes remain visible to the host, while deliberate writes by the test to a client path or tracked manifest fail the guard. The copy-on-write repository mount also avoids a false report when a separate workspace operation adopts sealed logs during a test.

The original VF-085 tests both failed with an inherited 1 MiB address-space limit and produced no checker verdict. Both repaired tests passed with the same parent setting and fixed child configuration, alone, and alongside an observed live JBMC process running the normal array regression. The integration companion also passed. These are controlled reproductions. The November failures have no retained first diagnostic. VF-085 stays open for a matching original failure or its ten-loaded-default-run closure rule.

## Decision on the 56 proof-cost tests still in the default tier

Keep all 56 in the default tier for this rollout. Every row below executed and passed on one input tree. Each ran in a fresh process with its exact test name, so its time includes any once-per-process fixture construction. A forwarding executable counted actual non-version JBMC invocations through `PATH` and separately counted compiler launches. The 56 runs made 287 such JBMC calls across 36 cases and 191 javac calls. A zero means no call through that instrumented path. The row can exercise the native checker, JVM or a stand-in. These measurements establish calls on this change. Historical calls per ordinary product change remain unknown. Do not add the row times or treat them as savings from retiering.

| Case (Rust test target) | Run alone | JBMC calls | Decision for this coverage |
| --- | ---: | ---: | --- |
| `conformance::the_corpus_agrees_with_the_jvm_on_the_tools_own_checker` | 49.57s | 0 | Keep the independent JVM oracle. Profile shared class preparation before narrowing the corpus. |
| `integration::arrays_are_compared_in_regression_proofs_as_left_by_each_version` | 17.57s | 8 | Keep real post-state comparison on both revisions. Pilot shared array setup with a mutated output as the negative control. |
| `integration::arrays_are_quantified_over_and_witnessed` | 13.52s | 14 | Keep a real quantified property and replayed witness. Exercise bound permutations in a cheap companion test. |
| `conformance::jbmc_runs_only_the_stages_that_change_the_domain_within_one_deadline` | 10.11s | 0 | Keep the staging and deadline control. Profile waiting in its scripted backend. |
| `compare::the_joint_example_passes_every_row` | 7.63s | 0 | Keep the cross-feature contract. Use the new shared Java class trees. |
| `integration::jbmc_applies_the_contracts_for_its_gaps` | 6.38s | 70 | First candidate to split matrix setup. Test contract selection cheaply and retain real backend enforcement and its negative control. |
| `integration::a_contract_closes_its_gap_and_the_verdict_rests_on_it` | 5.29s | 0 | Keep the contract or gap disposition against this input. |
| `integration::jbmc_own_approximations_are_gaps_in_the_same_modes` | 4.98s | 54 | First candidate to share setup with the contract matrix. Keep strict refusal and assumption-reporting cases on the actual backend. |
| `alignment::an_approved_relation_s_evidence_comes_from_a_proof_under_the_current_claim_key_and_goes_stale` | 4.90s | 0 | Keep stale-evidence rejection for an approved relation. |
| `integration::a_method_of_a_record_is_proved_on_its_components` | 4.28s | 2 | Keep this record/receiver mapping and its comparison verdict. |
| `integration::a_record_whose_constructor_changed_is_not_identical` | 3.97s | 2 | Keep this record/receiver mapping and its comparison verdict. |
| `application_core::v2_a_bounded_supported_list_as_input` | 3.76s | 0 | Keep bounded list semantics. Use the shared class trees. |
| `integration::generalized_quantifiers_fold_and_counterexamples_shrink` | 3.71s | 12 | Keep quantifier folds and witness shrinking on the real engine. |
| `integration::a_shift_that_overflows_is_found_on_the_records_components` | 3.54s | 4 | Keep this record/receiver mapping and its comparison verdict. |
| `value_parameters::a_list_parameter_is_the_own_checkers_alone_and_what_is_left_out_is_named` | 2.95s | 0 | Keep the input mapping and supported-domain boundary. |
| `integration::a_record_result_of_other_components_is_related_by_a_relation_over_them` | 2.94s | 6 | Keep this record/receiver mapping and its comparison verdict. |
| `application_core_joint::j2_the_native_claims_without_jbmc` | 2.82s | 0 | Keep the native-only negative control; the missing backend is deliberate. |
| `integration::the_contract_library_closes_gaps_on_its_records_and_max_trust_refuses_trusted_contracts` | 2.52s | 0 | Keep this record/receiver mapping and its comparison verdict. |
| `application_core::r1_the_native_property_cache` | 2.52s | 0 | Keep claim-key reuse and invalidation. Use the shared class trees and a private proof cache. |
| `integration::confirm_applies_the_own_checkers_contracts_for_jbmc` | 2.50s | 10 | Keep the contract or gap disposition against this input. |
| `integration::a_witness_through_contracts_is_run_on_a_jvm` | 2.42s | 0 | Keep the witness generation/replay control. |
| `integration::old_reads_an_array_as_the_call_received_it` | 2.29s | 6 | Keep the real backend result for this semantic change. |
| `value_parameters::a_string_parameter_is_the_own_checkers_alone_and_what_is_left_out_is_named` | 2.22s | 0 | Keep the input mapping and supported-domain boundary. |
| `integration::a_gap_is_refused_by_name_under_strict_and_named_as_an_assumption_under_assume` | 2.03s | 0 | Keep the refusal or explicitly bounded fallback. |
| `integration::a_change_confined_to_its_declared_inputs_is_proved_and_refuted_without_the_declaration` | 1.96s | 6 | Keep the real backend result for this semantic change. |
| `integration::a_record_result_is_compared_component_by_component` | 1.91s | 4 | Keep this record/receiver mapping and its comparison verdict. |
| `integration::a_static_method_that_became_a_records_method_is_related_by_the_components` | 1.70s | 4 | Keep this record/receiver mapping and its comparison verdict. |
| `integration::advised_stops_before_solving_with_each_gap_and_what_its_contract_states` | 1.65s | 3 | Keep the contract or gap disposition against this input. |
| `integration::throws_clauses_prove_the_exceptional_path` | 1.60s | 12 | Keep a real exceptional-path proof; share fixture preparation across its clause variations. |
| `integration::proofs_over_modelled_jdk_classes_are_decided_by_the_models` | 1.57s | 10 | Keep the real backend result for this semantic change. |
| `integration::identity_and_initialization_agree_with_the_jvm` | 1.52s | 2 | Keep the real backend result for this semantic change. |
| `conformance::a_domain_jbmc_is_not_given_is_refused_by_name` | 1.49s | 0 | Keep explicit refusal of an unsupported domain. |
| `integration::a_law_may_call_the_method_and_a_boolean_method_is_its_own_property` | 1.44s | 4 | Keep the real backend result for this semantic change. |
| `integration::the_json_reading_of_jbmc_gives_each_verdict_and_ending` | 1.43s | 8 | Keep the end-to-end verdict samples; add parser permutations in process. |
| `integration::a_target_identical_in_both_versions_needs_no_proof` | 1.33s | 0 | Keep the unchanged-target fast path and its no-engine assertion. |
| `integration::a_records_method_made_static_is_related_by_building_its_receiver` | 1.32s | 4 | Keep this record/receiver mapping and its comparison verdict. |
| `integration::a_postcondition_is_proved_over_every_input_and_refuted_with_a_witness` | 1.21s | 8 | Keep the witness generation/replay control. |
| `object_strings::a_string_inside_an_object_outside_the_regression_check_is_refused_by_name` | 1.21s | 0 | Keep the refusal or explicitly bounded fallback. |
| `integration::a_record_that_gained_a_component_is_related_by_building_the_previous_record` | 1.20s | 2 | Keep this record/receiver mapping and its comparison verdict. |
| `integration::a_counterexample_the_shared_callee_cannot_reproduce_falls_back_to_its_bytecode` | 1.19s | 4 | Keep the witness generation/replay control. |
| `integration::a_rounding_refactor_is_refuted_with_a_replayed_counterexample` | 1.17s | 2 | Keep the witness generation/replay control. |
| `integration::a_boolean_that_became_a_remaining_time_is_proved_under_the_stated_relation` | 1.13s | 2 | Keep the real backend result for this semantic change. |
| `summaries::a_real_regression_is_still_found_through_the_refinement` | 1.13s | 4 | Keep the real defect control for the refinement path. |
| `summaries::only_the_callee_a_spurious_counterexample_rests_on_is_computed_as_written` | 1.11s | 4 | Keep selective refinement; the spurious witness is the negative control. |
| `integration::a_catch_around_a_shared_callee_is_still_a_difference` | 1.07s | 2 | Keep the callee sharing and bytecode fallback boundary. |
| `integration::a_check_lost_in_the_move_to_a_record_is_found_on_the_components` | 1.06s | 2 | Keep this record/receiver mapping and its comparison verdict. |
| `integration::a_callee_unchanged_in_both_versions_is_one_function_in_the_proof` | 1.06s | 2 | Keep the callee sharing and bytecode fallback boundary. |
| `integration::a_method_whose_parameters_were_reordered_is_proved_against_the_previous_order` | 1.05s | 2 | Keep the input mapping and supported-domain boundary. |
| `integration::a_small_callee_is_computed_as_written_rather_than_shared` | 0.99s | 2 | Keep the callee sharing and bytecode fallback boundary. |
| `integration::a_method_moved_and_renamed_is_proved_against_its_previous_name` | 0.98s | 2 | Keep the real backend result for this semantic change. |
| `integration::a_rewrite_under_a_reordering_that_changes_a_tie_is_found` | 0.97s | 2 | Keep the real backend result for this semantic change. |
| `integration::results_of_two_types_need_a_relation` | 0.93s | 0 | Keep the preflight refusal before proving. |
| `integration::a_relative_jbmc_path_is_found_from_the_current_directory` | 0.93s | 2 | Keep the real executable lookup check. |
| `summaries::the_cache_is_used_with_the_own_checker_only` | 0.86s | 0 | Keep the cache eligibility and invalidation boundary. |
| `integration::the_previous_versions_parameters_must_be_mapped_when_they_differ` | 0.85s | 0 | Keep the missing-parameter-map refusal. |
| `integration::a_string_parameter_is_refused_under_jbmc` | 0.45s | 0 | Keep the unsupported-string boundary. |

A future tier proposal should replay a representative faulty implementation against the cheap control and the real engine check, then compare matched changed runs and full promotion gates. The first two matrix candidates account for 124 of the 287 observed invocations. Their per-case times are short compared with the JVM corpus run, so invocation count alone would give the wrong priority.
