# Decision on recording ordinary OpenCode and Pi sessions

**Proposed, off by default.** Today ITL can [import a saved stream](../engine/cli/README.md#read-saved-opencode-and-pi-streams).
Opening either client in a terminal does not start recording. This proposal
would extend [the repository recording switch](../engine/cli/README.md) only
for clients the user explicitly selects. Existing enrollments would stay unchanged.

## What the user would approve

Show the effective profile, exact file changes and affected repositories
before installation. Enroll one repository for this user, including its linked
worktrees. Keep each worktree's history separate. Never change an unrelated
plugin, extension, account, permission or model setting.

| Client | Proposed addition | Main risk and safeguard |
| --- | --- | --- |
| OpenCode | A versioned, ITL-owned v2 server plugin in the active plugin directory, usually `~/.config/opencode/plugins/`. | A shared server sees other projects. Verify each event's session location before forwarding it. Recheck enrollment in ITL. Forget the association on a move. Never infer ownership from the server's directory. |
| Pi | An ITL-owned module in the active extensions directory, usually `~/.pi/agent/extensions/itl.js`. Honor `--agent-dir` and `PI_CODING_AGENT_DIR`. | Reloads, branch changes and temporary sessions can look like resumes. Check the session and worktree on every start or switch. Give temporary sessions a process-only identity. |

## What would be saved

**The recorder would run with the client's permissions.** A user-level
plugin can load even in projects outside enrollment. It could read prompts,
files and credentials. The [Pi permissions model](https://github.com/earendil-works/pi/blob/968e93846beaa5c881d32ed95dd8b7be072e323f/packages/coding-agent/docs/extensions.md)
makes data minimization a responsibility of the recorder. Keep its code
small enough to audit, with no dependencies or network calls. Check
enrollment before forwarding metadata and time out quickly to avoid
holding up the client.

Keep local metadata for session starts, resumes, branches, turn boundaries,
tool categories, observed results, compactions, usage and failures. Use opaque
identifiers. Exclude prompts, paths, arguments, tool output, reasoning and error
text. Do not grant tool approval, modify a prompt, call a model or publish data.
A recorded tool call alone cannot establish which commit or job it produced.

Use one recorder per invocation. Explicit stream capture and managed workers
would suppress the ordinary recorder. Deduplicate callbacks, unsubscribe on
reload and bound the queue. Recording failures must leave the client usable.
`itl agents` would show whether each recorder was installed, observed, missing
events or unsupported. Unknown worktree ownership means no recording.

## How to stop

* **One launch.** Honor `ITL_HOOKS=off`. An existing OpenCode server may
  have inherited different settings. Use a standalone process for a reliable
  per-launch opt-out without disturbing other sessions.
* **One repository.** `itl agents off` would stop accepting new events
  immediately across its worktrees, including from previously loaded plugins.
  Keep the existing local history.
* **Last repository.** Remove only unchanged files installed by ITL. Report
  edited files for manual review and explain when a reload is needed.
* **If the recorder malfunctions.** Start Pi with `--no-extensions` to
  suppress extension discovery. For OpenCode, [disable the plugin by ID](https://github.com/anomalyco/opencode/blob/e78283a2217c8c7501c5b45a4687ab1781f8e8c2/services/site/src/docs/content/plugins.mdx)
  by prefixing its ID with `-` in `plugins` and restart the affected server.

**Recommendation.** Approve each client independently only after a rehearsal
shows isolation between two repositories, a clean resume, no duplicate events,
visible loss and immediate opt-out. Installation and any real-client trial
remain separate user decisions.
