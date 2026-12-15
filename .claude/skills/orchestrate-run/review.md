# A pre-landing review phase

A page of the [`orchestrate-run`](SKILL.md) skill: read it in full before you watch or hand over a pre-landing review
run, and again after a compaction. What [`SKILL.md`](SKILL.md) says of every run holds here too.

Before a product brief's unlanded commits land on `default`, a **fixer / review agent** reviews the unlanded diff
(`{base}..{head}`) directly in the domain run's workspace, applies confident fixes with targeted verification, notes
anything uncertain without holding up the queue, and records what it changed and found under `## Review & Fixer Notes`
in the brief.

```bash
python3 llm-dlc/tools/single_run.py review NAME-review --brief FILE --workspace WS [--domain-run NAME] [OPTION ...]
```

When the brief runs through the queue (`brief_queue.py next --finished`), the queue starts this phase automatically
between `domain-start` and `domain-land` whenever `review` is not `none`.

With the local writer, both agents use ordinary private commits. The watcher lands them together through
the queue. The review starts at the exact head of the completed domain workspace and uses that run's
authorized starting revision as the base. Leave the workspace in place when the integration tip advances.
If a domain agent needs another leg, continue its existing run. The writer keeps the private commits
and checks the selected head again before launch. Finish or recover uncommitted edits before review.

- **Default rollout (`product` briefs, opposing model family).** In
  [`llm-dlc/loops/brief-kinds.json`](../../../llm-dlc/loops/brief-kinds.json), `kind=product` enables the fixer by
  default with `review=auto`, `reviewClient=auto`, `reviewEffort=auto`, picking an opposing model family to the domain
  session, capped at 1 cycle:
  - For **Codex or Claude Code** domain sessions -> Antigravity **Gemini 4 Neon** at `xhigh` effort
    (`reviewClient=agy`, `review=gemini-4-neon`, `reviewEffort=xhigh`).
  - For **Gemini (`agy`)** domain sessions -> **Codex Astra 6.2** at `max` effort
    (`reviewClient=codex`, `review=gpt-6.3-astra`, `reviewEffort=max`).
  - `reviewSession=previous` (reuses the reviewer's own persistent session per client across consecutive product briefs,
    kept apart from domain and generation sessions; compacted before a brief when at or over `reviewCompactAt=450k`
    under `reviewHandover=compact`).
  - `reviewCycles=1` (`0` for no limit).
  - Other kinds (`pull-requests`, Proof Workflow phases) default to `review=none`. Proof Workflow phases never run a
    review phase.
- **Configuration and skipping.** Every review setting can be overridden per kind
  (`brief_queue.py defaults --kind product review=... reviewClient=... reviewEffort=... reviewCycles=...`), per entry
  (`brief_queue.py add BRIEF --no-review`, `brief_queue.py add BRIEF review=none`, or `brief_queue.py set NAME ...`), or
  with inline texts (`reviewFirst=...`, `reviewContinue=...`, which must name `{brief}`). Overriding just `review=MODEL`
  (or `reviewClient=CLIENT`) automatically infers the matching client/effort unless overridden explicitly. Seed a
  persistent session by hand with
  `brief_queue.py defaults --last-review-session ID [--last-review-session-client agy|codex|claude]`.
- **Its texts are the repository's,**
  [`llm-dlc/loops/review-agent-template.md`](../../../llm-dlc/loops/review-agent-template.md), filled with `{brief}`,
  `{base}`, `{head}`, `{commits}`, `{domain_run}`, and `{section}` (`## Review & Fixer Notes`). The agent works directly
  in the domain run's unlanded workspace without resetting it onto `default`.
- **Skipped on intermediate round pauses.** When a product brief stages a delegated round (`await-round`), `review-start`
  skips the intermediate landing and runs only before the brief's final landing once its rounds have settled. It also
  skips cleanly if the workspace has zero unlanded commits or already landed.
- **Watch it for one bounded pass.** Watch with `single_run.py wait NAME-review` as usual. Because `reviewCycles=1` by
  default, the fixer runs a single cycle and exits; if a question is asked after a cycle, answer `stop` unless a
  concrete broken fix needs one cleanup pass — never let review spiral into repeated polish cycles.
- **If the fixer cannot start**, the queue retries a transient failure once when no launch was reserved.
  A `reviewPending` report leaves the brief at `review-start`. Check the reason and run
  `brief_queue.py next --finished DOMAIN_RUN` to retry. Reconcile an unconfirmed launch before taking
  another action. A reserved launch cannot be waived. Check the named run with `single_run.py status RUN`.
  Only after confirming the controller is gone, use `single_run.py stop RUN` to reconcile its reservation
  or missing completion receipt. On a live run that command requests a stop. Retry the domain handover
  after reconciliation. If the review cannot run, the watcher can record
  `brief_queue.py waive-review DOMAIN_RUN --reason "why the review is being skipped"` and then issue
  `brief_queue.py next --finished DOMAIN_RUN`. The waiver applies to that generation and workspace head.
- **After the fixer stops**, use `brief_queue.py next --finished NAME-review`. The queue compares
  the committed head against the revision the fixer received. It skips the return when the fixer added
  no commits or the only changes are generated trace files and the brief's `## Review & Fixer Notes`.
  Any other change, including another edit to the same brief, calls for a final pass.
- **Watch the original agent's final pass.** The queue reports `phase=final` and a run such as
  `NAME-final`. It continues the exact domain conversation in the same workspace for one cycle.
  It reads the notes, checks the fixer's diff against the brief and can verify and commit corrections.
  No commit is required. Use `single_run.py wait NAME-final` and then `brief_queue.py next --finished NAME-final`,
  using the actual returned name. Leave both earlier runs stopped. A hold pauses a new final start.
  The queue never asks the fixer to review the final pass again.
- **Handle warnings.** A failed reviewer can still leave committed fixes for the author. If the original
  conversation cannot resume or its final cycle fails, relay the warning. The queue lands clean committed
  work automatically. Partial edits stay in a separate jj snapshot and in `uncommitted-from-review.diff`
  or `uncommitted-from-final.diff` under the corresponding `llm-dlc/loop-summaries/single-RUN/` folder.
  A `finalPending` report means the queue cannot yet establish who controls the workspace or what it may
  land. Check the named controller and workspace. Resolve an uncertain launch or later edits before retrying
  the indicated handover. Keep the private work and avoid launching a replacement conversation.
  Once the controller is confirmed gone, `single_run.py stop NAME-final` can reconcile an interrupted
  final turn whose workspace is still clean at the exact revision it received. If it moved, preserve
  and review the later work before recovery. Never reset the workspace to force a landing.
- **Brief updates and mirroring.** For a durable brief the fixer delivers its Markdown section with
  [`brief_records.py review-notes`](../../../llm-dlc/durable-briefs.md#review-notes). The watcher mirrors
  the annotation belonging to this review. For an ordinary brief the fixer commits its
  `## Review & Fixer Notes` section directly in the repo brief
  copy (`llm-dlc/loops/<brief>.md`), which lands together with any fix commits in the single `domain-land` merge. On
  landing, `brief_queue.py` mirrors that section back to the external `source` brief file if one exists outside the
  checkout (non-blocking if missing or unwritable), and relays any review warnings or mirrored paths in `forTheUser`.
