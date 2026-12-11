# JSON Pointer fragment spelling and member selection

## Fixture and earlier work

The literal member pairs, their distinct String leaves, the stable path, and the plus/space pair come from the #1078 fixture at its fix, `b55c69e65034e0531f643ae5670d645b15a1f721`. This comparison adds serialization in each token order, the slash versus two empty keys, and independent URI decoding. Each JVM history checks the fixture by direct member reads and verifies root identity and the stable plain-pointer lookup. [Earlier fixture](../../1078/4f822e02928307e8388699f43c9579a510baea32-b55c69e65034e0531f643ae5670d645b15a1f721/plan.json) · [Executable caller](public/caller/PublicCaller.java)

## Original artifacts and upstream tests

The #1083 setup prepared both revisions with the root Maven bundle, Maven 3.10.0 and Temurin 8u512. The template builds the pair together to bind both artifacts to one task receipt. The #1078 fix archive was available for the parent. All 35 non-directory entries of its offline JAR match those in the #1083 offline parent JAR. The caller uses the #1083 preparation. The landed revision needs its own changed `JSONPointer.class`. Each ordered runtime classpath consists of its revision's single `json-20260814.jar`. [Setup request](../../../../../setups/pr-json-java-1083-fdd889a05ba3/request.json) · [Input lock](../../../../../setups/pr-json-java-1083-fdd889a05ba3/input-lock.json) · [Setup decision](../../../../../setups/pr-json-java-1083-fdd889a05ba3/setup-record.md) · [Original deployment](original-deployment.json)

The caller-runtime job took 87 seconds, including 62.1 seconds in its requested steps. The landed-tests job took 115 seconds, including 86.9 seconds in its requested steps. The offline test receipt binds 36 tests on the parent and 38 on the landing, with zero failures, errors or skips on either side. Inspection of the landed `JSONPointerTest` shows the updated tilde spelling, a mixed tilde/slash path ending at array index zero, and distinct readbacks for literal `~1` and `/`. [Build receipt](../../../../../readiness/receipts/86c45447e7dd3e6b3ccca479008bf9e4455cdb2a7079cd176c82a4b03459b758.json) · [Build job and cost](../../../../../results/2026/12/11/20261211-111230-pr-json-java-1083-fd-pr-1083-caller-runti-61cdd5d9/result.json) · [Test receipt](../../../../../readiness/receipts/7558ce8653db2e386a479b270477927e0c984b2af916dbfe60089004ff2bba64.json) · [Test job and cost](../../../../../results/2026/12/11/20261211-111230-pr-json-java-1083-fd-pr-1083-landed-tests-0f56e2e2/result.json) · [Frozen subject routing](routing.json)

## First admission attempt

The first `project-job` invocation stopped at `project_evidence.ordered_inputs` with `KeyError: 'receipt'` while resolving the registered classpath. The comparison used `jobs/classpath.py write` on the same readiness receipt to expand the root module's order before admission. The plan revision records this limitation and the handoff records the archive inventory. [Admission record](plan-revisions/2.json) · [Caller-runtime handoff](handoff.json)

The first attempt to put the change-plan adapter in the standard worker step was refused at job admission. The diagnostic was `the project worker command differs from its registered directory or work key`. The standard job now uses its generated command. The separate change-plan job depends on its successful completion and checks the same ordered input key. [Refused job](../../../../../jobs/2026/12/11/20261211-111230-pr-json-java-1083-fd-review-deca08a1.json) · [Standard job](../../../../../jobs/2026/12/11/20261211-111230-pr-json-java-1083-fd-review-521e1882.json) · [Dependent qualification](../../../../../jobs/2026/12/11/20261211-111230-pr-json-java-1083-fd-review-a3744841.json)

## Scope

Each history observes one registered input on these two deployments. The strict forward predicate asks whether history zero both spells the two escaped tokens correctly and selects the directly indexed leaf. Its native attempt and Boolean JVM replay have their own verdict. Arbitrary tokens, other URI readers, and other JVMs remain outside the six finite comparisons. [Registered claims](plan.json)
