# One refused page no longer keeps the other trace pages back

Round zip-q38, 26 December 2026, on `665fa90888f3b13f694a6924a3682932875df764`. The hold, the sessions and the repository in all tests are made up.

## One page held up all of them

The writer checks every commit for text of a case that a person keeps private. The rendering of the trace pages is one commit, so one refused summary kept all of them back. Each new attempt rendered everything again and was refused again.

A page can get such text although its landing was allowed. A person can let exact versions of files and messages go out, and a rendering quotes those in a new file that nobody has decided on.

| | Before | Now |
| --- | --- | --- |
| a summary with refused text | the whole rendering is refused | the text is left out, and `*This part is not shown.*` stands in its place |
| a page that is refused all the same | the whole rendering is refused | this page keeps its earlier version, the others go out, and the log says how many stayed behind |
| a refused rendering | rendered again up to 20 times | rendered again only on another line, or once something about the holds has changed |

What is left out is a whole part: a commit with its message, a prompt with its reply, a file name, a title or a note. The other words of a part are about the same thing. A page that isn't refused comes out exactly as before, also a version that a person let go.

[`page_check`](../../factory/landing/held_line.py) asks the same rule as the writer's guard, which has moved into two functions for that and is otherwise unchanged. It only sorts pages out beforehand. The guard still checks the finished commit.

When the state of the holds changes, the next rendering covers all sessions once. So a part or a page comes back without anybody having to remember which one was missing. The ledger keeps only two checksums and the refused revision, no session and no path.

Twenty-seven deliberate faults, each put in alone and only in memory, were noticed.

**What stays:** `metrics.json` repeats commit titles and prompts, and the overview repeats titles. Nothing is left out in those, so with a refused title they keep their earlier version. Pages that a merge renders again, or that somebody renders in a checkout without the writer, aren't sorted out. The guard refuses them as before.

## Clearing a hold does not end the guard's refusal

Found while testing how a part comes back, and not repaired here. `held_results.py clear` promises that everything goes on. But if the collection of the case was replaced on the line before, the guard doesn't look at the decision and still refuses its text. So a cleared case can't land, and a part that was left out stays out. The tests show the return with a guard that no longer excludes anything. Whether a cleared case should pass is a person's decision.
