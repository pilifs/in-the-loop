# New briefs stay visible after a damaged list of notices

The watcher keeps `seen.json`, a local list of the drafts it was already told about, so that nobody is told twice.
On 25 December 2026, at revision `5371bed262c7`, damage to that list still hid new briefs or ended the look at the inbox.
Now it costs one repeat for each affected draft.

## Before and after

One auto drop and one manual draft, both already announced. The list is then damaged, and the inbox is looked at
now, one second later and after more than 900 seconds.

| Damage | Before | After |
| --- | --- | --- |
| Torn, empty or not text | An error at every look, no draft named | Both named once, then quiet, then the reminder for the auto drop |
| A list, a number, a text or `null` in place of the table | `AttributeError` at every look | The same |
| Very deep nesting | `RecursionError` at every look | The same |
| One row that is `null` | `AttributeError` at every look | Only that draft is named again |
| The auto drop's row without a time, or with a text as its time | An error at every look, no draft named | Only that draft is named again |
| The same in the manual draft's row | Quiet, because nothing reads that time, and the row stays damaged | Only that draft is named again, and the row is repaired |
| One time that is NaN, infinite or far in the future | The auto drop is never named again | It is named again |

The error had a second effect. `brief_queue.py watch` saves what it has said about ended phases and jobs before it looks
at the inbox. When the look then failed, that message was marked as said and never shown.

## What changed

- `earlier_notices` in `factory/briefs/brief_inbox.py` reads the list. It drops the rows that can't be used and keeps the
  others with their time. Content that can't be decoded counts as an empty list.
- `notice` writes the list again whenever it differs from what the inbox shows, also when there is nothing to announce.
- A denied read or a failed write stays visible as `problem`, and the list on disk stays as it is. The drafts are named beside it.
  Without the list nobody knows what was said, so they repeat until the error is gone. Before, only the error was shown.
- The queue, admissions, the five quiet seconds, the single notice of a manual draft and the reminder after 900 seconds are unchanged.

## Checks

`test_a_damaged_list_of_notices_costs_one_repeat_and_hides_no_draft` covers 13 kinds of damage beside an empty draft
and one that is still being written, at 0, 899 and 900 seconds. `test_a_file_error_stays_visible_beside_the_drafts_and_resets_nothing`
covers the denied read, the failed write, private notes and a damaged queue, which still stops the look. Both fail
against the earlier code. The quick tests and the replays passed. The slower tests have not run on this change.

## Stopping point

Reached. A damaged list of notices can no longer hide a good draft or end a look, and the next look is quiet.
Only that list is ever repaired.
