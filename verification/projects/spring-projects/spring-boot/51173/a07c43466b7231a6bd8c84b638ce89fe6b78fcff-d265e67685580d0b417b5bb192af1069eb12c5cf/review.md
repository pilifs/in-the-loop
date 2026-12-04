# Proof Workflow review

Align the default for server.tomcat.use-relative-redirects with Tomcat's default

**Primary intent — open on both revisions.**

**Parent.** Open. The pinned S19 smoke test starts OAuth discovery at api.login.yahoo.com. Its recorded closed-network setup withheld the task on both revisions. A local provider fixture is needed to measure the same public operation offline.

**Submitted revision.** Open. The pinned S19 smoke test starts OAuth discovery at api.login.yahoo.com. Its recorded closed-network setup withheld the task on both revisions. A local provider fixture is needed to measure the same public operation offline.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/a07c43466b7231a6bd8c84b638ce89fe6b78fcff...d265e67685580d0b417b5bb192af1069eb12c5cf) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/51173) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/assembly-spring-boot-51173/setup-record.json)

## Caller claims

### intent · offline-smoke

Read the original embedded servlet smoke-test redirect under its registered provider setup.

Both original revisions of Spring Boot #51173.

The original S batch recorded this exact smoke test and its failed offline prerequisite.

- **parent** · open · open. The pinned S19 smoke test starts OAuth discovery at api.login.yahoo.com. Its recorded closed-network setup withheld the task on both revisions. A local provider fixture is needed to measure the same public operation offline.
- **fix** · open · open. The pinned S19 smoke test starts OAuth discovery at api.login.yahoo.com. Its recorded closed-network setup withheld the task on both revisions. A local provider fixture is needed to measure the same public operation offline.

## Preservation and coverage

Registered controls include no explicit control.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
