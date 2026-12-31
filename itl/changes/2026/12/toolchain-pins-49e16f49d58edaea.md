# Show exact development pins and distinguish version drift

Factory compares the root toolchain manifest with local versions or artifact digests. A single-tool lookup shows the installer and consuming groups. The check preserves existing compatibility bounds and leaves installations unchanged.

- [tools.py](../../../../factory/commands/tools.py)
- [lint.md](../../../../factory/lint.md)
- [toolchains.py](../../../../lib/tools/toolchains.py)
- [made-up-pins.json](../../../../replays/source-lint/made-up-pins.json)
- [toolchains.toml](../../../../toolchains.toml)

```json
{
  "evidence": {
    "factory/commands/tools.py": "7f0cc52aa6001533011cbd603bfc36c61f026d1c594b7c5b52b4fd952d0fecd0",
    "factory/lint.md": "f19bcd22285d23e621d5001b7e3964dedd6f4fc0d08f2ada40a1941cee3683d8",
    "lib/tools/toolchains.py": "82ad54993bf422de4befece53576bab2e264f4cac43704385133a0ca6eb706c5",
    "replays/source-lint/made-up-pins.json": "a627efe1199d95ec7a58541239dd1503827cd30fd2db5c6830f972bd4aecfd52",
    "toolchains.toml": "c46cb71a68881fb560fb42adba7036aa6d166080ed9c40fd2a46e12130ae8412"
  },
  "id": "toolchain-pins",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory compares the root toolchain manifest with local versions or artifact digests. A single-tool lookup shows the installer and consuming groups. The check preserves existing compatibility bounds and leaves installations unchanged.",
  "title": "Show exact development pins and distinguish version drift"
}
```
