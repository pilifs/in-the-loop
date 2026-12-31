# Repeat a saved plugin call exactly, or say why not

A saved call holds the selection, the request, digests of the code and of everything the call read, and a digest of its answer. Inspect lists what differs by now, replay loads the provider only if nothing does, and compare answers the same request with another choice and names each changed identity. None of them loads a provider that does more than read. The loop reviews use this through loops/plugin_review.py.

- [README.md](../../../../engine/cli/README.md)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_plugins.py](../../../../engine/python/itl_plugins.py)
- [test_plugins.py](../../../../engine/python/test_plugins.py)
- [plugin_review.py](../../../../loops/plugin_review.py)
- [run_review.py](../../../../loops/run_review.py)
- [test_plugin_review.py](../../../../loops/test_plugin_review.py)

```json
{
  "evidence": {
    "engine/cli/README.md": "3df4c3680990ee0f872e3980820f80652c4f468323f74adbdbc8fd09f93a95c3",
    "engine/cli/tests/adoption.rs": "f9de50d6228e9105e31e149ca7ccdfdcf4f4ed8cbc4662d8f38cbd90177fb5d4",
    "engine/python/itl_plugins.py": "e358adffadb9f0eddba15dd8f0c5c2d7364a169c8495d33d08e322bc0c0fc33a",
    "engine/python/test_plugins.py": "26d1291c5452cc1e499854906d3abc1728f7aca3734625142ca38979982543f2",
    "loops/plugin_review.py": "3699abdd5bdb7534389326c66f55cef048bd3c101837e54e8de10e47fb0b5d5d",
    "loops/run_review.py": "3ba15e3202bf6bfce59ff5ebd1a9a801b04ec220787499ed73b4b473cbb29b19",
    "loops/test_plugin_review.py": "3faa0fe0cf5ea1fa54ea75a068d7c3f52f82cbbce02d47b1860863ff4a6f36a8"
  },
  "id": "plugin-saved-calls",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A saved call holds the selection, the request, digests of the code and of everything the call read, and a digest of its answer. Inspect lists what differs by now, replay loads the provider only if nothing does, and compare answers the same request with another choice and names each changed identity. None of them loads a provider that does more than read. The loop reviews use this through loops/plugin_review.py.",
  "title": "Repeat a saved plugin call exactly, or say why not"
}
```
