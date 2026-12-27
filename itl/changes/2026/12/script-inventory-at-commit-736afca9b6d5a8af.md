# Recover both script inventory files at one local commit

One verified Git tree supplies the sampled v1 Markdown and JSON outputs with separate input, classifier, renderer and output identities. The offline reader refuses partial results and leaves the checkout unchanged.

- [README.md](../../../../jobs/README.md)
- [script_inventory.py](../../../../jobs/script_inventory.py)
- [test_script_inventory_commit.py](../../../../jobs/test_script_inventory_commit.py)

```json
{
  "evidence": {
    "jobs/README.md": "31dca9ac4ed0e9ffdabaaa0d773f8fb7cea810ee431a4dea08731ab044dde7f8",
    "jobs/script_inventory.py": "9fdf9a8c3e82b734c4d07019a99a7c75ef4904cc1810da6d1f6da78d570174e4",
    "jobs/test_script_inventory_commit.py": "e014ca97ccf4b56045b1ee2185660fc35ccaf2f700bfcaeccb7e66ab31d65cf4"
  },
  "id": "script-inventory-at-commit",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One verified Git tree supplies the sampled v1 Markdown and JSON outputs with separate input, classifier, renderer and output identities. The offline reader refuses partial results and leaves the checkout unchanged.",
  "title": "Recover both script inventory files at one local commit"
}
```
