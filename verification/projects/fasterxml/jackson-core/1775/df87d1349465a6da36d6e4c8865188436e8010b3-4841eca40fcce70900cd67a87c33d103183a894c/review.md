# Proof Workflow review

Preserve exact UTF-8 root scalar output across the long String copy optimization.

**Primary intent — the property holds on the parent and on the merge.** The seven exact root scalars cover these two deployments. Other lengths, settings, buffer boundaries and throughput remain open. Packaging the standalone JMH archive and verifying its embedded core and benchmark index are separate outstanding operations.

| Subject | Registered method |
|---|---|
| repository-metadata | pinned-source |
| documentation | pinned-source |
| ci-build | artifact-check |
| benchmark | benchmark |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 9136ddb49861 (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 7fe2a6f89048 (receipt cfa95d3d9eaa). [Setup receipt](../../../../../readiness/receipts/cfc72031f580f25e12517952b9764f3bde4a5bf7dd397041f2d793ac1bdafeff.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-jackson-core-1775-0c856beed399-domain`), 2026-12-10T17:55:23Z: Bind the seven scalar histories to the receipt-derived JVM launch and two defining classes. Why: The two builds share a snapshot coordinate. Each launch needs its own artifact hashes and order. Changes: check, observation, other. [Record](plan-revisions/1.json)

**Parent `df87d1349465`.** The original JVM observation was `{"return": "2261616161616161616161616161616161616161616161616161616161616161615c22c5817a22"}`.

**Landed revision `4841eca40fcc`.** The original JVM observation was `{"return": "2261616161616161616161616161616161616161616161616161616161616161615c22c5817a22"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/df87d1349465a6da36d6e4c8865188436e8010b3...4841eca40fcce70900cd67a87c33d103183a894c) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1775) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both emit the UTF-8 encoding of '"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"Łz"' in full.

Default factory, writeString(S), where S is 32 lowercase a characters then a double quote, Ł (U+0141), and z.

The quote needs a reverse solidus. Ł needs two UTF-8 bytes. The prefix and suffix have known lengths.

Falsifier — An exception or a complete sink differing from the UTF-8 encoding of '"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"Łz"'.

Alternative implementation — Copy one character beyond the ASCII prefix and lose the quote escape.

Distinguishing public observation — After close, read the entire ByteArrayOutputStream and return its lowercase hexadecimal encoding. The exact expected result is registered for each pin.

Independent control — Q3 writes true with writeBoolean(true) in a fresh generator.

Remaining central question — Does the scan improve throughput on matched workloads and JVMs, and does preservation extend to other configurations and segment boundaries?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "2261616161616161616161616161616161616161616161616161616161616161615c22c5817a22"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)
- **fix** · finite original JVM · matched. {"return": "2261616161616161616161616161616161616161616161616161616161616161615c22c5817a22"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)

### Variation · q2

Both emit the UTF-8 encoding of '"zŁ\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"' in full.

Reverse only the order of the characters of S. Use the same factory, overload and sink.

Reversal puts the first multibyte character immediately after z and the long run last.

Falsifier — An exception or a complete sink differing from the UTF-8 encoding of '"zŁ\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"'.

Alternative implementation — Resume one position late after the early non-ASCII character.

Distinguishing public observation — After close, read the entire ByteArrayOutputStream and return its lowercase hexadecimal encoding. The exact expected result is registered for each pin.

Independent control — Q3 writes true with writeBoolean(true) in a fresh generator.

Remaining central question — Does the scan improve throughput on matched workloads and JVMs, and does preservation extend to other configurations and segment boundaries?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "227ac5815c22616161616161616161616161616161616161616161616161616161616161616122"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)
- **fix** · finite original JVM · matched. {"return": "227ac5815c22616161616161616161616161616161616161616161616161616161616161616122"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)

### Control · q3

Both emit the UTF-8 encoding of 'true' in full.

Default factory, writeBoolean(true).

The JSON boolean has four lowercase ASCII letters and no quotes.

Falsifier — An exception or a complete sink differing from the UTF-8 encoding of 'true'.

Alternative implementation — Quote every root scalar, including booleans.

Distinguishing public observation — After close, read the entire ByteArrayOutputStream and return its lowercase hexadecimal encoding. The exact expected result is registered for each pin.

Independent control — Q4 writes a short ASCII string with a fresh generator.

Remaining central question — Does the scan improve throughput on matched workloads and JVMs, and does preservation extend to other configurations and segment boundaries?

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "74727565"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)
- **fix** · finite original JVM · matched. {"return": "74727565"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)

### Control · q4

Both emit the UTF-8 encoding of '"green"' in full.

Default factory, writeString("green").

The five ordinary ASCII characters require only the enclosing quotes.

Falsifier — An exception or a complete sink differing from the UTF-8 encoding of '"green"'.

Alternative implementation — Pass the string through without delimiters.

Distinguishing public observation — After close, read the entire ByteArrayOutputStream and return its lowercase hexadecimal encoding. The exact expected result is registered for each pin.

Independent control — Q3 writes true with writeBoolean(true) in a fresh generator.

Remaining central question — Does the scan improve throughput on matched workloads and JVMs, and does preservation extend to other configurations and segment boundaries?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "22677265656e22"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)
- **fix** · finite original JVM · matched. {"return": "22677265656e22"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)

### Challenge · q5

Both emit the UTF-8 encoding of '""' in full.

Default factory, writeString("") (zero characters).

An empty JSON string has two delimiters and zero content.

Falsifier — An exception or a complete sink differing from the UTF-8 encoding of '""'.

Alternative implementation — Skip the entire token when the clean prefix is empty.

Distinguishing public observation — After close, read the entire ByteArrayOutputStream and return its lowercase hexadecimal encoding. The exact expected result is registered for each pin.

Independent control — Q3 writes true with writeBoolean(true) in a fresh generator.

Remaining central question — Does the scan improve throughput on matched workloads and JVMs, and does preservation extend to other configurations and segment boundaries?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "2222"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)
- **fix** · finite original JVM · matched. {"return": "2222"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)

### Challenge · q6

Both emit the UTF-8 encoding of '"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"' in full.

Default factory, writeString of exactly 32 lowercase a characters.

The value ends exactly at the 32-character scan threshold, with no escape to terminate the prefix.

Falsifier — An exception or a complete sink differing from the UTF-8 encoding of '"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"'.

Alternative implementation — Drop the last byte of a wholly clean prefix.

Distinguishing public observation — After close, read the entire ByteArrayOutputStream and return its lowercase hexadecimal encoding. The exact expected result is registered for each pin.

Independent control — Q3 writes true with writeBoolean(true) in a fresh generator.

Remaining central question — Does the scan improve throughput on matched workloads and JVMs, and does preservation extend to other configurations and segment boundaries?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "22616161616161616161616161616161616161616161616161616161616161616122"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)
- **fix** · finite original JVM · matched. {"return": "22616161616161616161616161616161616161616161616161616161616161616122"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)

### Challenge · q7

Both emit the UTF-8 encoding of '"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\u0141z"' in full.

Repeat Q1 with JsonWriteFeature.ESCAPE_NON_ASCII enabled and every other setting held at its default.

Escaping U+0141 adds a reverse solidus followed by u0141. This distinguishes respecting the feature even when a parser would recover the same string.

Falsifier — An exception or a complete sink differing from the UTF-8 encoding of '"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\u0141z"'.

Alternative implementation — Emit literal UTF-8 for Ł despite the escape policy.

Distinguishing public observation — After close, read the entire ByteArrayOutputStream and return its lowercase hexadecimal encoding. The exact expected result is registered for each pin.

Independent control — Q3 writes true with writeBoolean(true) in a fresh generator.

Remaining central question — Does the scan improve throughput on matched workloads and JVMs, and does preservation extend to other configurations and segment boundaries?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "2261616161616161616161616161616161616161616161616161616161616161615c225c75303134317a22"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)
- **fix** · finite original JVM · matched. {"return": "2261616161616161616161616161616161616161616161616161616161616161615c225c75303134317a22"} [Evidence](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json)

## Preservation and coverage

Registered controls include q3, q4.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 433.5 minutes after submission.

[`20261210-104856-pr-jackson-core-1775-review-55a2f924` job specification](../../../../../jobs/2026/12/10/20261210-104856-pr-jackson-core-1775-review-55a2f924.json)

[Execution record and original classpath](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/execution.json)

Q1–Q7 reuse the byte sink, empty write context and generator close from verification/projects/fasterxml/jackson-core/1838/d5111cba1d2869cd1add583da3ddee1c83617d0c-2d37cb842e1dd2d02c76b8ed2f2266874891d1fb/public/caller/PublicCaller.java for upstream fix 2d37cb842e1dd2d02c76b8ed2f2266874891d1fb. This caller reads the closed sink directly and registers ordinary root scalar inputs.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
