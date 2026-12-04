# Proof Workflow review

Preserve nested live JsonArray views and measure delegate removals at three finite sizes.

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The measured bound is three sizes with one instrumented ArrayList delegate; it provides no universal complexity or elapsed-time result.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `3c13aec04fa0`.** The original JVM observation was `{"return": "single=6|range=0|remaining=[0, 7]"}`.

**Landed revision `7047a257a22c`.** The original JVM observation was `{"return": "single=0|range=1|remaining=[0, 7]"}`.

[Landed comparison](https://github.com/google/gson/compare/3c13aec04fa0400f9e660ebf344ea5aa925dc3c0...7047a257a22cf79eef580538184c0cff6bb6975f) · [Submitted PR](https://github.com/google/gson/pull/3157) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Preservation · clear

All live views and the JSON backing retain the two endpoints.

Clear the nested middle [1,5) of an array containing 0 through 5.

The ordinary caller independently reads the nested view, its parent, the live list and the JSON array. The measured caller supplies a counting ArrayList behind that same public asList entry.

Falsifier — A different registered return field on either revision or failure of the independently observed empty control.

Independent control — empty

- **parent** · finite original JVM · matched. {"return": "[]|[0, 5]|[0, 5]|[0,5]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]|[0, 5]|[0, 5]|[0,5]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)

### Preservation · insert

The insertion occurs between 0 and 5 in the original JSON array.

Insert 7 through the cleared nested view of the same six elements.

The ordinary caller independently reads the nested view, its parent, the live list and the JSON array. The measured caller supplies a counting ArrayList behind that same public asList entry.

Falsifier — A different registered return field on either revision or failure of the independently observed empty control.

Independent control — empty

- **parent** · finite original JVM · matched. {"return": "[]|[0, 5]|[0, 5]|[0,5] -> [7]|[0, 7, 5]|[0, 7, 5]|[0,7,5]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]|[0, 5]|[0, 5]|[0,5] -> [7]|[0, 7, 5]|[0, 7, 5]|[0,7,5]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)

### Control · empty

Clearing an empty range preserves every element.

Clear the nested empty range [1,1) and read all four views.

The ordinary caller independently reads the nested view, its parent, the live list and the JSON array. The measured caller supplies a counting ArrayList behind that same public asList entry.

Falsifier — A different registered return field on either revision or failure of the independently observed empty control.

Independent control — empty

- **parent** · finite original JVM · matched. {"return": "[]|[0, 1, 2, 3, 4, 5]|[0, 1, 2, 3, 4, 5]|[0,1,2,3,4,5]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]|[0, 1, 2, 3, 4, 5]|[0, 1, 2, 3, 4, 5]|[0,1,2,3,4,5]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)

### Intent · cost8

One delegated range operation replaces 6 single-element removals, preserving both endpoints.

At size 8, clear [1,7) through JsonArray.asList() backed by a counting ArrayList subclass.

The ordinary caller independently reads the nested view, its parent, the live list and the JSON array. The measured caller supplies a counting ArrayList behind that same public asList entry.

Falsifier — A different registered return field on either revision or failure of the independently observed empty control.

Independent control — empty

- **parent** · finite original JVM · matched. {"return": "single=6|range=0|remaining=[0, 7]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)
- **fix** · finite original JVM · matched. {"return": "single=0|range=1|remaining=[0, 7]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)

### Intent · cost32

One delegated range operation replaces 30 single-element removals, preserving both endpoints.

At size 32, clear [1,31) through JsonArray.asList() backed by a counting ArrayList subclass.

The ordinary caller independently reads the nested view, its parent, the live list and the JSON array. The measured caller supplies a counting ArrayList behind that same public asList entry.

Falsifier — A different registered return field on either revision or failure of the independently observed empty control.

Independent control — empty

- **parent** · finite original JVM · matched. {"return": "single=30|range=0|remaining=[0, 31]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)
- **fix** · finite original JVM · matched. {"return": "single=0|range=1|remaining=[0, 31]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)

### Intent · cost128

One delegated range operation replaces 126 single-element removals, preserving both endpoints.

At size 128, clear [1,127) through JsonArray.asList() backed by a counting ArrayList subclass.

The ordinary caller independently reads the nested view, its parent, the live list and the JSON array. The measured caller supplies a counting ArrayList behind that same public asList entry.

Falsifier — A different registered return field on either revision or failure of the independently observed empty control.

Independent control — empty

- **parent** · finite original JVM · matched. {"return": "single=126|range=0|remaining=[0, 127]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)
- **fix** · finite original JVM · matched. {"return": "single=0|range=1|remaining=[0, 127]"} [Evidence](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json)

### General obligation · general-cost

Establish the asymptotic cost of all applicable removals.

Arbitrary array sizes, JVMs and list histories.

The ordinary caller independently reads the nested view, its parent, the live list and the JSON array. The measured caller supplies a counting ArrayList behind that same public asList entry.

Falsifier — An in-domain outcome contrary to the registered statement.

Independent control — empty

- **parent** · open · open. The measured bound is three sizes with one instrumented ArrayList delegate; it provides no universal complexity or elapsed-time result.
- **fix** · open · open. The measured bound is three sizes with one instrumented ArrayList delegate; it provides no universal complexity or elapsed-time result.

## Preservation and coverage

Registered controls include empty.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 42.6 minutes after submission.

[`20261203-121500-verification-intake-gson-3157-56c78a9a` job specification](../../../../../jobs/2026/12/03/20261203-121500-verification-intake-gson-3157-56c78a9a.json)

[Execution record and original classpath](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
