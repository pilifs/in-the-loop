# The door's first use against a real repository: two cases, watched

**Follow-up brief for `pilifs/in-the-loop` · November 28, 2026**
Written by the agent of the setup-as-a-tool run, as that brief's last gate asks, for the user to review, change and queue. It is small on purpose: two cases, a forecast of every request before one is sent, and a person watching.

- **Read first:** that run's record, [`in-the-loop-setup-as-a-tool-brief-results.md`](in-the-loop-setup-as-a-tool-brief-results.md); the door and the fetch rule in [`jobs/README.md`](../../jobs/README.md#setup-a-running-case-asks-for); and [Fetches of a build's inputs go through one queue](../operating-notes.md#fetches-of-a-builds-inputs-go-through-one-queue).
- **What it continues:** [`in-the-loop-setup-as-a-tool-brief.md`](in-the-loop-setup-as-a-tool-brief.md), which built the door and kept every gate on this machine's own mirrors.

## Outcome

The door has asked a real repository, on purpose, in a run a person watched. For each case there is a forecast written before the run and the receipt's count beside it. The one qualifier that S48's setup still carries is removed, or stays with its reason. One released-input case has taken its candidate from outside.

Nothing here is a measurement of speed. It is the first look at what the door does when the other end is not this machine.

## What is known before it starts

- **The door, the fetch run and the fetcher's rules are built and tested on loopback.** S48's Maven plugin closure resolves through the door from a local copy in one fetch run and one offline run; a real Gradle build does the same. A fresh reader's review of the door was fixed before the sample of gate 4 was taken (the results page lists each finding).
- **No new source is needed.** `python3 jobs/pipeline.py sources` on this machine lists `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://services.gradle.org/distributions/` and `https://repo.spring.io/` as allowed. Both cases below stay inside them. If a case turns out to need another, it waits and the user decides: the agent adds none.
- **The rule for outside requests is the machine's** (the user, 2026-11-28): one request at a time for the whole machine, 0.2 s between two to one host, a repository that answers 429 or 503 asked once more and never a third time, a warning and no stop above 1,000 files or 1 GiB in one resolution, no header that names the user or the project.
- **Local first.** A request names the machine's mirrors before any outside repository, so that only what no mirror holds is asked outside.

## Case 1: S48's Maven plugin closure, from Maven Central

S48 (Spring Boot PR 51551) builds and reads the WARs of the upstream Maven plugin on both pins. Its closure is the one thing in the S batch that rounds could not finish. In gate 2 it came through the door from a copy of the home's Maven repository, served on loopback as a stand-in for Maven Central. That is the qualifier: the bytes were verified by the checksums inside the copy.

**The request.** The operation of [`door-maven-war/gate.py`](../../verification/merged-pr-links/s01-s50/door-maven-war/gate.py), with two changes:
- its repositories are the S cache's full mirror first (`file://…/readiness-gates/s-full-mirror/`), then `https://repo.maven.apache.org/maven2/`;
- its pinned Maven distribution is at Central's own address, `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.13/apache-maven-3.9.13-bin.tar.gz`, with the SHA-512 the operation already pins.

**The forecast**, from gate 2's receipt (the door was asked for 2,008 paths, served 1,725 from the base, and asked upstream for the rest):

| What | Forecast |
|---|---|
| Files Central is asked for and has | about 240, 10,772,864 bytes, each with its `.sha1` (480 requests): the files the stand-in served |
| Paths the stand-in did not have | 43 asked (the 42 no repository had, and the one BOM that the mirror serves if the mirror is asked second). **Central may have some of them:** the stand-in was a copy of a Maven local repository, which holds no `maven-metadata.xml` and nothing the build of 2026-11-28 did not download. Each one Central has is a file more than the forecast, and a version index among them could lead Maven to other versions |
| The pinned Maven distribution | 1 file, 9,620,438 bytes |
| Requests to `repo.maven.apache.org` in all | about 525 if Central answers as the stand-in did, so about 105 s of waiting at 0.2 s apart |
| Against the ceiling | 241 files and under 21 MB, of 1,000 files and 1 GiB: no warning expected |

This is a forecast and not a bound. With the mirror first, every file the mirror holds is not asked of Central, which lowers the count; what Central has and the copy lacked raises it. The stop rule below (twice the forecast) is what holds if it is far off.

**What it shows.**
- Ready after one fetch run and one offline run, and the consumer's job passes on the bundle with the same readbacks as before.
- Every file Central served has the SHA-1 the copy's file has. The gate has the copy's list (`fromTheStandIn.wouldHaveAskedCentralFor`); a file that differs is a finding, not a failure to route round.
- The receipt's counts beside the forecast: `fetchRun.upstream.outside` (each address, bytes and seconds), `fetch.outside`, `fetch.doorAsked`, and no line under `warnings`.
- A second resolution of the same closure (another key) asks Central for nothing: the pool has it.

If it holds, gate 2's qualifier "resolved through the door from a local copy" becomes "from Maven Central", and the copy is no longer an input of anything.

## Case 2: S16's released inputs, from the next milestone

S16 (Spring Boot PR 9558) can't be built from its pin, and the two releases this machine holds don't match it: the setup-as-a-tool run left it `withheld`, with the fix's changed files matching 2.0.0.M3 in part (3 of 11) and 2.0.0.M2 not at all. The landing came after M3, so the next milestone is the candidate, and this machine does not hold it.

**The request.** S16's released-input row with one more candidate, `2.0.0.M4`, for the four modules the landing changed (`spring-boot`, `spring-boot-autoconfigure`, `spring-boot-test`, `spring-boot-test-autoconfigure`): each module's sources JAR and JAR under `https://repo.spring.io/milestone/org/springframework/boot/`.

**The forecast.** A released-input job asks for each file it is named once, and for the signature beside each JAR (`.asc`); it asks for no checksum file.

| What | Forecast |
|---|---|
| Files `repo.spring.io` is asked for | 8: four sources JARs and four JARs, a few megabytes |
| Signatures | 4: the `.asc` beside each JAR |
| Requests to `repo.spring.io` in all | 12, so under 3 s of waiting at 0.2 s apart |
| Against the ceiling | far under it: no warning expected |

**What the job does not do, and the record must say.** It does not go through the door, and it compares no file with a checksum the repository publishes: each JAR is pinned by the digest of what came. Its signature is checked with the keys the S setup retained and no other, so each JAR ends in one of these states: `verified`, with the signer; `not-checked`, with the key's id, when the signer's key is not among them (adding a key is the user's); `missing`, when the repository has no `.asc`; or `failed`, which blocks the lock and is reported, never left out.

**What it shows.** One of three results, each a result:
- every changed file of the fix is in M4's sources byte for byte (by git blob id): S16 has a released input, with that evidence and what it does and doesn't support;
- some differ: S16 stays withheld, with the count and the files, as for M3;
- the repository refuses (the O and R setups met 401 from `repo.spring.io/plugins-release`): `repository-unavailable`, and whether a stand-in exists is a question for the user, with the agent's evidence. The agent proposes and never adds one.

## Not in this run

- A pin job's online `git clone --mirror`. It is built and tested against a repository on loopback, and a git host is a source like any other: none is allowed on this machine today. It waits for a case that needs a mirror the machine lacks.
- Any other case of the S batch, the whole batch, or a comparison of wall time.
- S19, which the whole batch left withheld. What it lacks is not an input a repository serves: its smoke test asks `api.login.yahoo.com` for an OAuth2 issuer when it runs. A case whose tests need the network is a question of its own, not this run's.
- A change to the ceiling, the gap or the allowed sources.

## What to watch

- **Before:** `python3 jobs/pipeline.py sources` says nothing waits for a source; the forecast above is in the run's results page before the first job is admitted.
- **During:** the resolution job's log; `~/.cache/in-the-loop/fetch-queue.lock`, which holds when each host was last asked; `python3 jobs/pipeline.py view` for the job's state.
- **After each case:** the receipt beside the forecast, and the job's `attention`. Case 2 has no receipt: its record is the released-input job's output (`released-S16.json` beside the request: each file's address, digest and bytes, and each signature's state). That record has no count of requests, so the count to hold against the forecast is the files it names and their signatures. Its requests take their turn in the machine's one queue as the door's do.

**Stop and report, don't adjust,** when:
- a request goes to a host the forecast doesn't name;
- the count of outside requests passes twice the forecast;
- a repository answers 429 or 503 (the fetcher itself stops after the second, as `repository-unavailable`);
- at the door (case 1): a file is not what its checksum says, or a file comes with no checksum beside it. Case 2's job asks for no checksum file, as said above, so there the rule is the signature's: a signature that fails stops it;
- a `warnings` line appears.

## How to stop it

- **This resolution:** stop the runner. A job in flight is cancelled, at most one request is open, and a resolution publishes nothing unless its offline run passed. **A cancelled job is not finished: it runs again when a runner next starts,** and the pipeline has no command that takes a queued job out. So stopping the runner pauses the resolution; what keeps it from asking again is the next line, done before a runner starts. (That a job stopped in its preparation is recorded as cancelled, and not as an error, is the setup-as-a-tool line's fix C9: it holds for the runner once that line has landed in the checkout the runner runs from.)
- **Every outside request from then on:** the user takes the source out of `fetch_allow` in the machine's `pipeline.toml`. A resolution job is told its sources when it starts, so this holds for the next one, which is then refused as `unauthorized-source` at its first request; the one in flight is stopped by stopping the runner. A mirror on the machine goes on working.
- **The run:** as any run, by the watcher's `stop`.

## Sequence

1. Write the two requests and the forecast table, commit them, and end the cycle there, naming them. **No job that asks outside is submitted until the user has said so in the run's continue message,** which is theirs alone to change (for example: "Go ahead with case 1"). A new cycle is not that word: the watcher starts cycles by its own judgment. A cycle whose continue message has no such line submits nothing that asks outside, reports that the forecast waits for the user, and ends.
2. Case 1, once the user has said to go ahead: one resolution job and its consumer. Record the receipt beside the forecast.
3. Case 2, once the user has said to go ahead with it: one released-input job. Record which of the three results it was, and each file it asked for.
4. Update the setup-as-a-tool results page (gate 2's qualifier, S16's row) and VF-076, and list what the run saw that the forecast did not say.

## What not to do

- Don't allow a source, approve a stand-in, or raise a limit. They are the user's.
- Don't retry beyond what the fetcher does, and don't route round a refusal.
- Don't fill a withheld case from another place to make it pass.
- Don't run a third case because the first two went well. The next step after this run is the user's to choose.
