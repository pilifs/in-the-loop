# Seal verified offline transcript prefixes in the private capture store

OpenCode and Pi checkpoints select their original byte boundaries for capture. The shared store normalizes and redacts conversation records including compaction summaries and diagnostic text, reuses verified segments and restores immutable cuts without either client. Capture remains private.

- [offline_transcript.py](../../../../factory/clients/offline_transcript.py)
- [transcript_rows.py](../../../../factory/clients/transcript_rows.py)
- [capture_store.py](../../../../llm-dlc/tools/capture_store.py)
- [opencode_transcript.py](../../../../llm-dlc/tools/opencode_transcript.py)
- [pi_transcript.py](../../../../llm-dlc/tools/pi_transcript.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)

```json
{
  "evidence": {
    "factory/clients/offline_transcript.py": "a521ee1e0aca7872b4acf5bb00c8fb3368bea8679645c342012a30aeaee10dc9",
    "factory/clients/transcript_rows.py": "102b7fb52fefeabd86c58941b7d8720c347709fa877a3c041d744c7f26937542",
    "llm-dlc/tools/capture_store.py": "8b7b310461d8c2ff5474d19bf807a2a447ff1075d1acf20a9f64dcef9348f2ef",
    "llm-dlc/tools/opencode_transcript.py": "7d2672d542c1405539b862dad617a9949f33f8bccaa12632a1149c19b928ef2e",
    "llm-dlc/tools/pi_transcript.py": "e2a5dd527c1e761f2fa554ad44ea273da8f6d8efadc78a2738655b4f3cdcb2b0",
    "llm-dlc/tools/test_offline_transcript.py": "f166233d5d5182b0889fa6d9d2d0c5acf90f456cb773d38b06135cf6f13c12ae"
  },
  "id": "offline-trace-cuts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "OpenCode and Pi checkpoints select their original byte boundaries for capture. The shared store normalizes and redacts conversation records including compaction summaries and diagnostic text, reuses verified segments and restores immutable cuts without either client. Capture remains private.",
  "title": "Seal verified offline transcript prefixes in the private capture store"
}
```
