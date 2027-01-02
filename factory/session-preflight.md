# Compare a frozen session export offline

**Inactive rehearsal.** The [comparison](../build/publication/sessions/session_preflight.py) has no registered command,
store clients, source defaults or write callbacks. Leave the [cutover](session-cutover.md) stopped.
Even a complete match establishes only that these selected observations agree. The owner still
has to decide whether a real export is authorized. No real data was used here.

## Start with an invented comparison

Follow the [isolation procedure](session-store-parity.md#repeat-the-small-comparison) in a new
private directory, through the empty list check. Add the following settings to the clean
environment inside that function before importing anything. Set `ITL_WORK_HOME` and `ITL_JOURNAL`
to `"$D/work"`, `ITL_ORIGINALS_OFF` to `1`, `ITL_HOOKS` and `ITL_LANDING_RELAY` to `off`,
`CODEX_HOME` to `"$D/codex"` and `CLAUDE_CONFIG_DIR` to `"$D/claude"`. Keep the isolated
`ITL_ORIGINALS_CACHE`, empty local stores and the single approved timing file.
Use an offline environment with the checkout read-only for the examples.

```bash
session_store_check -c 'import factory, artifacts
for role in ("ordinary", "restricted"):
    assert not list(artifacts.store_for(role).list(""))'
session_store_check lib/tools/test_costs.py run --no-retry --dry-run factory/test_session_preflight.py
# Continue only with a permitted quick selection.
session_store_check lib/tools/test_costs.py run --no-retry factory/test_session_preflight.py
session_store_check -m factory.session_preflight_example small
session_store_check -m factory.session_preflight_example large
```

The [example](../build/publication/sessions/session_preflight_example.py) creates only disposable local sources. The small
case runs all five [native observers](session-store-parity.md) before freezing their reports.
It includes a primary with exact receipts, a retained cut, a silent end, an unbound tail,
a restricted original and equal rendered bytes under different rights. The large case has an
independent expected population of 8,205, including 8,201 raw observations, over 16 MiB of
inventory metadata alone, 1,046 events and one pending request. Its destination observations
are withheld. Both cases require the same result on two cold reads. The process peak in KiB
includes fixture generation. Index bytes count SQLite pages in the two private projections,
excluding the supplied export, temporary journals and filesystem overhead.

## Later export and invocation for Filip

1. First decide the purpose, admitted inputs and custody. Require read permission for **every**
   selected byte, including protected inputs and withdrawn material needed for comparison.
   Stop if unavailable. Keep these files outside logs, repositories and ordinary caches.
2. Under one owner fence freeze the complete Git base, ordered range, tested tip, writer,
   provider and workspace positions, policy with denials and closures, continuation position,
   pending requests and five destination identities and generations. Obtain the original
   independent inventory, protected witness, expected portable selection and independently
   scoped Q173 observations. Include every denied occurrence. A candidate listing cannot define
   the expected population. The owner must attest range completeness, the mapping to one
   cutoff, source coverage and the [protected witness](session-occurrences.md) at freeze.
   The offline reader has no way to rediscover that evidence.
3. Supply the flat export below on an immutable local mount. Keep the canonical selection
   and its independently authenticated SHA-256 outside it. Require a current check for this
   exact purpose, selection and denial epoch. Revocation or uncertainty returns `None`.
   Do not calculate that answer from the received files. Use separate owner-only absolute
   directories for the export and `TMPDIR`, with no symlink components. Keep the same
   isolation as the invented exercise. Disable network and all live clients.
4. In that authorized offline caller invoke the following Python API. The caller may write the
   returned counts and closed reasons to the designated private report. No exception detail,
   names, file digests, URLs, receipt IDs or source records belong there.

```python
from factory.services.session_preflight import compare

result = compare(export_directory, authorized_selection_bytes, current_authorized_digest)
```

After interruption give `resume=original_authorized_digest`. A restart rebuilds the projections
from byte zero. A different pin, interruption or revoked selection gives no credit. Never use an
earlier partial index. A failed stage leaves independent results visible. Only `compared` with
`eligible=true` means that all required comparisons completed on this selection. A missing stage,
unsupported shape, nonmatching outcome, pending effect, partial coverage or an open supplement
keeps the result at `stop`. The `authority` and `switch` fields are always false.

## Frozen format 1

All metadata uses [canonical JSON](../build/publication/sessions/session_history.py) with sorted keys, ASCII escapes,
compact separators and no nonfinite values. Hashes are lowercase SHA-256 over those bytes unless
the contract names a binary input. The selection is one value of at most 4 MiB without a newline.
Its exact keys are `form` (`session-preflight/1`), `boundary` and `files`.

| Boundary field | Required evidence |
|---|---|
| `base`, `revision`, `commits`, `writer` | Full 40-hex Git IDs. The ordered list excludes base, has 1–8,192 unique entries and ends at revision. The writer journal is pinned separately. |
| `position`, `prefix` | Complete [Q171 position](session-continuation.md) and digest of the canonical logical event export in Q158 order. Preserve original request boundaries, generation, declarations and head. |
| `policy`, `cutoff`, `stores` | Q172 policy digest also in Q171, positive owner cutoff, and one distinct location with positive generation as `[location,generation]` for each Q173 role. |
| `workspaces`, `sources` | Workspace count 1–10,000. Give every [Q99 capture and event source](../build/landing/session_inventory.py) and each `workspace-N` starting at zero an independent row count, including zeros. |
| `pending` | Digest of all expected outstanding Q171 effects in permission order, one canonical value plus LF per effect. Use the owner’s independent request backlog. Empty uses SHA-256 of zero bytes. |

`files` names exactly `journal`, `inventory`, `supplement`, `portable`, `private`, `archive`,
`sessions`, `legacy` and `replacement`. Each is a direct, singly linked regular file of the
same name. A null commitment means evidence withheld. Except for `portable`, give
`{bytes,rows,sha256}` for the entire file. Only the record count excludes the first line,
`["session-preflight/1",fileName,hashOfBoundary]`. Terminate each line with LF. Limits are
8 GiB, 2,000,000 rows and 64 KiB per line including LF. The journal and supplement allow
4 MiB per line. The reader checks exact length, count, order, digest and EOF.

- **Journal.** Give `[request,headAfterRequest,events]` per complete append, up to 128 events.
  The [checks](../build/publication/sessions/session_preflight_checks.py) replay the actual Q171 envelope transitions
  and recompute request IDs from the predecessor, then compare the terminal position, logical
  prefix and outstanding effects. They do not execute those effects or independently establish
  physical completion. Any Q233 effect reconciliation remains separate.
- **Inventory.** Give `[source,row]` in increasing rendered digest order, preserving source
  order within each digest. Keep the entire closure group together, at most 1,024 observations
  and 2 MiB of row JSON per digest. Use the digest as the Q99 file handle and provide
  `ordinary-DIGEST` or `restricted-DIGEST` in the export. The reader verifies bytes and
  reconciles every occurrence and commit binding, including retained edges. This first shape
  requires verified custody, unique non-null cut descriptors and commit IDs for trailers.
  Reseals spanning digests, job bindings, missing bytes and ambiguous identities stop comparison.
- **Supplement.** One record with `pin`, `population`, `decisions` and `document` from the
  independently witnessed Q172 freeze. Serialize the pin and population by field, and supply
  the parsed canonical supplement as the document. Include the original `restricted-DIGEST`
  files for all custody versions. The reader verifies full digests and sealed prefix lengths
  and hashes before comparing the protected memberships, grants, denials and statuses. The
  Q172 reader still requires a v1 prefix of at most 1,024 events.
- **Portable.** Supply the original [Q158 file](session-pages.md) and its detached receipt
  including the independent pin as the files entry. The frame verifier uses private scratch
  outside the evidence directory. It checks all pages, objects, primary edges and shared
  address vetoes. The comparison joins the exact occurrences to Q99 and the protected rows to
  Q172. `protected=false` reports only the Q99 and Q158 join. Compound v2 events still stop
  Q158. Portable coverage never substitutes for whole-session approval or serving.
- **Destinations.** Each file starts after the boundary header with its own complete Q173
  report, then one `[name,identityDigest,outcome]` per expected version. Freeze the row
  mapping from the owner's **independent plan** alongside the observer's outcomes. For
  `archive` and `private` use occurrence and hash of Q99 capture identity. For `legacy` and
  `replacement` use occurrence and hash of the exact Q158 grant. One origin must have served,
  the other staged. For `sessions` use request and hash of `[cut,target,liveReceipt]` for
  every primary obligation. This first shape requires one current verified native request
  per primary, the tip bound and a v1 history within Q173's original limits. The observer
  attests the physical comparison, including direct reads, closures, pointer checks and
  unrelated exclusions. The preflight verifies those pinned reports and both directions of
  the exact outcome sets without contacting an origin. Zero, partial or header-only evidence
  cannot establish coverage.

## Decisions remain separate

| Purpose | Evidence for this comparison | Decision still required |
|---|---|---|
| Private preservation | Independent original read, complete sealed prefix, protected membership and policy witness | Authorize restricted custody and the exact future reader. |
| Ordinary transfer | Eligible primary, current ordinary permission, exact destination, generation, receipt and both closures | Decide transfer authority per occurrence and store. Pending work needs independent effect verification. |
| Retained-only, silent or unbound version | Q172 preserves its own private evidence and shows the missing primary or binding | Keep private. Any wider transfer or release basis needs Filip's decision and new evidence. |
| Public release | Exact eligible member, current read grant, approval of the whole session, complete closure and no withheld shared address | Decide publication separately. A URL, equal bytes or a successful store read supplies no grant. |
| Serving or switching | Pinned route, direct readback, service, cache and rollback evidence at the same generation | Decide service and switch independently. This comparison cannot change either. |

The smallest next step for real use is an authorized immutable export and independent selection
for a small, fully supported range. For a longer prefix the protected and native readers need
a common bounded continuation first. Splitting the approval, dropping denials or truncating
the range would change the claim. Keep every existing refusal in force.
