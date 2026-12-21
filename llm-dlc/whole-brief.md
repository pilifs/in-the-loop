# One session per brief phase

Use this opt-in Proof Workflow for a disclosed multi-PR commission. One generator can prepare every case plan, one setup owner can submit independent jobs, and one domain owner can revisit any runnable position. Positions in a phase share the provider session's context. An independent, paired or blind assessment keeps its own workflow. The rollout gate is a due multi-PR run with provider session IDs and fresh job-backed reviews on two PRs.

## Commission and prepare

Run the following from the integration checkout. `roster` previews the identities extracted from a URL list or an authored brief. Supply `--roster positions.json` to select the intended URLs from prose, provide known pins or name an assessment. The ordered `positions` array accepts `url`, `assessment` (default `original`), `revisions` with `parent` and `fix`, and an optional per-case `question`. Two null pins record an unresolved comparison. An optional `profile` maps phase names to required client, model or effort. A mismatch stops admission. The original Markdown is stored byte for byte.

```sh
q=llm-dlc/tools/brief_queue.py
python3 "$q" batch roster commission.md --name library-batch --roster positions.json
python3 "$q" prove commission.md --whole-brief --name library-batch --roster positions.json
python3 "$q" batch status library-batch
python3 "$q" batch prepare library-batch later-batch --phase both --preview
python3 "$q" batch prepare library-batch later-batch --phase both
python3 "$q" batch prepare --window 5 --phase generate
python3 "$q" batch prepare --all --phase setup
python3 "$q" batch prepare --pause
```

An authored brief can also select `queue.proofMode: whole-brief` and use ordinary `brief_queue.py add`. Each preparation selection replaces the previous selection. The watcher uses the normal `next` and `watch` commands. A preview or status read starts zero sessions. Later briefs use dedicated preparation workspaces. One available session slot is reserved for the current domain turn, and the assembly budget protects CPU, memory, disk, runner jobs and spend. Global holds, family parks and exclusive evaluation windows apply. To express a prerequisite, put `"after": {"generate": ["prior-questions"], "domain": ["prior-result"]}` in the roster options. The domain cursor remains with the family selected by the queue. Use the queue's family park and move commands to change that turn.

## Generate or import

The owner reads `brief.md` and `roster.json` in the directory printed at admission. Register a new case from its phase workspace through `brief_queue.py prove URL`. For a named assessment use `--reassess KEY` and its frozen revision. This routes the comparison to the phase owner. Use the original per-case registration, classifier and controls. The generator writes `incoming.md` in the commission directory, saves progress in any order and commits the completed packet. The watcher validates and seals every position after the run lands.

A Markdown packet starts with a title. Each position starts with `## Case N`, a fenced JSON object, then `### Observation` and `### Control` with the actual instructions. The JSON identifies `url`, `assessment`, `revisions`, `kind` and `routing` or `routingRef`. A reference has `path` and the SHA-256 of the file bytes. The ordinary pinned source classifier supplies the routing. A work row declares the prerequisites and bounds before submission, for example `"prerequisites": ["two original JARs"], "limits": {"seconds": 3600, "attempts": 2, "cents": 0, "sources": ["https://repo.maven.apache.org/maven2/"]}`. A `setup` reference asks the watcher to requalify an existing deployment. A `prior` row supplies its exact published `review` reference. A `withheld` row supplies `owner`, `reason` and `retryWhen`. Use `brief_queue.py classify pins.json` for the ordered source decisions.

External generation accepts that Markdown or a JSON manifest with `files` listing supplied Markdown paths relative to the manifest. Existing reviewed prose can use a separate `positions` index. Each index row supplies the case metadata above plus `position`, `file`, a unique verbatim `section`, and verbatim `observation` and `control` within it. The importer retains the full submitted files, each exact section and a separate routing index. It records the stated source, author, importer, parent revision, time and known external cost. Omit `--cost-usd` for unmeasured spend.

```sh
q=llm-dlc/tools/brief_queue.py
python3 "$q" batch import library-batch reviewed.md --revision "$revision" --author "$author" --preview
python3 "$q" batch import library-batch reviewed.md --revision "$revision" --author "$author"
python3 "$q" batch inspect "$directory" --position 2
python3 "$q" batch import library-batch corrected.json --revision "$revision" --author "$author" --amend "$prior_seal"
python3 "$q" batch revise library-batch --revision "$revision" --roster changed-pins.json --reason "The second comparison was repinned"
```

The queue handover lock arbitrates an import against an internal start. Redelivery of accepted bytes returns the original receipt and its canonical revision, even after a later amendment. Incomplete packets remain drafts with diagnostics. A changed submission names its predecessor. Unchanged position inputs retain their work records. A started domain or a withdrawn commission needs a successor for changed scope. Every setup and domain launch reopens its landed inputs. The importer can record measured landing effort with `--landing-cost-usd`, separately from `--cost-usd`.

## Set up and prove

Read the accepted generation and the original instructions for every assigned position. Use the setup skill to prepare one request for the participating cases. Submit its pin and task manifests with `setup all`. The runner assigns each task to its case and the shared pin to every participating position. A request dedicated to one position may still use its number. The generation includes each project's profile sources, subject to the normal source rules. Set `setupClient` alongside `setup` and `setupEffort` to choose the setup phase's client, model and effort together. A redelivered manifest returns the same job IDs. Record independent observations and preservation controls on their original pins. Publish each result through the ordinary project publisher.

Follow [the setup sequence](../jobs/README.md#setup-as-a-tool) between submissions. Wait for the pin
and compose the lock before preparing tasks. Submit only the manifests emitted for the current request.
For a domain job that needs a prepared view, use the [readiness key](../jobs/README.md#setup-a-running-case-asks-for) for the
position’s task in its consumer manifest. Only a position marked `ready` in the sealed setup can submit.
Report a gap against that handoff. A direct `pipeline.py submit` cannot register the position.

```sh
q=llm-dlc/tools/brief_queue.py
python3 "$q" batch inspect "$directory" --position 2
python3 "$q" batch submit library-batch setup all path/to/pin.manifest.json
python3 "$q" batch submit library-batch setup all path/to/tasks.manifest.json
python3 "$q" project-setup "$url" --revision "$fix"
python3 "$q" batch row library-batch setup 2 ready.json --after "$last_row_seal"
python3 "$q" batch submit library-batch domain 2 path/to/job.manifest.json
python3 "$q" project-publish "$url" --revision "$fix"
python3 "$q" batch row library-batch domain 2 reviewed.json --after "$last_row_seal"
python3 "$q" batch status library-batch
python3 "$q" batch inspect "$directory"
```

The setup row has `state: ready` and a `handoff` reference. The domain row has `state: reviewed` and a `review` reference. Named assessments take `--assessment KEY` on the project setup and publication commands. A stopped row has `state: withheld`, `route`, `firstBlocker`, `owner` and `retryWhen`. Set `shared: true` for a missing prerequisite that blocks the roster. Omit `--after` for a position's first record. Commit the row histories and jobs before ending the turn. The watcher waits on outstanding runner jobs and resumes the same session for new results. A repeated poll cannot consume another attempt for the same setup request.

When every required row is accounted for, independent ready cases receive the complete setup handoff including its withheld rows. Set `"allReady": true` in the commission to block domain when any position is withheld. A wholly reused or withheld roster can finish with zero domain starts. The operator can deliver a materially changed input to an unfinished cleanly stopped phase with `python3 "$q" batch resume library-batch setup --input corrected-request.json --reason "The pinned build now includes the required module"`. The watcher checks the allowance and hold again. A provider-policy stop follows its existing operator procedure.

The runner checks each admitted setup manifest against its saved request and the position's original source, time and spend allowance. The execution allowance starts when a job starts. Queued gaps consume no time and concurrent intervals count once per position. If a stopped setup reaches its time limit, the watcher records the retired job IDs and the reason to reopen the position. An outstanding job can wake only the phase that still needs it.

## Enable ordinary admission

After a due live commission finishes, `python3 llm-dlc/tools/brief_queue.py batch rollout library-batch` reopens the provider turn records, phase landings, interleaved positions and collected reviews. Two distinct PRs need job receipts produced by that domain run. A watcher or operator can add `--apply` to commit the qualified policy. New ordinary multi-PR commissions then select whole-brief execution. `prove FILE --per-pr` selects individual admission. Product briefs, previously admitted cases and explicit execution settings retain their recorded owners.

The 15-PR rehearsal records the phase barriers, both recovered reviews and the external plan. Its results page includes the commands to restore the accepted instructions and the outstanding live requirement. [Brief 17 results](loops/17-one-session-per-brief-phase-results.md)
