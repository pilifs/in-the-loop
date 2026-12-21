# Reading the project's history

[Changes on develop](https://github.com/pilifs/in-the-loop/commits/develop/itl/changes/) · [Browse the files](../itl/changes/) · [All activity](https://github.com/pilifs/in-the-loop/commits/develop/)

Start with **Changes** for outcomes or **All activity** for individual commits. Collector subjects describe jobs that ran. A failed build can leave a prediction untested. Open the assessment for the checker verdict or the exact JVM observation. One commit can introduce several independent changes.

```sh
git log --oneline origin/develop -- itl/changes/
git log --oneline origin/develop
```

Keep both parents when looking for a result. Git may simplify the displayed history of a path. From the repository root, use the following commands with the relative file name and the original commit they identify.

```sh
python3 llm-dlc/tools/change_log.py origin "$NOTE" --rev origin/develop
git show "$COMMIT:$NOTE"
git show "$COMMIT:$EVIDENCE"
```

Use a full clone for origin lookup. A shallow boundary could make a later commit look like the original author. In a jj workspace without its own Git checkout, the default revision is the workspace's committed parent. Use an explicit commit ID with `--rev` during a merge.

The first command follows the exact path and bytes through all parents. It prints all origins and returns nonzero if the same file was introduced independently. The last two commands work in a plain Git clone. Follow evidence links at the introducing commit. A review path on the latest branch may have newer contents. The change records the original SHA-256.

## Recover the cited report

A change note can link to a results page that has since changed. When the note names a product
brief and cites its report, pass the note’s repository-relative path directly to the section reader.

```sh
NOTE=itl/changes/2026/12/events-linked-source-edition-78960d79d66e38c8.md
python3 llm-dlc/tools/doc_links.py --result "$NOTE"
python3 llm-dlc/tools/doc_links.py --result "$NOTE#where-the-work-stands"
python3 llm-dlc/tools/doc_links.py --read "$NOTE"
```

The first two commands open the cited report at the note’s unique introduction. The third opens
the brief accepted in that same commit. Both routes check the note and the report’s SHA-256.
A missing local note can be read from committed history. A conflicting copy, ambiguous origin,
shallow history or missing pin stops this lookup. For other evidence use
[the general history procedure](#reading-the-projects-history).

A report can cover several attempts. To check the request,
[compare the retained input](../briefs/README.md#recover-an-earlier-edition) with the accepted definition at the handoff commit.

## Record an outcome

Write one note for a significant capability, finding, decision, correction, regression or bespoke assessment. Keep routine operations, receipt bookkeeping and unchanged outcomes in All activity. A later editorial story can cite several outcomes and original commits. The directory `itl/highlights/` is reserved for those stories.

Run the preview at the repository root after preparing the supporting changes. For example, a change to the loop checker could use the following command.

```sh
python3 llm-dlc/tools/change_log.py note --kind capability --id initializer-loops \
  --title "Track concrete initializer loops separately" \
  --scope "Concrete iterations no longer consume the invariant synthesis limit." \
  --evidence lib/src/bmc/loops.rs lib/tests/loops.rs
```

Append `--write` to create the file. Include it and the evidence together in your usual `sync.py commit`. A preview creates no files. Save the human explanation in the title and scope. Use plain text and repository-relative evidence paths. Give a brief name with `--brief`. A finding keeps its provisional id and resolves via the [number map](../verification/finding-ids.json). A bespoke assessment needs `--kind assessment --case DIR` with its pinned comparison directory and evidence in that directory.

Preparation checks the evidence in the selected commit. If it differs, check which files
you included with `--only`. If the supporting files changed after the preview, regenerate
the uncommitted note with the final evidence and include only the new version.

Reuse an ID for a material revision to the same subject. The builder links its predecessor. An unchanged repeat produces no new note. To correct authored commentary, use the same ID and `--kind correction` with the existing evidence. Preserve earlier files. Never add a note to a commit already accepted.

## Standard project reviews

The writer prepares an entry for a first reported review and for a material revision. This includes a completed review whose answer remains open. Pending work, private staging alone and a collector location change produce no entry. The producer's own subject stays intact. Automatic reviews use the qualified intent, scope and evidence type. A finite JVM observation, a scoped proof and a Lean model answer different questions.

```sh
python3 llm-dlc/tools/change_log.py review "$CASE/review.json"
```

With a partial commit, prepare the companion using `--write` and name it together with the review in `--only`. A partial selection never takes an unselected note from the checkout. Without a partial selection the writer can build the companion directly from the frozen review. It prints the added path. Review evidence, decisions, permissions and release checks remain authoritative.

## A technical log without routine metrics

Run from the root of a Git clone. The optional range defaults to `origin/develop`.

```sh
python3 llm-dlc/tools/projection_history.py
python3 llm-dlc/tools/projection_history.py origin/main..origin/develop
```

The reader follows all parents. It omits only a metrics commit with both expected trailers,
the matching sole parent and a verified generated delta. Older unlabelled renders, mixed edits,
finding numbers and evidence remain visible. The labels make no claim about trust or release status.
GitHub's branch log and the ordinary Git log still contain every render.
