# The door against a real repository: results

The record of the run on [`in-the-loop-door-online-follow-up.md`](in-the-loop-door-online-follow-up.md) (queue
entry `in-the-loop-door-online-follow-up`, from 2026-11-29; Claude Opus 5.5, in the workspace
`foundation-domain-streams`). It follows the brief's four steps. The forecast below was written before any
request of this run left the machine, and nothing of the run is submitted until the watcher has approved it
(step 1).

## Where the work stands

| Step | State | What is in the repository |
|---|---|---|
| 1. The two requests and the forecast | **approved** by the watcher, 2026-11-29 01:25 UTC (below) | Case 1's two operations, case 2's setup request and its manifest (not submitted), the forecast as data ([`forecast.json`](../../verification/merged-pr-links/s01-s50/door-online/forecast.json)), the checker that holds a receipt to it ([`check.py`](../../verification/merged-pr-links/s01-s50/door-online/check.py)), and this page. One change to the product, so that case 2 is held to the brief's own stop rule (see *What changed before the run*) |
| 2. Case 1: S48's closure from Maven Central | **ready, as forecast to the request, no stop** (below, *The receipt*); the consumer failed before building on a temporary-folder rule of `replay.py`, fixed, and is submitted again | resolution `20261129-014547-resolve-48822672963f-build-and-read-the` (passed; the first admission's, `…011558…`, failed before any request, *The first admission*); the receipt `verification/readiness/receipts/48822672963f….json`; consumer `20261129-021203-read-s48-s-upstream-maven-plugin-wars-on` (pending; the first, `…011510…`, failed in 0.2 s). Case 1 again: its operation's record `verification/readiness/0c6971591623….json` and consumer `20261129-021211-look-at-the-view-of-s48-s-closure-resolv` (pending) |
| 3. Case 2: S16's released inputs from M4 | **submitted** with case 1 again, as the approval admits once `check.py case1` names no stop | batch `s16-online-pin`: pin job `20261129-010000-s16-online-pin-pin-9d6ac008` (offline, from this machine's mirror), then released-input job `20261129-010000-s16-online-pin-released-s16-579b49a8` (asks `repo.spring.io/milestone/` alone) |
| 4. The setup-as-a-tool page, VF-076, and what the forecast did not say | not started | |

## The approval (step 1)

The user delegated the approval of this forecast to the watcher (2026-11-28, in the brief). What the brief has the
watcher check, and where each is on this page:

| The watcher checks | Where |
|---|---|
| the hosts and addresses are the brief's, within the allowed sources | case 1: `repo.maven.apache.org` alone, for the repository `https://repo.maven.apache.org/maven2/` and the distribution at `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.13/apache-maven-3.9.13-bin.tar.gz` (the SHA-512 the operation already pinned); case 2: `repo.spring.io` alone. `python3 jobs/pipeline.py sources` lists both among the allowed sources and says no waiting job asks for another; `readiness.not_allowed` of each operation is empty |
| S16's paths are under `repo.spring.io/milestone/` | all eight are under `https://repo.spring.io/milestone/org/springframework/boot/` (`forecast.json`, `case2.files`); M3 and M2 are read from this machine |
| the counts are within the forecast | the tables below. Where this page's count differs from the brief's, it says why, and the reason is in the code |
| the stop rules are written into this page | *Stop and report* below, each with how the checker sees it |

What the watcher does not do (the brief): admit a request beyond this brief, allow a source, approve a stand-in or
raise a limit.

**The watcher's decision:** approved, 2026-11-29 01:25 UTC, by the watcher under the user's delegation (the brief's step 1). Checked against the brief:
- **Hosts:** case 1 asks `repo.maven.apache.org` alone (`s48-central.json` and `s48-central-again.json` name no other address), and case 2 asks `repo.spring.io` alone. Both are in `fetch_allow` (`jobs/pipeline.py sources`), and no waiting job asks for another source. The request's `github.com` URL only names the source: the pin job reads this machine's git mirror and has no network.
- **S16's paths:** all eight of `case2.files` are under `https://repo.spring.io/milestone/org/springframework/boot/`.
- **Counts:**
  - Case 1 is 523 requests, 240 files and the distribution (241 files, 20.4 MB). The brief forecast about 525 requests and 241 files under 21 MB, so it is within.
  - Case 2 is 20 requests, against the brief's at most 24.
  - Case 1 again is 42 requests, against the brief's "nothing". This page explains why from the code: not-found answers are not pooled. The requests are re-asks of paths Central does not have, to the same allowed host, with no file fetched. It is approved with its stop at 84; a file fetched from Central there is a stop.
- **Stop rules:** written above, under *Stop and report*, with the checker's thresholds (1,046 / 84 / 40).

Admitted: case 1, then case 1 again and case 2 once `check.py case1` names no stop. Not admitted: anything beyond these, a new source, a stand-in, or a raised limit. Those stay the user's.

## Case 1: S48's Maven plugin closure, from Maven Central

**The request.** Gate 2's operation as it ran in the rerun of 2026-11-28 (job
`20261128-192124-s48-with-no-copy-in-its-reads-a-maven-pl`), with the brief's two changes and nothing else that
reaches a repository:

- the repositories are the S cache's full mirror, `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`,
  then `https://repo.maven.apache.org/maven2/`;
- the pinned Maven distribution is at Central's own address, with the SHA-512 the operation already pins
  (`d9ccd44b…c015`, which the file this machine holds has).

The title and `describes.configuration` say so, and `resources` is 6 CPUs where gate 2 had 3 (its job was held
back 13 of its 21 minutes by its CPU quota; resources are not part of the key). The operation is
[`s48-central.json`](../../verification/merged-pr-links/s01-s50/door-online/s48-central.json), key
`48822672963f…`. It is a **real request on the machine's own runner**, not a gate with a runner of its own: its
consumer waits for it, the watcher's keeper admits its resolution, and the runner tells the resolution the sources
the machine's settings allow. So removing a source from `fetch_allow` stops it, as the brief's *How to stop it*
says. It is also the first resolution on that runner at all: its readiness store
(`~/.cache/in-the-loop/readiness`) does not exist yet, and the pool is empty.

**The forecast**, from gate 2's rerun (2,008 paths asked of the door: 1,725 from the base, 240 files from the
stand-in, 1 BOM from the folder, 42 that no repository had):

| What | Forecast | From |
|---|---|---|
| Files Central is asked for and has | **240, 10,772,864 bytes** (169 POMs, 71 JARs), each with its `.sha1`: 480 requests | the list gate 2 kept (`wouldHaveAskedCentralFor`), in `forecast.json`. None of the 240 is in the mirror the door asks first: checked file by file. The mirror holds the S cache's Gradle modules, and the closure is the Maven plugin's |
| Paths Central is asked for and does not have | **42**, one request each | the 6 JARs Gradle probes for beside a plugin's marker (named in the gate's controls; no Maven repository publishes them) and 36 on the Maven side, which gate 2 counted and did not name |
| The BOM the base is laid without | from the mirror, which is now asked first: no request to Central | `activemq-bom-6.1.8.pom`, which gate 2 asked of its stand-in before the folder |
| The pinned Maven distribution | 1 file, 9,620,438 bytes, 1 request, verified by the operation's SHA-512 | |
| Requests to `repo.maven.apache.org` in all | **523** (480 + 42 + 1), so at least 105 s of waiting at 0.2 s apart; in the receipt's words, 282 questions (`fetchRun.upstream.outside`) | |
| `fetch.outside` | 241 files, 20,393,302 bytes | |
| Against the ceiling | 241 files and 20 MB, of 1,000 files and 1 GiB: **no warning** | |
| Starts | one fetch run and one offline run, as in gate 2 | |

**Where the brief's forecast is not quite this, and why.** The brief says the 43 absent paths are "at most" and
that "with the mirror first the count can only be lower". The first holds and the second does not have to. A
path the copy lacked may be one Central has: gate 2's stand-in was a Maven *local* repository, which holds no
index of versions (`maven-metadata.xml`) and nothing the build of 2026-11-28 did not download. Each such path
Central has is a file more than this forecast (two requests, not one), and an index of versions among them could
lead Maven to ask for other versions. The 36 Maven-side paths cannot be read off beforehand: gate 2's receipt
keeps their count and not their names. This run's receipt names every one (`fetchRun.upstream.outside` lists each
address asked outside with its outcome), so after it the 42 are known.

**What it shows**, by `python3 verification/merged-pr-links/s01-s50/door-online/check.py case1`, which reads the
receipt and the bundle in the runner's store and nothing else:

- the state and the starts: ready after one fetch run and one offline run;
- every host asked, and the count of requests and of questions, beside the forecast;
- each of the 240 files Central served, by SHA-1, beside the copy's file of the same path: same, differs (a
  finding, and a stop), or not in the copy (a file the forecast did not have);
- which forecast paths were not asked, and which paths were asked that the forecast did not name;
- the absent paths by name, `fetch.outside`, `fetch.doorAsked`, the fetch slot, and `warnings`.

The consumer job then reads the four WARs on the bundle with no network, behind a closed door of its own, and
its last step compares its readbacks with the committed ones (`check.py readbacks`).

The checker was tried before the run on gate 2's own receipt and bundle, with the stand-in's addresses written as
Central's: it gives 523 requests, 282 questions, 240 files from Central with the copy's SHA-1 each, 42 absent, and
no stop. With a host the forecast does not name, 1,125 requests, a refusal and a warnings line put in, it names
each of the four and exits 1.

### The first admission (2026-11-29 01:16 UTC): no request left the machine

The watcher's keeper admitted the resolution a minute after the consumer was committed (job
`20261129-011558-resolve-48822672963f-build-and-read-the`, commit `611d6b61` on the default line). The job failed
in 0.2 s, in its first line: `FileNotFoundError: … verification/readiness/48822672963f….json`. It never reached
the fetcher. The machine's fetch queue (`~/.cache/in-the-loop/fetch-queue.lock`) was last written on 2026-11-28 at
18:39, for loopback, and the runner's readiness store still does not exist. No stop rule applies, since nothing
was asked.

**Why.** The consumer and its operation are committed on this run's line, and the keeper works in the default
checkout. `pipeline.py resolve` saw that and, as designed, read the operation at the asking job's commit and wrote
it into the default checkout, "so that the commit which admits the resolution job carries what it resolves". But
the keeper's admission commit was `sync.py commit --only verification/jobs`: the job file alone. The operation
stayed in the working copy until the next collection committed it (`6eb83c31`). A resolution job runs on the tree
of its own commit, so it ran with no operation. The tests did not see this. The pipeline's test of an operation
from another line commits everything, and the keeper's stand-in pipeline wrote no operation. This is the first
request ever submitted from a run's own workspace and resolved by the machine's keeper: the gates of the
setup-as-a-tool run each had a runner of their own.

**The fix, on this line.** `resolve --json` names each written row's operation file (`operation`). The keeper's
admission commits it with the job (`queue_keeping.admit`), and the printed form says to commit both.
`test_a_readiness_request_nothing_answers_is_admitted_once_by_a_commit_and_then_run` now has its stand-in write the
operation as the pipeline does, and requires the admission commit to hold both files. The test of an operation from
another line requires `resolve` to name it. The fix reaches the keeper when this line lands. This key does not need
it: its operation is now committed on the default line (`6eb83c31`), so a resolution admitted again runs on a tree
that has it.

**What is the watcher's.** The request is now `failed`, which the keeper does not admit again by itself. Its cause
was the admission, not the request, the door or a repository. The brief's "don't retry beyond what the fetcher
does" is about requests to a repository, and none was made. So the next step is the watcher's, from the default
checkout: `python3 jobs/pipeline.py resolve 48822672963f --again`, then a commit of the job it writes. The forecast
stands as approved: nothing about the request changed.

### The receipt (2026-11-29 01:58 UTC): as forecast, to the request

The watcher admitted the resolution again at 01:45 (job `20261129-014547-resolve-48822672963f-build-and-read-the`,
commit `szovwwxw`, after this line's fix had landed in `xmmqlvpn`). It passed in 12 min 12 s: one fetch run of
428.6 s and one offline run of 301.8 s, then the bundle. `check.py case1` names **no stop**.

| What | Forecast | Receipt |
|---|---|---|
| Hosts asked outside | `repo.maven.apache.org` | `repo.maven.apache.org` alone |
| Files Central is asked for and has | 240, 10,772,864 bytes, each with its `.sha1` | **240, 10,772,864 bytes**, each verified by its `.sha1`; no path the forecast did not name, and none it named left unasked |
| …against the copy gate 2 used | the copy's SHA-1 each | **240 the same**, 0 differ, 0 not in the copy |
| Paths Central does not have | 42 | **42**, by name: 33 JARs beside a BOM's POM and 3 indexes of versions of Spring Boot `4.0.9-SNAPSHOT` (the 36 on the Maven side), and the 6 JARs Gradle probes for beside a plugin's marker |
| The BOM the base is laid without | from the mirror, no request to Central | from the mirror: `fetch` counts 242 files, of which 241 are outside |
| The pinned Maven distribution | 1 file, 9,620,438 bytes, by the operation's SHA-512 | the same, from Central's own address |
| Requests to `repo.maven.apache.org` | 523; 282 questions | **523; 282 questions** (565 asked of the door's repositories, the mirror first) |
| Time waiting on Central | at least 105 s | 135.3 s for the 240 files |
| `fetch.outside` | 241 files, 20,393,302 bytes | **241 files, 20,393,302 bytes** |
| Door | 2,008 paths, 1,725 from the base | 2,008 paths (10,932 requests), 1,725 held, 241 from upstream, 0 unverified, 0 refused, 42 not found |
| `warnings` | none | **none** |
| Starts | one fetch run, one offline run | one fetch run, one offline run; fetch slot 1 of 10, no wait |

The machine's fetch queue holds `repo.maven.apache.org` last asked at 01:51:13, the end of the fetch run. The
resolution job's peak was 6.7 GiB, over its 6 GiB estimate (the operation's `resources`) and under its 9 GiB limit.

So the qualifier that gate 2 carried, "resolved through the door from a local copy", is answered: the same 240
files, byte for byte by SHA-1, came from Maven Central, and the copy is an input of nothing in this run.

### The first consumer: failed in 0.2 s, before building

The consumer `20261129-011510-read-s48-s-upstream-maven-plugin-wars-on` ran on the bundle at 01:59 and failed in
its first step: `OSError: [Errno 30] Read-only file system: …/readiness/48822672963fc61e/tmp/boot-maven-war-…`.
Its step set `TMPDIR="$PWD/tmp"`, a folder of the attempt's own work tree. But `replay.py` (of `../maven-war`)
took a `TMPDIR` only under `~/.cache/in-the-loop`, and anything else went to the cache's `tmp/`. In a readiness
view that is the view's: read-only, and left out of the base. Gate 2's consumer passed only because its inner
runner's work tree was under `~/.cache`. The resolution's own task was not affected: it names
`$ITL_READINESS_OUT/tmp`, which is under the runner's store.

**The fix** (`ytnynqus`): `replay.py` takes any `TMPDIR` that is not under `/tmp` (memory on this machine), in a
function of its own (`temp_folder`), with a unit test of the four cases. The operation does not pin `replay.py`, so
the key and the receipt stand. The consumer is submitted again with the same steps
(`20261129-021203-read-s48-s-upstream-maven-plugin-wars-on`). It asks for nothing new: the receipt is ready, and
the job runs on the bundle with no network.

### Case 1, a second time under another key

The same operation with one more sentence in `describes.configuration`
([`s48-central-again.json`](../../verification/merged-pr-links/s01-s50/door-online/s48-central-again.json), key
`0c6971591623…`), submitted after the first one is ready, with a consumer that only looks at its view.

| What | Forecast |
|---|---|
| Files from Central | **0**: the 240 files and the distribution come from the runner's pool, by the address they came from (`fetch.reused`: 241) |
| Requests to `repo.maven.apache.org` | **42, each answered 404**, and 2 more for each index of versions the first resolution met |

**This is not what the brief says** ("asks Central for nothing: the pool has it"). The pool keeps files, not
answers: a path every repository said it does not have is remembered for one resolution only
([`readiness.py`](../../jobs/readiness.py), `none_has`), so the second resolution asks the mirror and Central for
each of the first one's absent paths again. An index of versions is never pooled (`door.mutable`) and is asked
each time. What the second resolution does show is the part the brief cares about: no file leaves Central twice.
Whether absent answers should be kept too (for how long, since a repository can publish a version later) is a
question for after the run, and is not changed here.

## Case 2: S16's released inputs, from the next milestone

**The request.** [`verification/setups/s16-online/request.json`](../../verification/setups/s16-online/request.json):
S16 alone, its two pins as the S setup recorded them (fix `f2e77e46…`, parent `89af4a65…`), with three candidates
in this order: 2.0.0.M4, the sources JAR and JAR of each of the four modules the landing changed at
`https://repo.spring.io/milestone/org/springframework/boot/MODULE/2.0.0.M4/`; then 2.0.0.M3 and 2.0.0.M2 from this
machine, as in the acceptance sample. `setup.py check` finds nothing wrong with it, and `setup.py pin` wrote its
manifest ([`pin.manifest.json`](../../verification/setups/s16-online/pin.manifest.json): the pin job, offline, then
the released-input job, whose step is a fetch). Nothing of it is submitted.

**The forecast.**

| What | Forecast |
|---|---|
| Files `repo.spring.io` is asked for | **8**: four sources JARs and four JARs, about 3.8 MB (M3's eight are 3,801,112 bytes) |
| Their checksums | **8**: the `.sha1` beside each (see *What changed before the run*) |
| Signatures | **4**: the `.asc` beside each JAR. Expected answer: none published, so each JAR's signature is `missing`. The S setup of 2026-11-27 found no `.asc` for the 2017 milestones of this repository |
| Requests to `repo.spring.io` in all | **20**, under the brief's 24, so 4 s of waiting at 0.2 s apart. If the repository refuses, **1**: the first sources JAR is asked first, and a refusal leaves the candidate unreadable with nothing more of it asked |
| Against the ceiling | far under it |

**What to expect of the match.** The brief reasons that "the landing came after M3, so the next milestone is the
candidate". The dates say otherwise. S16's fix is of 2017-07-03, M3 was released on 2017-07-26, after both pins,
and the setup-as-a-tool page calls M3 "the release after its landing". Eight of the eleven changed files had
already changed again by M3. M4 is the second release after the landing, so it matches only if those files changed
back, which is unlikely: the likeliest result is "some differ". The local mirror holds the pins alone, with no
release tags, so this could not be read off beforehand. The case stays worth its 20 requests. It settles S16's
question with evidence, it is the first request of the machine's queue to `repo.spring.io`, and it is the first
outside use of the released-input job's fetch path.

**What it shows**, by `check.py case2 --released FILE` on the job's output `released-S16.json`: one of the brief's
three results (a released input, some differ with the count and the files, or the repository did not serve it),
each file's address, digest, bytes and what vouched for it, each signature's state, and the requests and hosts
beside the forecast.

## What changed before the run

**A released-input job holds what it fetches to the repository's checksum** ([`jobs/setup.py`](../../jobs/setup.py),
`local_file`). Before this run it fetched each named file once and pinned what came by its digest, with no
checksum. The brief's forecast for case 2 counts "eight files and their checksums", and its stop rule is "a file
is not what its checksum says, or a file comes with no checksum beside it". Neither could be held to a job that
asks for no checksum. Now a file a candidate names by its address is held to the `.sha1` beside it, asked for at
the same address under the same rule, as a door holds what it stages. A file with none is `unverifiable` and is
never read. One that is not what it says is `digest-mismatch`, which blocks the lock as a failed signature does
(`BLOCKS`), and nothing of either is kept. A file on this machine is held to the `.sha1` beside it where there is
one, as M2's and M3's are. Each file's `verifiedBy` says which of the three it was. The lock's schema and
[`jobs/README.md`](../../jobs/README.md#setup-as-a-tool) say the same. The test
`test_a_release_fetched_from_a_repository_is_held_to_the_sha1_beside_each_file_as_a_door_holds_what_it_stages`
serves a release on loopback and shows each finding. It also shows the exact requests for one candidate (each
file, its `.sha1`, the JAR's `.asc`) and the lock blocked by a JAR whose checksum is another file's.

## Stop and report, don't adjust

The brief's rules, and how the checker reports each (`stops` in its output, exit 1):

| Stop when | Seen by |
|---|---|
| a request goes to a host the forecast doesn't name | every host of `fetchRun.upstream.outside`, of each round's, and of a pinned input fetched from outside, against the forecast's `hosts`; for case 2, every fetched file's host, and that each is under `repo.spring.io/milestone/` |
| the count of outside requests passes twice the forecast | case 1: above 1,046; case 1 again: above 84; case 2: above 40 |
| a repository answers 429 or 503 | a question whose outcome is `repository-unavailable`, or a resolution withheld so. The fetcher itself asks once more after the time the repository names, never a third time |
| a file is not what its checksum says, or a file comes with no checksum beside it | `digest-mismatch` and `unverifiable`, in a question or as the resolution's outcome; for case 2, a candidate in either state, or a signature that `failed` (a `missing` one is recorded, not a stop: none is expected) |
| a `warnings` line appears | the receipt's `warnings` |
| (case 1) a file Central served is not the copy's | the SHA-1 comparison: a finding to report, not one to route round |

**What to watch while it runs** (the brief): the resolution job's log; `~/.cache/in-the-loop/fetch-queue.lock`,
which holds when each host was last asked; and `python3 jobs/pipeline.py view` for the job's state.

**How to stop it.** This resolution: stop the runner. A job stopped mid-step is cancelled, at most one request is
open, and a resolution publishes nothing unless its offline run passed. A cancelled job is not finished: it runs
again when a runner next starts. So stopping the runner pauses the resolution, and what keeps it from asking again
is the next line, done before a runner starts. Every outside request from then on: the user takes the source out
of `fetch_allow` in the machine's `pipeline.toml`. The next resolution is then refused as `unauthorized-source` at
its first request, and a mirror on the machine goes on working. The run: the watcher's `stop`.

## The commands, once the forecast is approved

Case 1 (one consumer; the keeper admits its resolution):

```sh
python3 jobs/pipeline.py submit --purpose test --case S48 --phase test --network none \
    --title "Read S48's upstream Maven plugin WARs on a bundle whose closure came from Maven Central" \
    --description "Case 1 of the door-online run (llm-dlc/loops/in-the-loop-door-online-follow-up.md): the consumer of S48's operation whose door asks this machine's mirror and then Maven Central. It waits for the resolution, reads the upstream Maven plugin's WARs on both pins with no network on the bundle, and compares its readbacks with the committed ones." \
    --needs-readiness verification/merged-pr-links/s01-s50/door-online/s48-central.json \
    --cpus 6 --memory 6G --duration 30m \
    --step parent 'mkdir -p tmp verification/merged-pr-links/s01-s50/door-online/readbacks && TMPDIR="$PWD/tmp" python3 verification/merged-pr-links/s01-s50/maven-war/replay.py parent --output verification/merged-pr-links/s01-s50/door-online/readbacks/parent.json' \
    --step fix 'mkdir -p tmp verification/merged-pr-links/s01-s50/door-online/readbacks && TMPDIR="$PWD/tmp" python3 verification/merged-pr-links/s01-s50/maven-war/replay.py fix --output verification/merged-pr-links/s01-s50/door-online/readbacks/fix.json' \
    --step compare 'python3 verification/merged-pr-links/s01-s50/door-online/check.py readbacks verification/merged-pr-links/s01-s50/door-online/readbacks' \
    --output verification/merged-pr-links/s01-s50/door-online/readbacks/parent.json \
    --output verification/merged-pr-links/s01-s50/door-online/readbacks/fix.json
```

Then, when its receipt is ready and `check.py case1` names no stop: case 1 again (a consumer of
`s48-central-again.json` whose one step looks for the distribution and the plugin's JAR in its view) and case 2
(`python3 jobs/pipeline.py submit --manifest verification/setups/s16-online/pin.manifest.json`) together. They
ask different hosts, and the machine's queue takes their requests one at a time.
