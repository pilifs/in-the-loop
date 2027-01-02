# What would disappear with the session manifests?

Use this offline check before changing storage. It computes the baseline from independently frozen source observations. It can compare a candidate and four store listings to that baseline. It has no service, credentials, source discovery, write path or authority to switch anything. Keep the Q94 archive warning and the existing writer and publication checks in force.

## Try it on invented data

Run the following in Bash from the checkout. It creates a fresh private directory and runs the commands in an empty environment. Only the fixture generator writes a bundle. Never name a real store.

```bash
umask 077
D=$(mktemp -d "$HOME/.cache/in-the-loop/parity-XXXXXXXX")
mkdir -p "$D"/{tmp,state,archive,lists,store,cache,config,data}
parity_fixture_command() {
    env -i PATH=/usr/bin:/bin LANG=C.UTF-8 HOME="$D" TMPDIR="$D/tmp" \
        XDG_STATE_HOME="$D/state" XDG_CACHE_HOME="$D/cache" XDG_DATA_HOME="$D/data" \
        XDG_CONFIG_HOME="$D/config" ITL_ORIGINALS_HOME="$D/archive" \
        ITL_ORIGINALS_STORE="dir:$D/store" ITL_ORIGINALS_CACHE="$D/lists" \
        ITL_ORIGINALS_UPLOAD=manual python3 -B -m "$@"
}
pin=$(parity_fixture_command factory.session_parity_fixture "$D/full")
parity_fixture_command factory.landing.session_parity baseline "$D/full" --pin "$pin"
parity_fixture_command factory.landing.session_parity compare "$D/full" --pin "$pin"
empty=$(parity_fixture_command factory.session_parity_fixture "$D/empty" --empty)
parity_fixture_command factory.landing.session_parity compare "$D/empty" --pin "$empty" || test "$?" = 1
```

The [fixture](../build/publication/sessions/session_parity_fixture.py) fixes the answers by hand. Expect 13 occurrences in 10 sessions, including a helper, a tail, an uncommitted log and a detached output. Four occurrences and one withdrawal depend solely on manifests. One earlier log has a recorded absence and no cut ID. One output is excluded. The three public captures include two with identical bytes. Both public origins verify three, even though the replacement uses four objects. The empty control reports four missing objects only at the replacement.

## Comparison interface for cutover

Call `factory.landing.session_parity.audit(root, pin, baseline=False)` with an absolute local `Path` and the independently retained SHA-256 of `index.json`, or use the CLI above. The CLI emits one JSON object. Store the invocation pin separately with the protected report to identify its inputs. Never put private identifiers, paths or payloads in tickets or public results.

- Exit 0 means `status` is `baseline` for the source-only check or `agrees` for a complete comparison. Exit 1 means `differs`. Exit 2 means `incomplete`. Check both `differences` and `gaps` on every attempt. A gap takes precedence. No result certifies retirement or authorizes a release.
- `schema` is `session-parity/v1`. `mode` selects the check. `sources` counts expected inputs, loaded inputs and rows. `expected` counts occurrences, clients, kinds, sessions, bindings, custody, evidence and decisions. `manifestOnlyOccurrences` counts occurrence IDs unique to the three layouts together. `manifestOnlyWithdrawals` counts names whose withdrawal is absent from every other decision source. A recorded absence, exclusion or missing legacy cut ID remains visible on success.
- `expectedStores` counts logical occurrences. In comparison mode `candidate` gives observed logical counts and `stores` the physical checks. A reason such as `legacy.extra-object` concerns only that origin. Gaps include missing inputs and unverified bytes. Differences include missing, extra, changed, duplicate, forbidden and ambiguous items. Counts may overlap. A partial comparison describes only the supplied evidence. `work` carries measurements separately from the verdict.

## Pin an export

This is the private operator procedure. It requires already authorized, frozen exports. Keep originals and every mapping to opaque IDs within their existing custody. Do not copy restricted records into ordinary storage. If any projection needs more access or disclosure authorities disagree, stop and ask the owner. The comparator neither takes snapshots nor verifies the operator's authority.

1. Freeze the complete range of ancestors of `revision` excluding ancestors of `base`, the policy versions, the workspace roster and a common positive integer cutoff. Keep the mapping from this cutoff to source offsets, snapshot generations, page heads and final batch numbers with the protected export. Reconcile changes during collection through that point. If that cannot be done, leave the input missing. Never replace an unreadable source with an empty list.
2. Project each legacy source independently as described below. Preserve pre-existing occurrences and distinct captures of equal bytes. Keep the reference-to-occurrence mapping with its evidence. Do not infer a cut from a digest. Have a separate reader prepare candidate observations. Derive the approved physical plans independently of observed objects and receipts. Pin each export and retain the index hash apart from the directory. A matching hash proves only that the supplied projection has not changed. It cannot detect an omission already in the export.
3. Run `baseline` on the frozen inputs. It needs neither candidate nor stores. For a comparison, reuse the exact boundary and source pins. Add the candidate, four plans and four listings to a new index. Use only storage-local evidence approved for this comparison. Keep private bytes under the protected root with restricted custody isolated. If only references can be supplied, report the gaps. Recheck with the same pins. Resolve discrepancies at the source before considering a new pin.

### Files and bounds

Use regular, singly linked local files under a dedicated directory without symlinks. No remote names, database handles, client settings or default credentials are accepted. Each JSON file is at most 64 MiB. Each byte stream is checked in blocks of at most 64 KiB against its declared length. Use lowercase hexadecimal for all hashes. Never supply a short digest.

`index.json` has exactly three fields.

- `schema` is `session-parity/v1`.
- `boundary` holds `base` and `revision` (40 hex each), `policies` with nonempty `normalizer`, `scanner` and `disclosure` version strings, `cutoff` and `workspaces` (1–10,000). Use integers from 0 through 2⁵³−1 for counts, offsets and generations unless a narrower bound is stated.
- `files` maps each input name to the SHA-256 of its exact `NAME.json`. Each file contains exactly `name`, `boundary` and `data`. Its `boundary` is the SHA-256 of the UTF-8 bytes of Python `json.dumps(boundary, sort_keys=True, separators=(",", ":"))`. The file name binds both role and origin. Pin the raw bytes of every file, including the index.

Every source and the candidate supplies the following shape as `data`. Batches run from 1 to the separately recorded last number without holes. Use an explicit empty batch for a known empty source.

```json
{"through":7,"last":1,"batches":[{"number":1,"rows":[]}]}
```

### Independent observations

Use the following source names. Keep one row per occurrence per source and binding. Project only the listed fields. Keep raw URLs, reasons, headers, prompts and provider data outside the JSON.

- `traces`, `changes-traces`, `llm-dlc-traces` cover `traces/`, `changes/traces/`, `llm-dlc/traces/` respectively. Visit every manifest in scope, including previous layouts. Include every `logs` entry, current `log`, `subagents[].log` and commit pointer, including pointers outside the log table. Preserve older cut metadata when a newer current pointer has the same digest. Project `withdrawn` and presence of a URL (`address`) as booleans and `resealed` as the successor digest. Omit absent marks.
- `trailers` covers each LLM-Trace line, including concurrent and digestless references. `commits` includes checkpoint, manifest and index bindings. `jobs` includes the flat and sharded job results and their bindings. For each include `binding`, an opaque identifier of the link. Keep distinct links distinct.
- `providers` starts with the client inventories, including helper links, ended and uncommitted sessions and bytes after a commit. Use Claude project files including detached tool results, Codex rollout identities and parent links, Antigravity conversation and parent rows and any supplied OpenCode and Pi checkpoints. `raw` independently covers raw custody occurrences and stream generations including detached outputs. Keep raw and redacted streams distinct.

Each capture has exactly the following identity fields in addition to those source-specific fields. Labels are nonempty strings up to 512 characters. Use null where a legacy coordinate or byte fact is unknown. All sources referring to the same occurrence must agree on the identity. Retain a separate unbound reference when the join cannot be justified.

```json
{"occurrence":"ref","session":"a","client":"codex","kind":"main","access":"ordinary",
 "stream":null,"generation":null,"cutId":null,"sha256":null,"bytes":null}
```

`client` is `claude-code`, `codex`, `agy`, `opencode`, `pi` or `unknown`. `kind` is `main`, `coactive`, `helper`, `uncommitted`, `tail`, `tool-output` or `successor`. A non-null `cutId` is a SHA-256 with a stream and generation. `sha256` and `bytes` describe the decoded content. Every manifest observation needs a digest.

Supply `file` for authorized decoded bytes in `ordinary/FILE` or `restricted/FILE` as selected by `access`. Raw and tool outputs require restricted access. Only successful byte verification yields `verified`. Otherwise give `state` as `reference` (default), `unreadable`, `absent` for a recorded historical gap, or `excluded` for an explicit exclusion. A bare reference, corrupt file or read failure leaves coverage incomplete.

### Release evidence and candidate

Each decision observation carries `session`, `sha256` and `disposition`. Strip the algorithm prefix after validating it. Add `successor` only to a `resealed` observation. Each successor needs its own capture and decision. Supply the following projections even if empty.

- `attempts` contains `attempted` and `verified` upload history. Neither attempts nor historical addresses authorize release.
- `facts` contains publication facts in time and append order, oldest first. Keep `public`, `withdrawn`, `unpublished`, `withheld` and `resealed`. The latest fact applies and any withdrawal persists.
- `ledger` contains effective writer receipts for `public`, `withdrawn`, `unpublished` and `resealed`. Distinguish the named and represented digest. Confirm the take-down disposition independently of the event name. `tags` uses validated reachable release receipts, including trailer, subagent and session coverage, `public`, `withdrawn` and `resealed`. Only affirmative release evidence from facts, ledger or tags can put a name in the public set.
- `fences` contains `withdrawn` or `unpublished` for every affected representation including pending readback. `closures` contains effective ordinary archive `withdrawn` or `withheld` decisions by digest alone, omitting `session`. Preserve permanent withdrawals across closure generations. `workspace-0` through `workspace-(workspaces−1)` each contain every `withdrawn` mark from that workspace, including marks absent from the promoted tree.

Withdrawals, holds and a person's pending unpublication deny public access. A withdrawal replaces an earlier public fact. A later positive fact or competing current authority still produces a discrepancy. Two competing successor digests leave an unresolved mapping even when a withdrawal settles the denial. Original and successor decisions are separate. If a session and digest together identify both an ordinary and a restricted capture, a public decision alone cannot distinguish them. The check reports incomplete coverage and withholds the name.

Verified ordinary copies belong to `archive` unless withdrawn, withheld or ambiguous. Restricted copies stay in `private`. Both release plans must cover exactly the independently public, verified ordinary captures with access `public`.

The `candidate` input has three row types in the same batch format. Include one capture per occurrence with its identity fields and effective `state`, one row per binding with `source`, `binding` and `occurrence`, and one row per session and digest with `session`, `sha256`, effective `disposition` and `successor` (null when absent). Include pending names and historical denials. Use `pending` for a name without a decision. The physical comparison independently checks claims of recoverable bytes.

## Physical evidence for each store

Supply one independent plan (`plan-STORE`) and one inventory (`STORE`) per destination. Both name the same `store` (`archive`, `private`, `legacy` or `replacement`) and positive integer `cutoff`. Use exactly the fields below.

- The plan adds `items`. Each item names one allowed occurrence with its exact `occurrence`, `stream`, `generation`, `cutId`, `sha256`, `bytes` and `access`. Preserve unknown legacy identities as null. Add `encoding` (`identity` or `gzip`) and a nonempty ordered `parts` array. Each part has an opaque `key`, encoded `bytes` and encoded `sha256`. Concatenating the parts then decoding must reproduce the logical length and digest. A gzip member may span parts and a stream may contain multiple members.
- The inventory adds `source` set to `origin`, a nonempty `snapshot` string, `pages` and `reconciled`. Each page repeats `snapshot`, gives its consecutive `page` number from 1 and has an `objects` array and Boolean `last` true only on the final page. Even an empty store needs a final page. The final reconciliation repeats `snapshot` and gives `through` equal to the cutoff and `objects` equal to the listed count. The supplier must reconcile all changes through that boundary before attesting a stable snapshot.
- Each listed object repeats the three part fields and adds a local `file` ID and `receipt`. The receipt repeats the three part fields plus `store`, `source` set to `origin`, `generation`, `access` and `encoding`. Only the file ID goes to the isolated reader. Use 1–128 ASCII letters, digits, dots, underscores or hyphens, starting with a letter or digit.

`expected` and `verified` count occurrences. `parts` counts distinct planned keys. `objects`, `bytes` and `receipts` count listed entries, their encoded lengths and supplied receipts, including invalid ones. Identical approved representations can serve multiple occurrences. Incomplete listings cannot establish absence. Counts alone cannot certify parity.

## Compare work on equivalent inputs

The optional `work` object has `baseline` and `candidate` readings. Each side carries an `inputs` pin (64 lowercase hex digits), `clients` and `stores`. Use a SHA-256 over the same ordered workload description on both sides, including occurrences, source versions, range and policy. The comparison checks supplied pins and collects nothing. It cannot verify how the readings were made.

An example for one side uses invented counts.

```json
{
  "inputs": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "clients": {"codex": {"sourceReads": 2, "sourceBytes": 100, "scans": 1,
    "scannedBytes": 80, "gzipPasses": 2, "gzipBytes": 160,
    "files": [{"device": 1, "inode": 2, "blocks": 8}]}},
  "stores": {"archive": {"payloadBytes": 60, "metadataBytes": 20, "objects": 1,
    "classA": 2, "classB": 1, "retries": 0, "temporaryBytes": {"modelled": 90}}}
}
```

Supply observed counters as integers from 0 through 2⁵³−1. Use `{"modelled": n}` for an estimate and omit unknown counters or supply null. Output metrics have `basis` (`observed`, `modelled` or `unknown`) and `value` (null for unknown). Use only clients in the expected inventory. Count every read, scan and gzip pass, including repeated input bytes. The remaining client fields are `normalizedBytes`, `commitWaitMs`, `transferredBytes`, `peakScratchBytes` and `queueLagMs`. For each of `archive`, `private`, `legacy` and `replacement`, report steady payload, metadata and objects separately from temporary duplication, requests and retries.

For `files`, supply at most 100,000 entries per side. Use unsigned 64-bit device and inode numbers for one filesystem inventory and allocated 512-byte blocks. Hard links count once per client and once across the whole side. Only `physicalBlocks` leaves the comparison. An empty list establishes zero. A modelled block total can replace the list for a client. With multiple clients, missing or modelled lists leave the combined total unknown.

`comparison` is `comparable` for matching pins with readings for every expected client on both sides. Different known pins always give `incomparable`, including store-only readings. Different client coverage on two populated, pinned sides also gives `incomparable`. Missing evidence otherwise gives `unknown`. Compare only fields with values on both sides. An invalid counter, unexpected field or client, or conflicting size for one file identity raises the `invalid-work` issue and suppresses the readings.

## Review controls

The same three [fixture tests](test_session_parity.py) failed on the submitted implementation `f1b4e4e9e6d7` before landing and passed on `833611e98487`. The inputs were invented. These controls exercise the comparison rules independently of any extraction or transfer.

| Input | First observation | Corrected result |
|---|---|---|
| A public fact followed by a withdrawal in the next batch | Reported a conflict | Agrees with the withdrawal. Reversing the order still reports a conflict. |
| A withdrawn or withheld name with two proposed successors | Counted six ordinary captures | Counts five. The denial holds and the unresolved mapping stays visible. |
| Two store-only readings with different input pins | Reported unknown | Reports incomparable. Removing a pin leaves the comparison unknown. |
