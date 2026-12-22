# Spring Boot U36–U40 · Class loading, DevTools and test contexts

**Nothing is measured yet. Registration of the five comparisons is refused because one digest in the brief's comparison index does not describe the pinned trees.** The digest is U37's. The other four reproduce exactly. Registration takes all five cases or none, so no comparison of this brief has a plan, a job or an observation.

| | Value |
|---|---|
| Case | U37 · [#51708](https://github.com/spring-projects/spring-boot/pull/51708) · `96f5c74b0304` → `252dce0361dd` |
| Digest in the brief's index | `9e3761c70bfbca9053dcde3bc2d40f8e508bb7181eed65b78e1e6b26d4f92188` |
| Digest the pinned trees give | `fb28e2e877f10872811a9a212b4f6328673b2aeee2d922e310b6b3059d83dabc` |
| The one difference | The Git mode of `DevToolsPropertyDefaultsPostProcessor.java`: `100644` in the index's decision, `100755` in both pinned trees |

The routing itself is the same either way: two changed files, the same blobs, the same trees, `shipped-runtime` and `build-proof`. Setting the two modes of that file to `100644` in the reproduced decision gives the index's digest exactly, so nothing else differs.

## What would make a retry useful

A new revision of the brief whose index names `fb28e2e877f10872811a9a212b4f6328673b2aeee2d922e310b6b3059d83dabc` for U37. The index belongs to the admitted brief, and only its owner changes it. With that one value, all five decisions equal the index, and the domain run can register, plan and measure in one pass: the callers and predictions are prepared ([below](#what-is-prepared)).

The same correction is needed once more in the Boot queue. Of the 60 index entries of the eleven Boot briefs, 58 reproduce. The other one that does not is V05 ([#52994](https://github.com/spring-projects/spring-boot/pull/52994)) of [boot-v01-v10-organic](boot-v01-v10-organic.md), which changes the same file. Its index names `c54797a4cf16a46ad674824a9ddee3f24dd3d2e39e58b0883c7010a3ebb37133` and its pinned trees give `7c6ffab86f0f95f2f6018bd6e81ca600316839c3550fa1d0683c9e9907b02a5b`. These two are the only entries that touch a file with mode `100755`, which suggests that whatever wrote the indexes records `100644` for every file.

## The five comparisons

| Case | Pull request | Setup | Registration | First unmet prerequisite |
|---|---|---|---|---|
| U36 | [#52284](https://github.com/spring-projects/spring-boot/pull/52284) | [ready, 11 tests](../../verification/readiness/receipts/76867861d7baaae45c41140e8d6378111211ab6983896c0a36a3be23c0f9dbed.json) | Decision equals the index | The batch's registration |
| U37 | [#51708](https://github.com/spring-projects/spring-boot/pull/51708) | [ready, 4 tests](../../verification/readiness/receipts/0c61b15cb46929ec3ffb69c03ee4c4531711772d5bd871a3bf68e159aec0ad39.json) | **Decision differs from the index** | A corrected index digest |
| U38 | [#51841](https://github.com/spring-projects/spring-boot/pull/51841) | [ready, 27 tests](../../verification/readiness/receipts/29ca00e0f6cf754c65abe8457b8b71466a07ec1ed9c507b331d482800f3225e5.json) | Decision equals the index | The batch's registration |
| U39 | [#51489](https://github.com/spring-projects/spring-boot/pull/51489) | [ready, 17 tests](../../verification/readiness/receipts/d26bf4673af90a1f04d0c6efe42625000780b7a378591ea5e0fc7b911994f491.json) | Decision equals the index | The batch's registration |
| U40 | [#50456](https://github.com/spring-projects/spring-boot/pull/50456) | [ready, 36 tests](../../verification/readiness/receipts/b3be1518b217da86698ac70bbb7e48b3140906f8285250e6bab58f7328a78427.json) | Decision equals the index | The batch's registration |

None of the brief's 21 rows has a result. There is no bounded proof, no counterexample, no JVM observation and no open question about a row: the rows have not been asked.

## How the difference was established

- **The refusal.** `python3 llm-dlc/tools/brief_queue.py project-register verification/setups/boot-u36-u40-loading-tests/request.json --json` exits 1 at #51708 and writes no file. Since `42c92f9a7043` the refusal names both digests. It is a domain run's command and answers only inside the run that owns the brief.
- **The mode in the pinned trees.** `git --git-dir ~/.cache/in-the-loop/git-mirrors/spring-boot.git ls-tree 252dce0361dd91c6283181150377189017dd420f -- module/spring-boot-devtools/src/main/java/org/springframework/boot/devtools/env/DevToolsPropertyDefaultsPostProcessor.java` prints `100755`, and the same for `96f5c74b03045d83367d09908f1194c30bd4af4e`. Every Git object from each commit down to the blob was hashed and equals its name, so the mode follows from the two commit IDs the brief pins. GitHub's own record of the two directory trees (`e3f2efdbf88c` and `77bc26ffb06c`) gives `100755` as well.
- **Nothing else differs.** The reproduced decision with `100644` in place of `100755` on that file has the index's digest.
- **The other entries.** Each of the 60 index entries was reproduced with the same classifier from the local mirror: 58 equal, and U37 and V05 differ in the way described.

The classifier is not at fault and was not changed: a file's mode is part of its Git tree entry, and the decision records it with the blob. [Registration](../project-proof.md#register-a-prepared-comparison-index-in-an-as-briefed-run) refuses a whole batch for one mismatch by design, and a test holds it to that.

## What is prepared

Prepared material is not evidence. It is in the run's scratch allocation `979e7b276c8c0e25de7a022992879f13` and in no commit, because a plan belongs beside a registered comparison.

- **Callers.** One for each case, compiled against both sides' pinned class paths on the pinned JDKs. Compiling ran no caller. The U36 archive alone was tried, with a plain JDK loader and no class of Spring Boot.
- **Rows.** 32 histories with their predictions for both revisions: the brief's 21 and 11 this run would add. Three of the added rows are about changes the brief does not name: the loader stops refusing resource names with a colon (#52284), a failed URI read gets other wording (#51841), and a filter that asks for the test class is handed the subclass where it used to get the declaring class (#51489). One added row would be registered as a problem both revisions share: a deleted file also hides a file of the same name in a folder below (#51841).
- **Reuse.** No earlier evidence is reused, and none can be before a measurement. The prepared callers take their design from the fixtures the brief names (`examples/631-boot-nested-package-version`, `examples/632-boot-nested-classpath-roots` and `examples/598-boot-fallback-bean-order`), and two helper files byte for byte from earlier registrations. The paths and revisions go on this page with the results.

## Inputs and limits

[Commission](../../briefs/accepted/boot-u36-u40-loading-tests.md) · [Setup record](../../verification/setups/boot-u36-u40-loading-tests/setup-record.md) · [Registration tool](../tools/project_register.py)

- Setup made all five cases ready at `tests-run`, and nothing of it is in question.
- The pins, the pull requests and the brief's rows are as admitted. This run changed no pin and wrote no comparison.
- How the index came to hold `100644` is not established. The brief was written outside this repository, and its routing record is not in it.

## Stopping point

Not reached. All five comparisons are accounted for by their first unmet prerequisite, and none of the 21 rows has a result. A reader can verify the two digests, the file mode in both pinned trees and that setup is ready. A retry is useful as soon as the brief's index names the digest above for U37. No later repair and no change outside the five landings was looked at.
