# Proof Workflow review

Reassess the downstream Maven class origin and ordinary PNG reader of the shipped Imaging artifact.

## Consumer observations

### consumer-evidence

- Parent `ebe0572d828c` — Loaded commons-lang3-3.20.0.jar (version 3.20.0). The independent caller on commons-imaging-1.0.0-alpha7-SNAPSHOT.jar reported png=true, text=false
- Fix `cb880244831a` — Loaded commons-lang3-3.21.0.jar (version 3.21.0). The independent caller on commons-imaging-1.0.0-alpha7-SNAPSHOT.jar reported png=true, text=false

| Frozen question and observed field | Parent prediction and result | Landed prediction and result | Independent control |
|---|---|---|---|
| provider · version | predicted `"3.20.0"`, observed `"3.20.0"` (matched) | predicted `"3.21.0"`, observed `"3.21.0"` (matched) | png |
| png · control | predicted `true`, observed `true` (matched) | predicted `true`, observed `true` (matched) | png |

[Plan](plan.json) · [Registration](observer-inputs.json) · [Deployment](../../../../../../../readiness/receipts/49276f01a3b0cf2ce9c4b85c7305963599669841342ac27136da026b4922f03f.json) · [Setup](../../../../../../../results/2026/12/03/20261203-224538-pr-commons-imaging-5-pr-558-consumer-runt-a991333c/result.json) · [Receipt](measurements/20261205-034300-pr-consumer-evidence-resolved-dependency-9881f705/collector.json) · [Observer](observer/Consumer.java) · [Measurement](measurements/20261205-034300-pr-consumer-evidence-resolved-dependency-9881f705/result.json)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The registered comparison uses default dependency management. Overrides remain open.

| Subject | Registered method |
|---|---|
| runtime-deployment | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `ebe0572d828c`.** The original JVM observation was `"3.20.0"`.

**Landed revision `cb880244831a`.** The original JVM observation was `"3.21.0"`.

[Landed comparison](https://github.com/apache/commons-imaging/compare/ebe0572d828c9129869ec9d8b12e326cf4701681...cb880244831a5a1dc11144b5002993050aad01f2) · [Submitted PR](https://github.com/apache/commons-imaging/pull/558) · [Registered plan](plan.json) · [Recorded setup](../../../../../../../setups/pr-commons-imaging-558-db574b819c7c/setup-record.json)

## Caller claims

### Intent · provider

The unoverridden downstream deployment selects and loads StringUtils from Commons Lang 3.20.0 on the parent and 3.21.0 on the merge.

One fresh JVM per pinned unoverridden Maven runtime graph.

Check the SHA-256 of the actual class CodeSource against the original ordered dependency inventory.

Falsifier — A different archive defines StringUtils, or a different version loads.

Independent control — png

- **parent** · original consumer observation · matched. "3.20.0" [Evidence](measurements/20261205-034300-pr-consumer-evidence-resolved-dependency-9881f705/result.json)
- **fix** · original consumer observation · matched. "3.21.0" [Evidence](measurements/20261205-034300-pr-consumer-evidence-resolved-dependency-9881f705/result.json)

### Control · png

Both shipped PNG parsers accept sample.PnG and reject sample.txt.

An independently observed public extension check on the same two JVM deployments.

Use the original public PngImageParser with one accepted and one unrecognized extension.

Falsifier — Either Boolean differs or the parser loads outside its pinned Imaging archive.

Independent control — png

- **parent** · original consumer observation · matched. true [Evidence](measurements/20261205-034300-pr-consumer-evidence-resolved-dependency-9881f705/result.json)
- **fix** · original consumer observation · matched. true [Evidence](measurements/20261205-034300-pr-consumer-evidence-resolved-dependency-9881f705/result.json)

## Preservation and coverage

Registered controls include png.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).
The first useful job result arrived 8.1 minutes after submission.

[Execution record and original classpath](measurements/20261205-034300-pr-consumer-evidence-resolved-dependency-9881f705/result.json)

[Job states, qualified conclusions and reproduction details](review.json)
