# What the memory limit report could see

## Before the change

On `84dbe9ea4fa69058df18e753dcfc74cba91cd9b4` the command had one enrolled conversation with a recent
verified start in a made-up client. Nothing ran under a limit. The command and the ordinary, full and JSON
renderers used stand-ins for the journal, installation, client, programs, scopes and stops.

| Only the client scope changed | Last start and current check in the old text | JSON `last` and `withoutNow` |
| --- | --- | --- |
| Empty | works, 0 Python programs without | `"limited", 0` |
| List unreadable | works, 0 Python programs without | `"limited", 0` |
| Two matches then a vanished entry | works, but 2 programs run without the limit | `"limited", 2` |
| Two matches then a readable nonmatch | works, but 2 programs run without the limit | `"limited", 2` |

The answers in each pair were identical. Moving the failure between two independent clients with two matches
each also left the full text and JSON unchanged. So did losing the sixth of six empty lists. Even a warning
in the sixth row alone would fall below the ordinary 15 lines.

## After the change

The same four answers keep `"last":"limited"`. In [the report](../../factory/services/python_limit.py),
`scopeCheck` qualifies `withoutNow` for each enrolled conversation.

| Observation | Current check in the text | JSON `scopeCheck` and `withoutNow` |
| --- | --- | --- |
| Empty | None seen, check complete | `"complete", 0` |
| List unreadable | Count unknown, client scope unreadable | `"unreadable", null` |
| Two matches then a vanished entry | At least two seen, incomplete | `"incomplete", 2` |
| Two matches then a readable nonmatch | Two seen, check complete | `"complete", 2` |

With no readable matches and an unreadable entry the count is also `null` and the check is `incomplete`.
If no client was found, the check did not run (`"noClient", null`). No new start is inferred from a scope.
A readable program carrying a conversation's mark in the client scope is outside this particular limit.
The check cannot establish that every launch got the limit.

[Report.test_a_failed_read_never_looks_like_a_completed_count](../../factory/test_python_limit.py) failed against
the original service at the revision above, mounted read-only in an isolated test. It passed with the change.
Moving the failure now changes which row carries the minimum, in the text and JSON. With the only failed read
in row six the ordinary answer names the affected agent on line two. For two conversations sharing one client,
one list read preserves the matching conversation's count while both checks flag the unreadable entry.
Nothing attributes that entry to either conversation.

All inputs to these comparisons were invented. They establish report behavior only. The limit, activation and
[the open finding](../../verification/findings.md#vf-152-an-agents-own-script-without-a-memory-limit-took-down-its-whole-window-and-other-sessions-work)
are unchanged.
