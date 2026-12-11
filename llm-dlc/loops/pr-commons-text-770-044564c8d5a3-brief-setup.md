# Setup of pr-commons-text-770-044564c8d5a3 (single-character)

Brief: `verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/single-character/pr-commons-text-770-044564c8d5a3-brief.md`.

## What was asked

Nothing new. The brief and the comparison record (`setup.created: false`) name the existing request
`verification/setups/pr-commons-text-770-f21c1d94a919/request.json`, case `pr-770`, and its immutable pair
(parent `52c1e545be7c0c0fad766e4133a055706f4a222d`, fix `14657580972a27e504d08c1057699aaa31e0e6bc`). This setup reuses
that request as filed. Its three tasks, all ready in the first setup, are:

- `caller-runtime` at `builds`. The plan names it for the observation and checker roles (q1–q5, q8 and the formal
  attempt `accent-score-is-zero`).
- `attached-test-jar` at `builds`. The plan names it for the route's `setupTask` and the compile role (q6–q7, the
  packaged tests JAR consumer).
- `landed-tests` at `tests-run`. It runs the landed regression on the landed code and the parent's copy of the test
  on the parent.

This assessment's routing index is its own copy, `llm-dlc/loops/pr-commons-text-770-044564c8d5a3-brief.routing.json`
(SHA-256 `5759d533a0f2d145d5ef450075c12f1a464a368078627d4bf5e7ae1b740db58d`, decision digest `bce1c44f…`). The
request was filed under the first brief's copy (`…-f21c1d94a919-brief.routing.json`, SHA-256 `2847d155…`), and that
file is not in this checkout.

## What was decided

- **Reuse the request unchanged; no pin, task or job submitted.** `expand` reports that this assessment's plan names
  no task the request lacks (`planTasksItLacks: []`). It pins feature 21 (`compatible`) for the observation, compile
  and checker roles, and the request's tool for each is `jdk-21.0.13-9-LTS`, the Temurin 21.0.13+9-LTS release
  the brief names for observations.
- **`expand`'s rewrite of the request was reverted.** Run on the reused request, `expand` rewrote one field: the
  `templateSha256` of `landed-tests`, because the shared `jobs/case_task.py` has changed since the first setup. That
  folder belongs to another assessment's setup, so this phase may not land changes to it. The rewrite would also
  have made the request disagree with the receipts it is bound to. I restored the file with `jj restore`. The
  receipts stay as they are: they record the template bytes they actually ran with.
- **No `judge` calls were made.** `jobs/setup.py judge` writes into the reused request's own folder
  (`verification/setups/pr-commons-text-770-f21c1d94a919/judgments.json`), which this phase may not land. The decisions
  above are therefore kept on this page. The first setup's judgment calls J1–J5 still apply as filed.
- **Reuse means reusing bytes.** Each receipt names the jobs that built its archives. The prior producer the brief
  names for the attached archives is `20261211-074705-pr-commons-text-770-pr-770-attached-test-211fa331`. The domain
  agent should reuse those bytes rather than rebuild them, and should record a rebuild and its reason if one is
  needed, as the brief asks.

- **The `## Setup record` section is left to the queue.** This setup ran in a narrowed worker checkout (view
  `single-character`, `assisted-assets`). Its sparse patterns hide the reused batch's files: they are in the commit
  but not on disk (`verification/batches/pr-commons-text-770-f21c1d94a919{,-pin,-proof}.json` and their history),
  and so are the first brief's routing copy. I ran `python3 jobs/setup.py record
  verification/setups/pr-commons-text-770-f21c1d94a919/request.json --into` this page, with this assessment's own
  routing index. It took the routing index through `ITL_SETUP_ROUTING_INDEX`:
  `llm-dlc/loops/pr-commons-text-770-044564c8d5a3-brief.routing.json`, SHA-256 `5759d533…`. That copy differs from
  the first brief's (`2847d155…`) only in the classifier's `implementationSha256`; its positions, rows and decision
  are the same. Without that index, `record` refused. With it, `record` found no pin map, so it reported "Nothing
  ready" and listed the pin as withheld. The cause is the view, not the setup: the first setup's record shows all
  three receipts ready, and the three receipt files are on disk here. This is the failure `llm-dlc/tools/worker_view.py`
  describes ("a reused setup's record could not be written from the narrowed checkout"). I did not widen the sparse
  checkout to get past it, because that would breach the view's boundary. I did not commit the wrong section or its
  `member-setup.*` files, because the queue writes a setup record (`brief_queue.write_setup_record`, from a whole
  checkout, for this assessment's comparison) only when this page holds none.

## What waits for the user

Nothing. The watcher or queue writes this page's `## Setup record` from a whole checkout, with
`ITL_SETUP_COMPARISON` set to this assessment's `comparison.json`:
`python3 jobs/setup.py record verification/setups/pr-commons-text-770-f21c1d94a919/request.json --into llm-dlc/loops/pr-commons-text-770-044564c8d5a3-brief-setup.md`.
The watcher should also know that shared `jobs/case_task.py` now has another digest (`b2e9b243…`) than the one
the reused request's template tasks were filed with (`b1168c7e…`). The receipts were made with the older template;
whether the proof stage still accepts them is not for this setup to decide.
