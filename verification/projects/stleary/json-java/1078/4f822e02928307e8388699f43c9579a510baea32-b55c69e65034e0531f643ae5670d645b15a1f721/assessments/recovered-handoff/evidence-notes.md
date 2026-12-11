# Selecting one JSON Pointer member

Both revisions lost the literal `~1` member when a builder pointer was written as a URI fragment and read back. The emitted fragment was `#/%7E1` and the query returned `slash`. Both also interpreted the plus in `#/a+b` as a space and returned `space`. These are separate remaining-defect claims, 1078.5 and 1078.6.

On the same document, `query("/~01")` returned `slash` on the parent and `literal` on the landing. All twelve readbacks in the first job matched their pre-measurement predictions. [First JVM observations](runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/observations.json)

## Reused preparation and fixture

The first assessment of this pair stopped at setup when two pin jobs wrote the same inventory path. This assessment reused its recovered Maven task and its collision fixture. The earlier plan put the keys inside a nested object. Here the keys are at the root so a single token distinguishes the two selections. [Earlier plan](../../plan.json) · [First setup stop](../../setup-stop.json) · [Recovered pin records](../../../../../../../experiments/merge-intake-hardening/pin-history-repair.json)

The preparation belongs to `pr-json-java-1078-88baa33522f2`, case `pr-1078`. Maven 3.10.0 built both original revisions on Temurin 1.8.0_512. The caller-runtime task is the input for compilation, observation and the checker. Its two build steps consumed 55.6 seconds wall time and 44.5 CPU seconds, with 694,005,760 bytes peak memory. Including preparation, the job took 73 seconds. The parent build used 27.666 wall seconds and 22.361 CPU seconds. The landing build used 27.908 wall seconds and 22.149 CPU seconds. The separate landed-tests task recorded 69 offline tests and cost 96 seconds including preparation. The revisions were pinned by commit ID. The signing key was unavailable for signature verification. [Input lock](../../../../../../../setups/pr-json-java-1078-88baa33522f2/input-lock.json) · [Setup record](../../../../../../../setups/pr-json-java-1078-88baa33522f2/setup-record.json) · [Build receipt](../../../../../../../readiness/receipts/5899e26373dc17acc28f9fa8bd29745ff622d74ce9bc101b2c4bae4bb404bed8.json) · [Build cost](../../../../../../../results/2026/12/11/20261211-074740-pr-json-java-1078-88-pr-1078-caller-runti-e93bf814/result.json) · [Upstream-test receipt](../../../../../../../readiness/receipts/f68b381744d190673960c859397684b477697796fb311e0728b6b9e7e1520def.json) · [Upstream-test cost](../../../../../../../results/2026/12/11/20261211-074740-pr-json-java-1078-88-pr-1078-landed-tests-8695e5d2/result.json)

Both runtime inventories select only `json-20260814.jar` from the root module. The readiness task contributed the original build inputs, ordered classpath and archive inventories. The public-comparison worker always rebuilds the task in its closed readiness environment to populate its private classpath. The setup JAR container and the JAR the JVM opened can therefore have distinct whole-file hashes. The execution records below identify what supplied the loaded bytes. [Setup inventory and role bindings](handoff.json) · [Classpath expansion](receipt-classpath.json) · [Registered deployment](original-deployment.json)

Writing the job with the receipt selector first stopped in `ordered_inputs` with `KeyError: 'receipt'`. The worker command accepted the explicit two-sided order produced by `jobs/classpath.py write` from the same receipt. [Registration of the failed operation and recovery](plan-revisions/2.json)

## Repository test scope

The earlier collision fixture came from the comparison plan at repository revision `3829cc0603e02d954501862e66f8906ed7524f2b` (plan SHA-256 `48c66c53c03b82499e3b8b779f1ed7296181052cdba21546c5db0aef91cec340`). [Earlier plan](../../plan.json)

The landed test blob adds `escapeSequencesInObjectKeys`, `builderPreservesLiteralTokens` and `tokenListPreservesLiteralTokens`. They distinguish literal keys `~1` and `~0` from their aliases by asserting distinct leaf strings after plain, URI-fragment, builder and token-list calls. The parent test blob lacks those three methods. The frozen routing assigns these tests to upstream test authors. [Both pinned test blobs](routing.json)

## Scope of the caller

Each history uses six distinct Java String leaves and a separate JVM on each revision. Literal getters identify the selected members. The ordinary-member control also checks the empty pointer by receiver identity. Other documents, arbitrary token strings, multi-token paths, arrays, other JVMs and concurrent modification remain outside these observations. [Caller](public/caller/PublicCaller.java) · [Pre-measurement predictions, alternatives and falsifiers](plan.json)

## Original JVM readbacks

| Claim | Parent | Landing | Alternative distinguished |
|---|---|---|---|
| 1078.1 Intent | `slash` | `literal` | Decode a stored token again at object lookup. |
| 1078.2 Variation | `slash-zero` | `slash-zero` | Treat the digits in either order as the escape for literal ~1. |
| 1078.3 Control | `ordinary` | `ordinary` | Return the literal-marker value for every pointer. |
| 1078.4 Challenge | `slash / slash / slash` | `literal / literal / literal` | Repair only the plain pointer string, or decode builder and list arguments as encoded input. |
| 1078.5 Remaining defect | `#/%7E1 → slash` | `#/%7E1 → slash` | Escape the literal token before percent encoding and recover literal on fragment readback. |
| 1078.6 Remaining defect | `space` | `space` | Preserve the literal plus during fragment decoding and select plus. |

Each return matched the registered Java String on the first caller attempt. [Twelve observations and loaded-class bindings](runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/observations.json)

## Archive and class identities

| SHA-256 | Parent | Landing |
|---|---|---|
| Setup producer JAR | `b1cb80219d783f23c5741f9c5ab6ab1784912b34162bde0c8386d07123e99313` | `4b3215fedc228d108f5dc6027587ad2b4dba1fb3532de358fd269897ea26d9cc` |
| JAR loaded by the caller | `8cdb589d9f1a85aa68fbe2dfb03f0c8bf44644abf29682f7a30eaab28f0e0ffc` | `d988f43ac1ada44ed6b8caaa055278c40f1151bc826c980aa6e4b85a26e5a72b` |
| PublicCaller | `990764b443b89697761cd9e7e66baa6b78009a4850d29d311aa95a349ffd77e9` | `990764b443b89697761cd9e7e66baa6b78009a4850d29d311aa95a349ffd77e9` |
| org.json.JSONObject | `03a2c39c6b37e6bc6b15f20e118c758a3f89177a7d988cfb83bfb39e3ebe9f91` | `03a2c39c6b37e6bc6b15f20e118c758a3f89177a7d988cfb83bfb39e3ebe9f91` |
| org.json.JSONPointer | `4ce23bbab1611a24b3b9f2e1b6a2c6c692094db8d860cfecf7fbd16df6e01552` | `dce30430c05f72f889e1d7882fc06382c3484712067d26c9b410559d9f56e860` |
| org.json.JSONPointer$Builder | `1c8f3b0bacf4bf620b900f677dd9c979c8b345f76c66a5bd0914ba973f2be259` | `1c8f3b0bacf4bf620b900f677dd9c979c8b345f76c66a5bd0914ba973f2be259` |

On each pin the rebuilt JAR matched all 43 setup entries by name and digest. The JVM loaded the project classes from that side’s rebuilt `json-20260814.jar` and the separately compiled caller from its classes directory. The class digests above come from the loaded origins in the JVM observations. [Archive attestations](runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/fresh-builds.json) · [Launch order and JVM release digest](runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/runtime.json)

## Strict literal-member obligation

At history zero the independent JVM predicate was false on the parent and true on the landing. Both first native attempts returned `unverifiable` at unwind 32 and maximum array length 96. Their first unsupported operation was `java.util.HashSet.<init>(Collection)` during `org.json.JSONObject.<clinit>` at line 152. Static initialization precedes the query. A strict proof from caller entry remains open on both pins. [Parent checker and replay](runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/native-parent.json) · [Landing checker and replay](runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/native-fix.json)

The first publication stopped while combining two records for `intent` on the same revision. The public caller supplied a String readback and the strict attempt supplied a Boolean replay and a checker refusal. The publisher treated their differing evidence kinds as disagreement. Revision 3 assigns the strict obligation its own ID and keeps every original prediction, caller, checker argument and control. [First publication diagnostic](qualification/first-publication-stop.json) · [Original qualification registration](qualification/first-caller-target.json) · [Plan revision](plan-revisions/3.json)

### Independent qualification on the original JARs

The target worker checked the parent deployment first and stopped before running either target. The first parent native receipt still matched its registered digest. The registered parent JAR had SHA-256 `8cdb589d9f1a85aa68fbe2dfb03f0c8bf44644abf29682f7a30eaab28f0e0ffc`. Maven’s rebuild for qualification produced `6db0cbf8e77870afda694a3272bbcf15a1b0fd20bdb1d1ab6e9fc4a0ee018cff`. Both JARs matched all 43 setup entries by name and content. The landing rebuild also differed from its registered whole-file digest. To pass this check the worker needs the exact ordered JARs used by the first native attempt on each pin. The original caller, bounds and control remain registered. [Qualification failure](runs/20261211-111305-pr-json-java-1078-bf-review-8c6bf9e1/execution.json) · [Rebuilt JARs](runs/20261211-111305-pr-json-java-1078-bf-review-8c6bf9e1/fresh-builds.json) · [Registered receipt and JAR digests](qualification/first-caller-target.json)

### Repeat of the public calls and strict check

The final job repeated all six histories on both original revisions. All twelve String readbacks matched the registered predictions again, including both fragment defects. At history zero the parent again returned false for literal-member selection and the landing returned true. Each strict checker again stopped at `HashSet(Collection)` in `JSONObject.<clinit>` with unwind 32 and maximum array length 96. The parent has a concrete counterexample, and the landing has a matching JVM readback. Strict checking from caller entry remains open on both revisions. [Repeated JVM observations](runs/20261211-111305-pr-json-java-1078-bf-review-ed73b085/observations.json) · [Parent strict receipt](runs/20261211-111305-pr-json-java-1078-bf-review-ed73b085/native-parent.json) · [Landing strict receipt](runs/20261211-111305-pr-json-java-1078-bf-review-ed73b085/native-fix.json)
