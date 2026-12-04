# Proof Workflow review

Defer the legacy stack-trace lookup until its public API is used

**Primary outcome — the change was observed as predicted, on the parent and on the merge.** The original cold-start parent proof still stops in Class.forName. A target conditioned on observed initialization has an extra premise. Lookup timing and a paired cold-start proof retain their own results.

| Subject | Consumer | Selected method |
|---|---|---|
| shipped-runtime | callers of the shipped API | original-jvm |

**Strict bytecode after observed initialization — established.** On the original parent JRE artifact, getRootCause returns the identical terminal object at every chain length from zero through eight when Throwables initializes to its independently recorded state.

Temurin 17.0.10+7, the original caller and parent JAR, one Exception terminal and zero through eight enclosing Exception objects. Native strict mode with unwind 32 and maximum array length 96. A fresh JVM captures the original Throwables initializer; a second capture in the target must match its class bytes and state digest.

Independent control — The original chain driver checks predicate, terminal reference identity and the single-throwable control on all nine inputs. The exact-image public lookup and its independent direct bootstrap control must also qualify.

[Registered question](bytecode-question.json) · [Target result](inspections/20261202-232002-pr-intake-routing-pa-guava-8921-9f406885/result.json) · [First JVM capture](inspections/20261202-232002-pr-intake-routing-pa-guava-8921-9f406885/capture.json) · [Strict target and original controls](inspections/20261202-232002-pr-intake-routing-pa-guava-8921-9f406885/target/20261202T232958Z-eef753a2/result.json) · [Original cold-start stop](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-parent/20261201T195449Z-2ddfcd83/result.json)

Identify the caught bootstrap lookup exception at Guava’s original getJla call on the exact observation JDK.

| Linked question | Scope | Original JVM verdict |
|---|---|---|
| bootstrap-lookup-outcome | q1, bounded-chains | [established](callers/bootstrap-lookup/runs/20261202-230757-pr-guava-8921-f690cc-guava-8921-e9a0d86e/observations.json) |
| bootstrap-image-control | independent control | [established](callers/bootstrap-lookup/runs/20261202-230757-pr-guava-8921-f690cc-guava-8921-e9a0d86e/observations.json) |

**bootstrap-lookup-outcome** · The parent records the missing sun.misc.SharedSecrets during getRootCause. Landed records it during the first lazyStackTraceIsLazy instead. Each returns the identical terminal object and then false, both with and without the recorder.

Stock Temurin 17.0.10+7, ordinary bootstrap image, fresh platform-parented Guava loader, two successive public calls on one exception chain. Repeat the values in a second fresh loader with JDK Flight Recorder active.

The evidence identifies the reflective failure on one runtime. The strict bounded identity claim still requires the checker to justify the initialization semantics.

**bootstrap-image-control** · The bootstrap loader defines String, and only java.base contains that resource. No system module contains the legacy class. Direct lookup raises ClassNotFoundException and its recorded stack identifies the control.

Fresh original JVM on each pin, using its boot module image and explicit null loader.

This control establishes the lookup only for the image and startup settings registered here.

[Registered predictions and controls](callers/bootstrap-lookup/public/comparison.json) · [Environment and inputs](callers/bootstrap-lookup/observation-request.json)

Both return R by identity then false. Parent lookup counts per call are [1,0]. Landed counts are [0,1].

- parent · `{"return": "root=true@1|lazy=false@0"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)
- fix · `{"return": "root=true@0|lazy=false@1"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)
- bounded-chains · parent · strict unresolved. the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:java.lang.Class.forName(Ljava/lang/String;ZLjava/lang/ClassLoader;)Ljava/lang/Class;@jdk-17.0.10 (java.lang.Class.forName(java.lang.String, boolean, java.lang.ClassLoader) at com.google.common.base.Throwables.getJla:489). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised) [Bounded receipt](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-parent/20261201T195449Z-2ddfcd83/result.json)
- bounded-chains · fix · strict established.  [Bounded receipt](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-fix/20261201T195452Z-067a8559/result.json)

[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../../review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| original · q1 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/efddfbbdb89779e59e3eae5efe0b658c802313c38ddf621a77f6ff7de7c10661.json) | — |
| original · q2 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/9bcd23bb472e4f8780b4fa7372254531b65b02fa691f2ba946c70f2e293edd0c.json) | — |
| original · q3 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/1a29c3b1ec899019189540025856d2bba5e65ff0f2ffcc6bb0ace978cecb4c04.json) | — |
| original · q4 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/8b43e5b42f448f8403aa6a907a7f1cba34945c8026b356672a8af34fde36de0f.json) | — |
| supplemental · bounded-chains | strict bounded bytecode with JVM controls | open | [parent unresolved](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-parent/20261201T195449Z-2ddfcd83/result.json), [fix established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-fix/20261201T195452Z-067a8559/result.json) |
| supplemental · q5 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/6b5e403d6c6fff9ca0fe425c5d4adb85a4025f7618f6b15229c8db654722b3b3.json) | — |
| general · general | unmeasured | open | — |

## Fresh measurements

- q1 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8921-a229f3b8/observations.json)
- q2 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8921-a229f3b8/observations.json)
- q3 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8921-a229f3b8/observations.json)
- q4 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8921-a229f3b8/observations.json)
- q5 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8921-a229f3b8/observations.json)

This assessment reopened 7 original job receipts. The parent is `0934bda08fa75a2d3bfb30ba721904b436dd82d3` and the landed revision is `9d7e29c251d8ad9ae0401a5b21f795409661c99c`.

[Scope and remaining obligations](evidence-notes.md)
