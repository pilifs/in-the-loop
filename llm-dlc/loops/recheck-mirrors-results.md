# The recheck of older proofs: pinned commits from a local mirror

PRF and pr-r · prf-4 · 27 December 2026 · starting revision `18af8170de80f5f021dbc31eb28c70978824aae3`

[The repair of 26 December](recheck-inputs-results.md) left 24 rows of the recheck of older proofs
([VF-055](../../verification/findings.md#vf-055-the-native-checker-chose-the-declaration-order-interface-default-accepting-a-result-the-jvm-refutes))
that can't run on declared inputs, because their preparation downloads. The user decided on 27 December: a pinned
commit comes from a local mirror, and the queue's rule stays that a job with declared inputs has no network. This
round builds that. 11 of the 24 rows can run now, 8 more once their mirror holds their commits, and
[5 still can't](#rows-that-still-cant-be-prepared).

No job was submitted, released or started in this round, and the checker was not asked: every run below put a
stand-in in its place. No stored answer and no example changed, and no source of the checker.

## What changed

- **The example tools** ([`runtime_upstream.py`](../../examples/tools/targets/runtime_upstream.py), `mirror` and
  `checkout`). With `TARGETS_GIT_MIRRORS` set to a folder, a pinned commit of a github.com repository is taken from
  the bare repository `NAME.git` there and from nowhere else. The mirror's own origin must be the repository that
  `target.json` names, and it must hold the commit and its recorded parent. The checkout still checks the commit's
  ID, which is the hash of its content, and records its tree. Anything missing is an `acquire` blocker with the
  reason. Without the variable nothing changes, the records included. A plan that allows no acquisition can take
  the commit from the mirror as well. The guide is
  [A pinned commit from a local mirror](../../examples/README.md#a-pinned-commit-from-a-local-mirror).
- **The records** ([`runtime.py`](../../examples/tools/targets/runtime.py)). [Where the mirror is
  named](#where-a-record-names-the-mirror) is its own section below.
- **The jobs.** A row that `inputs.json` lists under `mirrors` names a second readiness,
  `5161bcdbb9e40ed6447f3dee2444a16b56d302cb506b57e9d2ec6cc8ab9fb667`, which reads the folder
  `~/.cache/in-the-loop/git-mirrors` as it is, and sets the variable. The folder has no digest: a mirror grows when
  it is fetched, and the commit's ID is what pins the bytes. Every other row's job is, to the byte, what it was.
- **Rows keep their revision.** `again.py manifest CREATED REV1 ROWS1 REV2 ROWS2` gives each row the revision named
  before it, so a row that was released earlier keeps its job.

## Which commits are in a mirror

Read from the mirrors on 27 December, with git told not to ask an origin for missing objects. A commit counts as
there when the mirror has it with every file of its tree, and its parent.

| Row | Project | Mirror | Commits |
|---|---|---|---|
| 105 | apache/commons-numbers | `commons-numbers.git` | both there. [The row still can't run](#rows-that-still-cant-be-prepared) |
| 310 | ThreeTen/threetenbp | `threetenbp.git` (shallow) | both there |
| 311, 313, 326 | apache/commons-lang | `commons-lang.git` | all six there |
| 315 | ThreeTen/threeten-extra | `threeten-extra.git` | both there |
| 316 | apache/commons-csv | `commons-csv.git` | both there |
| 319 | google/guava | `guava.git` | both there |
| 320 | apache/commons-collections | `commons-collections.git` | both there |
| 335, 336, 346 | google/guava | `guava.git` | the mutant's base `f06690fa3e87` is there |
| 285 | spring-projects/spring-boot | `spring-boot.git` | **missing** |
| 309, 328 | apache/commons-math | `commons-math.git` (shallow) | **missing** |
| 321 | jfree/jfreechart | `jfreechart.git` (shallow) | **missing** |
| 327 | JodaOrg/joda-time | none | **no mirror** |
| 329 | apache/commons-geometry | none | **no mirror** |
| 307-1, 307-2 | spring-projects/spring-security | `spring-security.git` (shallow) | **missing** |

### What is missing, with its source

Twelve commits of six projects, for eight rows. Nothing was fetched: filling a mirror is a setup job, and the user
decides on it.

| Source | Commit | Row |
|---|---|---|
| `https://github.com/spring-projects/spring-boot` | `0c8b382d42db22b92efcf47000d0ff9ef4971629` (tag v2.7.18, the mutant's base) | 285 |
| `https://github.com/apache/commons-math` | `dabf3a5beb9ab697d570154b9961078a8586c787` and its parent `4564adbf19ebc6da19befcc7dbef310a00b4de13` | 309 |
| `https://github.com/apache/commons-math` | `63a48705a496bf2506121dcddbd8cac2a78f877c` and its parent `a49e443c44766df45d254e13bea377d4133f5ee6` | 328 |
| `https://github.com/jfree/jfreechart` | `3b1283db18f530478ea8b71310d713014e7e126a` and its parent `f210e33d06f03354fb49b98d2b2282f8c9a89303` | 321 |
| `https://github.com/JodaOrg/joda-time` (no mirror yet) | `3a413d7844c22dc6ddd50bf5d0d55ff3589e47ac` and its parent `efce99164f0bbd2c70e7f9d71884a32473e02c6d` | 327 |
| `https://github.com/apache/commons-geometry` (no mirror yet) | `17833efe2b8f1b563e8c261a28d26af441a3778c` and its parent `f57f82bea38dcf8646edb3c7f5f70818281a4c77` | 329 |
| `https://github.com/spring-projects/spring-security` | `fe9e4549780e940c9cef7f2991e75e0b686fc5d1` and its parent `fb39d9c255196031a9622cfd197d1fb05fd96bb2` | 307-1, 307-2 |

A new mirror is `NAME.git` in the folder, with `remote.origin.url` set to the source as written here (`.git` at the
end is allowed). These eight rows already declare the mirrors, so they need no further change: `again.py ready`
says "ready" for each once its commits are there.

## What the check says

`again.py ready`, a row at a time in the job's kind of sandbox, without network and with the checker's stand-in:

| Rows | Result |
|---|---|
| 310, 311, 313, 315, 316, 319, 320, 326, 335, 336, 346 | ready: all 68 tasks reach the checker, each with the claim and the bytes of its stored answer |
| 285 | 3 of 4 tasks reach the checker. The mutant's task stops: "the local mirror spring-boot.git does not have commit 0c8b382d…" |
| 309, 321, 328, 307-1, 307-2 | no task reaches the checker: "the local mirror … does not have commit …" |
| 327, 329 | no task reaches the checker: "there is no local mirror joda-time.git", "… commons-geometry.git" |
| the other 84 rows and the two single jobs | as on 26 December: ready |

With these, 41 of the 48 rows of `older-example-proofs` can run, with 260 of its 299 tasks.

**The bytes are the same.** For each of the 68 tasks the check held the new record's claim key, revisions and the
SHA-256 of every prepared JAR against the stored answer's. A slice compiled from the mirror's checkout is the JAR
the stored answer names. The tool's own test compares a slice from a mirror with the same slice fetched the usual
way: same commit, tree, parent, compiled files and class.

## Where a record names the mirror

A job's work folder is thrown away, so what stays on the line has to say it.

| Record | What it says | Does it stay on the line? |
|---|---|---|
| `prepared.json` of a revision | `source.checkout.fetchedFrom` is `local-mirror:NAME.git`, `source.checkout.mirror` names the folder, its origin and the project (`of`), and `source.provenance` says "the local mirror NAME.git of URL" where a lock says "github.com". The same for what a mutant says of its base | only for 307-1 and 307-2, whose jobs now declare the two `prepared.json` of their task as outputs |
| a receipt's `records/verifier.json` | `scope.revisions.REVISION.checkout` with `fetchedFrom` and `mirror`, only for a commit from a mirror | in the example's receipts, when a receipt is kept |
| the recheck's report `results/NNN.json` | `tasks.TASK.mirrors.REVISION` with the same two fields, read from the new receipt. Beside the comparison, not part of it | **yes**, for every row of `older-example-proofs` |

The claim and its key are the same whichever way the commit came: the tool's test builds the claim record from a
mirror's preparation and from the usual one and finds them equal, and the check below held every one of the 68
tasks against its stored claim. No job has written these records yet. I read them from the tests and from the
preparations that the check ran.

## Rows that still can't be prepared

Five rows stay under `fetch` in `inputs.json`. Their jobs are written without inputs and would stop as portion 0
did, so they are in no portion.

| Row | What it needs | Source |
|---|---|---|
| 286-1 | `spring-context-5.3.19-sources.jar`, SHA-256 `31456456f7d914da42b25cced9b8619626b2f67d350061957a2e417afe20f7bf` (pinned in the example's lock) | `https://repo.maven.apache.org/maven2/org/springframework/spring-context/5.3.19/` |
| 287-1 | `spring-security-crypto-6.3.8-sources.jar`, SHA-256 `8bc56ad963a05a46309522502acd549674d13f4d32b560c840250d4a8ac092c3` (pinned in the lock) | `https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-crypto/6.3.8/` |
| 289-1 | `spring-security-web-5.6.4-sources.jar`, **no SHA-256 pinned** | `https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-web/5.6.4/` |
| 290-1 | `spring-security-config-5.8.5-sources.jar`, **no SHA-256 pinned** | `https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-config/5.8.5/` |
| 105 | a Maven build of the project with JDK 11: Maven, its plugins and the dependencies from Maven Central. Its two commits are in the mirror | `https://repo.maven.apache.org/maven2/` |

### One setup job for the four sources JARs

Described, not submitted. It goes through `/run-setup` as one request:

1. **A pin job** writes the input lock: the four URLs above, each with its SHA-256. Two are in the examples' locks
   already. For 289 and 290 the pin job records the SHA-256 of the file it reads, after it matched Maven Central's
   `.sha1`, as the examples' locks say the other JARs were pinned. In each case only one file is taken from the JAR,
   and the lock already holds its git blob (`DataBinder.java` `8ee5e43b…`, `BCrypt.java` `17292840…`,
   `RegexRequestMatcher.java` `a334afc7…`, `AbstractRequestMatcherRegistry.java` `0df4204d…`), which the script
   checks before it patches the file.
2. **One task job** fetches the four files by URL and hash into the cache of JARs
   (`~/.cache/in-the-loop/targets`), which the first readiness already reads. Nothing is built.
3. **Afterwards, a small change here:** `again.py jars` also lays the sources JAR by name, the two missing pins go
   into the locks of 289 and 290, and the four rows leave `fetch`. That is a later revision, and it changes no answer.

Row 105 is another kind: every other example on the upstream-build route has its build captured, 105 has not. It
needs a setup job that captures the build, with the network. That is not described further here.

## The revision of the recheck

This round changes two files of the example tools, `examples/tools/targets/runtime_upstream.py` and
`examples/tools/targets/runtime.py`, and one test file.

- **Portions that are running or done stay as they are.** Their rows are on `93f934a892f7`, and they keep that
  revision: name them after it, and the batch leaves their jobs alone. Tried with rows 197 and 312 against the
  queue: "48 already there with the same work".
- **Their answers are not touched by the change.** Without `TARGETS_GIT_MIRRORS` the changed code takes the path
  it took, and none of their jobs sets it. An answer is compared by its claim key and the bytes it was decided on.
- **The 84 rows need no new revision.** They can all go on running on `93f934a892f7`.
- **Only the mirror rows need the revision that has this round**, because `93f934a892f7` can't take a commit from
  a mirror. The checker's sources are the same: `lib/src`, `lib/Cargo.toml`, `lib/Cargo.lock`, `lib/build.rs` and
  `lib/benchmark` do not differ between the two. But `lib/tests/costs.json` does, and the runner keeps a build of
  the checker for each state of the folder `lib`. So the first mirror job builds the checker once more from the
  same sources, about five minutes, as row 312's job did in portion 0.

## Not seen by the check

- Nothing after a step's first call of the checker.
- That the queue hands two readinesses to one job. The runner's code lays each one a job names
  (`jobs/pipeline.py`, `lay_readiness`), and the dry run accepts such a job. No job with two has run. The first
  portion of mirror rows shows it, and its smallest row is 313 (four tasks, five minutes estimated).
- A mirror that is changed while a job reads it.
- A receipt or a report that names a mirror, written by a real job. The fields are tested, and no job has run.

## What ran, and what didn't

- **Ran:** the quick tests that the change reaches and the replays, on the round's head (the handoff names the
  run), and the check over all 108 rows and the two single jobs.
- **Not run:** no job of this round, no resolution, no checker run, no slow test and no proof-tier test.
