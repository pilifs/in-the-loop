---
name: review-findings
description: Walk through what sync.py flags and what it redacted for review, one group at a time, and prepare the commands that settle them.
disable-model-invocation: true
---

Go through what `sync.py` raises with the user, and help them decide each one. The user decides. You show the evidence, recommend, and write down what they chose.

Start with `python3 factory redaction list`. If the comparison is absent or stale, use
`python3 factory redaction impact`. Report holds by number only. Use `python3 factory redaction show H7`
for counts. Leave the separate private terminal command to the person. A hold can stop the checkpoint
before claim checks and scanning, so report those as unchecked.

After blockers, look at `python3 factory redaction list --due` and `python3 factory redaction show R12`.
Mention stale or incomplete coverage. Offer `python3 llm-dlc/tools/sync.py review refresh` to the user.
Leave the first refresh and private inspection to them. A masked marker alone needs no approval.
For reminders the person may use `sync.py review snooze`, `seen`, `reopen` or `undo` in private.
Leave hold history, preview and restore to them too. Never use a reminder to settle a disclosure question.

There are two things to go through, and they are not alike:

- **Errors** (`ERROR`): something the redactor removes is still in a file, or a file is broken. These must be settled before a push.
- **Redacted values** (`redacted`): a value of a review kind (a public IP address, an IPv6 or MAC address, another user's home directory, an authorization or cookie header, a long token of unknown format) that the redactor replaced by a marker, `[REDACTED:kind#id]`, because nobody had approved it. Nothing waits on these. Going through them is for the logs' readability: an approved value is kept in logs made afterwards, and is put back in a log that is not uploaded yet. A published log stays as it is.

A row marked `warn` is a value of a review kind that still stands as found, in a log made before redaction by default or in a run record. It is redacted before its log is uploaded, so it needs a decision only if the user wants it kept.

**You never record a decision.** Approving a value is a person's call, made in their own terminal, where they see the real value. Don't run `sync.py allow approve`, `sync.py allow add`, `sync.py allow rekey` or `sync.py review accept`, don't edit `llm-dlc/allowlist.json` or `llm-dlc/reviewed-findings.json`, and don't suggest the `!` prefix, because it runs in this session and is refused. If a command is refused, that is the safeguard working. Say so and carry on: don't look for a way around it.

Output lands in a published transcript, so use only the masked commands below. Don't open a raw transcript or a log to see a value, don't read the tools' state folder (it holds the values and the key their ids are made under), and don't ask the user to paste one.

1. Run `python3 llm-dlc/tools/sync.py check` and `python3 llm-dlc/tools/sync.py review`.
   If `check` reports an `ERROR` that is not a finding (a missing log, a stale file), name it and offer to fix it.
   `check` also says how many logs it left out because they are older than the redaction rules' stamp. Findings in those logs aren't reported, so say so if the note appears.
   If there is nothing open, say so and stop.

2. Group the rows by kind and by what they look like, so that the user decides a group at a time. Run `python3 llm-dlc/tools/sync.py review show ID` for each one, to see the words around it. Don't guess from the masked value alone. A redacted row shows no part of its value in your session, which is a log ("its mask is shown at a person's terminal"): the words around its marker are what you have. A redacted row whose value "is not held on this machine" can be listed and cannot be approved: say so and leave it.

3. For each group, errors first, tell the user in a sentence or two what it appears to be and why, and give your recommendation. Then ask with AskUserQuestion:
   - **Keep it readable** (a redacted value that is harmless, such as a section number read as an address): you propose it for the allow list, with a reason in the user's terms.
   - **Leave it redacted**: nothing to do. This is the default, and the right answer whenever it is unclear what the value is.
   - **Real** (an error): stays open. Say what fixes it. It might be a new rule in `llm-dlc/tools/redaction_rules.py`, followed by `sync.py stamp`, or, for a log already published, `sync.py unpublish SID SHA --reason TEXT`, which is the user's call.

   Findings of kind `local-secret` or `account-id` can never be accepted, so they are always real. If the excerpt is too little to judge by, say so, and tell the user that `sync.py allow approve --show-values` prints the real value in their terminal before it asks for confirmation.

4. Propose what the user wants kept readable yourself, one command per reason:

   ```bash
   python3 llm-dlc/tools/sync.py allow propose ID ID --reason "why"
   ```

   The id is the one in the marker (`review` lists it). A proposal records the id, the kind and the reason: not the value, and no masked value. The allow list refuses kinds the redactor removes (`ERROR` findings such as an email); for those, give the user `python3 llm-dlc/tools/sync.py review accept ID --reason "why"` to run instead.
   Then ask the user to run `python3 llm-dlc/tools/sync.py allow approve --show-values` in a terminal that no agent reads, not in this session. It prints every proposal's real value (masked without the flag) and asks once for `false positive`, with no rescan, and commits the decision itself, so nothing is left for you to commit. Remind them to read those values before confirming, since you have seen only masked ones.

5. If `check` notes that approved entries are still named by a plain hash, tell the user that `python3 llm-dlc/tools/sync.py allow rekey` renames them under the machine's key, that it is theirs to run, and that `--dry-run` shows what it would do.

6. When they say they're done, run `python3 llm-dlc/tools/sync.py allow` and `python3 llm-dlc/tools/sync.py review` and report what is still open. Then commit the updated lists, following `CLAUDE.md`. List anything that was left redacted or marked real, with the fix an error still needs.
