# Gradle cache selection reaches the ordered buildpack lifecycle

A recording Docker API observes the real public builder. The artifact checks the argument arrays against the pinned lifecycle fixtures and executes a separate parent-compiled compatibility client.

Spring Boot PR #50899 compares first parent `c539367ea2e7` with merge `ccf6767e00f6`. 6/6 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| Image then volume | missing,accepted, volume=work, image=absent, bind=null | accepted,GradleException, volume=null, image=example/cache:v1, bind=null | matched / matched |
| Volume then image | accepted,missing, volume=work, image=absent, bind=null | accepted,GradleException, volume=work, image=null, bind=null | matched / matched |
| Immutable volume request | volume=work, original unchanged=true | volume=work, original unchanged=true | matched / matched |
| Untrusted and trusted phase arguments | Image method absent | analyzer,detector,restorer,builder,exporter / creator, exact argument arrays=true, no build-cache mount=true | matched / matched |
| Same parent-compiled cache client | work | LinkageError (IncompatibleClassChangeError) | matched / matched |
| State at analyzer creation with clean cache | Image method absent | analyzer, named image retained=true, adjacent image flag and name=true | matched / matched |

The unchanged parent-compiled client threw IncompatibleClassChangeError on the merge. The ordered command arrays matched all six pinned phase fixtures. The named image remained available for inspection when the clean-cache analyzer started.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T10/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T10.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t10-d13569b8.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/50899)
