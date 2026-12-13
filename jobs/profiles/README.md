# Build profiles

One file a repository, `OWNER/REPO.json` in lower case (`itl-build-profile/v1`): what earlier setups learned about
building that project offline, so that the next setup of it starts from here and not from a withheld log
(VF-097 item 11, 2026-12-01). [`../template.py`](../template.py) reads a profile when `python3 jobs/setup.py expand`
writes a case from the task template, and [`../case_task.py`](../case_task.py) applies its settings in the step.

| Key | What it says |
|---|---|
| `tool`, `jdk` | the build tool, and the feature version of the JDK it runs on, where the pin's own tree does not say |
| `base`, `defaultTests` | Build subdirectory and test selectors used when a change has no landed test. |
| `buildOnlyTasks`, `testTasks`, `failsafe` | Gradle tasks for build-only or test execution and Maven integration tests. |
| `keepMavenPlugins`, `pluginReports` | Maven checks that must run and their output globs. |
| `attachedClassifiers`, `classpathScopes`, `inspectConfigurations` | Additional attached JARs, Maven scopes and named or detached Gradle configurations. |
| `jdkRules` | Ordered rules with a `when` object and `jdk`. A case’s explicit JDK wins. Conditions can use `pomMatches`, `gradleMatches`, `branchMatches` and `jdkFeature`. Supply `branch` when branch selection matters. |
| `rebuildResources` | CPU, memory and duration overrides for a reconstruction. |
| `layout` | where the project's sources are when they are not under `src/main/java` and `src/test/java`: `main` and `test`, each an expression over a changed file's path with two groups (the module's folder, the class's path), optionally `names` (an expression a test class's simple name matches, where the project's are not named as Surefire's defaults take them: a Spock `*Spec`), and the `reason` |
| `toolchains` | JDK feature versions the build selects beside the ones the template reads from the pin (a Maven `jdkToolchain` or toolchains plugin, Gradle's daemon JVM criteria, and the toolchain the build's own logic names in the build script of `buildSrc` or of a build the settings include) |
| `repositories` | repositories the project's own build resolves from, asked after the request's `resolveFrom` |
| `content` | what one of the `repositories` holds, as the build's own content filter says it, each `{"repository", "groups"}` with its reason, `seenAt` and judgment: a group stands for itself and the groups under it, `group:artifact` for one module. The door asks that repository for those paths alone, as the build would: a door stands for all of a build's repositories at once, and would otherwise ask each of them for everything. `"absent": [403]` lists the 4xx statuses the repository answers for a file it lacks (a bucket that may not be listed says 403), which the door then reads as *not here* and not as a repository that could not be asked |
| `ivy` | the Ivy repositories the build names and a door may ask, each `{"url"}` with its reason, `seenAt` and judgment: an Ivy repository lays its files by its own pattern, so the door asks that one repository for its paths, and one nobody named withholds the resolution (`unnamed-repository`) |
| `pins` | files a repository of the build serves with no checksum beside them, each `{"path"` (the repository's path of the file) or `"url"` (an Ivy repository's file), `"sha256"` or `"sha512"}` with its reason, `seenAt` and judgment: the door takes such a file by this digest and by no other bytes. Take the digest from the project itself where it states one (Gradle's `gradle/verification-metadata.xml` does for every file its build verifies; the reason then names the file and the entry), since the project then vouches for the bytes. Otherwise it is the one a withheld receipt states for the file as it arrived (`unvouched`), a pin on first receipt, and the judgment says that nothing else stands behind it |
| `resources`, `timeout` | what a task of this project needs to run, where it is not the template's default: `cpus`, `memory`, `duration`, and a `memoryLimit` where the default cap (one and a half times the estimate) killed a run. With a `memoryLimit` it says `reason`, `seenAt` and `judgment`, like a setting. The resolution job and the task's own job both take it |
| `prepared` | files a task of the build fetches by itself, outside dependency resolution: each with an `id`, the `url` the task opens (https; `{version}` where it states one), `from` where the file is fetched when that is another address of it (a source the machine allows), `version` (`{"path", "pattern"}`: the file of the pinned tree and the expression whose one group is the version), how the step gives it to the build (`"serve": true`: answered on loopback at `url`; `at`: paths of the work tree it is laid at), `sha256` by version where known, and `reason`, `seenAt`, `judgment` |
| `settings` | what a step is given, one decision each |

A setting has an `id`, what it sets (`set`: `mavenFlags`, `gradleFlags`, `alsoModules`, `prepare`, `env`, `gradleTmp`,
`agentPreload`, `sourceTemplate`, `sourceDependencies`, `javacRelease`, `gradleProject`), the `reason`, the revisions
it was `seenAt`, and the `judgment` call that introduced it (which setup, which number). One that holds only for
some pins says so with `when` (`pathExists`, `pathAbsent`), and the step applies it where the checked-out tree meets
the condition; the record of each step lists what was applied. `gradleProject` says how the build names its
projects where that is not by their folders: a name with `{folder}`, or `{"name", "plainPrefixes"}` for the folders
that keep theirs. A setting with `"when": {"withoutPrepared": [ID]}` is a prepared file's recorded alternative
(leaving the task that fetches it out): it applies only to a case that says it goes without the file.

**A setting does not turn the project's own verification off or edit its build to get past a door.** A flag that
turns Gradle's dependency verification or Maven's checksum policy off, and a `prepare` that changes a file of the
pin, are recorded by the step as facts of the build that ran, and the review that uses the setup repeats them
(*Setup conditions*). Until 2026-12-03 Gradle's profile ran its build with `--dependency-verification=off`, because
a door staged no signature, and gRPC's deleted a line of `settings.gradle`, because r8's repository serves no
checksum: `ivy`, `pins` and the door's staging of signatures answer those, and both settings are gone.

Setup phases leave `jobs/` unchanged. Save a JSON list of complete candidate profiles as `profile-proposal.json`
beside a new request or beside the reassessment’s comparison for a reused request. Include reasons, revisions
and judgments. `setup.py check` checks the proposal with `template.profile_problems`. The product phase reviews
the evidence and promotes accepted profiles here. `python3 jobs/setup.py expand REQUEST` refuses a profile that states no reason.
A setting that turns out wrong is taken out with a commit that says why, like any other change.

**A setting that made a task ready belongs here, not in the case.** A case's own `set` is where a setup first tries
a setting. `python3 jobs/setup.py record REQUEST` flags each one that no profile holds, and a resolution that needed
more memory than its task states, until this folder holds it: the fast-follow setup of 2026-12-03 made Caffeine,
Spring Boot and Micronaut Core ready with settings that stayed in three cases' requests, and the next setup of each
would have found them again from a withheld log.

An `inputRepositories` entry names the canonical forge repository, the coordinates it supplies, and the setup evidence for that mapping. Expansion reports the current machine approval separately. The existing source-grant command owns approval.
