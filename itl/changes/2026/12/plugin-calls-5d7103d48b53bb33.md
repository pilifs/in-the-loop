# Call a selected plugin with your own code and replay the choice later

An application supplies a map from provider ID to code, which loads only after the selection. A saved selection keeps its provider and settings when the catalog changes and names every recorded file that differs. The Java and Pelican reviews give the same answers this way as through their own launchers.

- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_plugins.py](../../../../engine/python/itl_plugins.py)
- [java_runs.py](../../../../loops/java-formal-verification/runs/java_runs.py)
- [plugin_review.py](../../../../loops/plugin_review.py)
- [test_plugin_review.py](../../../../loops/test_plugin_review.py)
- [restructure.md](../../../../restructure.md)

```json
{
  "evidence": {
    "engine/cli/tests/adoption.rs": "78349565ff07124d4964834e294178ea2294c4ffa467825179c22c840bbde139",
    "engine/python/itl_plugins.py": "6f2c5f5fb9e09d065fb72fcb9b427686a35911303585d0bb120b93f2f031e1dc",
    "loops/java-formal-verification/runs/java_runs.py": "5b7199fcc9fb71973fcaa942d7824ff6a35f7e28ab728a436f69fff7d0605a19",
    "loops/plugin_review.py": "388a5dee28cf2b02a4d112fd8734b8294f832e41577bda89610391d3b3d3e71e",
    "loops/test_plugin_review.py": "c3dee8b820ca45bede96bdb77cdf065121b336b47660e54e0b1781c102e2eeab",
    "restructure.md": "c9125a1281cf1630f28f9c059b677ba03b9ea8c8b22dd7e0608f192bc60f9c41"
  },
  "id": "plugin-calls",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "An application supplies a map from provider ID to code, which loads only after the selection. A saved selection keeps its provider and settings when the catalog changes and names every recorded file that differs. The Java and Pelican reviews give the same answers this way as through their own launchers.",
  "title": "Call a selected plugin with your own code and replay the choice later"
}
```
