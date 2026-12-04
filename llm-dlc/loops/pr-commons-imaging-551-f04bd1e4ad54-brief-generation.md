# Commons Imaging #551 brief generation

| Input position | Case | State |
|---|---|---|
| 1 of 1 | `apache/commons-imaging#551` | written · [Brief](pr-commons-imaging-551-f04bd1e4ad54-brief.md) · [Registered plan](../../verification/projects/apache/commons-imaging/551/a85663ccd025ffaf487f1e651a6429568eb46d0a-ff516035f24a8b791fd612c11e8f7ac613d3e665/plan.json) |

## Authoring checks · 2026-12-04

- The [input list](../../verification/projects/apache/commons-imaging/551/a85663ccd025ffaf487f1e651a6429568eb46d0a-ff516035f24a8b791fd612c11e8f7ac613d3e665/pr-commons-imaging-551-f04bd1e4ad54-urls.md) names one PR. The [comparison record](../../verification/projects/apache/commons-imaging/551/a85663ccd025ffaf487f1e651a6429568eb46d0a-ff516035f24a8b791fd612c11e8f7ac613d3e665/comparison.json) and the [GitHub API](https://api.github.com/repos/apache/commons-imaging/pulls/551) identify the landed merge. The cached PR webpage showed an earlier open state. The API reports a June 23 merge, one submitted commit, two changed files, zero issue comments and zero review comments. The body names no linked issue.
- Read the [pinned comparison](https://github.com/apache/commons-imaging/compare/a85663ccd025ffaf487f1e651a6429568eb46d0a...ff516035f24a8b791fd612c11e8f7ac613d3e665). Its merge base is the recorded parent and the merge’s parents in order are that revision and the submitted head. The submitted head’s parent is the recorded target tip. Both entries in the [PR file list](https://api.github.com/repos/apache/commons-imaging/pulls/551/files) match the comparison by path, change type, patch, additions, deletions and postimage blob.
- Gave the same ordered `[{url,before,after}]` from that record to `brief_queue.py classify` and `earlier_work.py`. The complete [generation routing](pr-commons-imaging-551-f04bd1e4ad54-brief.routing.json) matches the frozen two-subject decision, SHA-256 `572c3abf0786a6e51a284eeb845828ea6abdf841c4d0c8d7403f4d02344d4770`. The [lookup](pr-commons-imaging-551-f04bd1e4ad54-brief.earlier-work.json) found five local evidence paths and zero shared-fixture proposals. It lacked both pins in its local mirror. The classifier obtained both Git trees from GitHub.
- Read [parent](https://github.com/apache/commons-imaging/blob/a85663ccd025ffaf487f1e651a6429568eb46d0a/src/main/java/org/apache/commons/imaging/common/Allocator.java) and [landed](https://github.com/apache/commons-imaging/blob/ff516035f24a8b791fd612c11e8f7ac613d3e665/src/main/java/org/apache/commons/imaging/common/Allocator.java) allocator source. Their Git blob IDs match the classified input (`fe51c90c725ee367582c727d7f6f6233fdecd214` and `097a843681113118dad56e3bac5decd4a71a0932`). Read the exception getters and both landed regression assertions. Arithmetic for 551.1 and 551.4 gives 6,000,000,000 exactly and 1,705,032,704 after narrowing to signed int. 551.2 costs 24. For list capacities 2 and 3 the old estimates are 32 and 36, the new ones 8 and 12. A 3-slot array at 12 bytes costs 36. These calculations and source reads supplied predictions only. [Exception API](https://github.com/apache/commons-imaging/blob/ff516035f24a8b791fd612c11e8f7ac613d3e665/src/main/java/org/apache/commons/imaging/common/AllocationRequestException.java) · [Added tests](https://github.com/apache/commons-imaging/blob/ff516035f24a8b791fd612c11e8f7ac613d3e665/src/test/java/org/apache/commons/imaging/common/AllocatorTest.java)
- The [POM](https://github.com/apache/commons-imaging/blob/ff516035f24a8b791fd612c11e8f7ac613d3e665/pom.xml) matches blob `67fd5066a99aad1daf27056f170d46b38d450dc9` on both sides. It binds the test JAR and declares Java 8 source and target. The [test directory](https://github.com/apache/commons-imaging/tree/ff516035f24a8b791fd612c11e8f7ac613d3e665/src/test/java/org/apache/commons/imaging/common) contains `RationalNumberTest.java` at blob `259eea4e2449a9e97d2920ffeeccb4eff50c4885`, unchanged by this PR. Only an original archive can settle 551.9 and 551.10.

## Open questions

The [setup request](../../verification/setups/pr-commons-imaging-551-f04bd1e4ad54/request.json) holds the pinned pair with no tasks yet. The original JARs, classifier inventories, classpaths, JDK build and all ten paired outcomes remain for setup and verification. 551.5 distinguishes the old and new accounting at a known byte limit. Whether compatibility requires retaining the fixed allowance remains open. 551.7 distinguishes a numerical diagnostic change from any API promise about units.

## Final check

The queue reader recognized one case, one variation and three remaining-defect rows. The plan reader accepted all ten claims. Their IDs, roles, domains, predictions, bases and falsifiers match the Markdown rows in order. Each claim names a control on its subject and the roles it needs. The lookup reader found all five evidence paths and its exact results instruction. There are zero fixture proposals. All 18 local link occurrences resolve. The changed-test selector found no applicable tests for the five files.

| Rule | Count |
|---|---:|
| Variation rows | 1 (551.2 changes only the declared width) |
| Variations that reverse order | 0 |
| Orders left open | 0 |
| Observations needing more than a public call on the shipped allocator | 2 (551.9 and 551.10 need the attached test JAR and its in-process reader) |
| Remaining defect rows | 3 (551.5 list allowance, 551.7 diagnostic units, 551.8 documented limit property) |
