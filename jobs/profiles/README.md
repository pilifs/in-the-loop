# Build profiles

One file a repository, `OWNER/REPO.json` in lower case (`itl-build-profile/v1`): what earlier setups learned about
building that project offline, so that the next setup of it starts from here and not from a withheld log
(VF-097 item 11, 2026-12-01). [`../template.py`](../template.py) reads a profile when `python3 jobs/setup.py expand`
writes a case from the task template, and [`../case_task.py`](../case_task.py) applies its settings in the step.

| Key | What it says |
|---|---|
| `tool`, `jdk` | the build tool, and the feature version of the JDK it runs on, where the pin's own tree does not say |
| `layout` | where the project's sources are when they are not under `src/main/java` and `src/test/java`: `main` and `test`, each an expression over a changed file's path with two groups (the module's folder, the class's path), optionally `names` (an expression a test class's simple name matches, where the project's are not named as Surefire's defaults take them: a Spock `*Spec`), and the `reason` |
| `toolchains` | JDK feature versions the build selects beside the ones the template reads from the pin (a Maven `jdkToolchain` or toolchains plugin, Gradle's daemon JVM criteria, and the toolchain the build's own logic names in the build script of `buildSrc` or of a build the settings include) |
| `repositories` | repositories the project's own build resolves from, asked after the request's `resolveFrom` |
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

To add one: put the setting in with its reason and where you saw it, in the same commit as the setup record that
shows the withheld receipt it answers. `python3 jobs/setup.py expand REQUEST` refuses a profile that states no reason.
A setting that turns out wrong is taken out with a commit that says why, like any other change.

**A setting that made a task ready belongs here, not in the case.** A case's own `set` is where a setup first tries
a setting. `python3 jobs/setup.py record REQUEST` flags each one that no profile holds, and a resolution that needed
more memory than its task states, until this folder holds it: the fast-follow setup of 2026-12-03 made Caffeine,
Spring Boot and Micronaut Core ready with settings that stayed in three cases' requests, and the next setup of each
would have found them again from a withheld log.
