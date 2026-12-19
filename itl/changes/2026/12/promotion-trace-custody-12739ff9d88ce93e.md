# Rehearse a pinned release and recover interrupted publication

An operator can rehearse a release under job limits while ordinary jobs keep their isolated filesystems. The writer retries truncated transfers, checks prior publication receipts across restarts and confirms an accepted tag without repeating the push.

- [pipeline.py](../../../../jobs/pipeline.py)
- [test_release_rehearsal.py](../../../../jobs/test_release_rehearsal.py)
- [release_rehearsal.py](../../../../jobs/workloads/release_rehearsal.py)
- [promotion.py](../../../../llm-dlc/tools/promotion.py)
- [promotion_records.py](../../../../llm-dlc/tools/promotion_records.py)
- [rehearsal.py](../../../../llm-dlc/tools/rehearsal.py)
- [release_delivery.py](../../../../llm-dlc/tools/release_delivery.py)
- [served_logs.py](../../../../llm-dlc/tools/served_logs.py)
- [test_rehearsal.py](../../../../llm-dlc/tools/test_rehearsal.py)
- [test_release_reads.py](../../../../llm-dlc/tools/test_release_reads.py)
- [test_writer_publication.py](../../../../llm-dlc/tools/test_writer_publication.py)
- [writer_effects.py](../../../../llm-dlc/tools/writer_effects.py)
- [writer_ledger.py](../../../../llm-dlc/tools/writer_ledger.py)
- [writer_publication.py](../../../../llm-dlc/tools/writer_publication.py)
- [rehearse.py](../../../../verification/experiments/event-driven-commits/rehearse.py)
- [Previous change](../../2026/12/promotion-trace-custody-fd5c2e99ccf0a8ed.md)

```json
{
  "evidence": {
    "jobs/pipeline.py": "e0b3fa089f3697dcb074efce7e6e99af8daf0aa468c5aecadabbd1864c090519",
    "jobs/test_release_rehearsal.py": "664f07e5567a21ad0f609ae446975e8fb6206e38eab9909844cc1ea989256aff",
    "jobs/workloads/release_rehearsal.py": "30028071fa95c3d955e85373d606f90759664a50e15ad9b84e23bee59cc2d00d",
    "llm-dlc/tools/promotion.py": "814db57e784526e6557b69323d8c5ab1d1d62a6db319de5828284a1f87825647",
    "llm-dlc/tools/promotion_records.py": "d7902ba2a3ef4c800deeb208e61d40026f2ce3aae89725a02633f8a9b8b1df9d",
    "llm-dlc/tools/rehearsal.py": "27299f4e42c1f444ed6e788808ed9e259274a38c0cdf5d00fe16da59e15e8c1d",
    "llm-dlc/tools/release_delivery.py": "f90862b3ff3799911998b20a9bf07d9e94bca22437b0b5d5bb3f1496468258f4",
    "llm-dlc/tools/served_logs.py": "6381f7091356fd9a5b7284451efe85e07396e437bfcea7750c41cbb0c476c80b",
    "llm-dlc/tools/test_rehearsal.py": "e4ec73102a30b351a164d7295bd991bcdff38a5fb63b8dee5c46af69267dcb1a",
    "llm-dlc/tools/test_release_reads.py": "ea709a09a42da9a05a5e4ab4de0a2c9dc4585463e1c7a98bce9f325a599ba4ee",
    "llm-dlc/tools/test_writer_publication.py": "04f8aed2d68608a54cc42262313491909bd3d094829ea8e30c4c3a204284c91e",
    "llm-dlc/tools/writer_effects.py": "d614b0c02068f463b147c6fcbaa1cc800495e59d2c474b6d9412c37ac322a14c",
    "llm-dlc/tools/writer_ledger.py": "a894e48024a20c55fb8e4db61c1e83e119a68a17e2607264a48d3676c9c0af8b",
    "llm-dlc/tools/writer_publication.py": "556eecff383762e68ff319c77edb4e88695f264ac169617a1c6eb51a0714d6af",
    "verification/experiments/event-driven-commits/rehearse.py": "e6a4bba7b9ea01e1891f90a9222bad864594e51354744d54b1e668a0109517a4"
  },
  "id": "promotion-trace-custody",
  "kind": "capability",
  "previous": "itl/changes/2026/12/promotion-trace-custody-fd5c2e99ccf0a8ed.md",
  "schema": "itl-change/v1",
  "scope": "An operator can rehearse a release under job limits while ordinary jobs keep their isolated filesystems. The writer retries truncated transfers, checks prior publication receipts across restarts and confirms an accepted tag without repeating the push.",
  "title": "Rehearse a pinned release and recover interrupted publication"
}
```
