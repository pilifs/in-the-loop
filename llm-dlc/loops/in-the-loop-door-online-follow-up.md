# The door's first use against a real repository: two cases, watched

**Follow-up brief for `pilifs/in-the-loop` · November 28, 2026**
Written by the agent of the setup-as-a-tool run, as that brief's last gate asks; reviewed by the user and queued after that run on 2026-11-28, with one change (step 1: the forecast is approved before any request leaves the machine). It is small on purpose: two cases, a forecast of every request before one is sent, and someone watching.

- **Read first:** that run's record, [`in-the-loop-setup-as-a-tool-brief-results.md`](in-the-loop-setup-as-a-tool-brief-results.md); the door and the fetch rule in [`jobs/README.md`](../../jobs/README.md#setup-a-running-case-asks-for); and [Fetches of a build's inputs go through one queue](../operating-notes.md#fetches-of-a-builds-inputs-go-through-one-queue).
- **What it continues:** [`in-the-loop-setup-as-a-tool-brief.md`](in-the-loop-setup-as-a-tool-brief.md), which built the door and kept every gate on this machine's own mirrors.

## Outcome

The door has asked a real repository, on purpose, in a run a person watched. For each case there is a forecast written before the run and the receipt's count beside it. The one qualifier that S48's setup still carries is removed, or stays with its reason. One released-input case has taken its candidate from outside.

Nothing here is a measurement of speed. It is the first look at what the door does when the other end is not this machine.

## What is known before it starts

- **The door, the fetch run and the fetcher's rules are built and tested on loopback.** S48's Maven plugin closure resolves through the door from a local copy in one fetch run and one offline run; a real Gradle build does the same. A fresh reader's review of the door was fixed before the acceptance sample (the results page lists each finding).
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
| Files Central is asked for and has | at most 240, 10,772,864 bytes, each with its `.sha1` (480 requests) |
| Paths Central is asked for and does not have | at most 43 (the 42 no repository had, and the one BOM that the mirror serves if the mirror is asked second) |
| The pinned Maven distribution | 1 file, 9,620,438 bytes |
| Requests to `repo.maven.apache.org` in all | about 525, so about 105 s of waiting at 0.2 s apart |
| Against the ceiling | 241 files and under 21 MB, of 1,000 files and 1 GiB: no warning expected |

With the mirror first the count can only be lower: every file the mirror holds is not asked of Central.

**What it shows.**
- Ready after one fetch run and one offline run, and the consumer's job passes on the bundle with the same readbacks as before.
- Every file Central served has the SHA-1 the copy's file has. The gate has the copy's list (`fromTheStandIn.wouldHaveAskedCentralFor`); a file that differs is a finding, not a failure to route round.
- The receipt's counts beside the forecast: `fetchRun.upstream.outside` (each address, bytes and seconds), `fetch.outside`, `fetch.doorAsked`, and no line under `warnings`.
- A second resolution of the same closure (another key) asks Central for nothing: the pool has it.

If it holds, gate 2's qualifier "resolved through the door from a local copy" becomes "from Maven Central", and the copy is no longer an input of anything.

## Case 2: S16's released inputs, from the next milestone

S16 (Spring Boot PR 9558) can't be built from its pin, and the two releases this machine holds don't match it: the acceptance sample left it `withheld`, with the fix's changed files matching 2.0.0.M3 in part and 2.0.0.M2 not at all. The landing came after M3, so the next milestone is the candidate, and this machine does not hold it.

**The request.** S16's released-input row with one more candidate, `2.0.0.M4`, for the four modules the landing changed (`spring-boot`, `spring-boot-autoconfigure`, `spring-boot-test`, `spring-boot-test-autoconfigure`): each module's sources JAR and JAR under `https://repo.spring.io/milestone/org/springframework/boot/`.

**The forecast.** Eight files and their checksums: at most 24 requests to `repo.spring.io`, a few megabytes.

**What it shows.** One of three results, each a result:
- every changed file of the fix is in M4's sources byte for byte (by git blob id): S16 has a released input, with that evidence and what it does and doesn't support;
- some differ: S16 stays withheld, with the count and the files, as for M3;
- the repository refuses (the O and R setups met 401 from `repo.spring.io/plugins-release`): `repository-unavailable`, and whether a stand-in exists is a question for the user, with the agent's evidence. The agent proposes and never adds one.

## Not in this run

- A pin job's online `git clone --mirror`. It is built and tested against a repository on loopback, and a git host is a source like any other: none is allowed on this machine today. It waits for a case that needs a mirror the machine lacks.
- Any other case of the S batch, the whole batch, or a comparison of wall time.
- A change to the ceiling, the gap or the allowed sources.

## What to watch

- **Before:** `python3 jobs/pipeline.py sources` says nothing waits for a source; the forecast above is in the run's results page, and the watcher has approved it (step 1), before the first job is admitted.
- **During:** the resolution job's log; `~/.cache/in-the-loop/fetch-queue.lock`, which holds when each host was last asked; `python3 jobs/pipeline.py view` for the job's state.
- **After each case:** the receipt beside the forecast, and the job's `attention`.

**Stop and report, don't adjust,** when:
- a request goes to a host the forecast doesn't name;
- the count of outside requests passes twice the forecast;
- a repository answers 429 or 503 (the fetcher itself stops after the second, as `repository-unavailable`);
- a file is not what its checksum says, or a file comes with no checksum beside it;
- a `warnings` line appears.

## How to stop it

- **This resolution:** stop the runner. A job in flight is cancelled and recorded as such, at most one request is open, and a resolution publishes nothing unless its offline run passed.
- **Every outside request from then on:** the user takes the source out of `fetch_allow` in the machine's `pipeline.toml`. A resolution job is told its sources when it starts, so this holds for the next one, which is then refused as `unauthorized-source` at its first request; the one in flight is stopped by stopping the runner. A mirror on the machine goes on working.
- **The run:** as any run, by the watcher's `stop`.

## Sequence

1. Write the two requests and the forecast table, commit them, and end the cycle there: no resolution job of this run is admitted before the forecast is approved. **The user delegated that approval to the watcher (2026-11-28).** The watcher reads the forecast against this brief, admits case 1 when it holds, and the user may review it later.
   - **What the watcher checks:**
     - the hosts and addresses are the brief's, within the allowed sources;
     - S16's paths are under `repo.spring.io/milestone/`;
     - the counts are within the forecast;
     - the stop rules are written into the results page.
   - **What it doesn't do:** it doesn't admit a request beyond this brief, allow a source, approve a stand-in or raise a limit. Those stay the user's.
2. Case 1: one resolution job and its consumer. Record the receipt beside the forecast.
3. Case 2: one released-input job. Record which of the three results it was.
4. Update the setup-as-a-tool results page (gate 2's qualifier, S16's row) and VF-076, and list what the run saw that the forecast did not say.

## What not to do

- Don't allow a source, approve a stand-in, or raise a limit. They are the user's.
- Don't retry beyond what the fetcher does, and don't route round a refusal.
- Don't fill a withheld case from another place to make it pass.
- Don't run a third case because the first two went well. The next step after this run is the user's to choose.
