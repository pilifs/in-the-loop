# Proof Workflow review

Identify the Lang provider selected by a downstream Maven consumer of the original Imaging package, with and without consumer version management. Exercise that provider through Imaging’s filename check.

**Primary intent — covered.** The comparison covers the two registered consumer profiles and two filenames on the locked JVM. Compatibility for other Imaging calls, filenames, consumer graphs or JVMs remains open.

| Subject | Registered method |
|---|---|
| ci-build | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `ebe0572d828c`.** The original JVM observation was `{"return": "resolved=org.apache.commons:commons-lang3:3.20.0,providers=[org.apache.commons:commons-lang3:3.20.0],loaded=org.apache.commons:commons-lang3:3.20.0"}`.

**Landed revision `cb880244831a`.** The original JVM observation was `{"return": "resolved=org.apache.commons:commons-lang3:3.21.0,providers=[org.apache.commons:commons-lang3:3.21.0],loaded=org.apache.commons:commons-lang3:3.21.0"}`.

[Landed comparison](https://github.com/apache/commons-imaging/compare/ebe0572d828c9129869ec9d8b12e326cf4701681...cb880244831a5a1dc11144b5002993050aad01f2) · [Submitted PR](https://github.com/apache/commons-imaging/pull/558) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · 558.1

The consumer selects and loads commons-lang3 3.20.0 on the parent and 3.21.0 on the merge, with one provider on each side.

Resolve the runtime of a minimal consumer of the original Imaging artifact with the manage-lang profile off. Look up org.apache.commons.lang3.StringUtils.

Maven propagates the direct default-compile Lang dependency. Match the actual defining code source against the resolved component digest.

Falsifier — A different resolved version, missing or duplicate resource, loading error or code source outside the selected artifact.

Independent control — 558.3

- **parent** · finite original JVM · matched. {"return": "resolved=org.apache.commons:commons-lang3:3.20.0,providers=[org.apache.commons:commons-lang3:3.20.0],loaded=org.apache.commons:commons-lang3:3.20.0"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)
- **fix** · finite original JVM · matched. {"return": "resolved=org.apache.commons:commons-lang3:3.21.0,providers=[org.apache.commons:commons-lang3:3.21.0],loaded=org.apache.commons:commons-lang3:3.21.0"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)

### Variation · 558.2

Both consumer builds select and load commons-lang3 3.20.0 with exactly one provider.

Change only the activation of the consumer profile manage-lang to on. It sets commons-lang3 to 3.20.0 in dependencyManagement. Repeat the same graph, ordered StringUtils resource and defining-class checks.

Consumer dependency management governs the version selected for a transitive dependency without adding a dependency edge.

Falsifier — Any other selected or loaded version, missing or duplicate resource, failed load or mismatched defining digest.

Independent control — 558.3

- **parent** · finite original JVM · matched. {"return": "resolved=org.apache.commons:commons-lang3:3.20.0,providers=[org.apache.commons:commons-lang3:3.20.0],loaded=org.apache.commons:commons-lang3:3.20.0"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)
- **fix** · finite original JVM · matched. {"return": "resolved=org.apache.commons:commons-lang3:3.20.0,providers=[org.apache.commons:commons-lang3:3.20.0],loaded=org.apache.commons:commons-lang3:3.20.0"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)

### Control · 558.3

Both revisions deliver and load exactly one commons-io:commons-io:2.22.0 provider.

Resolve the same baseline consumer runtime and look up org.apache.commons.io.IOUtils.

Both pinned POMs independently declare this unchanged compile dependency. The resolved coordinate and the class origin must agree.

Falsifier — IO missing, another version, duplicate IOUtils resources, failed load or different code-source digest.

Independent control — 558.3

- **parent** · finite original JVM · matched. {"return": "resolved=commons-io:commons-io:2.22.0,providers=[commons-io:commons-io:2.22.0],loaded=commons-io:commons-io:2.22.0"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)
- **fix** · finite original JVM · matched. {"return": "resolved=commons-io:commons-io:2.22.0,providers=[commons-io:commons-io:2.22.0],loaded=commons-io:commons-io:2.22.0"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)

### Challenge · 558.4

Both original main JARs return true using their selected Lang providers.

Use the baseline consumer loader to invoke the public static Imaging.hasImageFileExtension(String) on sample.PnG. Bind Imaging and StringUtils to the recorded JARs.

PNG is registered with extension png. The String overload calls StringUtils.toRootLowerCase on the way to checking the extension. This tests actual linkage and the documented answer for a supported filename.

Falsifier — A false return, exception or linkage error on either identified deployment.

Independent control — 558.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)

### Remaining defect · 558.5

Both pins are predicted to return true. The documented extension criterion calls for false.

Repeat the String overload on sample.notpng in each identified baseline runtime.

The final extension is notpng. The registered PNG extension is png. Both original sources lowercase the full name through Lang and test its undotted suffix. The positive observation on sample.PnG checks that a valid PNG name works on the same deployment.

Falsifier — A false return on the merge refutes the predicted surviving false positive. A parent result other than true refutes the predicted persistence.

Independent control — 558.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/observations.json)

## Preservation and coverage

Registered controls include 558.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

3 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 1006.3 minutes after submission.

Earlier stop in `20261203-224538-pr-commons-imaging-5-review-56f79a12`. [Errno 2] No such file or directory: '/tmp/project-proof-ec6dye3d/jars/fix/commons-imaging-1.0.0-alpha7-SNAPSHOT.jar'

[`20261203-224538-pr-commons-imaging-5-review-56f79a12` job specification](../../../../../jobs/2026/12/03/20261203-224538-pr-commons-imaging-5-review-56f79a12.json)

[`20261203-224538-pr-commons-imaging-5-review-b62a3b63` job specification](../../../../../jobs/2026/12/03/20261203-224538-pr-commons-imaging-5-review-b62a3b63.json)

[`20261203-224538-pr-commons-imaging-5-review-7ef17716` job specification](../../../../../jobs/2026/12/03/20261203-224538-pr-commons-imaging-5-review-7ef17716.json)

[Execution record and original classpath](runs/20261203-224538-pr-commons-imaging-5-review-7ef17716/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
