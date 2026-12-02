# Proof Workflow review

Defer the legacy stack-trace lookup until its public API is used

**Primary outcome — established.** the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:java.lang.Class.forName(Ljava/lang/String;ZLjava/lang/ClassLoader;)Ljava/lang/Class;@jdk-17.0.10 (java.lang.Class.forName(java.lang.String, boolean, java.lang.ClassLoader) at com.google.common.base.Throwables.getJla:489). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)

| Subject | Consumer | Selected method |
|---|---|---|
| shipped-runtime | callers of the shipped API | original-jvm |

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
