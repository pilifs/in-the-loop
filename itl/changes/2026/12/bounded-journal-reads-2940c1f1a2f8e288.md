# Release the shared journal lock before reader verification

Capture the clean head, open file and byte length together for live and offline readers. Verify the entire original extent before applying a revision cutoff. Rechecks use independent offsets, and detaching closes the file. Snapshot copies reuse the capture. Only the exclusive writer can stage payloads, reconcile an intent or append.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [report.rs](../../../../engine/cli/src/report.rs)
- [README.md](../../../../engine/local/README.md)
- [lib.rs](../../../../engine/local/src/lib.rs)
- [payload.rs](../../../../engine/local/src/payload.rs)
- [snapshot.rs](../../../../engine/local/src/snapshot.rs)

```json
{
  "evidence": {
    "ARCHITECTURE.md": "2498086ad0e7af3bfc090cdb32f0ac1b3b63c651ff30dba8cb4d646d8b7297f8",
    "engine/cli/src/report.rs": "84e490572d6cfa068e5ee210dce7f0b6f915361690eefd2adcab880980c2fb16",
    "engine/local/README.md": "288f2e6367048fe42ecf1b8de521664a5dea09d5304b1084b33c3850b4c7c2cb",
    "engine/local/src/lib.rs": "32dd2ca47553d30c660ef6bde5bbfeda2b3e8b670e57c7482e17f0df31ca4548",
    "engine/local/src/payload.rs": "e8d87b7cdca30c65f3182d40772e369088d724446fd27e1e3a8dae52d6f46c28",
    "engine/local/src/snapshot.rs": "d7334d3b4d8c4bd84a69b2fcf6e315a8a8f82f2e0bfd3c0d2b85e179c179d32f"
  },
  "id": "bounded-journal-reads",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Capture the clean head, open file and byte length together for live and offline readers. Verify the entire original extent before applying a revision cutoff. Rechecks use independent offsets, and detaching closes the file. Snapshot copies reuse the capture. Only the exclusive writer can stage payloads, reconcile an intent or append.",
  "title": "Release the shared journal lock before reader verification"
}
```
