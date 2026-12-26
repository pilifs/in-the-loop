# Three repairs from the slower tests, and archiving right after a commit

Round zip-9, 26 December 2026, on `e5685dd52a351848e947fa0724779abe47cb9766`. The slower tests had run on the integrated line and three of them failed. The fourth part repairs a fault that [an earlier round](escape-c-results.md#a-commit-that-leaves-early-archives-nothing) had recorded. Everything here uses made-up repositories and archives.

## A stopped domain could not be restarted

`brief_intake.py` read the prefix of the writer's refs through `writer_runs`. `a83d3c1e34d2` removed that import there, so each confirmed or previewed restart ended in an `AttributeError`. No work was lost, since it ended before anything changed.

The queue asks the same question before it lends a parked domain's workspace, with a copy of the same Git command. Both now call [`has_commits`](../../factory/landing/writer_workspace.py). The quick test asks a real, tiny repository:

| The session's commit | Before | Now |
| --- | --- | --- |
| none, or only one from before the launch | `AttributeError` | starts anew |
| another session's, prepared or on the line | `AttributeError` | starts anew |
| its own, prepared | `AttributeError` | refused |
| its own, on the line | `AttributeError` | refused |

A look through the product code for other names read from a module that no longer has them found none.

## The rehearsal's test runner did not start

The rehearsal copies a list of files into a repository of its own and runs the tests there. `7a50a15543cb` gave the runner a new module, `javac_cache`, that the list lacked. Behind that failure was a second one: since `10c224b13f34` the runner also reads the folder `lib/tools/test_guards`. Both are in the list now, and the files are copied with their mode. The folder's scripts keep tests away from live clients, and without the mode they wouldn't start. The quick test starts the copied runner in an empty folder, because a folder that is read doesn't show in the imports.

## The word that left a message

`test_a_log_closes_while_the_writer_is_measuring_the_session` expected the word "stale" in a refusal. `36ee549d3eaf` moved the check into one function for a session's metrics and its summary, so "stale metrics" would be wrong for half of its uses. The new message, "more logs closed during rendering", says what happened in both. No code reads the text. Only the test changed, and it now expects those words with the session's name.

## Run records are archived right after the commit

Both ways to commit archived the workspace's private run records in their last line. An exit before it skipped them, and a file that was rewritten before the next commit was then in no archive.

| Exit after the commit is made | Archived before | Now |
| --- | --- | --- |
| `sync.py commit`, the working copy changed meanwhile | yes, but later than the change | yes |
| a plain `jj commit`, the working copy changed meanwhile | no | yes |
| `sync.py commit --submission`, repeated, finds its receipt | no | yes |
| the hook of a plain commit, repeated, finds its receipt | yes, unless the working copy had changed | yes |
| the hook of a plain commit that is on the line already | no | yes |

The archiving now comes directly after the commit, before the workspace is refreshed. In the test, the file is rewritten at that very moment and the committed version is still in the archive.

**When it fails,** the commit, its receipt and its exit status stay as they are, even if the hook log can't be written either. One file that fails no longer holds back the others. The failure is counted on stderr, and in the answer of a plain commit's hook, whose stderr nobody sees. Both give only the number and kind of errors, because session logs become public. The private hook log has the details. Antigravity's hook still gets an empty answer.

**What is owed** is noted in the archive before the first file is archived, and the note goes away once everything is. So a killed commit leaves it too. The next commit or sync of any workspace tries again, which also covers a workspace's last commit. `python3 llm-dlc/tools/artifacts.py status` names the folders.

- Each commit makes a note of its own and removes only those that were there before it listed the files. Otherwise one of two commits at once would remove the note of a newer file that the other couldn't archive.
- The note names the folder by its real path, device and inode. If it is gone, a link or another folder by then, nothing is read there, and the status says so.
- A folder that can't be read, or only a part of it, stays owed and holds up no other one.
- A commit elsewhere skips a folder while a commit there is archiving it. Otherwise both would store the same part.

Thirty deliberate faults, each put in alone and only in memory, were noticed: twenty-seven in this part and three in the question for a session's commits.

**What stays:** a file that can't be archived and is rewritten or deleted before the next try is lost to the archive. The failure was said at the time. If the archive can't even take the note, only the next commit or sync of the same workspace catches up. The clients' display of the hook's answer was not tried with a real client, and the whole rehearsal job has not run.

### One unreadable note stopped every workspace

The review found this after the handoff of `0f1aaa5572f5`, with a throwaway archive. All notes were read before the committing workspace's own records. If one note could not be read, the commit archived nothing and left no note itself, and the status stopped. Once the note could be read again, a later commit caught up its folder, but nobody knew of the workspace that had committed in between.

Now each note is read by itself, and counts only if its content matches the digest in its name. The first repair lacked that, so a damaged note with the right number of fields still stopped the status. A closed, damaged or changed note holds up only its own folder. The status names the note, and that workspace's own next commit settles it, since the note is found by its name.
