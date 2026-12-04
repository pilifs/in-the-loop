# Proof Workflow review

Defer the legacy stack-trace lookup until its public API is used

**Primary outcome — the change was observed as predicted, on the parent and on the merge.** The identity property covers acyclic chains of depth zero through eight on the clean, pinned Temurin 17.0.10+7 JRE. Other JDKs, modified bootstrap search, cyclic graphs and general lazy-stack behavior remain open.

| Subject | Consumer | Selected method |
|---|---|---|
| shipped-runtime | callers of the shipped API | original-jvm |

**Strict bounded bytecode from cold startup — established.** The public root-cause API returns the identical terminal throwable for bounded acyclic chains.

Fresh OpenJDK 17.0.10+7. One terminal Exception and zero through eight enclosing Exception objects.

Independent control — Apply the original oracle to terminal reference, independent chain identity and the unchanged single-exception history at all nine depths on each pin. Independently observe the missing bootstrap class and a present bootstrap class on the same JVM.

[Registered question](bytecode-question.json) · [Target result](inspections/20261203-011334-pr-intake-routing-co-guava-8921-64f16b7d/result.json)

| Cold application startup | Original target | Current strict result | JVM control inputs |
|---|---|---|---:|
| parent | [Earlier receipt](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-parent/20261201T195449Z-2ddfcd83/result.json) | [established](inspections/20261203-011334-pr-intake-routing-co-guava-8921-64f16b7d/target/receipts/bounded-chains-parent/20261203T012636Z-359d0a65/result.json) | 9 |
| fix | [Earlier receipt](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-fix/20261201T195452Z-067a8559/result.json) | [established](inspections/20261203-011334-pr-intake-routing-co-guava-8921-64f16b7d/target/receipts/bounded-chains-fix/20261203T012638Z-d9b537f4/result.json) | 9 |

[Image, original JVM and checker controls](inspections/20261203-011334-pr-intake-routing-co-guava-8921-64f16b7d/controls.json) · [Original lookup inside Guava](../routing-1/callers/bootstrap-lookup/runs/20261202-230757-pr-guava-8921-f690cc-guava-8921-e9a0d86e/observations.json)

Both return R by identity then false. Parent lookup counts per call are [1,0]. Landed counts are [0,1].

- parent · `{"return": "root=true@1|lazy=false@0"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)
- fix · `{"return": "root=true@0|lazy=false@1"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)
- bounded-chains · parent · strict established.  [Bounded receipt](inspections/20261203-011334-pr-intake-routing-co-guava-8921-64f16b7d/target/receipts/bounded-chains-parent/20261203T012636Z-359d0a65/result.json)
- bounded-chains · fix · strict established.  [Bounded receipt](inspections/20261203-011334-pr-intake-routing-co-guava-8921-64f16b7d/target/receipts/bounded-chains-fix/20261203T012638Z-d9b537f4/result.json)

[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../routing-1/review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| original · q1 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/efddfbbdb89779e59e3eae5efe0b658c802313c38ddf621a77f6ff7de7c10661.json) | — |
| original · q2 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/9bcd23bb472e4f8780b4fa7372254531b65b02fa691f2ba946c70f2e293edd0c.json) | — |
| original · q3 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/1a29c3b1ec899019189540025856d2bba5e65ff0f2ffcc6bb0ace978cecb4c04.json) | — |
| original · q4 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/8b43e5b42f448f8403aa6a907a7f1cba34945c8026b356672a8af34fde36de0f.json) | — |
| supplemental · bounded-chains | strict bounded bytecode with JVM controls | [established](inspections/20261203-011334-pr-intake-routing-co-guava-8921-64f16b7d/result.json) | [parent established](inspections/20261203-011334-pr-intake-routing-co-guava-8921-64f16b7d/target/receipts/bounded-chains-parent/20261203T012636Z-359d0a65/result.json), [fix established](inspections/20261203-011334-pr-intake-routing-co-guava-8921-64f16b7d/target/receipts/bounded-chains-fix/20261203T012638Z-d9b537f4/result.json) |
| supplemental · q5 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/6b5e403d6c6fff9ca0fe425c5d4adb85a4025f7618f6b15229c8db654722b3b3.json) | — |
| general · general | unmeasured | open | — |

This assessment reopened 7 original job receipts. The parent is `0934bda08fa75a2d3bfb30ba721904b436dd82d3` and the landed revision is `9d7e29c251d8ad9ae0401a5b21f795409661c99c`.
