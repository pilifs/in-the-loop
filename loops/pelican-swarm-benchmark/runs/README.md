# Review editorial rehearsals

[Open the offline demo](demo/index.html) in a local checkout. On GitHub, download the page and open it in a browser. Source links need the checkout layout.

[Keep the title](cover-only/results.md) · [Change the title](cover-and-title/results.md)

What does the editor need to reopen when choosing the runner-up cover?
These are two scripted decisions on the bicycle storyboard. They contain no entrant submissions, panel data or measurements of book quality.

```sh
pelican_runs=loops/pelican-swarm-benchmark/runs/review.py
python3 "$pelican_runs" list
python3 "$pelican_runs" show cover-only --json
python3 "$pelican_runs" compare cover-only cover-and-title
python3 "$pelican_runs" browse "$HOME/pelican-runs.html"
```

The alternate cover reopens assembly. A different title also reopens the opening and closing spreads.
The [reader](pelican_runs.py) compares spread IDs in the order requested. Reverse the pair to see which spreads become usable again.

## Keep a rehearsal

Each folder holds one [run record](cover-only/run.json), the [recorded output](cover-only/rehearsal.json) and the author's [report](cover-only/results.md).
The record names the loop, stable ID, title choice and two file digests.
The output names the history and receipt digests and lists which parts stay usable or need work.
A directory rename preserves identity. Reusing an ID is an error.
An absent or changed report removes the report link. A missing or inconsistent output removes its observation.
These checks assume a trusted run record. They cannot establish who authored it.

For another rehearsal keep a new ID, the exact JSON printed by [the studio](../studio.py) and a short results page.
Pin both files in a new `pelican-rehearsal/v1` record.
The reader examines regular data files only in immediate child directories.
It skips missing or invalid records and never runs code supplied by a record.

Ordinary review needs only Python 3.11+ on Linux. To regenerate the two decisions independently, use the [studio commands](../README.md#try-the-runner-up-cover).
[The loop checks](../../check.sh) compare the full recorded output bytes with fresh receipt-checked output from the distributed itl client.
