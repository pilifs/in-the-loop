# Redact what review would flag, by default, and let approval restore it

## Outcome

Six review kinds stay in a log as found: `public-ip`, `ipv6`, `mac-address`, `other-home-dir`, `auth-header` and `long-token`. A log with an undecided finding can't be uploaded, checkpointed or promoted until an agent proposes it and the user approves it. On 2026-12-04 that refused two Proof Workflow landings (VF-109), and put 105 HTML Standard section numbers from one jsoup generation, plus one test file's name, in front of the user.

After this brief:
- **A value of a review kind is replaced at sealing by a marker**, unless an approved allow-list entry names it. The secret kinds the redactor already removes are unchanged.
- **An unreviewed redaction is a note, never an error.** No commit, landing, checkpoint or promotion waits on review, and proposing becomes optional, for readability only.
- **Approving restores the value** in every log sealed afterwards. In a log that is sealed but not yet uploaded, the value is put back at its marker before the upload, and the log is sealed again.
- **Nothing already published changes.**

Update `ARCHITECTURE.md`, `llm-dlc/specification.md` (its redaction sections), `llm-dlc/operating-notes.md`, and the guidance on findings, in the same commits. CLAUDE.md's wording on findings is the user's file: put the change you propose to it in the results page, for the user to apply.

## The marker must not reveal the value

`redactor.finding_id` is `sha256(kind \0 value)[:32]`, with no key. For a low-entropy kind it can be reversed by enumeration: every IPv4 address in minutes, a MAC address with a known vendor prefix, a home-directory name from a short list. `masked` narrows it further. `llm-dlc/allowlist.json` and the review list are published, so a finding that was proposed and never approved can already be recovered from its id. A marker carrying the same id would leak the same way.

Give markers and allow-list entries a keyed id: HMAC-SHA256 with a key held on this machine, like the other private state, never in a commit, a log or the archive's ordinary class. Keep the same value producing the same marker within a log, so a reader can still follow it. Write the re-keying of the existing allow list as a command, tested on copies. Agents never edit the real allow list, so the user runs the command, and it says which proposals it could not re-key because their value is no longer held here.

## Restoring before an upload, not after

A log is published from the bytes sealed at commit. When an approval names a marker in a log that is sealed but not yet uploaded, put the value back and seal again before the upload. Record the new digest beside the old one, and keep the original in the private archive. Logs already published are **not** republished: it is expensive. Write that option up in a finding, with what it would take, and don't build it.

## Order and scope

This runs after the current Proof Workflow wave and before `java-pr-proof-transfer-20`. It changes rule results, so finish with `python3 llm-dlc/tools/sync.py stamp` (not `--equivalent`).

Leave these out:
- VF-100's three items, which stay the user's separate decisions (say how this change bears on items 1 and 2);
- republishing published logs;
- the detection patterns themselves. What no rule detects is still published as today: say so plainly in the specification.

## Acceptance

Each item gets the cheapest test that fails on today's code, tagged in `lib/tests/costs.json`. Then replay these:
- **Redaction:** the logs of jsoup #2595's generation seal with markers in place of its section numbers. `check` reports notes, not errors, and a stand-in phase with such logs lands with no allow-list change.
- **Restore:** on a copy of the allow list, never the real one, an approval followed by a re-seal of a not-yet-uploaded log puts the values back; a published log's bytes are unchanged.
- **Keyed ids:** an IPv4 marker can't be matched by enumerating addresses without the key, and the re-keying command, run on a copy, keeps every approved entry's decision.

Never run a real promotion, push, upload or approval in a test.

## No setup phase

Queue this without a setup phase. The work is in this repository's tooling, and its replays use logs and stores already on this machine.
