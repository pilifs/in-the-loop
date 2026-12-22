# Proof Workflow review

Spring Boot #53029 · Retain a Unicode log path when JUL reads Boot configuration

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U19.1 to U19.4 are the brief’s. Rows U19.5 to U19.6 were added by this run and registered with them, before any measurement. The observations are of JavaLoggingSystem called directly on the two pinned core/spring-boot archives and Temurin 25.0.5+8 on Linux, in a JVM whose default and file-name encodings are UTF-8 (checked in the process), on a class path with no other logging backend. Windows, JDK 21, a non-UTF-8 JVM, a template that is not ASCII, and logging.file.name are outside them. U19.5 covers every scalar value from U+0080 in one position of the path, 1,024 to a name; it creates no directory and opens no file. Both builds resolved timestamped Spring Framework 7.0.12 snapshot modules, as setup recorded.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `2de84614e207`.** The original JVM observation was `{"return": "pattern=<root>/caf\\u00C3\\u00A9/spring.log / intended=false / latin1Misreading=true"}`.

**Landed revision `5c7849c175e2`.** The original JVM observation was `{"return": "pattern=<root>/caf\\u00E9/spring.log / intended=true / latin1Misreading=false"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/2de84614e20717e8c007826f880d2f9763c6c67c...5c7849c175e2c5e6db1329099887422e566c5e3e) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/53029) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U19.1

Parent uses `cafÃ©` → merge uses `café`. Both end in `/spring.log` with normalized separators.

Read the substituted pattern for directory `café`.

Compare with the selected directory joined to `spring.log`. Reading UTF-8 as Latin-1 accounts for the parent's two characters in place of `é`.

Falsifier — The merged pattern is missing, retains a placeholder or differs from the intended path.

Alternative implementation — The merged pattern is missing, retains a placeholder or differs from the intended path.

Distinguishing public observation — Read the substituted pattern for directory `café`. Parent uses `cafÃ©` → merge uses `café`. Both end in `/spring.log` with normalized separators.

Independent control — U19.3 — ASCII path characters survive the properties byte encoding on both sides.

Independent control — U19.3

- **parent** · finite original JVM · matched. {"return": "pattern=<root>/caf\\u00C3\\u00A9/spring.log / intended=false / latin1Misreading=true"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern=<root>/caf\\u00E9/spring.log / intended=true / latin1Misreading=false"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)

### Variation · U19.2

Parent returns the path decoded as Latin-1 from its UTF-8 bytes → merge preserves both characters and `/spring.log`.

Change only the directory component to `日志`, creating it under the same root.

Neither character belongs to Latin-1. Compare the directory component to the original Java string.

Falsifier — The merged pattern contains replacement characters, escaped text or a different directory.

Alternative implementation — The merged pattern contains replacement characters, escaped text or a different directory.

Distinguishing public observation — Change only the directory component to `日志`, creating it under the same root. Parent returns the path decoded as Latin-1 from its UTF-8 bytes → merge preserves both characters and `/spring.log`.

Independent control — U19.3 — ASCII path characters survive the properties byte encoding on both sides.

Independent control — U19.3

- **parent** · finite original JVM · matched. {"return": "pattern=<root>/\\u00E6\\u0097\\u00A5\\u00E5\\u00BF\\u0097/spring.log / intended=false / latin1Misreading=true"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern=<root>/\\u65E5\\u5FD7/spring.log / intended=true / latin1Misreading=false"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)

### Control · U19.3

Both produce the normalized path ending `/cafe/spring.log`.

Use directory `cafe` with the same configuration.

ASCII path characters survive the properties byte encoding on both sides.

Falsifier — Either revision changes the path or fails to substitute.

Alternative implementation — Either revision changes the path or fails to substitute.

Distinguishing public observation — Use directory `cafe` with the same configuration. Both produce the normalized path ending `/cafe/spring.log`.

Independent control — ASCII path characters survive the properties byte encoding on both sides.

Independent control — U19.3

- **parent** · finite original JVM · matched. {"return": "pattern=<root>/cafe/spring.log / intended=true / latin1Misreading=true"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern=<root>/cafe/spring.log / intended=true / latin1Misreading=true"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)

### Challenge · U19.4

Parent should fail to open the misdirected path and leave the intended file absent → merge should write `probe-31` in the requested `spring.log`.

After reading the `café` pattern, create a default JUL `FileHandler`, publish an INFO `LogRecord` containing `probe-31`, close it and inspect the intended file. Leave the misdecoded directory absent.

A handler consumes the installed pattern. A direct read at the originally chosen path checks the actual destination.

Falsifier — The merged configuration looks correct yet no record reaches that file.

Alternative implementation — The property could read back correctly from the manager while a handler still opens another path, or none. Only a record written through a handler and read at the chosen path shows where logging goes.

Distinguishing public observation — Read the installed pattern from the JDK’s LogManager and compare it, as an exact string, with the chosen directory joined to spring.log and with the JDK’s own ISO-8859-1 reading of that path’s UTF-8 bytes. For the handler rows read the file at the path originally chosen.

Independent control — U19.3 — ASCII path characters survive the properties byte encoding on both sides.

Independent control — U19.3

- **parent** · finite original JVM · matched. {"return": "pattern=<root>/caf\\u00C3\\u00A9/spring.log / intended=false / latin1Misreading=true / open threw java.nio.file.NoSuchFileException cause=null file=<root>/caf\\u00C3\\u00A9/spring.log.lck / intendedFile=absent / misdecodedDirectory=absent", "files": {"u19/café/spring.log": null, "u19/cafÃ©/spring.log": null}} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern=<root>/caf\\u00E9/spring.log / intended=true / latin1Misreading=false / opened, published 1 record, closed / intendedFile=present text=probe-31\\u000A / misdecodedDirectory=absent", "files": {"u19/café/spring.log": "5776d22db89b628de19a2be46b3b62c7180857f85a8b98d279d887f315d3ae5c", "u19/cafÃ©/spring.log": null}} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)

### Challenge · U19.5

Parent: none of the 1,086 patterns is the intended path and every one is its ISO-8859-1 misreading → merge: all 1,086 are the intended path, so all 1,111,936 code points are kept.

For every Unicode scalar value from U+0080 to U+10FFFF, 1,024 to a directory name (1,086 names, 1,111,936 code points), set `logging.file.path` to that name under the root, start a new `JavaLoggingSystem` on the same template and read the pattern. No directory is created.

Every code point above U+007F takes two to four bytes in UTF-8, and a reader of single bytes sees each byte as a character of its own. An escaped properties value carries any UTF-16 unit.

Falsifier — A count differs: a name the merge alters, or one the parent keeps.

Alternative implementation — The repair could hold for the two examples and fail elsewhere: for the characters ISO-8859-1 itself contains, which could be written without an escape, or for supplementary characters, which take two.

Distinguishing public observation — For every Unicode scalar value from U+0080 to U+10FFFF, 1,024 to a directory name (1,086 names, 1,111,936 code points), set `logging.file.path` to that name under the root, start a new `JavaLoggingSystem` on the same template and read the pattern. No directory is created. Parent: none of the 1,086 patterns is the intended path and every one is its ISO-8859-1 misreading → merge: all 1,086 are the intended path, so all 1,111,936 code points are kept.

Independent control — U19.3 — ASCII path characters survive the properties byte encoding on both sides.

Independent control — U19.3

- **parent** · finite original JVM · matched. {"return": "names=1086 codePoints=1111936 / asIntended=0 codePointsKept=0 / asLatin1Misreading=1086 / other=0 / firstLost=U+0080"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)
- **fix** · finite original JVM · matched. {"return": "names=1086 codePoints=1111936 / asIntended=1086 codePointsKept=1111936 / asLatin1Misreading=0 / other=0 / firstLost=none"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)

### Variation · U19.6

Parent: the root has a console handler alone and the directory stays empty → merge: the root has a file handler and a console handler, and `spring.log.0` holds one line with `probe-32`.

Give no configuration location, so that Boot’s packaged `logging-file.properties` is used with directory `café`. Log `probe-32` at INFO through `Logger.getLogger("brief.u19")`, run the shutdown handler and list the directory.

This is the configuration an application gets by setting `logging.file.path` and nothing else. The packaged template keeps ten files, so the JDK appends a generation number to the name.

Falsifier — The merge writes no file there, or the parent does.

Alternative implementation — The two-line template of the scenario is the caller’s own. The packaged template has more keys, comments and a handler list, and the repair rewrites all of it: it could install the path and lose the handlers.

Distinguishing public observation — Give no configuration location, so that Boot’s packaged `logging-file.properties` is used with directory `café`. Log `probe-32` at INFO through `Logger.getLogger("brief.u19")`, run the shutdown handler and list the directory. Parent: the root has a console handler alone and the directory stays empty → merge: the root has a file handler and a console handler, and `spring.log.0` holds one line with `probe-32`.

Independent control — U19.3 — ASCII path characters survive the properties byte encoding on both sides.

Independent control — U19.3

- **parent** · finite original JVM · matched. {"return": "pattern=<root>/caf\\u00C3\\u00A9/spring.log / intended=false / latin1Misreading=true / rootHandlers=[java.util.logging.ConsoleHandler] / filesInIntendedDirectory=[] probeLines=0 / misdecodedDirectory=absent", "files": {"u19/café/spring.log.0": null, "u19/cafÃ©/spring.log.0": null}} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern=<root>/caf\\u00E9/spring.log / intended=true / latin1Misreading=false / rootHandlers=[java.util.logging.FileHandler, java.util.logging.ConsoleHandler] / filesInIntendedDirectory=[spring.log.0] probeLines=1 / misdecodedDirectory=absent", "files": {"u19/cafÃ©/spring.log.0": null}} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json)

## Preservation and coverage

Registered controls include U19.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 37.3 minutes after submission.

[`20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa` job specification](../../../../../jobs/2026/12/21/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa.json)

[Execution record and original classpath](runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/execution.json)

examples/624-boot-jul-paused-context/caller/PublicCaller.java (as of c679a48e3aac), the JUL fixture the brief names, checks a Logback appender. Here that check is a read of the configured path, compared as an exact string (EW-2). No observation or verdict of that example is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a33519, SHA-256 b68e670b1c15): it writes every character outside printable ASCII as its code unit. JulState.java is new in this registration and byte-identical in U16, U17, U18 and U19: it reads the JUL root and the system properties before a history and puts them back after its last observation (EW-2 of the brief). The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
