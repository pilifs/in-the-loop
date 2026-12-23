# Run briefs side by side, one in each workspace

The brief queue had one turn at a time. Now every workspace has its own turn: briefs that share one take turns as before, and briefs in different ones run side by side. One next starts them all, and a named finish hands over its own brief alone. A reviewed brief whose landing conflicts with another one lands unchanged, together with the merge its watcher settled in a prepared folder. A run waits 45 minutes for the watcher's answer instead of 15.

- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [specification.md](../../../../llm-dlc/specification.md)
- [brief_queue.py](../../../../llm-dlc/tools/brief_queue.py)
- [landing.py](../../../../llm-dlc/tools/landing.py)
- [queue_order.py](../../../../llm-dlc/tools/queue_order.py)
- [test_brief_queue.py](../../../../llm-dlc/tools/test_brief_queue.py)
- [test_queue_order.py](../../../../llm-dlc/tools/test_queue_order.py)
- [test_writer_merges.py](../../../../llm-dlc/tools/test_writer_merges.py)
- [writer_runs.py](../../../../llm-dlc/tools/writer_runs.py)
- [writer_workspace.py](../../../../llm-dlc/tools/writer_workspace.py)

```json
{
  "evidence": {
    "llm-dlc/operating-notes.md": "90d46ab5f06aa19b5921157b69d5a6f5cc8ef476c38acdf8f72c89a6bc796958",
    "llm-dlc/specification.md": "f2bf6ba6c6f53fcaf3109008316052c61d32b1226045714d6ba8cb75775f70e0",
    "llm-dlc/tools/brief_queue.py": "b3f21f79ab29ef40a49615b028c1877c7baa484ffb40ed977c8fd5511ec53aea",
    "llm-dlc/tools/landing.py": "bfaf87ec46729987c4b682cff4419e32a7212897de3d7292701536dfc0f7b7ad",
    "llm-dlc/tools/queue_order.py": "d1babd0a08aee5f9e308c5e1d9e24739d54886e0edba1a7136dd8dc80f1bbbbe",
    "llm-dlc/tools/test_brief_queue.py": "bda81f8773fa03d7eb00b32c9ccd906fa10b18a59fade1b586d110f1e71842ff",
    "llm-dlc/tools/test_queue_order.py": "65a3f53606a897624264bfd2f006d4dec5d520899406732cda8f5b4820430faa",
    "llm-dlc/tools/test_writer_merges.py": "40daf17655b1e785652a34de9de2a5f5658fd7eee10f8ef6ad2ecc6072e33623",
    "llm-dlc/tools/writer_runs.py": "8bffb859d61cf778015cf5344cea7a0a39097fc01305b21f45cca8859e7dbb7b",
    "llm-dlc/tools/writer_workspace.py": "bec120821c363e3fa881c1f02cd0904c56f5f794a595e56b214224d9a2d32872"
  },
  "id": "briefs-side-by-side",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The brief queue had one turn at a time. Now every workspace has its own turn: briefs that share one take turns as before, and briefs in different ones run side by side. One next starts them all, and a named finish hands over its own brief alone. A reviewed brief whose landing conflicts with another one lands unchanged, together with the merge its watcher settled in a prepared folder. A run waits 45 minutes for the watcher's answer instead of 15.",
  "title": "Run briefs side by side, one in each workspace"
}
```
