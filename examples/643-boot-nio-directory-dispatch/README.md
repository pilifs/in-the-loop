# NIO paths expose directory discovery and change legacy subclass dispatch

The file-backed caller runs on an ordinary JVM thread. The same parent-compiled subclass runs on both releases. D is its independently known classes directory.

Spring Boot PR #50194 compares first parent `6d28fc10f938` with merge `6644a6cbff48`. 6/6 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| Known directory code source | fileSource=D, fileHome=D, sourcePath=missing, homePath=missing | fileSource=D, fileHome=D, sourcePath=D, homePath=D | matched / matched |
| Bootstrap class with absent source | fileSource=null, sourcePath=missing, homePath=missing, fallback=true | fileSource=null, sourcePath=null, homePath=fileHome, fallback=true | matched / matched |
| Legacy file getters | fileSource=D, fileHome=D | fileSource=D, fileHome=D | matched / matched |
| Child directory through the old API | rootPath=missing, childUnderFile=true, childExists=true | rootPath=fileHome, childUnderFile=true, childExists=true, childUnderPath=true | matched / matched |
| Legacy temp subclass | atSentinel=false, exists=true | atSentinel=true, exists=false | matched / matched |
| Legacy home source override | fileOverride=true, sourcePath=missing | fileOverride=true, sourcePath=null | matched / matched |

An unchanged parent-compiled ApplicationTemp subclass redirected the merged File getter to its nonexistent sentinel. The ApplicationHome subclass still returned its supplied File while the new path accessor returned null.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T06/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T06.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t06-2bdc5ebd.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/50194)
