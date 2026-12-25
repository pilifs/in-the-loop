# Capture and reopen private OpenCode and Pi transcript checkpoints

The offline workers capture a running prefix, settled reply and compaction boundary. Reopening a numbered prefix verifies its identity and bytes and distinguishes chronological activity from reconstructed context. The command exposes counts and hashes. It neither starts a client nor attributes jobs or commits.

- [offline_transcript.py](../../../../factory/clients/offline_transcript.py)
- [transcript_rows.py](../../../../factory/clients/transcript_rows.py)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [harness_trial.py](../../../../factory/harness_trial.py)
- [opencode_transcript.py](../../../../llm-dlc/tools/opencode_transcript.py)
- [pi_transcript.py](../../../../llm-dlc/tools/pi_transcript.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)

```json
{
  "evidence": {
    "factory/clients/offline_transcript.py": "0de28d560375172886945186de89a4f3b2fb151fcc4d38c6149398b01a6c80a2",
    "factory/clients/transcript_rows.py": "befa0efca4775a1cb35ce9df62e1b532226390163001e43bef6cb7bcd4d367af",
    "factory/clients/trial_transport.py": "19b944eac7c98490a3e2568710610c76cea673931609c0cd4f3d1ae6813094d4",
    "factory/harness_trial.py": "3442406feee6236e6ee1eb9c42db93a7597fcc4cca35d93642c5dd072b7e391e",
    "llm-dlc/tools/opencode_transcript.py": "31d82bf05c16d371e7d8e26f5c8a12ec343b1bde3382869d7168b22fbbd76cad",
    "llm-dlc/tools/pi_transcript.py": "6deb5491b47ab49eafe3ba46d53fb297c5b4b94f7ef1454ff6492cae02ec650b",
    "llm-dlc/tools/test_offline_transcript.py": "c22029a63b97599fb86251d39516c42e409b7161e2efe3a7b1ac8491584fd700"
  },
  "id": "offline-harness-transcripts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The offline workers capture a running prefix, settled reply and compaction boundary. Reopening a numbered prefix verifies its identity and bytes and distinguishes chronological activity from reconstructed context. The command exposes counts and hashes. It neither starts a client nor attributes jobs or commits.",
  "title": "Capture and reopen private OpenCode and Pi transcript checkpoints"
}
```
