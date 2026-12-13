# Proof Workflow review

Observe a forced collision between two independent JUnit directory requests

[Previous assessment](../../review.md)

**Primary intent — the property holds on the parent and on the merge.** One placeholder and an isolated writable directory per side. The fixture determines draws only in OutputDir. No claim about collision probability.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `2f834cd3f44d`.** The original JVM observation was `{"return": "owned-17,owned-17,true,local fixture,drawBytes=8/16"}`.

**Landed revision `17ce9f1d4fd6`.** The original JVM observation was `{"return": "owned-17,owned-17,true,local fixture,drawBytes=8/16"}`.

The additional runtime on both original revisions passed its offline setup operation `1e954b02dc92`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/junit-team/junit-framework/compare/2f834cd3f44d5aad9cf1f1e2b33d40ea38542b08...17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/6046) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q5

The second request reaches the first marker on both revisions.

One owned-{uniqueNumber} template, independent requests and consecutive draws 17 and 17. Write a marker after the first request.

Decimal substitution of the same draw produces the same path. Read the marker content and count bytes consumed.

Falsifier — A request refuses, chooses another directory, consumes another draw or loses the marker.

Alternative implementation — A request refuses, chooses another directory, consumes another draw or loses the marker.

Distinguishing public observation — One owned-{uniqueNumber} template, independent requests and consecutive draws 17 and 17. Write a marker after the first request.

Independent control — Distinct draws give separate directories and hide the first marker.

Independent control — q6

- **parent** · finite original JVM · matched. {"return": "owned-17,owned-17,true,local fixture,drawBytes=8/16"} [Evidence](runs/20261213-144200-backlog-13-retained-6046-a3df75f6/observations.json)
- **fix** · finite original JVM · matched. {"return": "owned-17,owned-17,true,local fixture,drawBytes=8/16"} [Evidence](runs/20261213-144200-backlog-13-retained-6046-a3df75f6/observations.json)

### Control · q3

The literal path consumes no fixture draw and exists on both revisions.

A literal left/right-$literal path.

The template has no placeholder.

Falsifier — The literal changes or consumes randomness.

Alternative implementation — The literal changes or consumes randomness.

Distinguishing public observation — A literal left/right-$literal path.

Independent control — The literal path consumes no fixture draw and exists on both revisions.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "left/right-$literal,true,0"} [Evidence](runs/20261213-144200-backlog-13-retained-6046-a3df75f6/observations.json)
- **fix** · finite original JVM · matched. {"return": "left/right-$literal,true,0"} [Evidence](runs/20261213-144200-backlog-13-retained-6046-a3df75f6/observations.json)

### Control · q6

Distinct draws give separate directories and hide the first marker.

Repeat the two-request history with 17 and 29.

Only the first directory receives a marker.

Falsifier — The second directory is absent, aliased or contains the marker.

Alternative implementation — The second directory is absent, aliased or contains the marker.

Distinguishing public observation — Repeat the two-request history with 17 and 29.

Independent control — Distinct draws give separate directories and hide the first marker.

Independent control — q6

- **parent** · finite original JVM · matched. {"return": "owned-17,owned-29,true,absent,drawBytes=8/16"} [Evidence](runs/20261213-144200-backlog-13-retained-6046-a3df75f6/observations.json)
- **fix** · finite original JVM · matched. {"return": "owned-17,owned-29,true,absent,drawBytes=8/16"} [Evidence](runs/20261213-144200-backlog-13-retained-6046-a3df75f6/observations.json)

## Preservation and coverage

Registered controls include q3, q6.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 39.1 minutes after submission.

[`20261213-144200-backlog-13-retained-6046-a3df75f6` job specification](../../../../../../../jobs/2026/12/13/20261213-144200-backlog-13-retained-6046-a3df75f6.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261213-144200-backlog-13-retained-6046-a3df75f6/fresh-builds.json)

- parent junit-platform-launcher-6.2.0-SNAPSHOT.jar: Setup member inventory unavailable; member differences are unknown.
- fix junit-platform-launcher-6.2.0-SNAPSHOT.jar: Setup member inventory unavailable; member differences are unknown.

[Execution record and original classpath](runs/20261213-144200-backlog-13-retained-6046-a3df75f6/execution.json)

The earlier test reused one request or supplied two different draws. A pair of fresh requests now consumes the same positive long twice.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
