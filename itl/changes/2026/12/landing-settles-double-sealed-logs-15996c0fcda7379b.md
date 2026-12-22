# A landing settles logs that were sealed twice

On 2026-12-22 the writer refused a finished series because three subagent logs had been sealed twice, before and after a scanner change. The bytes were identical and only the cut IDs differed. The project owner decided that the line's binding stands in this case. Admission still refuses any change to a binding that the line has. The preview had accepted the same series, because it only looked at the selection. It now merges and checks like a landing and submits nothing.

- [test_workspaces.py](../../../../llm-dlc/tools/test_workspaces.py)
- [test_writer_merges.py](../../../../llm-dlc/tools/test_writer_merges.py)
- [trace_publication.py](../../../../llm-dlc/tools/trace_publication.py)
- [writer_workspace.py](../../../../llm-dlc/tools/writer_workspace.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_workspaces.py": "fc1fdfc633041328c5e065b2a4e8273633dbca9eb25e14efcd64aca8861f412a",
    "llm-dlc/tools/test_writer_merges.py": "d34958749a839fae0f13d7ba5c8f1af28931bb68e2c8a2d3736b1c56431e447d",
    "llm-dlc/tools/trace_publication.py": "65b58ac30b02d3b0f35b12f8d7938663067307aefc7e9a93bede2f08dc580bfe",
    "llm-dlc/tools/writer_workspace.py": "1e82b14942767abf688b432b5a7e863e170204fbab438169e9d972f945dc37b3"
  },
  "id": "landing-settles-double-sealed-logs",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "On 2026-12-22 the writer refused a finished series because three subagent logs had been sealed twice, before and after a scanner change. The bytes were identical and only the cut IDs differed. The project owner decided that the line's binding stands in this case. Admission still refuses any change to a binding that the line has. The preview had accepted the same series, because it only looked at the selection. It now merges and checks like a landing and submits nothing.",
  "title": "A landing settles logs that were sealed twice"
}
```
