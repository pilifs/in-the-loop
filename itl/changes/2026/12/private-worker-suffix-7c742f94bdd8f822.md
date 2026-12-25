# Resume private trace conversion from the verified source cursor

OpenCode and Pi extend an existing capture through appended source records. The parser keeps opaque entry references across private rows and branches. Pi context edits are separate redacted events. Compaction and branch summaries retain the identifiers later messages refer to.

- [offline_transcript.py](../../../../factory/clients/offline_transcript.py)
- [pi_client.py](../../../../factory/clients/pi_client.py)
- [capture_store.py](../../../../llm-dlc/tools/capture_store.py)
- [opencode_transcript.py](../../../../llm-dlc/tools/opencode_transcript.py)
- [pi_transcript.py](../../../../llm-dlc/tools/pi_transcript.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)

```json
{
  "evidence": {
    "factory/clients/offline_transcript.py": "7a76bdfe19f9b0768729036e0573f0c7d4c0ccd237ec85aa94c69ffd53bbf2a5",
    "factory/clients/pi_client.py": "5c4ad2c0881b60c9a383438446d82f15f5e9e48faeb75a795a230fc0e280e5fe",
    "llm-dlc/tools/capture_store.py": "de51265f501792d68ae71d02a4c2db8acb45da43d02be0a0dda308864be41335",
    "llm-dlc/tools/opencode_transcript.py": "99f3da73097052da0a91da5f056b83455712d553a73c948263e0805eab91754a",
    "llm-dlc/tools/pi_transcript.py": "42e533ca057f8b0e0d7d17ad4ed6cc18ba8a2096611e284da8d249e3edc45a38",
    "llm-dlc/tools/test_offline_transcript.py": "67f6a5e1237597d59bc0885c2927adbd1980b24fe86b500e8919d093c4ab958a"
  },
  "id": "private-worker-suffix",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "OpenCode and Pi extend an existing capture through appended source records. The parser keeps opaque entry references across private rows and branches. Pi context edits are separate redacted events. Compaction and branch summaries retain the identifiers later messages refer to.",
  "title": "Resume private trace conversion from the verified source cursor"
}
```
