# 12b · Jackson decimal conversions and lz4 block compatibility

[Brief 12b](12b-proof-follow-ups-2.md) · Product run `proof-follow-ups-2` · Predecessor [12](proof-follow-ups-brief.md) · 2026-12-13

| Caller | Outcome | Local report |
|---|---|---|
| Jackson Core [#1818][J] | Both 2.23 releases and both 2.x tips lose one at 2⁵³ + 1 and clamp 2⁶³ after the exact decimal read. The intended precision repair holds. | [Draft][JD] · [Caller](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/DecimalLong.java) · [2.23.1 output](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/DecimalLong.txt) |
| lz4-java [#181][L] | The public view is fixed. The submitted default reader rejects its own output and older blocks when the high nibble is nonzero. | [Draft][LD] · [Caller](../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/BlockRead.java) · [Head output](../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/BlockRead.txt) |
| Codec stripe boundary | **Held** at [VF-061, stop 21][held]. The [landed census][census] found 65,536 mismatches at exactly 16 bytes on 1.13 and none in 262,144 histories on 1.14. | No conclusion beyond that census. |

## Stopping point

12b reached its stopping point. Both direct reviews are reported and were read back from another workspace. All evidence here is finite original-JVM execution. No report was sent upstream. The user decides whether to file either draft.

Brief 12's checksum outcome remains **unmet**. The provider stop left the Codec boundary proof unfinished. There is no qualified fixed-release verdict over its guard, transferred lz4 relation with factory premise, transition certificate, qualifier extension, matched comparison or associated numbered-target handoff. The held proof was excluded by this brief and has no retry here. Earlier cold-start and decoder findings remain open. The file and view controls below address compatibility and concrete caller behavior only.

[VF]: ../../verification/findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report
[held]: ../../verification/findings.md#vf-061-openais-filter-stops-clustered-on-raw-bytecode-lean-work-precautions-for-more-lean-work
[census]: https://github.com/pilifs/in-the-loop/commit/e6f6587239b1e84e0d237a592104dda271040d3a

## Publication and readback

The integration workspace `in-the-loop` published each review through the local writer. In `in-the-loop-foundation-domain-streams` I reopened each completed command and its submission receipt by ID. I checked the assessment, both commits, registration, plan, collector digest, original worker command and its declared inputs, and every published file against the accepted Git tree. Each reported value agreed with its collected observation. The linked records contain full SHA-256 values and worker invocations. A match means the registered prediction came true, including predicted failures. Jackson’s first publication (`37840d4533ac`) and its refresh below have identical assessment, plan, caller, collector receipt and observations. The refresh adds the link to the release draft. Both generations are in the readback record.

| Review | Key | Publication and readback | PR observations matched | Job receipt | Review JSON |
| --- | --- | --- | --- | --- | --- |
| [Jackson #1818](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/review.md) | release-confirm-1 | [f6feb74c22d5](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/readback.json) | [22/22](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json) | a1ccfa217ffe | fc0909ea1dd8 |
| [lz4-java #181](../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/review.md) | original | [8f3ddeec6337](../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/readback.json) | [20/20](../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json) | 84200a97b7b9 | 5750bedfc164 |

Open the exact assessments from the repository root.

```sh
python3 llm-dlc/tools/brief_queue.py report https://github.com/FasterXML/jackson-core/pull/1818 --revision dfd3a5f6 --assessment release-confirm-1
python3 llm-dlc/tools/brief_queue.py report https://github.com/lz4/lz4-java/pull/181 --revision d0106013
```

## Jackson Core #1818

The [release-confirm-1 review][J] pairs the original PR deployments. The [report draft][JD] links the upstream changes and the dated issue search. The [caller][JC] creates a new default String parser for each order, advances once, and reads just that token. The only type inquiry is in the separate #1814 row. All launches use Temurin 21.0.13+9. The release runs use the signed JAR alone. PR deployments put their own build before FastDoubleParser 2.0.1. Each branch job preserves the build's ordered classpath. The five extra deployments compiled the same caller class (`334a89bc88e1`).

| Side | Origin | JAR SHA-256 | Evidence |
| --- | --- | --- | --- |
| 2.22.4 | signed JAR | `2d30c375cddea9657a1e1ef97547a2694b663b355facb4de53a097782b312d1a` | [scope and classes](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/confirmation/releases.json) |
| fe1625a9 | PR build | `0ceb4638fb6e8ed0d49afc24119c62d0757ffe3e49bab04d1ddab672560b055b` | [ordered classpath](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/runs/20261213-174422-pr-jackson-core-1818-review-85129236/execution.json) |
| dfd3a5f6 | PR build | `ad8f0910af82ce1ad425c2ce237da2ed82cefbfe4833474244e472cf656ce7db` | [ordered classpath](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/runs/20261213-174422-pr-jackson-core-1818-review-85129236/execution.json) |
| 2.23.0 | signed JAR | `449798beb4c4ec26de9cc25b39ca2198036883fb905ca968cbef7136d19a25d9` | [scope and classes](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/confirmation/releases.json) |
| 2.23.1 | signed JAR | `1c12e69c46a89eef0d503b7e34bf9c9571e7e1d1b01e700b64bfea6f09c9b0c2` | [scope and classes](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/confirmation/releases.json) |
| b144204f | branch build | `89dd8f3cb3628afb7bd7fac512381703447107d67c81a470fe5e912d61d6dab2` | [scope and classes](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/confirmation/nov29.json) |
| 89da16dd | branch build | `e569487044196e2dbadd75fae07f91bbc002d6971a70e83d39af3c5e0eccb6d6` | [scope and classes](../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/confirmation/dec13.json) |

The [release receipt][JR] binds 2.22.4, 2.23.0 and 2.23.1. Both JARs for 2.23.1, binaries and sources, have GOODSIG. The claim concerns Central's published bytes. No 2.23.1 source commit was pinned. [November 29][JN] and [December 13][JT] identify the dated and refreshed 2.x pins separately. Each passed 22 upstream numeric tests in the observation build, including the tests for #1828. The [original PR setup][JP] ran five tests. The November and December builds used Maven 3.10.0 and the same timestamped jackson-base parent, 2.24.0-20261211.080413-2.

### Integral decimals

The reference is `new BigDecimal(text).longValueExact()`. Every decimal-first equality check succeeded, so the table shows the exact numeric value in the input's notation. Overflow on the reference means an ArithmeticException. In the parser it means an InputCoercionException for the floating token with target type long. Direct access misses the same two values on all seven sides. Reading the decimal first avoids both discrepancies only on 2.22.4 and the parent.

<details>
<summary>56 long getter observations on seven deployments</summary>

| Side | Order | Literal | Decimal read | Reference | Long getter | Agrees |
| --- | --- | --- | --- | --- | --- | --- |
| 2.22.4 | decimal → long | 9007199254740992.0 | 9007199254740992.0 | 9007199254740992 | 9007199254740992 | yes |
| 2.22.4 | long first | 9007199254740992.0 | — | 9007199254740992 | 9007199254740992 | yes |
| 2.22.4 | decimal → long | 9007199254740993.0 | 9007199254740993.0 | 9007199254740993 | 9007199254740993 | yes |
| 2.22.4 | long first | 9007199254740993.0 | — | 9007199254740993 | 9007199254740992 | no |
| 2.22.4 | decimal → long | 9223372036854774784.0 | 9223372036854774784.0 | 9223372036854774784 | 9223372036854774784 | yes |
| 2.22.4 | long first | 9223372036854774784.0 | — | 9223372036854774784 | 9223372036854774784 | yes |
| 2.22.4 | decimal → long | 9223372036854775808.0 | 9223372036854775808.0 | overflow | InputCoercionException | yes |
| 2.22.4 | long first | 9223372036854775808.0 | — | overflow | 9223372036854775807 | no |
| fe1625a9 | decimal → long | 9007199254740992.0 | 9007199254740992.0 | 9007199254740992 | 9007199254740992 | yes |
| fe1625a9 | long first | 9007199254740992.0 | — | 9007199254740992 | 9007199254740992 | yes |
| fe1625a9 | decimal → long | 9007199254740993.0 | 9007199254740993.0 | 9007199254740993 | 9007199254740993 | yes |
| fe1625a9 | long first | 9007199254740993.0 | — | 9007199254740993 | 9007199254740992 | no |
| fe1625a9 | decimal → long | 9223372036854774784.0 | 9223372036854774784.0 | 9223372036854774784 | 9223372036854774784 | yes |
| fe1625a9 | long first | 9223372036854774784.0 | — | 9223372036854774784 | 9223372036854774784 | yes |
| fe1625a9 | decimal → long | 9223372036854775808.0 | 9223372036854775808.0 | overflow | InputCoercionException | yes |
| fe1625a9 | long first | 9223372036854775808.0 | — | overflow | 9223372036854775807 | no |
| dfd3a5f6 | decimal → long | 9007199254740992.0 | 9007199254740992.0 | 9007199254740992 | 9007199254740992 | yes |
| dfd3a5f6 | long first | 9007199254740992.0 | — | 9007199254740992 | 9007199254740992 | yes |
| dfd3a5f6 | decimal → long | 9007199254740993.0 | 9007199254740993.0 | 9007199254740993 | 9007199254740992 | no |
| dfd3a5f6 | long first | 9007199254740993.0 | — | 9007199254740993 | 9007199254740992 | no |
| dfd3a5f6 | decimal → long | 9223372036854774784.0 | 9223372036854774784.0 | 9223372036854774784 | 9223372036854774784 | yes |
| dfd3a5f6 | long first | 9223372036854774784.0 | — | 9223372036854774784 | 9223372036854774784 | yes |
| dfd3a5f6 | decimal → long | 9223372036854775808.0 | 9223372036854775808.0 | overflow | 9223372036854775807 | no |
| dfd3a5f6 | long first | 9223372036854775808.0 | — | overflow | 9223372036854775807 | no |
| 2.23.0 | decimal → long | 9007199254740992.0 | 9007199254740992.0 | 9007199254740992 | 9007199254740992 | yes |
| 2.23.0 | long first | 9007199254740992.0 | — | 9007199254740992 | 9007199254740992 | yes |
| 2.23.0 | decimal → long | 9007199254740993.0 | 9007199254740993.0 | 9007199254740993 | 9007199254740992 | no |
| 2.23.0 | long first | 9007199254740993.0 | — | 9007199254740993 | 9007199254740992 | no |
| 2.23.0 | decimal → long | 9223372036854774784.0 | 9223372036854774784.0 | 9223372036854774784 | 9223372036854774784 | yes |
| 2.23.0 | long first | 9223372036854774784.0 | — | 9223372036854774784 | 9223372036854774784 | yes |
| 2.23.0 | decimal → long | 9223372036854775808.0 | 9223372036854775808.0 | overflow | 9223372036854775807 | no |
| 2.23.0 | long first | 9223372036854775808.0 | — | overflow | 9223372036854775807 | no |
| 2.23.1 | decimal → long | 9007199254740992.0 | 9007199254740992.0 | 9007199254740992 | 9007199254740992 | yes |
| 2.23.1 | long first | 9007199254740992.0 | — | 9007199254740992 | 9007199254740992 | yes |
| 2.23.1 | decimal → long | 9007199254740993.0 | 9007199254740993.0 | 9007199254740993 | 9007199254740992 | no |
| 2.23.1 | long first | 9007199254740993.0 | — | 9007199254740993 | 9007199254740992 | no |
| 2.23.1 | decimal → long | 9223372036854774784.0 | 9223372036854774784.0 | 9223372036854774784 | 9223372036854774784 | yes |
| 2.23.1 | long first | 9223372036854774784.0 | — | 9223372036854774784 | 9223372036854774784 | yes |
| 2.23.1 | decimal → long | 9223372036854775808.0 | 9223372036854775808.0 | overflow | 9223372036854775807 | no |
| 2.23.1 | long first | 9223372036854775808.0 | — | overflow | 9223372036854775807 | no |
| b144204f | decimal → long | 9007199254740992.0 | 9007199254740992.0 | 9007199254740992 | 9007199254740992 | yes |
| b144204f | long first | 9007199254740992.0 | — | 9007199254740992 | 9007199254740992 | yes |
| b144204f | decimal → long | 9007199254740993.0 | 9007199254740993.0 | 9007199254740993 | 9007199254740992 | no |
| b144204f | long first | 9007199254740993.0 | — | 9007199254740993 | 9007199254740992 | no |
| b144204f | decimal → long | 9223372036854774784.0 | 9223372036854774784.0 | 9223372036854774784 | 9223372036854774784 | yes |
| b144204f | long first | 9223372036854774784.0 | — | 9223372036854774784 | 9223372036854774784 | yes |
| b144204f | decimal → long | 9223372036854775808.0 | 9223372036854775808.0 | overflow | 9223372036854775807 | no |
| b144204f | long first | 9223372036854775808.0 | — | overflow | 9223372036854775807 | no |
| 89da16dd | decimal → long | 9007199254740992.0 | 9007199254740992.0 | 9007199254740992 | 9007199254740992 | yes |
| 89da16dd | long first | 9007199254740992.0 | — | 9007199254740992 | 9007199254740992 | yes |
| 89da16dd | decimal → long | 9007199254740993.0 | 9007199254740993.0 | 9007199254740993 | 9007199254740992 | no |
| 89da16dd | long first | 9007199254740993.0 | — | 9007199254740993 | 9007199254740992 | no |
| 89da16dd | decimal → long | 9223372036854774784.0 | 9223372036854774784.0 | 9223372036854774784 | 9223372036854774784 | yes |
| 89da16dd | long first | 9223372036854774784.0 | — | 9223372036854774784 | 9223372036854774784 | yes |
| 89da16dd | decimal → long | 9223372036854775808.0 | 9223372036854775808.0 | overflow | 9223372036854775807 | no |
| 89da16dd | long first | 9223372036854775808.0 | — | overflow | 9223372036854775807 | no |

</details>


### Precision order

For `0.1` the independently parsed double has raw bits `3fb999999999999a`. Widening the rounded float produces `3fb99999a0000000`. The original repair holds on the merge, both 2.23 releases and both tested tips.

<details>
<summary>14 precision observations</summary>

| Side | Order | Float matches JDK | Double bits | Double matches JDK |
| --- | --- | --- | --- | --- |
| 2.22.4 | float → double | yes | `3fb99999a0000000` | widened float |
| 2.22.4 | double → float | yes | `3fb999999999999a` | yes |
| fe1625a9 | float → double | yes | `3fb99999a0000000` | widened float |
| fe1625a9 | double → float | yes | `3fb999999999999a` | yes |
| dfd3a5f6 | float → double | yes | `3fb999999999999a` | yes |
| dfd3a5f6 | double → float | yes | `3fb999999999999a` | yes |
| 2.23.0 | float → double | yes | `3fb999999999999a` | yes |
| 2.23.0 | double → float | yes | `3fb999999999999a` | yes |
| 2.23.1 | float → double | yes | `3fb999999999999a` | yes |
| 2.23.1 | double → float | yes | `3fb999999999999a` | yes |
| b144204f | float → double | yes | `3fb999999999999a` | yes |
| b144204f | double → float | yes | `3fb999999999999a` | yes |
| 89da16dd | float → double | yes | `3fb999999999999a` | yes |
| 89da16dd | double → float | yes | `3fb999999999999a` | yes |

</details>


### Separate #1814 history

For `123456789012345678901234567890` each call to `getNumberType()` gave BIG_INTEGER, then `getDoubleValue()` agreed with the JDK's BigInteger conversion. The final `getBigIntegerValue()` below reproduces setup finding J11 in this run's own job.

| Side | Final result |
| --- | --- |
| 2.22.4 | java.lang.IllegalStateException: cannot get BigInteger from current parser state |
| fe1625a9 | 123456789012345678901234567890 |
| dfd3a5f6 | 123456789012345678901234567890 |
| 2.23.0 | 123456789012345678901234567890 |
| 2.23.1 | 123456789012345678901234567890 |
| b144204f | 123456789012345678901234567890 |
| 89da16dd | 123456789012345678901234567890 |

[Entry 30][VF] now distinguishes the stated choice to round through double (`RC-f640fc9808`) from the lost overflow signal (`RC-ec0cc6d6f6`). The latter is a regression in observed behavior. The floating-token API leaves room for a maintainer decision about overflow. The later exception repair did not restore either old result. The original NaN observation remains outside this assessment.

[J]: ../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/review.md
[JD]: ../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/evidence-notes.md
[JC]: ../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/public/caller/PublicCaller.java
[JR]: ../../verification/readiness/receipts/7f3522d8edcb6347ee55066961dfc057ab85e556044f694adf07632d3aea56bc.json
[JN]: ../../verification/readiness/receipts/e7ed9bceaf192a79c598610e0f9c1cdf6efcaec40d0d2a954772df74780a5a08.json
[JT]: ../../verification/setups/proof-follow-ups-tip/setup-record.md
[JP]: ../../verification/projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/handoff.json

## lz4-java #181

[The PR review][L] tests the exact merge base against the unmerged proposal. The [report draft and one-command caller][LD] cover both upstream failures. The [complete original-JVM matrix][LM] adds mask-only and the published controls. File labels, call orders and the native-loader control are implemented in [Matrix.java][MX] and [measure.py][MP].

### Which bytes ran

Each side below names one isolated class path. The three Ant builds used the unmodified pins, JDK 8u512 and their own committed native resources. The [original setup job][LU] kept the JARs in ordinary archive `20261213T123612Z-92311611e06f254c`. Scratch allocation `3fb0e0fbb47f5eef5082177682ee06e6` is the unused initial restore. The [PR inventory][LI] reopens the exact archived files. The [release receipt][LR] binds original `org.lz4:lz4-java` bytes. Neither release is a build of a PR pin.

| Side | Source | Separate upstream result |
|---|---|---|
| 171 | Central 1.7.1, tag `45639f68` | release control |
| 180 | Central 1.8.0, tag `78eae489` | release control |
| base | `a9c1b3a7` | 102 passed |
| mask | `0c20de6d` | 102 passed |
| head | `d0106013` | 100 passed, two failures in the default reader |

The 102 per pin comprise XXHash32Test, XXHashFactoryTest and LZ4BlockStreamingTest at seed `5EED0181` on JDK 8. J17 names the two failures as expected, so a passing readiness receipt with 348 executed checks includes both. The head's double-close test uses “Testing!” and the concatenation test writes two generated 64-byte payloads. The reductions use one byte in each nonempty stream.

All matrix launches used Temurin 21.0.13+9. Every writer and reader ID in the tables below identifies a row in this provider key. `jni` used the system loader and an empty library search path, so the native binary came from the listed JAR's Linux amd64 resource. `java` used the same JAR under a [non-system loader][JL]. Native.isLoaded was false there. The safe view always uses the safe stream even when the fastest factory is native. View-only calls have no compressor. The matrix checks provider code sources and keeps their class digests. The two rightmost columns show SHA-256 prefixes.

| ID | Fast compressor | Fast reader | Fast hash | Safe hash | JAR | Native |
| --- | --- | --- | --- | --- | --- | --- |
| base-jni | LZ4JNICompressor | LZ4JNIFastDecompressor | StreamingXXHash32JNI | StreamingXXHash32JavaSafe | 13eb03feace1 | 9008c9b9ae43 |
| base-java | LZ4JavaUnsafeCompressor | LZ4JavaUnsafeFastDecompressor | StreamingXXHash32JavaUnsafe | StreamingXXHash32JavaSafe | 13eb03feace1 | none |
| mask-jni | LZ4JNICompressor | LZ4JNIFastDecompressor | StreamingXXHash32JNI | StreamingXXHash32JavaSafe | 835173e8774a | 9008c9b9ae43 |
| mask-java | LZ4JavaUnsafeCompressor | LZ4JavaUnsafeFastDecompressor | StreamingXXHash32JavaUnsafe | StreamingXXHash32JavaSafe | 835173e8774a | none |
| head-jni | LZ4JNICompressor | LZ4JNIFastDecompressor | StreamingXXHash32JNI | StreamingXXHash32JavaSafe | 0685742ab647 | 9008c9b9ae43 |
| head-java | LZ4JavaUnsafeCompressor | LZ4JavaUnsafeFastDecompressor | StreamingXXHash32JavaUnsafe | StreamingXXHash32JavaSafe | 0685742ab647 | none |
| 171-jni | LZ4JNICompressor | LZ4JNIFastDecompressor | StreamingXXHash32JNI | StreamingXXHash32JavaSafe | f1167a45d4b8 | 108157738367 |
| 171-java | LZ4JavaUnsafeCompressor | LZ4JavaUnsafeFastDecompressor | StreamingXXHash32JavaUnsafe | StreamingXXHash32JavaSafe | f1167a45d4b8 | none |
| 180-jni | LZ4JNICompressor | LZ4JNIFastDecompressor | StreamingXXHash32JNI | StreamingXXHash32JavaSafe | d74a3334fb35 | 9008c9b9ae43 |
| 180-java | LZ4JavaUnsafeCompressor | LZ4JavaUnsafeFastDecompressor | StreamingXXHash32JavaUnsafe | StreamingXXHash32JavaSafe | d74a3334fb35 | none |

### Public Checksum view

With seed 0, start with byte 00 (high nibble set) or 07 (zero high nibble). Update the view with the low byte of an int, append 01 on the stream, reset the view, update the stream with the starting byte, append 01 02 through a view slice, reset the stream, and update through a one-byte view slice. The first and last calls compare update overloads. Both slices have unused guard bytes. The caller compares the unsigned stream with the same view after each step. The independent [example 649 scalar][SC] runs on precisely the bytes accumulated since the last reset.

All 280 stream results agree with the scalar. The view agrees on 196 snapshots and differs on 84. Every discrepancy is a dropped high nibble on a release or base. Both proposed revisions preserve the full word. In particular, the stream for 00 gives `cf65b03e` where the old view gives `0f65b03e`. For 07 both read `002e0d32`.

<details>
<summary>280 view snapshots, including the resets</summary>

| Side | Factory | First | Last operation | Unsigned stream | Scalar | View | View agrees |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | safe | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| base-jni | safe | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| base-jni | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-jni | safe | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| base-jni | safe | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| base-jni | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-jni | safe | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| base-jni | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-jni | safe | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| base-jni | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-jni | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-jni | safe | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| base-jni | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-jni | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-jni | fastest | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| base-jni | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| base-jni | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-jni | fastest | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| base-jni | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| base-jni | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-jni | fastest | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| base-jni | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-jni | fastest | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| base-jni | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-jni | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-jni | fastest | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| base-jni | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-jni | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-java | safe | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| base-java | safe | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| base-java | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-java | safe | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| base-java | safe | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| base-java | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-java | safe | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| base-java | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-java | safe | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| base-java | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-java | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-java | safe | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| base-java | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-java | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-java | fastest | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| base-java | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| base-java | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-java | fastest | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| base-java | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| base-java | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-java | fastest | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| base-java | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-java | fastest | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| base-java | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-java | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| base-java | fastest | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| base-java | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| base-java | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-jni | safe | 00 | int | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-jni | safe | 00 | stream-append | c671e7b8 | c671e7b8 | c671e7b8 | yes |
| mask-jni | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-jni | safe | 00 | stream-byte | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-jni | safe | 00 | view-append | 663e9a55 | 663e9a55 | 663e9a55 | yes |
| mask-jni | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-jni | safe | 00 | slice | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-jni | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-jni | safe | 07 | stream-append | 976041c7 | 976041c7 | 976041c7 | yes |
| mask-jni | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-jni | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-jni | safe | 07 | view-append | 1d42999f | 1d42999f | 1d42999f | yes |
| mask-jni | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-jni | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-jni | fastest | 00 | int | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-jni | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | c671e7b8 | yes |
| mask-jni | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-jni | fastest | 00 | stream-byte | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-jni | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 663e9a55 | yes |
| mask-jni | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-jni | fastest | 00 | slice | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-jni | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-jni | fastest | 07 | stream-append | 976041c7 | 976041c7 | 976041c7 | yes |
| mask-jni | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-jni | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-jni | fastest | 07 | view-append | 1d42999f | 1d42999f | 1d42999f | yes |
| mask-jni | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-jni | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-java | safe | 00 | int | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-java | safe | 00 | stream-append | c671e7b8 | c671e7b8 | c671e7b8 | yes |
| mask-java | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-java | safe | 00 | stream-byte | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-java | safe | 00 | view-append | 663e9a55 | 663e9a55 | 663e9a55 | yes |
| mask-java | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-java | safe | 00 | slice | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-java | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-java | safe | 07 | stream-append | 976041c7 | 976041c7 | 976041c7 | yes |
| mask-java | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-java | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-java | safe | 07 | view-append | 1d42999f | 1d42999f | 1d42999f | yes |
| mask-java | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-java | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-java | fastest | 00 | int | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-java | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | c671e7b8 | yes |
| mask-java | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-java | fastest | 00 | stream-byte | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-java | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 663e9a55 | yes |
| mask-java | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-java | fastest | 00 | slice | cf65b03e | cf65b03e | cf65b03e | yes |
| mask-java | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-java | fastest | 07 | stream-append | 976041c7 | 976041c7 | 976041c7 | yes |
| mask-java | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-java | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| mask-java | fastest | 07 | view-append | 1d42999f | 1d42999f | 1d42999f | yes |
| mask-java | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| mask-java | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-jni | safe | 00 | int | cf65b03e | cf65b03e | cf65b03e | yes |
| head-jni | safe | 00 | stream-append | c671e7b8 | c671e7b8 | c671e7b8 | yes |
| head-jni | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-jni | safe | 00 | stream-byte | cf65b03e | cf65b03e | cf65b03e | yes |
| head-jni | safe | 00 | view-append | 663e9a55 | 663e9a55 | 663e9a55 | yes |
| head-jni | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-jni | safe | 00 | slice | cf65b03e | cf65b03e | cf65b03e | yes |
| head-jni | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-jni | safe | 07 | stream-append | 976041c7 | 976041c7 | 976041c7 | yes |
| head-jni | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-jni | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-jni | safe | 07 | view-append | 1d42999f | 1d42999f | 1d42999f | yes |
| head-jni | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-jni | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-jni | fastest | 00 | int | cf65b03e | cf65b03e | cf65b03e | yes |
| head-jni | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | c671e7b8 | yes |
| head-jni | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-jni | fastest | 00 | stream-byte | cf65b03e | cf65b03e | cf65b03e | yes |
| head-jni | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 663e9a55 | yes |
| head-jni | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-jni | fastest | 00 | slice | cf65b03e | cf65b03e | cf65b03e | yes |
| head-jni | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-jni | fastest | 07 | stream-append | 976041c7 | 976041c7 | 976041c7 | yes |
| head-jni | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-jni | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-jni | fastest | 07 | view-append | 1d42999f | 1d42999f | 1d42999f | yes |
| head-jni | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-jni | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-java | safe | 00 | int | cf65b03e | cf65b03e | cf65b03e | yes |
| head-java | safe | 00 | stream-append | c671e7b8 | c671e7b8 | c671e7b8 | yes |
| head-java | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-java | safe | 00 | stream-byte | cf65b03e | cf65b03e | cf65b03e | yes |
| head-java | safe | 00 | view-append | 663e9a55 | 663e9a55 | 663e9a55 | yes |
| head-java | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-java | safe | 00 | slice | cf65b03e | cf65b03e | cf65b03e | yes |
| head-java | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-java | safe | 07 | stream-append | 976041c7 | 976041c7 | 976041c7 | yes |
| head-java | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-java | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-java | safe | 07 | view-append | 1d42999f | 1d42999f | 1d42999f | yes |
| head-java | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-java | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-java | fastest | 00 | int | cf65b03e | cf65b03e | cf65b03e | yes |
| head-java | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | c671e7b8 | yes |
| head-java | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-java | fastest | 00 | stream-byte | cf65b03e | cf65b03e | cf65b03e | yes |
| head-java | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 663e9a55 | yes |
| head-java | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-java | fastest | 00 | slice | cf65b03e | cf65b03e | cf65b03e | yes |
| head-java | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-java | fastest | 07 | stream-append | 976041c7 | 976041c7 | 976041c7 | yes |
| head-java | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-java | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| head-java | fastest | 07 | view-append | 1d42999f | 1d42999f | 1d42999f | yes |
| head-java | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| head-java | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-jni | safe | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-jni | safe | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| 171-jni | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-jni | safe | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-jni | safe | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| 171-jni | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-jni | safe | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-jni | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-jni | safe | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| 171-jni | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-jni | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-jni | safe | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| 171-jni | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-jni | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-jni | fastest | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-jni | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| 171-jni | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-jni | fastest | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-jni | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| 171-jni | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-jni | fastest | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-jni | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-jni | fastest | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| 171-jni | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-jni | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-jni | fastest | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| 171-jni | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-jni | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-java | safe | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-java | safe | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| 171-java | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-java | safe | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-java | safe | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| 171-java | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-java | safe | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-java | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-java | safe | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| 171-java | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-java | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-java | safe | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| 171-java | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-java | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-java | fastest | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-java | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| 171-java | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-java | fastest | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-java | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| 171-java | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-java | fastest | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| 171-java | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-java | fastest | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| 171-java | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-java | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 171-java | fastest | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| 171-java | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 171-java | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-jni | safe | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-jni | safe | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| 180-jni | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-jni | safe | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-jni | safe | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| 180-jni | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-jni | safe | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-jni | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-jni | safe | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| 180-jni | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-jni | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-jni | safe | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| 180-jni | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-jni | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-jni | fastest | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-jni | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| 180-jni | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-jni | fastest | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-jni | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| 180-jni | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-jni | fastest | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-jni | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-jni | fastest | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| 180-jni | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-jni | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-jni | fastest | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| 180-jni | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-jni | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-java | safe | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-java | safe | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| 180-java | safe | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-java | safe | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-java | safe | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| 180-java | safe | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-java | safe | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-java | safe | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-java | safe | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| 180-java | safe | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-java | safe | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-java | safe | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| 180-java | safe | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-java | safe | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-java | fastest | 00 | int | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-java | fastest | 00 | stream-append | c671e7b8 | c671e7b8 | 0671e7b8 | no |
| 180-java | fastest | 00 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-java | fastest | 00 | stream-byte | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-java | fastest | 00 | view-append | 663e9a55 | 663e9a55 | 063e9a55 | no |
| 180-java | fastest | 00 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-java | fastest | 00 | slice | cf65b03e | cf65b03e | 0f65b03e | no |
| 180-java | fastest | 07 | int | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-java | fastest | 07 | stream-append | 976041c7 | 976041c7 | 076041c7 | no |
| 180-java | fastest | 07 | view-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-java | fastest | 07 | stream-byte | 002e0d32 | 002e0d32 | 002e0d32 | yes |
| 180-java | fastest | 07 | view-append | 1d42999f | 1d42999f | 0d42999f | no |
| 180-java | fastest | 07 | stream-reset | 02cc5d05 | 02cc5d05 | 02cc5d05 | yes |
| 180-java | fastest | 07 | slice | 002e0d32 | 002e0d32 | 002e0d32 | yes |

</details>


### Emitted files and header controls

Each fresh default writer uses the fast compressor and fastest streaming hash with seed `9747b28c`. The release and base views supply the low 28 bits, mask supplies all 32 bits and head wraps the full view in Drop4BitsChecksum. A separate little-endian read at byte 17 checks the first block's checksum. The raw one-byte and compressed cases distinguish checksum rejection from decompression failure.

| File | Input or controlled change |
|---|---|
| one | 00 and one close |
| low | 0c, whose scalar begins with zero |
| compressed | 128 zero bytes, required to take the compressed branch |
| double | 00 and two closes, identical bytes to one |
| upstream | The eight UTF-8 bytes of Testing! and two closes |
| concat | Two independent streams, 00 then 01 |
| wrong | Flip the low bit of one's checksum |
| full | Put the full 32-bit scalar in one's header |
| masked | Put the low 28 bits in one's header |

<details>
<summary>90 files with checksums, storage method and SHA-256 prefix</summary>

| Writer | File | Method | Scalar | Low 28 | Header | File SHA |
| --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| base-jni | wrong | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb8 | 6a736423cde8 |
| base-jni | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| base-jni | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| base-jni | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| base-jni | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | 0d8f2b2b | b0a5125c5bf9 |
| base-jni | double | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| base-jni | upstream | raw | 7ec47b2d | 0ec47b2d | 0ec47b2d | f22601d6aef2 |
| base-jni | concat | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 90d144d637ff |
| base-java | one | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| base-java | wrong | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb8 | 6a736423cde8 |
| base-java | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| base-java | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| base-java | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| base-java | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | 0d8f2b2b | b0a5125c5bf9 |
| base-java | double | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| base-java | upstream | raw | 7ec47b2d | 0ec47b2d | 0ec47b2d | f22601d6aef2 |
| base-java | concat | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 90d144d637ff |
| mask-jni | one | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| mask-jni | wrong | raw | ba2acfb9 | 0a2acfb9 | ba2acfb8 | 8e2b36f2619b |
| mask-jni | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| mask-jni | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| mask-jni | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| mask-jni | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | dd8f2b2b | 96f1d8a6ea7a |
| mask-jni | double | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| mask-jni | upstream | raw | 7ec47b2d | 0ec47b2d | 7ec47b2d | 5340ac215716 |
| mask-jni | concat | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 952d1eb79cd0 |
| mask-java | one | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| mask-java | wrong | raw | ba2acfb9 | 0a2acfb9 | ba2acfb8 | 8e2b36f2619b |
| mask-java | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| mask-java | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| mask-java | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| mask-java | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | dd8f2b2b | 96f1d8a6ea7a |
| mask-java | double | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| mask-java | upstream | raw | 7ec47b2d | 0ec47b2d | 7ec47b2d | 5340ac215716 |
| mask-java | concat | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 952d1eb79cd0 |
| head-jni | one | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| head-jni | wrong | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb8 | 6a736423cde8 |
| head-jni | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| head-jni | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| head-jni | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| head-jni | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | 0d8f2b2b | b0a5125c5bf9 |
| head-jni | double | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| head-jni | upstream | raw | 7ec47b2d | 0ec47b2d | 0ec47b2d | f22601d6aef2 |
| head-jni | concat | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 90d144d637ff |
| head-java | one | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| head-java | wrong | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb8 | 6a736423cde8 |
| head-java | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| head-java | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| head-java | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| head-java | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | 0d8f2b2b | b0a5125c5bf9 |
| head-java | double | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| head-java | upstream | raw | 7ec47b2d | 0ec47b2d | 0ec47b2d | f22601d6aef2 |
| head-java | concat | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 90d144d637ff |
| 171-jni | one | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 171-jni | wrong | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb8 | 6a736423cde8 |
| 171-jni | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| 171-jni | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 171-jni | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| 171-jni | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | 0d8f2b2b | b0a5125c5bf9 |
| 171-jni | double | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 171-jni | upstream | raw | 7ec47b2d | 0ec47b2d | 0ec47b2d | f22601d6aef2 |
| 171-jni | concat | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 90d144d637ff |
| 171-java | one | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 171-java | wrong | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb8 | 6a736423cde8 |
| 171-java | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| 171-java | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 171-java | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| 171-java | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | 0d8f2b2b | b0a5125c5bf9 |
| 171-java | double | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 171-java | upstream | raw | 7ec47b2d | 0ec47b2d | 0ec47b2d | f22601d6aef2 |
| 171-java | concat | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 90d144d637ff |
| 180-jni | one | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 180-jni | wrong | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb8 | 6a736423cde8 |
| 180-jni | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| 180-jni | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 180-jni | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| 180-jni | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | 0d8f2b2b | b0a5125c5bf9 |
| 180-jni | double | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 180-jni | upstream | raw | 7ec47b2d | 0ec47b2d | 0ec47b2d | f22601d6aef2 |
| 180-jni | concat | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 90d144d637ff |
| 180-java | one | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 180-java | wrong | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb8 | 6a736423cde8 |
| 180-java | full | raw | ba2acfb9 | 0a2acfb9 | ba2acfb9 | 8e6c10c03804 |
| 180-java | masked | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 180-java | low | raw | 061f730c | 061f730c | 061f730c | 4dde18a72e21 |
| 180-java | compressed | LZ4 | dd8f2b2b | 0d8f2b2b | 0d8f2b2b | b0a5125c5bf9 |
| 180-java | double | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 966288cab3e2 |
| 180-java | upstream | raw | 7ec47b2d | 0ec47b2d | 0ec47b2d | f22601d6aef2 |
| 180-java | concat | raw | ba2acfb9 | 0a2acfb9 | 0a2acfb9 | 90d144d637ff |

</details>


### Cross-reads and corruption checks

For a single 00 byte the scalar is `ba2acfb9`. The table shows what the default reader did with each default writer's file. Every pair had the same result for all four provider combinations. Each Java-only writer produced exactly the same file bytes as its native counterpart.

| Writer | Header | 1.7.1 reader | 1.8.0 reader | Base reader | Mask reader | Head reader |
|---|---|---|---|---|---|---|
| 1.7.1 | 0a2acfb9 | accepts | accepts | accepts | rejects | rejects |
| 1.8.0 | 0a2acfb9 | accepts | accepts | accepts | rejects | rejects |
| Base | 0a2acfb9 | accepts | accepts | accepts | rejects | rejects |
| Mask | ba2acfb9 | rejects | rejects | rejects | accepts | accepts |
| Head | 0a2acfb9 | accepts | accepts | accepts | rejects | rejects |

The head reader's single-argument constructor selects the overload without Drop4BitsChecksum. Its boolean overload with true uses the wrapper and preserves the same stopping rule. That single change reads the old files correctly. A double close leaves identical file bytes. A second stream is never reached on the failing default read. This accounts for both J17 failures and distinguishes a proposal defect from a native library or test artifact. The [candidate][LC] concerns the proposal alone. The four review findings share one cause. `RC-211eda77b2` covers the one-close round-trip, `RC-dbd43d3cf7` double close, `RC-e6be72bb89` concatenation and `RC-c9f9c9e734` the decompressor overload.

Of 4,500 reads, 2,520 returned the expected complete bytes and EOF. The other 1,980 rejected the checksum. For every row, the header and the selected reader's checksum explain acceptance or rejection. Both providers make the same decisions. The zero-high-nibble files succeed everywhere. All wrong-low-bit files are rejected.

The one-argument input constructor delegates to the fast decompressor overload. Both use an unwrapped fastest stream view. The boolean overloads use the fast decompressor and wrap only on head. The explicit decompressor column supplies the JavaSafe fast decompressor and accepts the constructor's fastest hash. The view column supplies that safe decompressor and a JavaSafe stream's own Checksum. Each cell gives ✓ and the exact number of bytes through EOF, or × and the line of `IOException: Stream is corrupted` in refill. For concat, only false reads both streams.

<details>
<summary>base-jni reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | one | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | double | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | upstream | 7ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | concat | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | one | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | double | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | upstream | 7ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | concat | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |

</details>
<details>
<summary>base-java reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | one | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | double | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | upstream | 7ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | concat | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | one | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | double | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | upstream | 7ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | concat | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |

</details>
<details>
<summary>mask-jni reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | one | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| mask-jni | double | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | upstream | 7ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| mask-jni | concat | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| mask-jni | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | one | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| mask-java | double | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | upstream | 7ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| mask-java | concat | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| mask-java | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |

</details>
<details>
<summary>mask-java reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | one | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| mask-jni | double | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | upstream | 7ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| mask-jni | concat | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| mask-jni | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | one | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| mask-java | double | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | upstream | 7ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| mask-java | concat | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| mask-java | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | one | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | double | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | upstream | 0ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | concat | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | full | ba2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | masked | 0a2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |

</details>
<details>
<summary>head-jni reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| base-jni | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-jni | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| base-jni | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| base-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| base-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-java | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| base-java | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-java | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| base-java | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| base-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| base-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| mask-jni | one | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | ✓ 128 | × 261 | × 261 | ✓ 128 | ✓ 128 |
| mask-jni | double | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-jni | upstream | 7ec47b2d | ✓ 8 | × 261 | × 261 | ✓ 8 | ✓ 8 |
| mask-jni | concat | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-jni | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| mask-java | one | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | ✓ 128 | × 261 | × 261 | ✓ 128 | ✓ 128 |
| mask-java | double | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-java | upstream | 7ec47b2d | ✓ 8 | × 261 | × 261 | ✓ 8 | ✓ 8 |
| mask-java | concat | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-java | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-jni | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| head-jni | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-jni | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| head-jni | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| head-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| head-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-java | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| head-java | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-java | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| head-java | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| head-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| head-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-jni | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| 171-jni | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-jni | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| 171-jni | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| 171-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| 171-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-java | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| 171-java | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-java | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| 171-java | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| 171-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| 171-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-jni | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| 180-jni | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-jni | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| 180-jni | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| 180-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| 180-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-java | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| 180-java | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-java | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| 180-java | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| 180-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| 180-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |

</details>
<details>
<summary>head-java reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| base-jni | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-jni | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| base-jni | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| base-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| base-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-java | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| base-java | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| base-java | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| base-java | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| base-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| base-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| mask-jni | one | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | ✓ 128 | × 261 | × 261 | ✓ 128 | ✓ 128 |
| mask-jni | double | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-jni | upstream | 7ec47b2d | ✓ 8 | × 261 | × 261 | ✓ 8 | ✓ 8 |
| mask-jni | concat | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-jni | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| mask-java | one | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | ✓ 128 | × 261 | × 261 | ✓ 128 | ✓ 128 |
| mask-java | double | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-java | upstream | 7ec47b2d | ✓ 8 | × 261 | × 261 | ✓ 8 | ✓ 8 |
| mask-java | concat | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-java | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| mask-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-jni | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| head-jni | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-jni | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| head-jni | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| head-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| head-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-java | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| head-java | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| head-java | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| head-java | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| head-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| head-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-jni | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| 171-jni | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-jni | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| 171-jni | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| 171-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| 171-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-java | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| 171-java | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 171-java | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| 171-java | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| 171-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| 171-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-jni | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| 180-jni | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-jni | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| 180-jni | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| 180-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| 180-jni | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-java | one | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | × 261 | ✓ 128 | ✓ 128 | × 261 | × 261 |
| 180-java | double | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |
| 180-java | upstream | 0ec47b2d | × 261 | ✓ 8 | ✓ 8 | × 261 | × 261 |
| 180-java | concat | 0a2acfb9 | × 261 | ✓ 1 | ✓ 2 | × 261 | × 261 |
| 180-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | full | ba2acfb9 | ✓ 1 | × 261 | × 261 | ✓ 1 | ✓ 1 |
| 180-java | masked | 0a2acfb9 | × 261 | ✓ 1 | ✓ 1 | × 261 | × 261 |

</details>
<details>
<summary>171-jni reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-jni | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| base-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| base-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-java | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| base-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| base-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | one | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | double | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | upstream | 7ec47b2d | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | concat | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | wrong | ba2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | one | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | double | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | upstream | 7ec47b2d | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | concat | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | wrong | ba2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-jni | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| head-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| head-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-java | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| head-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| head-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-jni | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 171-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 171-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-java | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 171-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 171-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-jni | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 180-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 180-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-java | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 180-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 180-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |

</details>
<details>
<summary>171-java reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-jni | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| base-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| base-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-java | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| base-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| base-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | one | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | double | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | upstream | 7ec47b2d | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | concat | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | wrong | ba2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | one | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | double | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | upstream | 7ec47b2d | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | concat | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | wrong | ba2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| mask-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-jni | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| head-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| head-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-java | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| head-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| head-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-jni | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 171-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 171-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-java | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 171-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 171-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-jni | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 180-jni | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 180-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-java | wrong | 0a2acfb8 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 180-java | full | ba2acfb9 | × 259 | × 259 | × 259 | × 259 | × 259 |
| 180-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |

</details>
<details>
<summary>180-jni reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | one | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | double | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | upstream | 7ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | concat | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | one | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | double | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | upstream | 7ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | concat | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |

</details>
<details>
<summary>180-java reader — 90 files, 450 calls</summary>

| Writer | File | Header | Default | true | false | Decompressor | View |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| base-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| base-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| base-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| base-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| base-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | one | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-jni | compressed | dd8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | double | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | upstream | 7ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | concat | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | one | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| mask-java | compressed | dd8f2b2b | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | double | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | upstream | 7ec47b2d | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | concat | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | wrong | ba2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| mask-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| head-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| head-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| head-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| head-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| head-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 171-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 171-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 171-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 171-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 171-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-jni | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-jni | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-jni | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-jni | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-jni | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | one | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | low | 061f730c | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | compressed | 0d8f2b2b | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 | ✓ 128 |
| 180-java | double | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |
| 180-java | upstream | 0ec47b2d | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 | ✓ 8 |
| 180-java | concat | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 2 | ✓ 1 | ✓ 1 |
| 180-java | wrong | 0a2acfb8 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | full | ba2acfb9 | × 261 | × 261 | × 261 | × 261 | × 261 |
| 180-java | masked | 0a2acfb9 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 | ✓ 1 |

</details>

[LC]: ../../verification/findings.md#candidates-to-sort
[L]: ../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/review.md
[LD]: ../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/evidence-notes.md
[LM]: ../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/compatibility/matrix.json
[MX]: ../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/compatibility/Matrix.java
[MP]: ../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/compatibility/measure.py
[JL]: ../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/compatibility/JavaOnly.java
[LU]: ../../verification/results/2026/12/13/20261213-100000-proof-follow-ups-lz4-pr181-lz4-pr181-27021d24/result.json
[LI]: ../../verification/setups/pr-lz4-java-181-39dcb2b5bb15/setup-record.md
[LR]: ../../verification/readiness/receipts/f6a03a02680dffaf8d34e35a51987064c4059b7a2c5adb27197ef6bb8ae159ab.json
[SC]: ../../examples/649-lz4-streaming-xxh32/adapter/streams/Scalar32.java

## Job ledger

Job links open the original collector receipts. Wait is the pipeline's interval from the registered creation time. In particular the December tip request retains its original 13:00 UTC creation time. Wait includes time before dispatch. Prep is separate from step execution. CPU and peak are the runner's measurements. A passed observation job can report failed library behavior.

| Collector | First result | Purpose or first stop | Wait s | Prep s | Run s | CPU s | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [20261213-130034-proof-follow-ups-tip-jackson-2x-jackson-t-062fb0c6](../../verification/results/2026/12/13/20261213-130034-proof-follow-ups-tip-jackson-2x-jackson-t-062fb0c6/result.json) | passed | New tip setup | 17940.0 | 36.5 | 42.6 | 47.5 | 791.2 |
| [20261213-175434-resolve-ef1c570893b9-build-the-resolved](../../verification/results/2026/12/13/20261213-175434-resolve-ef1c570893b9-build-the-resolved/result.json) | passed | Tip resolution | 124.0 | 16.3 | 96.3 | 94.7 | 1658.4 |
| [20261213-174422-jackson-1818-release-dec13-b7d5f243](../../verification/results/2026/12/13/20261213-174422-jackson-1818-release-dec13-b7d5f243/result.json) | passed | December 2.x | 911.2 | 35.9 | 44.4 | 50.1 | 778.1 |
| [20261213-174422-jackson-1818-release-nov29-d8c46b7c](../../verification/results/2026/12/13/20261213-174422-jackson-1818-release-nov29-d8c46b7c/result.json) | passed | November 2.x | 848.2 | 29.7 | 43.4 | 46.9 | 792.6 |
| [20261213-174422-jackson-1818-release-releases-9c186367](../../verification/results/2026/12/13/20261213-174422-jackson-1818-release-releases-9c186367/result.json) | passed | Three signed Jackson releases | 848.2 | 28.4 | 2.1 | 3.5 | 92.7 |
| [20261213-174422-pr-jackson-core-1818-review-85129236](../../verification/results/2026/12/13/20261213-174422-pr-jackson-core-1818-review-85129236/result.json) | passed | Jackson review | 849.2 | 28.9 | 47.3 | 61.3 | 770.6 |
| [20261213-174430-pr-lz4-java-181-39dc-pin-8a287c5a](../../verification/results/2026/12/13/20261213-174430-pr-lz4-java-181-39dc-pin-8a287c5a/result.json) | passed | lz4 pair pin | 729.9 | 16.1 | 0.8 | 0.6 | 46.3 |
| [20261213-181226-resolve-b37e72fefcc9-recover-the-ant-bui](../../verification/results/2026/12/13/20261213-181226-resolve-b37e72fefcc9-recover-the-ant-bui/result.json) | failed | Rejected scratch path before JVM launch | 132.0 | 17.8 | 0.2 | 0.1 | 23.9 |
| [20261213-182722-resolve-a45c53fec010-recover-the-ant-bui](../../verification/results/2026/12/13/20261213-182722-resolve-a45c53fec010-recover-the-ant-bui/result.json) | passed | Ordinary-input resolution | 139.0 | 15.1 | 0.6 | 0.4 | 37.1 |
| [20261213-174430-pr-lz4-java-181-39dc-pr-181-original-arch-536fec21](../../verification/results/2026/12/13/20261213-174430-pr-lz4-java-181-39dc-pr-181-original-arch-536fec21/result.json) | passed | PR inventory | 2738.9 | 22.4 | 0.2 | 0.1 | 13.9 |
| [20261213-181923-cross-read-lz4-java-releases-and-pr-181-2c418aabf3ba](../../verification/results/2026/12/13/20261213-181923-cross-read-lz4-java-releases-and-pr-181-2c418aabf3ba/result.json) | passed | lz4 public matrix | 646.0 | 22.0 | 5.0 | 5.0 | 82.6 |
| [20261213-181124-proof-follow-ups-2-r-jackson-522da5b8](../../verification/results/2026/12/13/20261213-181124-proof-follow-ups-2-r-jackson-522da5b8/result.json) | passed | DecimalLong.java | 196.4 | 17.7 | 1.2 | 1.1 | 82.8 |
| [20261213-181124-proof-follow-ups-2-r-lz4-71fdb3af](../../verification/results/2026/12/13/20261213-181124-proof-follow-ups-2-r-lz4-71fdb3af/result.json) | passed | BlockRead.java | 1124.4 | 21.8 | 0.8 | 0.9 | 54.5 |
| [20261213-174430-pr-lz4-java-181-39dc-review-8d16c7ba](../../verification/results/2026/12/13/20261213-174430-pr-lz4-java-181-39dc-review-8d16c7ba/result.json) | failed | lz4 review | 3466.9 | 14.2 | 1.2 | 1.6 | 113.1 |
| [20261213-174430-pr-lz4-java-181-39dc-review-282253d0](../../verification/results/2026/12/13/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/result.json) | passed | lz4 review | 3761.9 | 14.0 | 2.8 | 4.1 | 120.4 |

<details>
<summary>Earlier setup failures for these two projects, charged separately</summary>

| Collector | First result | Purpose or first stop | Wait s | Prep s | Run s | CPU s | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [20261213-100000-proof-follow-ups-jackson-2x-jackson-r-b66e0dcf](../../verification/results/2026/12/13/20261213-100000-proof-follow-ups-jackson-2x-jackson-r-b66e0dcf/result.json) | failed | First smoke and report promise unfulfilled | 7410.0 | 21.6 | 12.8 | 20.1 | 203.8 |
| [20261213-113914-resolve-63fca1b5a104-lz4-pr181-lz4-java](../../verification/results/2026/12/13/20261213-113914-resolve-63fca1b5a104-lz4-pr181-lz4-java/result.json) | failed | Ant test classpath reference missing | 152.0 | 18.3 | 77.8 | 51.2 | 705.8 |
| [20261213-113914-resolve-7f3522d8edcb-jackson-releases-ja](../../verification/results/2026/12/13/20261213-113914-resolve-7f3522d8edcb-jackson-releases-ja/result.json) | failed | Initial Jackson smoke stopped on #1814 | 152.0 | 18.2 | 29.9 | 40.9 | 333.7 |
| [20261213-114931-jackson-2x-jackson-releases-on-the-prepa](../../verification/results/2026/12/13/20261213-114931-jackson-2x-jackson-releases-on-the-prepa/result.json) | failed | Report glob missed the output directory | 839.0 | 21.8 | 32.5 | 57.8 | 230.7 |
| [20261213-115211-resolve-63fca1b5a104-lz4-pr181-lz4-java](../../verification/results/2026/12/13/20261213-115211-resolve-63fca1b5a104-lz4-pr181-lz4-java/result.json) | failed | Earlier source used again | 118.0 | 16.9 | 40.5 | 49.3 | 613.1 |
| [20261213-115211-resolve-7f3522d8edcb-jackson-releases-ja](../../verification/results/2026/12/13/20261213-115211-resolve-7f3522d8edcb-jackson-releases-ja/result.json) | failed | Earlier source used again | 118.0 | 16.8 | 28.3 | 39.7 | 323.8 |
| [20261213-120022-resolve-readiness-63fca1b5a104-lz4-pr181](../../verification/results/2026/12/13/20261213-120022-resolve-readiness-63fca1b5a104-lz4-pr181/result.json) | failed | Bundled JNI contradicted the setup assumption | 60.0 | 22.5 | 56.1 | 69.1 | 745.3 |
| [20261213-120902-resolve-readiness-63fca1b5a104-lz4-pr181](../../verification/results/2026/12/13/20261213-120902-resolve-readiness-63fca1b5a104-lz4-pr181/result.json) | failed | Two head tests failed | 148.0 | 14.8 | 103.5 | 123.0 | 968.7 |
| [20261213-121829-resolve-readiness-63fca1b5a104-lz4-pr181](../../verification/results/2026/12/13/20261213-121829-resolve-readiness-63fca1b5a104-lz4-pr181/result.json) | failed | Two failures undeclared at tests-run level | 169.0 | 14.7 | 102.9 | 123.4 | 969.2 |

</details>


The first paired lz4 observer stopped before it recorded any row. It required the checksum-only call to load LZ4BlockInputStream. Its [execution record][stop] names the first failed provider check. The independently collected matrix had already run. [Plan revision 1][revision] narrowed the provider list to the two reached hash classes on the view and its zero-nibble control. The registry labels the revision as a change to prediction and control because their rows acquired provider lists. Comparing the frozen plans shows no changes to their predicted values, arguments, controls or deployed JARs. The revised observer still checks all five providers on block calls.

[stop]: ../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/runs/20261213-174430-pr-lz4-java-181-39dc-review-8d16c7ba/execution.json
[revision]: ../../verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/plan-revisions/1.json

The first lz4 inventory resolution stopped at `Router.declared_read` before Java started. The registered scratch copy was ineligible. The original [inventory][old-inv], [matrix][old-mat] and [source launch][old-call] remained blocked with zero execution attempts. The [replacement declaration][new-inv] names the same files from an ordinary archive restoration, verified individually by SHA-256. No claim, prediction, Java source or archive digest changed.

[old-inv]: ../../verification/jobs/2026/12/13/20261213-174430-pr-lz4-java-181-39dc-pr-181-original-arch-a632526a.json
[old-mat]: ../../verification/jobs/2026/12/13/20261213-180534-cross-read-lz4-java-releases-and-pr-181-86c0609e87b1.json
[old-call]: ../../verification/jobs/2026/12/13/20261213-181124-proof-follow-ups-2-r-lz4-0ce3ab79.json
[new-inv]: ../../verification/setups/pr-lz4-java-181-39dcb2b5bb15/request.json

Together the two unsuccessful jobs in 12b used 1.4 seconds of step execution and 1.7 CPU seconds. The nine failed jobs inherited from setup used 484.3 step seconds and 574.5 CPU seconds. The [original setup decisions](proof-follow-ups-brief.md#the-judgment-calls-and-by-whom) preserve J11 through J17. The initial local changed-file check for the lz4 handoff ran 762 passing tests but its inputs changed when the tip record arrived. The stable check ran 1,093 passing tests. The replacement input declaration passed 1,049 selected tests. That was a local test rerun, outside the queue charges.
