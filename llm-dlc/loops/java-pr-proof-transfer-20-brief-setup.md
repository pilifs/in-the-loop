# Setup: java-pr-proof-transfer-20

The setup phase of [`java-pr-proof-transfer-20-brief.md`](java-pr-proof-transfer-20-brief.md), through
`/run-setup`. One request covers the batch:
[`verification/setups/java-pr-proof-transfer-20/request.json`](../../verification/setups/java-pr-proof-transfer-20/request.json).

## What was asked

- **Positions 1–12** were already set up by their own Proof Workflow runs, which the brief's step 2 says ran
  before this brief (batch `ad6115c7…`). Eleven of those setups are complete, and every task they asked for is
  ready. This request does not ask for them again, so that arms A, B and C get the same pinned artifacts the first
  attempts used (judgment call J1):
  `pr-spring-framewo-37234-7a405fbcacf2`, `pr-jackson-core-1698-e733eae1f0cd`, `pr-jackson-core-1693-3242c3e4a84d`,
  `pr-commons-collect-731-1393bc51f5f3`, `pr-commons-collect-742-22b415755218`, `pr-jsoup-2595-a2efbe9387fa`,
  `pr-jsoup-2615-cc9e90192da1`, `pr-resilience4j-2507-4668470137f7`, `pr-resilience4j-2510-508c5babb80c`,
  `pr-commons-imaging-551-f04bd1e4ad54`, `pr-commons-imaging-558-db574b819c7c` (each under `verification/setups/`).
- **Position 2** (Spring #37003, which only removes a TODO comment from a test) had no setup, because its Proof
  Workflow review took the `pinned-source` route. It is in this request (`p02-spring-37003`, landed tests at
  `tests-run`), so that the matched arms have a build for all 12 rows.
- **Positions 13–20**, the guided cases: each is a merged PR, set up with the task template `landed-tests` at
  `tests-run` and its runtime closure (`runtime: true`), because every one of them names a caller-visible runtime
  observation. Cases `p13-lang-1875` … `p20-guava-8850`.
- Where to resolve from: this machine's S-batch mirror first, then Maven Central, the Gradle plugin portal and
  repo.spring.io.

## What was decided

- Five merge commits (Commons Lang #1875 and #1519, Agrona #385, Reactor #4440, H2 #4572) are not in this
  machine's mirrors, so their parents could not be read here. The first pin job fetches them by id. After it
  runs, each parent is taken from the merge commit's first parent, the case gets the template, and the request is
  pinned again.
- Agrona's repository has moved to `https://github.com/aeron-io/agrona`, which is not on the machine's source list.
  It is the project's own repository, so it is named anyway: the pin job's fetch from it is warned, and the source
  is proposed for a person to allow.
- The first pin job (`20261204-230517-java-pr-proof-transf-pin-d22bd169`) passed and fetched the five merges. Their
  first parents were read from the mirrors (four squash merges; H2's is a true merge, and its first parent is the
  target branch), the five cases took the template, and the request was pinned again (J8).
- H2 builds from the `h2/` folder of its tree (template option `base`, J5). Its landed test `TestMVStore` runs from
  a main method under H2's own `TestBase`, not as a JUnit class, so its task may be withheld at `tests-not-shown`
  (J6).
- Reactor's two-actor jcstress fixture is not prepared by setup. The landed JUnit tests are; running the fixture is
  case 18's own observation, to be asked for mid-proof (J7).
- The second pin job (`20261204-230517-java-pr-proof-transf-pin-22287853`) passed: 35 entries, no problems, the five
  parents and Gradle 9.9.1 among them. The input lock was composed from it, and the nine cases' `landed-tests`
  tasks were submitted as batch `java-pr-proof-transfer-20`.
