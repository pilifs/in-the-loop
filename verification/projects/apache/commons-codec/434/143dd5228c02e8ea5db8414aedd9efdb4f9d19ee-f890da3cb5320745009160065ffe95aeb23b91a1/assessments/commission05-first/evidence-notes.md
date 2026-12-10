# Evidence for the configured Base16 inverse

On both revisions, `encodeToString` mapped the distinct unsigned bytes 238 and 255 to the same string of two U+FFFD characters. Passing the second string to `decode(String)` threw `IllegalArgumentException` each time. The landed byte decoder distinguished the two wire pairs and recovered both original values. B16.10 registers the text loss separately. The plan asks whether the String API should document this boundary for binary alphabets. [Public readbacks](runs/20261210-043106-pr-commons-codec-434-review-baef9914/observations.json) · [Plan and maintainer question](plan.json)

## What the byte reader established

For the configured table, the literal `10` decoded to 16 on the parent and 1 on the landing. Reversing the literal to `01` gave 1 and 16, respectively. The uppercase control spelled byte 47 as `2F` and decoded an independently supplied `2F` to 47 on both JARs. The explicit lowercase control spelled byte 175 as `af` and decoded literal `af` to 175 on both. [Public caller](public/caller/PublicCaller.java) · [Executable histories](public/comparison.json)

| All 256 one-byte inputs, in ascending order | Parent | Landed |
|---|---:|---:|
| Encoder produced the two specified bytes in order | 256 | 256 |
| Decoder returned the intended byte | 144 | 256 |
| Decoder returned another byte | 52 | 0 |
| Decoder threw exactly `IllegalArgumentException` | 60 | 0 |

The caller generated each decoder input from the configured digit positions, independently of the encoder. A separate replay checked every actual wire and readback against the positional oracle and matched the original observations, including the final LF in each ordered transcript. The change plan established all ten registered comparisons at their finite input and history bounds. Other alphabets, longer messages, streams, concurrent use, other JVMs and Base32 remain open. [Population checks and transcript digests](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/ordered-pair-check.json) · [Parent transcript](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/ordered-pairs-parent.txt) · [Landed transcript](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/ordered-pairs-fix.txt) · [Change plan and per-claim receipts](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/change-plan/result.json)

## Original deployments and independent controls

Both jobs ran the root module on Temurin `21.0.13+9-LTS`. The ordered product classpath contained one whole JAR per revision. Its SHA-256 matched the setup inventory. Every history bound the loaded caller, `Base16`, `Base16$Builder` and `BaseNCodec` to their registered class bytes on each side. The job verified both controls on these same deployments. The setup's 31 parent and 35 landed upstream tests supplied build and test evidence separately. [Original JARs](original-deployment.json) · [Class bindings](runs/20261210-043106-pr-commons-codec-434-review-baef9914/observations.json) · [Setup receipt](../../../../../../../../verification/readiness/receipts/6f034b839b32a8d40411d55db99f7b8ed5fbbf63b63a9dbd0d3a7535d245a6aa.json)

## First registration, sources and costs

The brief author registered the ten predictions, alternatives, controls, question and population in revision 0 at `b3ac37e607ba2cc4738d9d4e399a46c75212473c`. The domain worker contributed the Java caller, class bindings and independent qualification adapter. Revision 1 and both manifests were present at `eff4e5f878f6ba4cfdb90d6f108e2fe460e3c4ef` before the first job started. All ten domains, predictions, falsifiers and controls carried forward verbatim. All requested environments passed preflight. [Frozen plan](plan-revisions/frozen.json) · [First executable plan](plan-revisions/1.plan.json) · [First-attempt registration and exposure](first-attempt.json)

The worker reused the neutral Codec inputs from repository revision `35423bec6425cf05dc49e3a4a5a2bf83446143bd`, the upstream pins and the prepared original JARs. The brief credits example 552 for using literal wire input and radix arithmetic. The caller and the table fixture were written for this assessment. The shared change-plan probe and driver came from `verification/experiments/java-pr-fast-follow`, used at the qualification job's source commit `d6845f0b6f6481013cb834ecc47335dc67f47903`. The worker saw no earlier answer for this pair or transplanted-test result. [Input card](../../../../../../../../verification/experiments/first-attempt-evidence-hardening/inputs/codec-434.json) · [Earlier-work lookup](../../../../../../../../llm-dlc/loops/pr-commons-codec-434-99cdfaf1f632-brief.earlier-work.json) · [Study handoff](../../../../../../../../verification/experiments/first-attempt-evidence-hardening/transfer.md)

| Collected job | Starts | Elapsed | Measured step wall | Measured step CPU |
|---|---:|---:|---:|---:|
| [First public observations](runs/20261210-043106-pr-commons-codec-434-review-baef9914/execution.json) | 1 | 72.0 s | 52.1 s | 61.8 s |
| [Paired qualification](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/execution.json) | 1 | 102.0 s | 82.8 s | 101.7 s |

The first job was `20261210-043106-pr-commons-codec-434-review-baef9914`. The qualification job was `20261210-043106-pr-commons-codec-434-review-15b9b88e`. The collector records 18.6 s and 18.1 s of preparation respectively. Preparation CPU, local caller-compilation CPU and monetary cost are unknown. The jobs kept the original predictions throughout. [First job description](../../../../../../../../verification/jobs/2026/12/10/20261210-043106-pr-commons-codec-434-review-baef9914.json) · [Qualification job description](../../../../../../../../verification/jobs/2026/12/10/20261210-043106-pr-commons-codec-434-review-15b9b88e.json)

## Verification tool limitation

The qualification worker first tried to open the original collector receipt to reuse the earlier JVM measurements. The first job's receipt was on the collector's line and unavailable in the qualification job's exported checkout. The worker measured all 20 side-specific histories again. Both attempts produced the identical observation record, SHA-256 `6103964227dc8d16f286d59f4a6751595fc8923a481ccceec4ae069e578d38ab`. The second execution records the failed receipt lookup under `measurement.measuredAnew`. [First observations](runs/20261210-043106-pr-commons-codec-434-review-baef9914/observations.json) · [First failed operation in the second execution](runs/20261210-043106-pr-commons-codec-434-review-15b9b88e/execution.json)

The first publication also stopped while trying to reopen `artifacts-fix.json` from the setup job. This assessment checkout held the setup receipt and embedded inventories. The publisher needed the original serialized files. The collector supplied its 40,192-byte landed and 40,195-byte parent inventories. Each matched the receipt's SHA-256, byte count and embedded contents. The two inventories were staged as publication inputs. This recovery used the original measurements and required zero additional job starts. [First publication stop](first-publication-stop.json) · [Setup handoff](handoff.json)
