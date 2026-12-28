# Instructions for Antigravity (agy)

Read [CLAUDE.md](CLAUDE.md) in full before non-trivial work. It is the shared procedure for all three clients.
Before a fresh workspace, merge, default test run, separate build or external fetch, read the matching section of [operating notes](llm-dlc/operating-notes.md).

> Note: Do **not** create an `AGENTS.md` or `AGENTS.override.md` at the repository root — Codex reads those before `CLAUDE.md` and its instruction-parity check (`agent_client.py instructions --client codex`) fails if either exists.

## Non-Negotiable Rules (Always Active)

- **Version control (`jj`, colocated with `git`):**
  - Never run `git commit`. Use `jj --no-pager ...` when inspecting status/diff/log so commands never block on a pager.
  - Commit each finished, verified feature immediately without asking:
    `python3 llm-dlc/tools/sync.py commit -m "Summary line" -m "What changed, why, and how it was verified."`
  - When the working copy holds another session's uncommitted files, commit only yours with `sync.py commit --only PATH ... -m ...`.
  - If `jj` reports *"The working copy is stale"*, never run `jj workspace update-stale` yourself — run `python3 llm-dlc/tools/unstale.py` from the workspace root.
- **Generated trace files & publication:**
  - Never hand-edit `llm-dlc/traces/`, `llm-dlc/index.json`, or `LLM-Trace` commit trailers (`sync.py` owns them).
  - Never push `main`, create promotion tags, or run `sync.py push` / `sync.py release` unless the user explicitly asks (or runs `/publish`).
- **Person-only decisions & secrets (enforced by `.agents/hooks.json` and tool guards):**
  - Never edit `llm-dlc/allowlist.json` or `llm-dlc/reviewed-findings.json`, and never run `sync.py allow approve|add|vouch|rekey`, `sync.py review accept`, `sync.py delegate on`, `single_run.py message` (to change the message), `jobs/pipeline.py sources allow|replace`, or `artifacts.py withdraw` (except `--dry-run`). Use `sync.py allow propose <id> --reason "..."` instead.
  - Never pass `--skip-tests` to `sync.py push` or `sync.py release`: `--skip-tests REASON` is for the user alone.
  - Don't print secrets: `llm-dlc/infra/langfuse/.env`, `~/.config/llm-traces/cloudflare-token`, `~/.config/llm-traces/r2-credentials`, the wrangler OAuth token, and Antigravity's own `~/.gemini/antigravity-cli/antigravity-oauth-token`. Transcripts are published. Don't print raw transcripts or `~/.claude.json` either, and test redaction with made-up values only, each built from pieces at run time and never written as one literal: the checkpoint refuses a credential-shaped value new to the remote, made up or not ([operating notes](llm-dlc/operating-notes.md#a-tests-made-up-credential-is-built-at-run-time)). The tokens in `~/.config/in-the-loop/` are never read, printed or named in a command. The key of the finding ids and the record of redacted values in the tools' state folder are private too: never read, print or name them in a command; only `sync.py` reads them.
- **Verification jobs, tests & runs:**
  - Queue proofs, model checks, setup jobs, and anything over 1 minute or 1 GB via `python3 jobs/pipeline.py submit` (or `/run-setup`), following `CLAUDE.md#verification-jobs`.
  - Follow the [quick-test decision table](llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays).
    Preview the exact scope first. Under quick-only orders use `--quick-only` at both steps, including
    `python3 factory test run FILE --quick-only` or `python3 factory change check --from BASE --quick-only`.
    A file leaves the series and replays due. Respect stricter orders. Report omitted tests. The user controls `--slow`.
  - In Pairs check your assignment and `python3 factory pairs mailbox` on join, return or a missed notice.
    Follow [the mailbox procedure](factory/mailbox.md). Only the original conversation may use
    `/usr/local/lib/itl-pairs/dispatch read --next` directly. Verify, reconcile and acknowledge each ID separately.
    Keep [one background wait](factory/pairs.md#collect-messages-in-antigravity) with the eight-hour bound,
    five-minute grace and manual paste fallback. Mailbox watches stay in the foreground.
  - Never start a run or invoke `/orchestrate-run` as a step of your own work (VF-045).
- **Temp files & sandbox notes:**
  - Keep temporary files off `/tmp`; use a directory under `~/.cache/in-the-loop/` (never inside the checkout).
  - On Linux hosts where `jj`, `cargo`, `node`, or `z3` symlink into `~/tools` or `~/.cargo`, ensure those paths are mounted read-only (and `~/.config/jj` + trace state writable) via Antigravity settings when running inside the terminal sandbox.
- **Architecture:**
  - Follow [the shared editing rule](CLAUDE.md#architecture). Local changes belong with the component. Revisit the design principles when a shared guarantee changes.
