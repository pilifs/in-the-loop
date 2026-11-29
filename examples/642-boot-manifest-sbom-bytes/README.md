# The tools command follows the SBOM location in the archive manifest

The caller loads authentic tools classes from the disposable archive. A JDK JarFile read gives the independent byte oracle. File output uses a distinct destination.

Spring Boot PR #51505 compares first parent `a2869a0c6b38` with merge `87cacdaabd38`. 3/5 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| Manifest points to A | Unknown command, help=true, returned | Stream, '{"id":"A",\r\n"version":1}\r\n', equals archive=true | matched / matched |
| Manifest points to B | Unknown command, help=true, returned | Stream, '{"version":2,"id":"B"}', equals archive=true | matched / matched |
| Command order in help | extract,list-layers,help | extract,list-layers,sbom,help | matched / matched |
| Separate file destination | Unknown command, help=false, UnknownOptionException, file=false | File, empty stdout=true, '{"id":"A",\r\n"version":1}\r\n', equals archive=true | refuted / matched |
| Source archive integrity control | Distinct destination, source bytes preserved=true, both entries readable=true | Distinct destination, source bytes preserved=true, both entries readable=true | open / open |

The parent file-destination call emitted the unknown-command diagnostic, threw while parsing the option, and wrote no file. The brief's parent criterion held. The extra preregistered expectation that help would print was refuted.

The complete help stream matches each upstream fixture after substituting the archive name. On the parent, help rejects the option before it interprets the destination value. The measured distinct-file control preserved both archive entries. The merged outcome with coincident paths remains open.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T05/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T05.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t05-e1f4d165.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/51505)
