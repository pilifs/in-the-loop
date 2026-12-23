# Record commands while many agents write

itl run waits up to 30 seconds for others that write to the same history, both at its start and at its end. It used to give up after two. A command with --events was then refused, and one that had already run stayed without a result. If the wait is ever too short, the message now says that the history was busy. itl agents and itl init finish everything before they print. A reader that stops early, such as head, no longer leaves hooks in the settings or a file missing.

- [agents.rs](../../../../engine/cli/src/agents.rs)
- [capture.rs](../../../../engine/cli/src/capture.rs)
- [init.rs](../../../../engine/cli/src/init.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [lib.rs](../../../../engine/local/src/lib.rs)

```json
{
  "evidence": {
    "engine/cli/src/agents.rs": "7e13b92f7224fb0345d0f6d08bc2cc0a782d4b1b1cd6bcff623393b912f91dc9",
    "engine/cli/src/capture.rs": "c56c34988fa2bd2fb44cb64f9501454792548d2d94091111aa1f1fc62204bed2",
    "engine/cli/src/init.rs": "41145f2e0d6d351dfec933a53183589ba44b099e6454cb77b9de1db12782fbb5",
    "engine/cli/tests/adoption.rs": "fcbc0aceba9539cabb9b45a8f4f6e7133a1d5cf616871220dfe6bbcab1a1beaa",
    "engine/cli/tests/agents.rs": "8dc685bcfc575791468a6c8bd0b1274d35b836f49487d9a3730d23cdfff02b06",
    "engine/local/src/lib.rs": "6c7fce69355ce2b6d94cfc4cd8d3f595e7609b5b384033cb453a3f8f37746f48"
  },
  "id": "command-waits-for-history",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "itl run waits up to 30 seconds for others that write to the same history, both at its start and at its end. It used to give up after two. A command with --events was then refused, and one that had already run stayed without a result. If the wait is ever too short, the message now says that the history was busy. itl agents and itl init finish everything before they print. A reader that stops early, such as head, no longer leaves hooks in the settings or a file missing.",
  "title": "Record commands while many agents write"
}
```
