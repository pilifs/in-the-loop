# Proof Workflow review

Spring Boot #52843 · Rename a nested JSON field after an empty key

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U08.1 to U08.4 are the brief’s. Rows U08.5 to U08.6 were added by this run and registered with them, before any measurement. The observations are of JsonWriter on the two pinned core/spring-boot archives and Temurin 25.0.5+8, for maps written with members.add(). Arrays between the maps, value processors and several empty keys in one map are outside them. Both builds resolved released Spring Framework 7.0.11 jars.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `e3f7b5b6192d`.** The original JVM observation was `{"return": "cityPaths=[city] / json={\"payload\":{\"label\":\"first\",\"city\":\"Lyon\"}}"}`.

**Landed revision `936fa10b9e23`.** The original JVM observation was `{"return": "cityPaths=[payload.city] / json={\"payload\":{\"label\":\"first\",\"town\":\"Lyon\"}}"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/e3f7b5b6192dd66b724a2b1149aadb0595229de7...936fa10b9e23e4f001fb7d47435021fb7be9c860) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52843) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U08.1

Callback `city` and inner `{"label":"first","city":"Lyon"}` → `payload.city` and `{"label":"first","town":"Lyon"}`.

Write the empty key followed by the city inside `payload`.

The city is still a direct child of the outer payload map. The callback rule fixes the output spelling for that location.

Falsifier — The merged callback sees a root-level city or the writer emits the unprocessed name.

Alternative implementation — The merged callback sees a root-level city or the writer emits the unprocessed name.

Distinguishing public observation — Write the empty key followed by the city inside `payload`. Callback `city` and inner `{"label":"first","city":"Lyon"}` → `payload.city` and `{"label":"first","town":"Lyon"}`.

Independent control — U08.3 — An ordinary sibling with the same emitted name provides a reference for the processor's scope.

Independent control — U08.3

- **parent** · finite original JVM · matched. {"return": "cityPaths=[city] / json={\"payload\":{\"label\":\"first\",\"city\":\"Lyon\"}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)
- **fix** · finite original JVM · matched. {"return": "cityPaths=[payload.city] / json={\"payload\":{\"label\":\"first\",\"town\":\"Lyon\"}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)

### Variation · U08.2

Both see `payload.city` and write `{"town":"Lyon","label":"first"}` inside `payload`.

Reverse only the two inner insertions.

The first member now occurs before the empty input key. Its parent remains the same.

Falsifier — Either revision loses the path when city comes first or writes the fields in the opposite order.

Alternative implementation — Either revision loses the path when city comes first or writes the fields in the opposite order.

Distinguishing public observation — Reverse only the two inner insertions. Both see `payload.city` and write `{"town":"Lyon","label":"first"}` inside `payload`.

Independent control — U08.3 — An ordinary sibling with the same emitted name provides a reference for the processor's scope.

Independent control — U08.3

- **parent** · finite original JVM · matched. {"return": "cityPaths=[payload.city] / json={\"payload\":{\"town\":\"Lyon\",\"label\":\"first\"}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)
- **fix** · finite original JVM · matched. {"return": "cityPaths=[payload.city] / json={\"payload\":{\"town\":\"Lyon\",\"label\":\"first\"}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)

### Control · U08.3

Both see `payload.city` and write `{"label":"first","town":"Lyon"}` inside `payload`.

Replace the empty input key with `label`, keeping the original order.

An ordinary sibling with the same emitted name provides a reference for the processor's scope.

Falsifier — A normal first key also causes a shortened path.

Alternative implementation — A normal first key also causes a shortened path.

Distinguishing public observation — Replace the empty input key with `label`, keeping the original order. Both see `payload.city` and write `{"label":"first","town":"Lyon"}` inside `payload`.

Independent control — An ordinary sibling with the same emitted name provides a reference for the processor's scope.

Independent control — U08.3

- **parent** · finite original JVM · matched. {"return": "cityPaths=[payload.city] / json={\"payload\":{\"label\":\"first\",\"town\":\"Lyon\"}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)
- **fix** · finite original JVM · matched. {"return": "cityPaths=[payload.city] / json={\"payload\":{\"label\":\"first\",\"town\":\"Lyon\"}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)

### Challenge · U08.4

Paths `city, city` → `payload.city, city`. The inner Lyon field changes from `city` to `town` while the later root field stays `"city":"Nice"` on both.

Append a root `city` with value `Nice` after the original payload.

The two occurrences have different parents. Only one meets the declared rename condition.

Falsifier — The merged output renames both occurrences, neither, or the outer one alone.

Alternative implementation — The repair could rename by a member’s name instead of its path, or restore the path only inside the nested map: the root city would then be renamed too, or be given a nested path.

Distinguishing public observation — Record the path the name processor is given for every city, in call order, and compare the emitted text with the literal expected text, member by member.

Independent control — U08.3 — An ordinary sibling with the same emitted name provides a reference for the processor's scope.

Independent control — U08.3

- **parent** · finite original JVM · matched. {"return": "cityPaths=[city, city] / json={\"payload\":{\"label\":\"first\",\"city\":\"Lyon\"},\"city\":\"Nice\"}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)
- **fix** · finite original JVM · matched. {"return": "cityPaths=[payload.city, city] / json={\"payload\":{\"label\":\"first\",\"town\":\"Lyon\"},\"city\":\"Nice\"}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)

### Variation · U08.5

Parent: the filter is asked about `payload`, `payload`, `note`, and the note is written. Landing: it is asked about `payload`, `payload`, `payload.note`, and the note is left out.

Write `{"payload":{"":"empty","note":"hidden"}}` through a writer whose path filter records every path it is asked about and removes exactly `payload.note`.

The filter and the name processor read the same current path. The pull request reports the filter; this row ties the name-processor rows to that report.

Falsifier — The landing still writes the note, or either filter is asked about other paths.

Alternative implementation — The name-processor rows could pass on a path that only name processing reads, with the reported filter case unrepaired.

Distinguishing public observation — Write `{"payload":{"":"empty","note":"hidden"}}` through a writer whose path filter records every path it is asked about and removes exactly `payload.note`. Parent: the filter is asked about `payload`, `payload`, `note`, and the note is written. Landing: it is asked about `payload`, `payload`, `payload.note`, and the note is left out.

Independent control — U08.3 — An ordinary sibling with the same emitted name provides a reference for the processor's scope.

Independent control — U08.3

- **parent** · finite original JVM · matched. {"return": "filterPaths=[payload, payload, note] / json={\"payload\":{\"\":\"empty\",\"note\":\"hidden\"}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)
- **fix** · finite original JVM · matched. {"return": "filterPaths=[payload, payload, payload.note] / json={\"payload\":{\"\":\"empty\"}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)

### Challenge · U08.6

Parent: the callback sees `outer.city`. Landing: `outer.payload.city`. Neither is `payload.city`, so both write `{"outer":{"payload":{"label":"first","city":"Lyon"}}}`.

Move the original payload one level down, under `outer`, and write it with the rename rule unchanged.

After the empty key the parent goes up one level from a path the empty key never extended: one level is lost, and no more.

Falsifier — The parent’s callback sees a root-level `city` at this depth, or the landing loses a level.

Alternative implementation — At depth one, losing a level and resetting to the root give the same path. One more level tells them apart.

Distinguishing public observation — Move the original payload one level down, under `outer`, and write it with the rename rule unchanged. Parent: the callback sees `outer.city`. Landing: `outer.payload.city`. Neither is `payload.city`, so both write `{"outer":{"payload":{"label":"first","city":"Lyon"}}}`.

Independent control — U08.3 — An ordinary sibling with the same emitted name provides a reference for the processor's scope.

Independent control — U08.3

- **parent** · finite original JVM · matched. {"return": "cityPaths=[outer.city] / json={\"outer\":{\"payload\":{\"label\":\"first\",\"city\":\"Lyon\"}}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)
- **fix** · finite original JVM · matched. {"return": "cityPaths=[outer.payload.city] / json={\"outer\":{\"payload\":{\"label\":\"first\",\"city\":\"Lyon\"}}}"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json)

## Preservation and coverage

Registered controls include U08.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 20.2 minutes after submission.

[`20261221-120827-boot-u06-u10-json-co-u08-d612530e` job specification](../../../../../jobs/2026/12/21/20261221-120827-boot-u06-u10-json-co-u08-d612530e.json)

[Execution record and original classpath](runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/execution.json)

The ordered pair writer of examples/627-boot-json-named-pairs/caller/PublicCaller.java (as of 6b3d80f838e6) is kept: LinkedHashMap members written through JsonWriter.of and compared in their order. Its Jackson read-back is not kept: the emitted text is compared as text (EW-2). No observation or verdict of that example is reused. Recorder.java is new in this registration and byte-identical in U06, U07, U08 and U09 (EW-1 and EW-2 of the brief); each pair compiles its own copy. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
