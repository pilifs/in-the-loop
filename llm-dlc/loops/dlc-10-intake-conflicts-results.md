# The intake list names drafts that block each other

Several drafts can lie in the inbox that look ready and still can't all be admitted. On 25 December 2026, at revision
`5371bed262c7`, `intake list` said nothing about that. The second draft was refused only after the first was admitted.
The list now has `conflicts` when there are any.

## Before and after

Eight made-up drafts formed four pairs. Before, all eight were listed without a remark. Now each pair is named once.

| The drafts share | Example | Why only one gets in | What the list says to do |
| --- | --- | --- | --- |
| The text | `manual/one.md` and `auto/two.md` with the same bytes | The document already belongs to an entry | Compare notes and attachments, then choose one |
| The file name | `manual/same.md` and `auto/same.md` | The file name already belongs to an entry, whatever `--name` says | Rename the others with their notes and attachments |
| The queue name | `alpha.md` and `alpha-brief.md`, or long names with the same first 40 characters | The queue name is taken | Preview the others with another `--name` |

## How it works

- `conflicts` in `factory/briefs/brief_inbox.py` groups the drafts in one pass over what the inventory has read already. It uses the
  same rule for queue names as the preview, and the same digest of the text as the admission.
- A group is left out when all its drafts also share something stricter. Two drafts with the same text can't both get in
  under another name, so that advice would lead nowhere. Otherwise groups can overlap: three drafts can share a queue name
  while two of them also share a file name. The strictest groups come first.
- Drafts that are still settling count, so that a list right after a batch was dropped is complete.
  A draft whose text can't be read doesn't count, and neither does one that already belongs to a queue entry. Their rows say why.
- The digest of the text stays inside. The list shows file names, the shared queue name and the remedy, never text, notes or digests.

## Checks

`test_a_listing_names_each_group_of_colliding_drafts_once` covers a clean batch of ten, all groups above with their exact order,
an empty neighbor, a broken attachment folder, settling drafts, private notes and that no file changes.
`test_a_named_collision_is_refused_and_an_admitted_draft_leaves_the_groups` admits one draft of a group and shows the three
refusals, the pending receipt and an unchanged preview of another draft. A comparison with the earlier code on one made-up inbox gave
the same rows, the same notice, the same saved list of notices and the same preview. The quick tests and the replays passed.
The slower tests have not run on this change.

The list compares drafts with each other. That a draft's name is taken by an existing entry is still said by its preview.

## Stopping point

Reached. One `intake list` names all collisions between waiting drafts. A clean list, notices, previews and admission are unchanged.
