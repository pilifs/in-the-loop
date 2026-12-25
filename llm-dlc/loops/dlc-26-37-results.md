# The intake reads only what it needs

Three small tasks. All three problems still existed on 25 December 2026 at `df96368b8d024607e7680348cf77f61477090f14`.

| Task | Case | Before | Now |
| --- | --- | --- | --- |
| 37 | The setups of the intake tests, without the tests themselves | 31 setups made 93 searches of the template folder, 248 reads and 31 parsers, in about 230 ms | 33 setups make one listing, 8 reads and one parser, in about 50 ms |
| 26 | One automatic draft is confirmed beside 100 others with a note and an attachment | 203 files opened, 200 of them not its own | its own text, three times |
| 26 | The same beside 400 others | 803 files opened | its own text, three times |
| Sign-in | After a commit the client says that its login has run out, and the message holds a U+2028 | the loop asks the watcher, whose login is the same | it stops and says that a person must sign in |
| Sign-in | The agent goes on after such a message, writes a U+2028, and the turn is cut off | the login counts as expired | it doesn't |

## What stays as it was

- Every test of the intake has files and options of its own. The parser gives its own list to a parse without `--set`, so each test
  gets a copy. The queue's code builds its parser as before.
- The check before an automatic confirmation follows the same rules, in the same code. A fresh edit of the draft's text, note or
  attachment makes it wait. The list of drafts, the search for conflicts and the notices still read every draft.
- The first part of draft 26 wasn't built: the list is fast enough.

## Checks

```sh
python3 lib/tools/test_costs.py run --changed --from 56c7d3c4931593c47703b64ddb4c4f5a1c99c700
```

- Each of 15 deliberate faults fails a quick test.
- The real loop ran with a stand-in client that commits and then reports an expired login, before and after, with an ordinary
  space and with a U+2028.
- All drafts, streams and runs in these checks are made up.
- The line this round began on stopped every quick check, because six guard tests of other rounds had no mark. The three commits
  were checked with exactly those messages passed over. The line has the marks since `56c7d3c49315` and is merged here, so the
  command above runs unchanged.

Not tested: tests that take over 0.2 seconds. Most of the intake's own tests are among them, and they use the changed setup.

## Stopping point

The intake tests read their templates once per class, and none can change what the next one starts from. A confirmation opens no
other draft. A rare line separator hides no message about a login and invents none.
