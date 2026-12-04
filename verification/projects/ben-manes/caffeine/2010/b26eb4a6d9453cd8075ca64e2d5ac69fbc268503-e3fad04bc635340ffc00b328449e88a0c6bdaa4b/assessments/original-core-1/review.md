# Proof Workflow review

Observe JCache disable calls at the real JMX query and unregister boundary.

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The case tests the original core and JCache archives on the locked JDK 25. Other manager histories and support configurations remain open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `b26eb4a6d945`.** The original JVM observation was `{"return": "queries=1|unregisters=0|before=0|after=0"}`.

**Landed revision `e3fad04bc635`.** The original JVM observation was `{"return": "queries=0|unregisters=0|before=0|after=0"}`.

[Landed comparison](https://github.com/ben-manes/caffeine/compare/b26eb4a6d9453cd8075ca64e2d5ac69fbc268503...e3fad04bc635340ffc00b328449e88a0c6bdaa4b) · [Submitted PR](https://github.com/ben-manes/caffeine/pull/2010) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · management

The parent queries for candidate beans. Landed skips that query. The registry is empty on both sides.

Start a named cache with both features disabled, then disable management once through its cache manager.

The platform MBeanServerBuilder wraps the real server and forwards every call. Counts are scoped to the named cache and the manager operation, with independent before/after queries outside that interval.

Falsifier — A different registered return field on either revision or failure of the independently observed positive control.

Independent control — positive

- **parent** · finite original JVM · matched. {"return": "queries=1|unregisters=0|before=0|after=0"} [Evidence](runs/20261203-125200-verification-intake-caffeine-2010-ea9aa388/observations.json)
- **fix** · finite original JVM · matched. {"return": "queries=0|unregisters=0|before=0|after=0"} [Evidence](runs/20261203-125200-verification-intake-caffeine-2010-ea9aa388/observations.json)

### Intent · statistics

The parent queries for candidate beans. Landed skips that query. The registry is empty on both sides.

Start a named cache with both features disabled, then disable statistics once through its cache manager.

The platform MBeanServerBuilder wraps the real server and forwards every call. Counts are scoped to the named cache and the manager operation, with independent before/after queries outside that interval.

Falsifier — A different registered return field on either revision or failure of the independently observed positive control.

Independent control — positive

- **parent** · finite original JVM · matched. {"return": "queries=1|unregisters=0|before=0|after=0"} [Evidence](runs/20261203-125200-verification-intake-caffeine-2010-ea9aa388/observations.json)
- **fix** · finite original JVM · matched. {"return": "queries=0|unregisters=0|before=0|after=0"} [Evidence](runs/20261203-125200-verification-intake-caffeine-2010-ea9aa388/observations.json)

### Control · positive

Both systems reach the actual unregister operation once and remove the registered MBean.

Enable management on a fresh cache, verify its bean is present, disable it once, and independently query again.

The platform MBeanServerBuilder wraps the real server and forwards every call. Counts are scoped to the named cache and the manager operation, with independent before/after queries outside that interval.

Falsifier — A different registered return field on either revision or failure of the independently observed positive control.

Independent control — positive

- **parent** · finite original JVM · matched. {"return": "queries=1|unregisters=1|before=1|after=0"} [Evidence](runs/20261203-125200-verification-intake-caffeine-2010-ea9aa388/observations.json)
- **fix** · finite original JVM · matched. {"return": "queries=1|unregisters=1|before=1|after=0"} [Evidence](runs/20261203-125200-verification-intake-caffeine-2010-ea9aa388/observations.json)

## Preservation and coverage

Registered controls include positive.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 40.2 minutes after submission.

[`20261203-125200-verification-intake-caffeine-2010-ea9aa388` job specification](../../../../../../../jobs/2026/12/03/20261203-125200-verification-intake-caffeine-2010-ea9aa388.json)

[Execution record and original classpath](runs/20261203-125200-verification-intake-caffeine-2010-ea9aa388/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
