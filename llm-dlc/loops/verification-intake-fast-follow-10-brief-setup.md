# Setup of the fast follow: ten new Java pull requests

The setup phase of [`verification-intake-fast-follow-10-brief.md`](verification-intake-fast-follow-10-brief.md),
done through `/run-setup` (`jobs/setup.py`). One request for the ten cases:
[`verification/setups/verification-intake-fast-follow-10/request.json`](../../verification/setups/verification-intake-fast-follow-10/request.json).
The brief names no existing project setup request and has no `.routing.json` sibling, so there is nothing to reuse
or index.

## What was asked

- Every case is a merged pull request with both sides pinned by full commit id, the fix's first parent as the
  brief's table gives it, and the task template `landed-tests`: both pins built offline on prepared inputs, the
  landed test classes run at the fix (`tests-run`), the parent build-only where it has none of them.
- Sources: the machine's mirrors for Commons Codec, Tika, Caffeine, Gson and Log4j 2, which already hold both pins.
  Spring Boot's and JUnit's mirrors lack theirs, which the pin job fetches from the projects' own (allowed)
  GitHub organisations. Netty and Micronaut Core have no mirror here: the pin job clones them from
  `github.com/netty/` and `github.com/micronaut-projects/`, both outside the machine's list, so those clones are
  warned and the two folders proposed for the user to allow or not.
- Dependencies resolve through the door from this machine's S-batch mirror first, then Maven Central, the Gradle
  plugin portal, repo.spring.io and central.sonatype.com.
- Case options: Tika keeps its packaged `tika-core` jar (the change is a resource, so the template would keep none);
  Log4j 2 keeps `log4j-api` and `log4j-core` (the template would name the deleted `*-java9` modules) and names the
  landing's two `*IT` classes as its tests, which the template's test pattern leaves out.
- After the first pin job: Commons Codec is pinned from the machine's full mirror (`commons-codec-full.git`), since
  `commons-codec.git` is a partial clone that blocked both revisions. Spring Boot keeps the jars of the four modules
  whose metadata moved and the metadata consumer library, at `builds` (no landed test, none needed). Micronaut Core
  runs the landing's two Spock specifications at `tests-run` (the template sees Java test files only) and keeps the
  processor path's jars. JUnit #6322 keeps the launcher and platform jars beside the two changed modules. JUnit #6307
  is pinned with no build task: its scope assessment needs only the pinned sources, and its optional example audit
  (`:documentation:consoleLauncherTest`) is a task for the domain agent to ask for mid-proof.

## What I decided

The judgment calls, each with its reason, are in the record below (`setup.py judge`).

## Setup record

(written by `python3 jobs/setup.py record`, once the jobs have run)
