# Which sources should a reviewer reopen?

A print shop posts a state for each job. Can you reuse an earlier source
reading when the post still says `ready`? Compare a diff with Core ITL,
then check the original records independently. Review the actual candidate
separately. This exercise never grants approval.

## Prepare two private projects

Use Python 3.11+, Git and an existing `itl`. From this folder, start a shell
with a disposable home. Keep this directory private. Use a new one on each
run to preserve the first answers.

```bash
umask 077
mkdir -p "$HOME/.cache/in-the-loop"
d=$(mktemp -d "$HOME/.cache/in-the-loop/recheck.XXXXXXXX")
mkdir -p "$d"/{tmp,state,cache,data,config,archive,lists,store}
env -i HOME="$d" PATH="$(dirname "$(command -v itl)"):/usr/bin:/bin" \
  TMPDIR="$d/tmp" LANG=C.UTF-8 XDG_STATE_HOME="$d/state" XDG_CACHE_HOME="$d/cache" \
  XDG_DATA_HOME="$d/data" XDG_CONFIG_HOME="$d/config" ITL_STATE_DIR="$d/state" \
  ITL_ORIGINALS_HOME="$d/archive" ITL_ORIGINALS_CACHE="$d/lists" \
  ITL_ORIGINALS_STORE="dir:$d/store" ITL_ORIGINALS_UPLOAD=manual \
  GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null bash --noprofile --norc
```

In that shell, run [the generator](prepare.py). For a blind trial give the
reviewer just the generated projects and the steps through [Record each
decision](#record-each-decision). Keep the worked example and the generator
separate until both decisions are written. Prepare an independent answer
from the raw sources first.

```bash
python3 -IBS prepare.py "$HOME/projects"
cd "$HOME/projects/one"
git init -q
sha256sum base.json before.json after.json alternative.json
cat base.json before.json after.json
diff -ru before after
```

Git supplies a local identity. The four JSON files are manifests. Each
revision ID is the SHA-256 of the file itself. Check each parent against
that ID, starting at the base. Each tree has a separate inventory and a
hash per source file. A diff exit of 1 means differences.

## Record each decision

In `one`, start with the roster, earlier sources and ordinary diff. For
every job, write down which sources to reopen, which you could skip and
what evidence you lack. Keep this list before opening `.itl`.

Ask **which unchanged answers have changed support, and which claims
have no evidence that would let me carry them forward?** Use the
[upstream comparison](../../../engine/cli/README.md#did-the-inputs-behind-this-case-change).
The question reads each posted state. Work out the required state separately.

```bash
answers=$(mktemp -d "$HOME/answers.XXXXXXXX")
itl ask board/state --input early --save before --json > "$answers/early.json"
itl ask board/state --save after --json > "$answers/later.json"
itl questions compare before after --upstream --json > "$answers/scan.json"
cat "$answers/scan.json"
```

Keep each `saved.sha256` from the command output separately from the
[exported answer](../../../engine/cli/README.md#prepare-an-answer-for-review).
Check `definition_sha256` against the base question and each inventory
`revision` against its manifest. Set `id` to a job from the roster.
Repeat the last command for a changed and an apparently unchanged job.

```bash
read_board_answer_pin() {
  python3 -c 'import json, sys; print(json.load(sys.stdin)["saved"]["sha256"])' < "$1"
}
early_pin=$(read_board_answer_pin "$answers/early.json")
later_pin=$(read_board_answer_pin "$answers/later.json")
itl questions verify before --pin "$early_pin" --export "$answers/before.answer"
itl questions verify after --pin "$later_pin" --export "$answers/after.answer"
itl questions compare before after --upstream --case "${id:?choose a job}" --json
```

Record your revised list and the deciding records. Now read all sources.
Starting at each job, follow every `needs` entry to its end. Compare
source IDs, values and links with both inventories, including jobs with
no starting record. Resolve file names relative to their own trees.
Apply the rule in `base.json`. Repeat with `alternative.json`, which uses
the `after/` tree. Check ancestry and scope even when bytes match.

In `$HOME/projects/two`, initialize Git again. Start with the roster and
ITL, record a list, then use the diff and earlier evidence. Check all
sources before comparing with the preparer's answer. Separate corrections
by the same reviewer from new observations. Count distinct opens and
repeated requests, including shared responses and recovery work.

## Follow a changed input

Return to `$HOME/projects/one` and follow the path behind `ash` all the way back.
Try `itl questions compare before after --upstream --case ash --values-for p1`.
Would the nearest change give you the same decision? Then match every
changed source with its inventory record. In these projects the filename
stem is the record ID. Try `itl questions where p7 --answer after` and
expect an unknown observation.
If a source has no record, use the original `needs` lists to find its
consumers. Even a complete list of IDs cannot establish that every link
was captured.

## Decide what to reopen

Treat a nearest change as the start of a search. Another change further
along the same path may decide the outcome. A gap, a missing job and an
input absent from the inventory each require a source check even if no
change appears. Leave unavailable evidence unresolved.

Reuse a previously checked fact only for a direct extension with the same
question, scope, roster meaning and fully accounted inputs. Verify the
file pins and the complete dependency path first. Read an affected path in full
if its coverage is uncertain. Reopen the whole roster on a rewrite, a
change of scope, or a missing input whose reach you cannot bound.

For example, on the ordinary extension you can avoid reinterpreting
`p6.json` once you establish the complete path for `birch`. Recompute
that decision on the alternative. An identical inventory can serve
different rules. Reassess the current revision on its own merits.
