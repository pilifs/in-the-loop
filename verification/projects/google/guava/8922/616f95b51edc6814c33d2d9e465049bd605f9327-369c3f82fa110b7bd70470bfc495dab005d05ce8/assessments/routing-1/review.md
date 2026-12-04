# Proof Workflow review

Preserve eight-byte FarmHash fingerprints at the end of a slice

**Primary outcome — the property holds on the parent and on the merge.** Public dispatch to the guarded fallback, JVM initialization and the behavior of the native operation remain open. The earlier valid-input JVM observations cover the selected VarHandle reader.

| Subject | Consumer | Selected method |
|---|---|---|
| shipped-runtime | callers of the shipped API | original-jvm |

**Bounded class-file inspection — established.** In each landed endian-specific word reader, a short tail takes the range-error branch and a full word takes the branch containing the native read site.

Conditional on entering either compiled JRE fallback reader with a non-null byte array of length 0 through 16 and a starting position from zero through its length. Inspect control flow up to the range-error or native-read block.

Independent control — The VarHandle reader delegates to the same VarHandle.get method on both pins, independently of either fallback guard.

[Registered question](bytecode-question.json) · [Class-file result](inspections/20261202-220400-pr-intake-routing-by-landed-word-read-gua-dffc8d11/result.json)

Both return `f3d2cee53d149ec9`, the hash of the scalar word `0807060504030201` (hex).

- parent · `{"return": "f3d2cee53d149ec9|f3d2cee53d149ec9"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)
- fix · `{"return": "f3d2cee53d149ec9|f3d2cee53d149ec9"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)

[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../../review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| original · q1 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/receipts/1402faa0be5e5ff643edb8cc9681e121184d162e2c2f65f65b453b7f8d6dc5e1.json) | — |
| original · q2 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/receipts/c43c54c07b3bacbbe6c03fd51ac5f10efdd63522e32f4e8df9180b7846bda960.json) | — |
| original · q3 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/receipts/ce33fc2c5d167b65b90341b75f7f593ef2c1a530ddc194f8ff0d160f5c9b7daf.json) | — |
| original · q4 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/receipts/763f28fa0756381a53b2bb3301ead10cef5ad3e410126e368b82117e6a15f826.json) | — |
| general · general | unmeasured | open | — |

## Fresh measurements

- q1 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8922-0bd29018/observations.json)
- q2 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8922-0bd29018/observations.json)
- q3 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8922-0bd29018/observations.json)
- q4 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8922-0bd29018/observations.json)
- parent · `com/google/common/hash/LittleEndianByteArray#load64([BI)J`, `com/google/common/hash/LittleEndianByteArray$VarHandleLittleEndianBytes$1#getLongLittleEndian([BI)J`. [Plain and instrumented executions](runs/20261202-210500-pr-intake-routing-ob-guava-8922-0bd29018/measurement.json)
- fix · `com/google/common/hash/LittleEndianByteArray#load64([BI)J`, `com/google/common/hash/LittleEndianByteArray$VarHandleLittleEndianBytes$1#getLongLittleEndian([BI)J`. [Plain and instrumented executions](runs/20261202-210500-pr-intake-routing-ob-guava-8922-0bd29018/measurement.json)

This assessment reopened 1 original job receipts. The parent is `616f95b51edc6814c33d2d9e465049bd605f9327` and the landed revision is `369c3f82fa110b7bd70470bfc495dab005d05ce8`.

[Scope and remaining obligations](evidence-notes.md)
