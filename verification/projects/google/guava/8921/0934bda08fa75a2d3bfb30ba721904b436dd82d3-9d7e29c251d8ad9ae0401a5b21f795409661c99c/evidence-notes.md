# Original evidence and open obligations

Parent `0934bda08fa75a2d3bfb30ba721904b436dd82d3` and landed revision `9d7e29c251d8ad9ae0401a5b21f795409661c99c`.

[Frozen statements, domains, independent controls and falsifiers](plan.json) · [Original ordered deployment](original-deployment.json)

## Recovered upstream tests

Collector job `20261201-170000-java-pr-intake-2026-guava-8921-landed-te-1b1962ea` supplies these original summaries. The project caller’s verdict for each question is recorded separately in the review.

| Test source and runtime | Executed | Failures | Errors | Build exit | Receipt |
|---|---:|---:|---:|---:|---|
| Landed tests on landed | 40 | 0 | 0 | 0 | [Original summary](upstream-tests/tests-fix.json) |
| Parent tests on parent | 40 | 0 | 0 | 0 | [Original summary](upstream-tests/tests-parent.json) |

## Earlier target attempts

Job `20261201-180000-java-pr-intake-2026-guava-8921-0aba2d51` stopped before producing its execution record. The last line of the sealed step log reads `ImportError: cannot import name 'prepare' from 'measure'`. [Original collector receipt](worker-stops/20261201-180000-java-pr-intake-2026-guava-8921-0aba2d51/receipt.json) · [Original step log](worker-stops/20261201-180000-java-pr-intake-2026-guava-8921-0aba2d51/step.txt)

Job `20261201-180000-java-pr-intake-2026-guava-8921-b4136479` reached build. Compile the JVM control on JDK 17 with --release 21. The target reported `error: release version 21 not supported`. [First preparation diagnostic](runs/20261201-180000-java-pr-intake-2026-guava-8921-b4136479/receipts/bounded-chains-parent/executions/20261201T194242Z-55f85a77/attempt.json)

Job `20261201-180000-java-pr-intake-2026-guava-8921-4dbca553` reached classpath. Resolve the declared dependency class providers. The target reported `a declared ordered class does not have multiple dependency providers`. [First preparation diagnostic](runs/20261201-180000-java-pr-intake-2026-guava-8921-4dbca553/receipts/bounded-chains-parent/executions/20261201T194710Z-36b59dab/attempt.json)

Job `20261201-180000-java-pr-intake-2026-guava-8921-9b29f008` reached receipt validation. Publish bounded-chains-fix under its project comparison ID. The target reported `'pr-guava-8921-fd76eebe95e8' does not match '^\\d{3}$'`. [First preparation diagnostic](runs/20261201-180000-java-pr-intake-2026-guava-8921-9b29f008/receipts/bounded-chains-fix/executions/20261201T195056Z-764f1e51/attempt.json)

Job `20261201-180000-java-pr-intake-2026-guava-8921-9b29f008` reached receipt validation. Publish bounded-chains-parent under its project comparison ID. The target reported `'pr-guava-8921-fd76eebe95e8' does not match '^\\d{3}$'`. [First preparation diagnostic](runs/20261201-180000-java-pr-intake-2026-guava-8921-9b29f008/receipts/bounded-chains-parent/executions/20261201T195053Z-83b1dec9/attempt.json)


## Outstanding scope

### bounded-chains · Additional formal obligation

Fresh OpenJDK 17.0.10+7. One terminal Exception and zero through eight enclosing Exception objects.

The registered precondition is `links >= 0 && links <= 8`, assertion `result`, unwind 32, maximum array length 96 and gap policy `strict`.

- **parent** · the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:java.lang.Class.forName(Ljava/lang/String;ZLjava/lang/ClassLoader;)Ljava/lang/Class;@jdk-17.0.10 (java.lang.Class.forName(java.lang.String, boolean, java.lang.ClassLoader) at com.google.common.base.Throwables.getJla:489). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised). [First native receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/native-parent.json)
- **fix** · qualify the checker candidate verified independently. [First native receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/native-fix.json)

- **parent** · Latest strict target **unresolved**. [Qualified target receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-parent/20261201T195449Z-2ddfcd83/result.json)
- **fix** · Latest strict target **established**. [Qualified target receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-fix/20261201T195452Z-067a8559/result.json)

Registered control q3. [Independent control receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/1a29c3b1ec899019189540025856d2bba5e65ff0f2ffcc6bb0ace978cecb4c04.json)

### general · Formal obligation

All supported public inputs, configurations and operation histories at this entry.

The finite histories do not exhaust the general public domain.
Bind initialization and the observable stack-trace behavior for the remaining supported loader states and operation histories.

Registered control q3. [Independent control receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/1a29c3b1ec899019189540025856d2bba5e65ff0f2ffcc6bb0ace978cecb4c04.json)
