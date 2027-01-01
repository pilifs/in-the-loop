# Review of Pairs client controls

The submitted settings revision `94b403eb833f` and the review revision
`63f11a176dec` were still private candidates at review. These observations
use disposable terminals, signatures and journals. They do not establish
that a live model honored a setting.

## Terminal checks

Review of `94b403eb833f` found that a targeted tmux send could also reach a
synchronized sibling. With an earlier identical slash command visible, the
first matching row could prevent Enter on the new command. A combined SGR
reset after a faint hint could also hide ordinary draft text from the
empty-prompt check. The reviewer added sibling, scrollback, same-length edit
and SGR controls in `63f11a176dec` and reported passing run
`e5e2411403a24052af6cb4a8a3af058b`.

## Settings and queue checks

On `63f11a176dec` a Claude stand-in hid its cursor for 350 ms after accepting
the window. The immediate second submission refused the unavailable prompt.
Only the first command reached the terminal. Passing a settings ID to
the ordinary proposal reader in a disposable ITL journal raised a missing
`packet` key. An idle Codex stand-in with queued work received a compact
request without any queue lookup. The controls below test the individual
effects before a live trial.

The new terminal control withholds the second prompt until the dispatcher
has observed the hidden cursor. After redraw it received the window once
and the effort once. Separate controls rejected a changed pane, a draft
and an expired wait. The journal checks found only settings events and a
normal refusal from the ordinary reader. The daemon tests blocked both
mutations on queued, incomplete and unavailable replies.

## Checks requiring an operator

A read-only sample matched the empty prompt shape on Claude Code 2.1.358,
Codex 0.180.0 and Antigravity 1.6.7. No input went to a live conversation.
An isolated Codex server recognized the queue method and rejected a
nonexistent thread. The terminal tests exercise exact input with stand-ins.
Check actual command interpretation, menus, settings persistence and
completion in an [attended trial](../../factory/pairs.md#check-a-client-version-before-first-use).
