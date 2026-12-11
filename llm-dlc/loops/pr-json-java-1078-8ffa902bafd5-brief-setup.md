# Setup of pr-json-java-1078-8ffa902bafd5 (slash-control)

Brief: `verification/projects/stleary/json-java/1078/4f822e02928307e8388699f43c9579a510baea32-b55c69e65034e0531f643ae5670d645b15a1f721/assessments/slash-control/pr-json-java-1078-8ffa902bafd5-brief.md`.

## What was asked

Nothing new. The brief's technical notes and the comparison record (`setup.created: false`) name the existing request
`verification/setups/pr-json-java-1078-88baa33522f2/request.json`, case `pr-1078`, and its immutable pair: parent
`4f822e02928307e8388699f43c9579a510baea32`, fix `b55c69e65034e0531f643ae5670d645b15a1f721`. This setup reuses that
request as filed. Its two tasks were both ready in the first setup (that setup's record, J5 and J6), built with Maven
3.10.0 on Temurin 1.8.0_512 and resolved from this machine's S-batch mirror, then Maven Central:

- `caller-runtime` at `builds`, receipt `verification/readiness/receipts/5899e26373dc17acc28f9fa8bd29745ff622d74ce9bc101b2c4bae4bb404bed8.json`
  (state `ready`). This assessment's plan names it for the route's `setupTask` and for the compile and observation
  roles, which every claim (1078.1–1078.7) requires. The runtime closure of the root module is empty at each pin
  (the pom's junit, json-path and mockito-core are test scope).
- `landed-tests` at `tests-run`, receipt `verification/readiness/receipts/f68b381744d190673960c859397684b477697796fb311e0728b6b9e7e1520def.json`
  (state `ready`, 69 tests executed offline). It runs the landed `JSONPointerTest` regressions
  (`escapeSequencesInObjectKeys`, `builderPreservesLiteralTokens`, `tokenListPreservesLiteralTokens`), which bear
  on the routing row `subject-8ee0d969ab50` (routed `scope`, pinned source: the plan names no task for it).

This assessment's routing index is its own copy, `llm-dlc/loops/pr-json-java-1078-8ffa902bafd5-brief.routing.json`
(SHA-256 `599d1c7ee79ca5812e8301048a1a5fcab19e0c4c35a878bdd81f809a1d66af88`; decision digest `38529d53…`, routed
`build-proof`). The request was filed under the first brief's copy, `llm-dlc/loops/pr-json-java-1078-88baa33522f2-brief.routing.json`
(SHA-256 `f1ffaaa1…`), which this checkout's view does not hold on disk. The two copies differ in one field,
`author.implementationSha256` (the classifier's own digest); the positions, rows and decision are the same.

## What was decided

- **Reuse the request unchanged; no pin, task or job submitted.** `setup.py expand` reports that this plan names no
  task the request lacks (`planTasksItLacks: []`). The plan pins JDK feature 8 (`compatible`) for compile and
  observation, and the case's JDK is `jdk-1.8.0_512`, the same as the first setup's. `builds` is the level the plan
  asks of `caller-runtime`. No role of this plan runs tests, so that level is enough.
- **`expand`'s rewrite of the request was reverted.** On the reused request `expand` rewrote one field: the
  `templateSha256` of `landed-tests`. It now reads `b2e9b243…` where the file says `25396b1b…`, because the shared
  `jobs/case_task.py` has changed since the first setup. That folder belongs to the first assessment's setup, and
  this phase may not land a change to it. The rewrite would also have made the request disagree with the receipts it
  is bound to. I restored the file with `jj restore`.
- **No `judge` calls were made.** `jobs/setup.py judge` writes into the reused request's own folder
  (`verification/setups/pr-json-java-1078-88baa33522f2/judgments.json`), which this phase may not land, so the
  decisions are kept on this page. The first setup's judgment calls J1–J6 stand as filed. J1 and J4 are withdrawn
  there (by J2 and J5). J5 and J6 describe the Maven build that made both receipts.
- **Reuse means reusing bytes.** The brief asks for the build inputs, producer job and inventory, JDK, ordered
  classpath and defining archive of each pin. All of these come from the receipt `5899e26373dc`
  (`python3 jobs/classpath.py write 5899e26373dc --module .`) and its job's `artifacts-SIDE.json`, not by hand. If
  the domain agent rebuilds the archives instead, it should record the rebuild and its reason, as the brief asks.
- **The `## Setup record` section is left to a whole checkout.** This setup ran in a narrowed worker checkout (view
  `slash-control`, `assisted-assets`). Its sparse patterns hide the reused batch's maps. These files are in the
  commit but not on disk: `verification/batches/pr-json-java-1078-88baa33522f2{,-pin}.json` and the first brief's
  routing copy. I ran `python3 jobs/setup.py record verification/setups/pr-json-java-1078-88baa33522f2/request.json
  --into` this page. Without a routing index, `record` refused because the request's own index is not on disk and
  this brief's copy has other bytes. I gave it this brief's index through `ITL_SETUP_ROUTING_INDEX`, the way a run
  is given one. `record` then found no pin map, said *Nothing ready*, and listed the pin as withheld ("the batch
  pr-json-java-1078-88baa33522f2-pin has no map here"). The cause is the view, not the setup: both receipts are on
  disk here and are `ready`. I did not widen the sparse checkout. I did not commit that wrong section or the
  `member-setup.*` files it wrote. Commons Text #770's `single-character` setup hit the same failure earlier today and
  proposed the view fix for the integration writer (proposal `4fec842a…` on change `nvtzqkyz`, one file,
  `llm-dlc/tools/worker_view.py`). I did not file a second copy.

## What waits for the user or the watcher

The page's `## Setup record` must be written from a whole checkout. In that checkout, set `ITL_SETUP_COMPARISON` to
`verification/projects/stleary/json-java/1078/4f822e02928307e8388699f43c9579a510baea32-b55c69e65034e0531f643ae5670d645b15a1f721/assessments/slash-control/comparison.json`.
`ITL_SETUP_ROUTING_INDEX` is optional there: the first brief's copy is on disk.

    python3 jobs/setup.py record verification/setups/pr-json-java-1078-88baa33522f2/request.json --into llm-dlc/loops/pr-json-java-1078-8ffa902bafd5-brief-setup.md

The #770 setup found that the queue holds a setup's landing while its page has no record
(`run_record.setup_record_owed`). The queue's own `write_setup_record` would write the record from a whole
checkout, but only after the landing, so the setup and the queue each wait for the other. That holds here too.

The shared `jobs/case_task.py` now has another digest (`b2e9b243…`) than the one the reused request's template
tasks were filed with (`25396b1b…`). The receipts were made with the older template. Whether the proof stage still
accepts them is not for this setup to decide.

## Second pass (2026-12-11, continued by the queue)

The queue continued this setup because the page still has no `## Setup record`. I re-read the brief. Its technical
notes still name the reused request and case `pr-1078`, so the plan and the reuse are unchanged.

- **The record still cannot be written here.** This checkout has the same narrowed view: the reused batch maps are
  in the tree but not on disk. `compose_lock` reads `verification/batches/pr-json-java-1078-88baa33522f2-pin.json`
  from disk (`jobs/setup.py`, `batch_rows`), so `record` would again write "nothing ready". `worker_view.py` hides
  these files on purpose. Widening the checkout would count as an exposure, so I left the view as it is.
- **The pair-level `setup-stop.json` is out of date.** The pair's folder (one level above `assessments/`, not this
  brief's folder) holds a stop from the first setup, written at 09:53 by `urnkwpvw`. It names the pin job
  `20261211-074740-pr-json-java-1078-88-pin-02271c38`. That pin row has since been rerun: the batch map's current job
  is `…-pin-9918ee49`, and the reused request's lock is `pinned` with 6 entries. This brief's folder has no
  `setup-stop.json` and no `handoff.json`.
- **The command works where the batch maps are on disk.** The recovered-handoff assessment reused the same request
  and wrote its record that way (`xuroyxmu`, 12:26).
- **Two old jobs are still pending, and neither blocks this setup.** Both come from the first setup's Gradle
  attempt, whose inputs were withheld (readiness `2616afcf0fc1` and `edea38316429`), and the Maven receipts above
  replaced them:
  - `20261211-074740-pr-json-java-1078-88-pr-1078-caller-runti-c3ab69a7`
  - `20261211-074740-pr-json-java-1078-88-pr-1078-landed-tests-ece891a3`

  Cancelling them is the watcher's call.

What still waits is the one command above, run from a whole checkout.
