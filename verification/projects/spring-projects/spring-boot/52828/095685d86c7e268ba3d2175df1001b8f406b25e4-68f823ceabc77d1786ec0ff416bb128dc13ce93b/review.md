# Proof Workflow review

Spring Boot #52828 · Parse Docker repository separators consistently

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U43.1 to U43.4 are the brief’s. Rows U43.5 to U43.7 were added by this run and registered with them, before any measurement. The observations are of `ImageReference.of(String)` in the two pinned archives of buildpack/spring-boot-buildpack-platform and of core/spring-boot-docker-compose (4.0.11-SNAPSHOT) with Spring Framework 7.0.11 on Temurin 25.0.5+8. The class path is the runtime scope of the first module followed by that of the second, each as setup recorded it (its J2), so both parsers run in one JVM and each changed `Regex` class loads from its own module’s jar. The two types are named with their packages in the caller. A failed parse is recorded by its exception type; the message, which differs between the two modules and repeats the input, is not compared. U43.7 uses `ImageReference.forJarFile`, which the buildpack module alone has. No registry and no Docker daemon is contacted. Digests, upper-case names, a separator at the start or end of a name and the callers of the two parsers inside Boot are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `095685d86c7e`.** The original JVM observation was `{"return": "buildpack: throws java.lang.IllegalArgumentException; compose: throws java.lang.IllegalArgumentException"}`.

**Landed revision `68f823ceabc7`.** The original JVM observation was `{"return": "buildpack: docker.io/team/my---app:1.0 (domain docker.io, name team/my---app, tag 1.0, digest null); compose: docker.io/team/my---app:1.0 (domain docker.io, name team/my---app, tag 1.0, digest null)"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/095685d86c7e268ba3d2175df1001b8f406b25e4...68f823ceabc77d1786ec0ff416bb128dc13ce93b) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52828) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U43.1

Both go from `IllegalArgumentException` to the canonical form for `my---app`.

Parse `team/my---app:1.0` with both parsers.

The distribution grammar allows a nonempty run of hyphens between alphanumeric segments.

Falsifier — Either parser rejects three hyphens on the merge or changes the repository name.

Alternative implementation — Either parser rejects three hyphens on the merge or changes the repository name.

Distinguishing public observation — Parse `team/my---app:1.0` with both parsers. Both go from `IllegalArgumentException` to the canonical form for `my---app`.

Independent control — U43.3 — A double underscore is specifically allowed as one separator.

Independent control — U43.3

- **parent** · finite original JVM · matched. {"return": "buildpack: throws java.lang.IllegalArgumentException; compose: throws java.lang.IllegalArgumentException"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)
- **fix** · finite original JVM · matched. {"return": "buildpack: docker.io/team/my---app:1.0 (domain docker.io, name team/my---app, tag 1.0, digest null); compose: docker.io/team/my---app:1.0 (domain docker.io, name team/my---app, tag 1.0, digest null)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)

### Variation · U43.2

Both go from the canonical form for `my..app` to `IllegalArgumentException`.

Change only the separator from `---` to `..`, giving `team/my..app:1.0`.

A dot must separate nonempty segments. Two consecutive dots leave one empty.

Falsifier — Either merged parser accepts or silently normalizes the doubled dot.

Alternative implementation — Either merged parser accepts or silently normalizes the doubled dot.

Distinguishing public observation — Change only the separator from `---` to `..`, giving `team/my..app:1.0`. Both go from the canonical form for `my..app` to `IllegalArgumentException`.

Independent control — U43.3 — A double underscore is specifically allowed as one separator.

Independent control — U43.3

- **parent** · finite original JVM · matched. {"return": "buildpack: docker.io/team/my..app:1.0 (domain docker.io, name team/my..app, tag 1.0, digest null); compose: docker.io/team/my..app:1.0 (domain docker.io, name team/my..app, tag 1.0, digest null)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)
- **fix** · finite original JVM · matched. {"return": "buildpack: throws java.lang.IllegalArgumentException; compose: throws java.lang.IllegalArgumentException"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)

### Control · U43.3

Both revisions of both parsers return the canonical form for `my__app`.

Parse `team/my__app:1.0`.

A double underscore is specifically allowed as one separator.

Falsifier — Rejection or collapse to a single underscore by either parser.

Alternative implementation — Rejection or collapse to a single underscore by either parser.

Distinguishing public observation — Parse `team/my__app:1.0`. Both revisions of both parsers return the canonical form for `my__app`.

Independent control — A double underscore is specifically allowed as one separator.

Independent control — U43.3

- **parent** · finite original JVM · matched. {"return": "buildpack: docker.io/team/my__app:1.0 (domain docker.io, name team/my__app, tag 1.0, digest null); compose: docker.io/team/my__app:1.0 (domain docker.io, name team/my__app, tag 1.0, digest null)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)
- **fix** · finite original JVM · matched. {"return": "buildpack: docker.io/team/my__app:1.0 (domain docker.io, name team/my__app, tag 1.0, digest null); compose: docker.io/team/my__app:1.0 (domain docker.io, name team/my__app, tag 1.0, digest null)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)

### Challenge · U43.4

Before, both initial parses throw `IllegalArgumentException`. After, both directions preserve the full input and `(registry.example:5000, team/my---app, 1.0, null)`.

Parse `registry.example:5000/team/my---app:1.0`. Feed each successful rendering to the other parser and read all fields again.

The port belongs to the registry and the last colon introduces the tag. Neither changes the repository grammar.

Falsifier — The port is lost, parsed as a tag, or the two parsers cannot consume each other’s output.

Alternative implementation — Both parsers could accept the hyphens and still disagree once a registry with a port is in front: the port could be taken for the tag, or one parser could render a name the other cannot read. Two parsers that agree with each other could also both be wrong, so the four fields are compared with the input and not with each other.

Distinguishing public observation — Parse `registry.example:5000/team/my---app:1.0` with both parsers, hand what each one renders to the other parser, and read `toString()`, `getDomain()`, `getName()`, `getTag()` and `getDigest()` of all four results.

Independent control — U43.3 — A double underscore is specifically allowed as one separator.

Independent control — U43.3

- **parent** · finite original JVM · matched. {"return": "buildpack: throws java.lang.IllegalArgumentException; compose: throws java.lang.IllegalArgumentException; compose reading the buildpack rendering: nothing to read; buildpack reading the compose rendering: nothing to read"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)
- **fix** · finite original JVM · matched. {"return": "buildpack: registry.example:5000/team/my---app:1.0 (domain registry.example:5000, name team/my---app, tag 1.0, digest null); compose: registry.example:5000/team/my---app:1.0 (domain registry.example:5000, name team/my---app, tag 1.0, digest null); compose reading the buildpack rendering: registry.example:5000/team/my---app:1.0 (domain registry.example:5000, name team/my---app, tag 1.0, digest null); buildpack reading the compose rendering: registry.example:5000/team/my---app:1.0 (domain registry.example:5000, name team/my---app, tag 1.0, digest null)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)

### Variation · U43.5

Both go from the canonical form for `my._app` → `IllegalArgumentException`.

Change only the separator to `._`, giving `team/my._app:1.0`.

The distribution grammar takes one separator between two segments: a dot, one or two underscores, or a run of hyphens. A dot followed by an underscore is two separators with nothing between them.

Falsifier — Either merged parser accepts the mixed pair, or the parent already refuses it.

Alternative implementation — The merge could refuse a doubled dot alone and go on accepting two separator characters of different kinds, as the parent’s rule of one or two characters did.

Distinguishing public observation — Change only the separator to `._`, giving `team/my._app:1.0`. Both go from the canonical form for `my._app` → `IllegalArgumentException`.

Independent control — U43.3 — A double underscore is specifically allowed as one separator.

Independent control — U43.3

- **parent** · finite original JVM · matched. {"return": "buildpack: docker.io/team/my._app:1.0 (domain docker.io, name team/my._app, tag 1.0, digest null); compose: docker.io/team/my._app:1.0 (domain docker.io, name team/my._app, tag 1.0, digest null)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)
- **fix** · finite original JVM · matched. {"return": "buildpack: throws java.lang.IllegalArgumentException; compose: throws java.lang.IllegalArgumentException"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)

### Variation · U43.6

Both revisions of both parsers return the canonical form for `my--app`.

Change only the separator to two hyphens, giving `team/my--app:1.0`.

Two hyphens are a run of hyphens, and the parent’s rule of one or two separator characters already admitted them. Its limit was a count, which three hyphens exceeded.

Falsifier — Either revision of either parser refuses two hyphens.

Alternative implementation — The parent could have refused every repeated hyphen, so that the merge would change two hyphens as well as three. This row places the parent’s limit between two and three.

Distinguishing public observation — Change only the separator to two hyphens, giving `team/my--app:1.0`. Both revisions of both parsers return the canonical form for `my--app`.

Independent control — U43.3 — A double underscore is specifically allowed as one separator.

Independent control — U43.3

- **parent** · finite original JVM · matched. {"return": "buildpack: docker.io/team/my--app:1.0 (domain docker.io, name team/my--app, tag 1.0, digest null); compose: docker.io/team/my--app:1.0 (domain docker.io, name team/my--app, tag 1.0, digest null)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)
- **fix** · finite original JVM · matched. {"return": "buildpack: docker.io/team/my--app:1.0 (domain docker.io, name team/my--app, tag 1.0, digest null); compose: docker.io/team/my--app:1.0 (domain docker.io, name team/my--app, tag 1.0, digest null)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)

### Variation · U43.7

`IllegalArgumentException` → `docker.io/library/my---app:1.0` with fields `(docker.io, library/my---app, 1.0, null)`.

Ask the buildpack module for the reference of a jar file named `my---app-1.0.jar` with `ImageReference.forJarFile`.

The method takes the name in front of the version from the file name and parses it with the same path grammar, through `ImageName.of`. A project named `my---app` reaches the parser this way without anyone writing an image name.

Falsifier — The merge refuses the file name, or the parent accepts it.

Alternative implementation — The change could reach `ImageReference.of(String)` alone. The buildpack module parses names at a second public entry, which the Compose module does not have.

Distinguishing public observation — Ask the buildpack module for the reference of a jar file named `my---app-1.0.jar` with `ImageReference.forJarFile`. `IllegalArgumentException` → `docker.io/library/my---app:1.0` with fields `(docker.io, library/my---app, 1.0, null)`.

Independent control — U43.3 — A double underscore is specifically allowed as one separator.

Independent control — U43.3

- **parent** · finite original JVM · matched. {"return": "buildpack forJarFile: throws java.lang.IllegalArgumentException"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)
- **fix** · finite original JVM · matched. {"return": "buildpack forJarFile: docker.io/library/my---app:1.0 (domain docker.io, name library/my---app, tag 1.0, digest null)"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json)

## Preservation and coverage

Registered controls include U43.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.1 minutes after submission.

[`20261222-101238-boot-u41-u45-resourc-u43-946abdcd` job specification](../../../../../jobs/2026/12/22/20261222-101238-boot-u41-u45-resourc-u43-946abdcd.json)

[Execution record and original classpath](runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/execution.json)

examples/647-boot-buildpack-cache-selection (as of c998f984f008), the fixture the brief names, holds the record of a comparison of the buildpack builder against a recording Docker API and no caller source of its own. What is taken from it is the wiring: the buildpack platform module on the class path with its own dependencies and no Docker daemon. The Compose module is added as a second consumer. No file, observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and bytes as hex. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
