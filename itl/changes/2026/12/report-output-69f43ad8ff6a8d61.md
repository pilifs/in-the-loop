# Buffer display output without masking command or file failures

Reuse the workflow projection in inference. Quiet only a broken pipe reported by stdout itself. Continue verification and requested writes after a reader leaves and preserve the command status.

- [impact.rs](../../../../engine/cli/src/impact.rs)
- [files.rs](../../../../engine/cli/src/impact/files.rs)
- [fresh.rs](../../../../engine/cli/src/impact/fresh.rs)
- [protect.rs](../../../../engine/cli/src/impact/protect.rs)
- [request.rs](../../../../engine/cli/src/impact/request.rs)
- [budget.rs](../../../../engine/cli/src/impact/request/budget.rs)
- [report.rs](../../../../engine/cli/src/impact/request/budget/report.rs)
- [demo.rs](../../../../engine/cli/src/impact/request/demo.rs)
- [guard.rs](../../../../engine/cli/src/impact/request/guard.rs)
- [recovery.rs](../../../../engine/cli/src/impact/request/recovery.rs)
- [supply.rs](../../../../engine/cli/src/impact/request/supply.rs)
- [inference.rs](../../../../engine/cli/src/inference.rs)
- [pick.rs](../../../../engine/cli/src/pick.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [queries.rs](../../../../engine/cli/tests/queries.rs)
- [check_queries.py](../../../../engine/python/check_queries.py)

```json
{
  "evidence": {
    "engine/cli/src/impact.rs": "017f5670a33629bc992fcbc53f615b186d80a316ddd33d1ed2f6ef16e1a370e4",
    "engine/cli/src/impact/files.rs": "3f102873407d7613bc2659d92023bcbc2501a1bc6f49bc14b7bc89606d6c371e",
    "engine/cli/src/impact/fresh.rs": "0f18479d826020dbba42256753caeea3ac2a1021152cbab62edff4303ab86acd",
    "engine/cli/src/impact/protect.rs": "0f136c757c7d516c2573564919037ec2f3bf036c156ff11c504c2fe1422df33a",
    "engine/cli/src/impact/request.rs": "884d3b77a21bf7e8ff2a4c84f8dd38fe18d9b905ed9d350fcd2a61391925787e",
    "engine/cli/src/impact/request/budget.rs": "26cca2b8f9cd4836ae2d56be3dac3668a3b038f4c242972de1f3c7c4aaf9e45d",
    "engine/cli/src/impact/request/budget/report.rs": "705d6822c06ac756e66c97e18e51da7a19bfbea0b5bfb34cac6f71c3c3781252",
    "engine/cli/src/impact/request/demo.rs": "6f4d5a9f4009183a83d599847d1205f465b5a43712a3f58ecb5f6959d62ff18e",
    "engine/cli/src/impact/request/guard.rs": "61d36bef766a2091bca771a24fe910b7fe9220fe1b8f269879c89a1cf88465c5",
    "engine/cli/src/impact/request/recovery.rs": "df20f11ea5c2ccf5772eadcb082940642a1e157e15be93752758be03762e833b",
    "engine/cli/src/impact/request/supply.rs": "4476756b4db4cd1a6b64bac95ae22ceaa5f039e3bb98c8104a15a8dc895bca88",
    "engine/cli/src/inference.rs": "e9c9ee21bbf2d850408cd96c1d33dfc14901f3c3ec86eb7ec5126a0e0ecb2b8e",
    "engine/cli/src/pick.rs": "ec27dac17d4115b343ffb0803cdc89218f75d1e3c72d6feff1a0be91c4e13684",
    "engine/cli/tests/adoption.rs": "6f733d61d228ba4666d9697fdbf137d7325385988014b79bac69e3f51b67ff05",
    "engine/cli/tests/queries.rs": "5ae50d0e7ebdf8d777182d7a01cadccc123cc0e3ec9b13b7916a705a2a9420c9",
    "engine/python/check_queries.py": "668397a0ac5aa7bafb715a75109af278c0b9071a69d58dbe53656a1d4ac6b9e3"
  },
  "id": "report-output",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Reuse the workflow projection in inference. Quiet only a broken pipe reported by stdout itself. Continue verification and requested writes after a reader leaves and preserve the command status.",
  "title": "Buffer display output without masking command or file failures"
}
```
