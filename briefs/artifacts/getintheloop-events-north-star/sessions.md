# The first session with ITL

A developer opens a familiar repository after using two agent sessions. They remember asking for a fix. They cannot remember which session made the change, which test ran, or what happened after the agent stopped. Give them a local way to retrace the work.

## Start from what ships

Read [the CLI](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/engine/cli/README.md#compare-two-attempts), [commit links](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/engine/cli/README.md#connect-a-session-to-work) and [the adoption test](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/engine/cli/tests/adoption.rs). The Linux command already works in a Git worktree. With a trusted build installed, use a disposable repository containing at least one commit. A first experiment needs no provider.

```sh
itl run -- true
itl run -- false
itl log
itl replay
```

The second command deliberately returns a failure. Run the lines individually. Use the session identifiers printed by `itl run` to try `itl link SESSION HEAD` and `itl why HEAD` in that disposable example. A link here is a deliberate test assertion. Neither command actually made a change.

The [foreground adapter](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/engine/adapters/README.md) observes a process. The [standard records](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/engine/standard/README.md) already distinguish sessions, invocation starts and finishes, gaps, commits, links, withdrawals and extensions. [Local histories](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/engine/local/README.md) are private and scoped to a worktree. Use this foundation. A user should get value before learning how those records are stored.

## Build an ordinary experience

**Record.** Put the simplest supported way to start recording where a new user will find it. No Java project, workflow declaration or custom question should be necessary. Explain what the adapter can observe before asking for access to richer local data. Include an example for someone who already uses an agent.

**Reopen.** Let the developer pick a recent session without copying an opaque ID. Show a short sequence of recognizable steps, their outcomes and the relevant files, tools, instructions or changes where actually captured. Offer more detail without dumping a transcript. Give a person with only process metadata an accurate, useful view. With an authorized provider adapter or an equivalent local recording, show the additional detail that makes a real session understandable.

**Follow.** From a commit, show the sessions that contributed, the basis of each connection and the relevant part of each session. From a session, let the user reach its commits. A shared file or a declared handoff can explain how two sessions relate. A nearby timestamp or a successful exit cannot establish contribution. Make confirming or correcting a proposed association easy.

## Try this sequence

| Step | Ordinary activity | What should be visible |
|---|---|---|
| 1 | Session A writes a failing example for a rounding rule. | The example and its failed check |
| 2 | Session B uses that example, changes the rule and obtains a passing result. | The handoff and a separate check, with the basis of the connection |
| 3 | A documentation session C overlaps but works on an unrelated file. | Its own history, without automatic attribution to the fix |
| 4 | The developer commits the example and fix together. | Both A and B, with the relevant work from each |
| 5 | Session B continues with release notes and another commit. | The later activity in B, clearly separated when reviewing the first commit |

Use real changes in a disposable Git repository. A tiny local script or recorded client can stand in for a model. Keep an explicit user assertion available where automatic evidence ends. The labels A, B and C belong only to this example.

## A small design choice with large consequences

The existing `Linked` assertion covers a session. [The report](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/engine/cli/src/report.rs) includes later invocations in that session. Preserve the original meaning when reading old histories. Explore a narrower assertion identifying an invocation, a set of contributions or a session boundary at the time a commit was linked. Ensure older readers cannot mistake a narrow claim for an unrestricted one.

A wrapper invocation, a provider conversation and a factory leg have different lifetimes. One parent session may span briefs. A new local invocation can resume an existing provider thread. Several worktrees may have separate private stores. Keep these relationships explicit when evidence exists. Use the simplest display that lets a person follow the work without first learning the storage model.
