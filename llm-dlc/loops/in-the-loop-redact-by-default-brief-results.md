# Redact what review would flag, by default, and let approval restore it: results

The brief is [`in-the-loop-redact-by-default-brief.md`](in-the-loop-redact-by-default-brief.md). One agent worked on it on 2026-12-04 in the workspace `in-the-loop-foundation-domain-streams`, on `onsllqqu` (`develop` as it stood after the Proof Workflow wave's landings of that day). It had no setup phase and queued no job: every test is unit or tool tier, and the replays run in seconds.

## Stopping point

The work is done when all of this holds, and each line can be checked from this page:

- a value of a review kind is a marker in a sealed log unless a person approved it, an unreviewed redaction is a note, an approval puts the value back in a log that is not uploaded yet, and a published log's bytes never change, each with the cheapest test that fails on the code before, tagged in `lib/tests/costs.json` (*What was built*);
- markers and allow-list entries are named by a keyed id, and the re-keying of the allow list is a command, tested on copies (*What was built*, *The replays*);
- the three replays of the brief's *Acceptance* ran, and this page has their counts (*The replays*);
- `ARCHITECTURE.md`, `llm-dlc/specification.md`, `llm-dlc/operating-notes.md`, `llm-dlc/README.md` and the skills that speak of findings say what the code does, and the change proposed to `CLAUDE.md` is here for the user (*For the user*);
- republishing published logs is written up and not built (VF-114), and VF-100 says how the change bears on its items 1 and 2;
- the rules are stamped with `sync.py stamp`, and `check` reports 0 errors.

**Reached, on 2026-12-04.** Every line holds, and nothing is queued or running. The rules are stamped (`3db172584cee`, 2026-12-04T18:00:32Z), after a pass over every transcript and log under the final rules that found no open error. The work is one commit on `onsllqqu`, not landed and not pushed: the landing is the watcher's, and three things are the user's (*For the user*): re-keying the real allow list, `CLAUDE.md`'s wording, and the decisions VF-114 and VF-100 ask for. None of them holds anything up.

## What was built

Redaction policy 10. The six review kinds are `public-ip`, `ipv6`, `mac-address`, `other-home-dir`, `auth-header` and `long-token`; the detection patterns are as they were.

| What | Where | Tests (all in `llm-dlc/tools/`) |
|---|---|---|
| **A marker in place of the value.** After everything the redactor removed before, each value of a review kind that no approved entry names becomes `[REDACTED:kind#id]`. It is found where the scanner finds it (colour codes stripped, positions mapped back); text two rules find is named by the later rule; an approval is of the value, whatever kind names it; the rules then run again until nothing changes, so a marked log is one the rules leave as it is. What a value is only the start of goes with it, as `[REDACTED:rest]`: the rest of a header's value, the dotted tail of a token, what is left of a value that overlapped another. Pool workers mark as the process does. | `redaction_rules.py` (`Rules._mark`, `_reach`, `marker`, `MARKER_RE`), `redactor.py` | `test_redact_by_default.Markers` (13 tests) |
| **A keyed id.** `finding_id(kind, value, key)` is HMAC-SHA256 under a key of 32 random bytes in the machine's state folder, mode 0600, made once (the first writer wins), and itself one of the machine's secrets, which the redactor removes wherever it is quoted. A marker holds its first 16 hex digits. The kinds the redactor removes keep the plain hash. | `redaction_rules.finding_id`, `sync.finding_key` | `KeyedIds` (3), `test_literals_note` |
| **The values, kept privately.** What each marker stood for is written to the machine's private record of findings under a lock, with the sessions it was marked in: it is how `allow approve` shows a person the value, and how a marker is put back. | `sync.remember_marked`, `remember_findings` | `Values` (2) |
| **A note, never an error.** `check` says per session how many values stand redacted that nobody reviewed, how many a person approved since (to be put back before the upload), and how many stand as found in logs of before policy 10 (to be redacted before the upload). A log is `eligible` or `refused` for publication: there is no `needs-a-person` any more. A proposal waiting is a note. `stamp` proposes nothing. | `sync.check_sessions`, `judge_sealed`, `cmd_stamp` | `test_performance.Caches`, `Stamp`; `Scans` (3), `Decided` (1) |
| **Sealed again before the upload.** A log that is not published and holds a marker of an approved value, or a raw value of a review kind, is sealed again: approved values back, unapproved ones marked. The result is read under the rules before it goes anywhere, and if putting a value back would complete something the redactor removes, nothing is put back in that log and it is sealed again for the unapproved values alone. A withdrawal of the log a log was sealed again as stands for the log itself. The new log is stored, sealed in the private archive beside the old one, and published under its own digest. The digest the commit names and the digest published are recorded together: `logs[OLD].resealed` in the manifest, a `resealed` publication fact, and `resealed: ["SESSION/sha256:OLD=sha256:NEW"]` in a promotion's receipt, which `trace`, the session summary, the inventory, `release show`, `adopt-logs` and the push gate all read. A published log is asked of the CDN first and never sealed again. | `Rules.resealed`, `sync.Uploader.sealed_again`, `promotion.publish_pending`, `inventory`, `public_receipt` | `SealedAgain` (6); `test_performance.Uploads` (5 new); `test_promotion.Writer.test_a_log_whose_marker_a_person_approved_is_sealed_again_and_the_receipt_names_what_was_published` |
| **The allow list by keyed ids.** A proposal holds an id, a kind, a reason, who and when: no value and no masked value. An approved entry counts by its value under any name. `check` accepts an entry named under this machine's key, by the plain hash of before (a note: run `allow rekey`) or under another machine's key (a note), and counts an approved entry by its value whatever names it, so one list may hold approvals from several machines. A proposal made before policy 10 is approved by the name it has and then named under the key. With no readable key, `propose`, `approve` and `rekey` refuse. `sync.py allow rekey` renames every entry under the key: a person's command on the list itself (one typed confirmation, the decisions that were in order recorded as theirs, the list committed), anyone's with `--dry-run` or `--copy PATH`. It refuses to write a list whose approved entries are not exactly the ones it read, and says which proposals it could not rename because their value is no longer held on the machine. | `sync.rekeyed`, `rekey_allowlist`, `allowlist_problems`, `cmd_allow` | `AllowList` (10); `test_review`, `test_delegation` |
| **Listings that show no value.** `review` lists a redacted value by its marker's id; `review show` shows the words around the marker. In an agent's session, which is itself a log, no part of a redacted value is printed, its mask included; only a person at a terminal is shown the mask. | `sync.open_findings`, `show_finding`, `shown_mask` | `test_performance.ReviewShow` (2) |

Documentation in the same commits: [`specification.md`](../specification.md#redaction) (policy 10, *What nobody has looked at*, *Markers and their ids*, *What is not detected is still published*, the allow list and what an approval changes, the `resealed` field, the caches), [`ARCHITECTURE.md`](../../ARCHITECTURE.md), [`operating-notes.md`](../operating-notes.md) (two rules: a value of a review kind waits for no one; the key and the values are private, and a test computes ids after it points the state folder at its own), [`README.md`](../README.md), and the skills `/review-findings`, `/publish` and the redaction page of `/orchestrate-run`.

## The replays

[`verification/experiments/redact-by-default/replay.py`](../../verification/experiments/redact-by-default/replay.py) runs them, and prints counts and digests only. `world` builds a scratch world outside the checkout (a repository with a bare remote, a home and a state folder of its own, a folder for the CDN and one for the archive's store, as a promotion's rehearsal sets them) and drives this checkout's `sync.py` in it as a subprocess. `keys` runs here. What they printed on 2026-12-04, against the code as committed, is kept in [`results/`](../../verification/experiments/redact-by-default/results/).

**Redaction.** The log of jsoup #2595's generation that holds the 105 section numbers of the HTML Standard as found (session `01a2400f-be56`, log `b8e103b8cee1`, 1.5 MB, sealed under policy 9: the numbers that became the 105 `public-ip` proposals of `rnxxpwrx`) is the transcript of a stand-in phase's session, in a repository with no allow list.

- `sync.py commit` seals it under policy 10 with 105 `public-ip` markers, one a value, 105 of 105 section numbers. The rules find no value of a review kind left in the log, and nothing they remove.
- `sync.py check`: 0 errors, 0 warnings. The session's note: "105 value(s) of review kinds (public-ip ×105) are redacted in 1 log(s) not uploaded yet, and nobody has reviewed them".
- The phase's line changes `phase.md` and its session's manifest, metrics and summary: no allow list. `sync.py decisions --at` finds every decision in order, and `sync.py checkpoint --rev` put the phase on the stand-in remote's `develop`.

**Restore.** In the same world:

- `sync.py release` promoted the phase on the stand-ins and published its log in the folder, markers and all.
- The session wrote on and committed: a second log, 105 markers, not uploaded.
- The 105 approvals the real list got on 2026-12-04 were written into the scratch repository's copy of the allow list, under the scratch world's key, and recorded as a person's in the scratch state. `check`, still 0 errors and 0 warnings, now says: "105 value(s) a person approved since stand redacted in 1 log(s) not uploaded yet: each log is sealed again with them before its upload".
- The second `sync.py release` sealed the second log again ("105 marker(s) put back to a value a person approved, 0 value(s) of review kinds redacted") and published it as `b958764cfb4a`: 105 of 105 section numbers back, no marker left, and byte for byte the log that sealing the transcript under the approvals gives. The log as first sealed was not published. The receipt in the stand-in tag names both digests, and `release show` and `trace` say so.
- The first, published log is byte for byte what it was, under the same name, and still holds its 105 markers.

Nothing real was promoted, uploaded or approved: the writer itself refuses unless its remote, its CDN and its store are a rehearsal's folders, the default run was skipped as a rehearsal skips it (the stand-in line has no test), and the real allow list has the same hash before and after.

**Keyed ids.** In this checkout, with this machine's key (read by `sync.py` alone):

- The 105 ids that `rnxxpwrx` published for the generation's proposals are plain hashes. Hashing the 3,276,800 dotted numbers of four parts (the first three up to 31, the last up to 99) took under four seconds and recovered all 105 values. The same candidates match none of the 105 marker ids of those values, hashed plainly with the kind or bare, under this machine's key or under a made-up one, and the ids under the two keys share nothing.
- `sync.py allow rekey --copy` on a copy of the real list (1,027 entries: 1,026 approved, 1 proposed) named every entry under this machine's key. The approved entries of the copy are, entry for entry, the decisions of the original, and none is left under a plain hash. No proposal was left that it could not re-key: the one open proposal's value is held on this machine. The real list was not written.

## Found on the way

- **An independent review found twelve defects in the first version, and all twelve are fixed.** A second agent was given the brief and the diff, none of the author's conclusions, and made-up values only. The ones that mattered most: a log withdrawn after it was sealed again was published a second time through the log its commit names; a marker replaced only the text a rule matched, so the rest of a cookie header or half a token went out with nothing reporting it (what a value is only the start of now goes with it, as `[REDACTED:rest]`); a restore the rules refused dropped the marking of unapproved values too; a proposal made before policy 10 could not be approved; and the marking stopped after three rounds. VF-115 lists all twelve, and what the review met that this change did not make.
- **Review findings were warnings, not errors, before this change.** No upload, checkpoint or promotion refused a log for one. What stopped the two landings of 2026-12-04 was the rule that an agent proposes each finding, the allow-list change that made on a phase's line, and the landing that refused it (VF-109). The change removes the reason to propose.
- **`sync.py upload` refuses a folder that stands in for the CDN**, by design: a rehearsal publishes through its writer alone. So the restore replay promotes on stand-ins with `sync.py release`, which is also the path a real log takes now.
- **The first `check` under the new rules read everything**: 732 sessions, 309 GB of logs decompressed, 21 minutes, 0 errors. Its 48 warnings were there before: 42 are one session's published logs in which the `signed-url` rule reads an older marker followed by a comma as a value (the rule matches the same text on `develop`; the patterns are out of this brief), and 6 are sources waiting for the user's answer.
- **`release show` did not say that a log was sealed again**: it now prints each, from the receipt.

## For the user

1. **Re-key the allow list**, at your terminal, when you choose: `python3 llm-dlc/tools/sync.py allow rekey --dry-run` shows the counts, the same command without `--dry-run` asks for one typed confirmation and commits. Until then `check` carries one note about it and nothing waits. On a copy it renamed all 1,026 approved entries and the one open proposal, kept every decision, and left none it could not rename.
2. **`CLAUDE.md`'s wording on findings** (your file; nothing in it was changed). Proposed, in place of the sentences named:
   - In the checkpoint bullet, "a push that would expose a conflict, a raw payload, a credential or an undecided redaction decision" → "a push that would expose a conflict, a raw payload, a credential or a redaction decision no person is recorded as having taken".
   - The bullet "`check` reports three levels…": keep it, and replace its last two sentences ("Any other published log with findings warns until a person decides. Review new logs thoroughly before they go out; a finding in a log not yet uploaded is still an error.") by: "A published log made before redaction policy 10 with findings warns until a person decides. Since policy 10 (2026-12-04) a value of a review kind (an address, another user's home directory, a header, a long token) is a marker in the log, `[REDACTED:kind#id]`, unless a person approved it: `check` counts the unreviewed ones in a note, and no commit, landing, checkpoint or promotion waits for a review. What the redactor removes is still an `ERROR` wherever it is found in a file. What no rule detects is published as before, so read a new log before it goes out."
   - The bullet "A finding that turns out to be a false positive stays raised until a person records it. …": replace its first three sentences (up to "nothing waits on it, and approving needs no rescan.") by: "A redacted value needs nothing from you. Propose one only when the log reads worse without it and you can say what it is from the words around its marker (`python3 llm-dlc/tools/sync.py review show ID`; the output is masked, and in your session shows no part of a redacted value): `python3 llm-dlc/tools/sync.py allow propose <id> --reason "why"`, with the id in the marker, commits the proposal itself, which holds no value. A proposal is a note in `check`. When the user approves it (`python3 llm-dlc/tools/sync.py allow approve`, in their own terminal, whenever they choose), the value stays in every log sealed afterwards and is put back, before the upload, in a log that is sealed and not uploaded yet; a published log does not change." The rest of the bullet (`review accept` for a kind the redactor removes, never approve or accept yourself, the merge exception of 2026-11-14, `review` and `/review-findings`) stands.
   - In the last bullet, "…and turns open warnings into allow-list proposals that `check` keeps warning about until a person decides; they need no action before the stamp." → "…and proposes nothing: a value of a review kind is redacted, not carried."
   - Add to the "Don't print secrets" bullet: "The key of the finding ids and the record of redacted values in the tools' state folder are private too: never read, print or name them in a command; only `sync.py` reads them."
3. **Republishing published logs** is VF-114: what it would take, and a recommendation to build it, if at all, as a person's command for named logs.
4. **VF-100**: its entry now says how this change bears on items 1 and 2. In short: item 1 (settling a recurring false positive where the value originates) no longer saves anyone a decision that something waits for, only markers in logs; item 2 (publishing before a promotion) would now freeze markers that an approval could otherwise still put back.

## Left

VF-115 holds the list, each with what would settle it. In short:

- The real allow list is still named by plain hashes until the user re-keys it; history keeps the ids and masked values of every proposal ever published.
- `llm-dlc/reviewed-findings.json` (the kinds the redactor removes) keeps plain hashes and masked values; keying it is the natural next step and was out of this brief.
- A delegated watcher's commands still print masked values into its own session.
- One key a machine: a marker is put back only where it was made.
- Rule defects the review met and this change did not make (line separators, a lone surrogate, an ordering of two rules, the `signed-url` guard): a change to the rules of their own.
- What no rule detects is published as before.
- Republishing published logs: VF-114, not built.

## Reproduce

```
python3 lib/tools/test_costs.py run --changed --from onsllqqu       # the tests of what changed
cd llm-dlc/tools && python3 -m unittest test_redact_by_default      # the 38 new tests alone, a few seconds
python3 verification/experiments/redact-by-default/replay.py world --scratch ~/.cache/in-the-loop/redact-by-default/replay
python3 verification/experiments/redact-by-default/replay.py keys --scratch ~/.cache/in-the-loop/redact-by-default/replay
python3 llm-dlc/tools/sync.py allow rekey --dry-run                  # what re-keying the real list would do; writes nothing
```

The `world` replay needs a workspace of this machine that stores the generation's log; `keys` reads this machine's key through `sync.py` and the allow list of the checkout, and writes only its copy.
