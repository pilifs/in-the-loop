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

## Loaded classes for the six fragment readbacks

The independent replay used the same compiled caller on Temurin 8u512 for both pins. Its SHA-256 was `0849cdbf4aa59bf143f8727598256491536599cc3b8c32325f326eb4a3cc9910`. Each revision supplied the JSON classes from its own root module JAR, the sole project archive on its runtime classpath. All six histories matched the registered pair of outcomes, including the ordinary control. [Loaded class bindings and readbacks](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/observations.json) · [Independent replay receipts](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/change-plan/result.preservation.md)

| Loaded artifact or class (SHA-256) | Parent | Landed |
|---|---|---|
| `json-20260814.jar` | `14d64dafee15d230bd9d5c1e1f1b9c2844833fdc464aa3ad531b0032bca530b5` | `db04a324ed9b544fbdded51de79016526436ecff5fad49d4a4c360d8b487344d` |
| `org.json.JSONPointer` | `dce30430c05f72f889e1d7882fc06382c3484712067d26c9b410559d9f56e860` | `60a27d3ec5eaf56a459cd85a8c4882551fb309fab62cd5a2602c1a9aae588746` |
| `org.json.JSONObject` | `03a2c39c6b37e6bc6b15f20e118c758a3f89177a7d988cfb83bfb39e3ebe9f91` | Same as parent |
| `org.json.JSONPointer$Builder` | `1c8f3b0bacf4bf620b900f677dd9c979c8b345f76c66a5bd0914ba973f2be259` | Same as parent |

The replay's rebuilt JAR on each side matched the setup archive by member names and contents. [Ordered runtime archives](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/runtime.json) · [Comparison against the setup archives](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/fresh-builds.json)

## Strict forward round trip on history zero

On the original JVM, `roundTripsForward(0)` returned `false` on the parent and `true` on the landing. On both revisions the first strict attempt stopped in `org.json.JSONObject.<clinit>:152` at `java.util.HashSet(Collection)`. The checker lacks the constructor's collection-copying behavior. A strict retry needs support for that operation while retaining the original caller, independent control, precondition `history == 0`, assertion `result`, unwind limit 32 and maximum array length 96. [First parent stop](runs/20261211-111230-pr-json-java-1083-fd-review-e69a7ddc/native-parent.json) · [First landed stop](runs/20261211-111230-pr-json-java-1083-fd-review-e69a7ddc/native-fix.json) · [Parent predicate replay](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/native-parent.json) · [Landed predicate replay](runs/20261211-111230-pr-json-java-1083-fd-review-a3744841/native-fix.json)
