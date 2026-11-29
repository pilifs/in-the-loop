# VF-088 watcher handoff

Keep the brief queue and checkpoints on their existing hold during the log review. The signed-URL fix is already in the default line at `5d155d7e`. Use the custody repair in workspace `vf088-custody`. Leave the advisor's `0235dea7` and the rewrite candidate `676991149344` set aside. The advisor commit includes four withdrawals without archive receipts and a separate change to the credential-matching rule. The local development line already contains work after the published tip.

## Verify the preserved snapshots

The inventory covers the 29 entries in the advisor's 17:06 UTC signed-URL check on November 29. Each row identifies a session, the full historical JSONL digest, the restricted occurrence, and the SHA-256 and size of the original gzip file. All 29 gzip receipts reported `remote_verified`. The last two columns can also be compared with the restore result's `raw_sha256` and `bytes`. [Inventory](snapshots.tsv)

Run the following in the **watcher session on the capturing machine**, from the repair workspace. It checks the store directly, records a result per occurrence, and prints only counts, digests and receipt metadata. It can be rerun after an interruption. Success prints the final count of 29.

```bash
(
  set -eu
  cd /home/filip/code/in-the-loop-vf088-custody
  export TMPDIR="$HOME/.cache/in-the-loop/agent-tmp"
  {
    read -r header
    count=0
    while IFS=$'\t' read -r session sha occurrence gzip_sha gzip_bytes; do
      python3 llm-dlc/tools/artifacts.py analyze "$occurrence" \
        --purpose "VF-088 historical snapshot restore" --verify-snapshot "$sha"
      count=$((count + 1))
    done
    test "$count" -eq 29
    echo "Verified $count historical snapshot restores."
  } < verification/vf-088/snapshots.tsv
)
```

If any restore fails, retain every workspace and copy, record the occurrence ID and error, and keep that log pending. A later handoff can retry the same immutable occurrence.

## Complete the publication review

The original detector also matched its own exact replacement. With the corrected detector, five of the 29 original snapshots have only that marker at every signed-URL match. Keep those five eligible for ordinary publication after the other checks. They are `051e402b/e1c2c03a3d91`, `6c5c7798/0d727db7e86e`, `6c5c7798/d98b813bf527`, `e61d882b/50a460f7fcb9` and `e61d882b/8d2dd8759738`. The advisor had already withdrawn `50a460f7fcb9` on its own line. The other 24 have at least one value that the rule would replace. Two subsequent snapshots outside the original inventory, `01a222d3/d4c90cab1957` and `6c5c7798/f6d651bb8933`, also matched only the marker. These counts concern the signed-URL rule alone.

1. Land the custody change locally before making any withdrawal. Keep using `sync.py` for all manifest updates. The four earlier withdrawals exist on the advisor's side line. The default checkout still held those four files at preservation time.
2. Re-sync the affected **current** session logs by full session ID under the fixed rules. Compare the masked findings, the new SHA-256s, and the commit references. A new current log can cover several older commit snapshots. A matching original in private storage preserves the historical bytes even when the public rendering changes.
3. Review historical snapshots individually. For an authorized private-only decision, the person uses `sync.py review withhold SESSION FULL_SHA --reason TEXT`, or the watcher uses `sync.py delegate withhold SESSION FULL_SHA --reason TEXT` under active delegation. Verify the manifest records the occurrence for the digest. Keep a reason tied to the actual finding. Review any older unrelated finding separately. Use the user's review path for an ambiguous finding. Granting a permanent exception to a class of credential-looking strings is a separate decision.
4. Run `python3 llm-dlc/tools/sync.py check`. The November 29 stamp attempt with the corrected detector refused to advance while nine distinct signed-URL findings and one `env-secret` finding were open. A finding can occur in many snapshots. Use masked review for each, then run `python3 llm-dlc/tools/sync.py stamp` and recheck. Review published-log warnings separately before any checkpoint.
5. Report the restore count, remaining publication findings, and the local and remote tips to the user. The public-history rewrite, a promotion, and resuming the queue remain separate decisions. The custody repair requires no force-push.
