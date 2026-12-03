# Build profiles

One file a repository, `OWNER/REPO.json` in lower case (`itl-build-profile/v1`): what earlier setups learned about
building that project offline, so that the next setup of it starts from here and not from a withheld log
(VF-097 item 11, 2026-12-01). [`../template.py`](../template.py) reads a profile when `python3 jobs/setup.py expand`
writes a case from the task template, and [`../case_task.py`](../case_task.py) applies its settings in the step.

| Key | What it says |
|---|---|
| `tool`, `jdk` | the build tool, and the feature version of the JDK it runs on, where the pin's own tree does not say |
| `layout` | where the project's sources are when they are not under `src/main/java` and `src/test/java`: `main` and `test`, each an expression over a changed file's path with two groups (the module's folder, the class's path), and the `reason` |
| `toolchains` | JDK feature versions the build selects beside the ones the template reads from the pin (a Maven `jdkToolchain` or toolchains plugin, Gradle's daemon JVM criteria, and the toolchain the build's own logic names in the build script of `buildSrc` or of a build the settings include) |
| `repositories` | repositories the project's own build resolves from, asked after the request's `resolveFrom` |
| `resources`, `timeout` | the estimate of a task of this project, where it is not the template's default |
| `settings` | what a step is given, one decision each |

A setting has an `id`, what it sets (`set`: `mavenFlags`, `gradleFlags`, `alsoModules`, `prepare`, `env`, `gradleTmp`,
`agentPreload`, `sourceTemplate`, `sourceDependencies`, `javacRelease`), the `reason`, the revisions it was `seenAt`,
and the `judgment` call that introduced it (which setup, which number). One that holds only for some pins says so
with `when` (`pathExists`, `pathAbsent`), and the step applies it where the checked-out tree meets the condition; the
record of each step lists what was applied.

To add one: put the setting in with its reason and where you saw it, in the same commit as the setup record that
shows the withheld receipt it answers. `python3 jobs/setup.py expand REQUEST` refuses a profile that states no reason.
A setting that turns out wrong is taken out with a commit that says why, like any other change.
