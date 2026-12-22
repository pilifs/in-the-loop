# The release test expects an agent to ask before it installs Rust

The install page tells agents to ask before they change the user's machine. The release test had no one to answer, so its case that starts from nothing failed when the agent did the right thing. The project owner approved making that case a conversation on 2026-12-22. The agent has to ask before anything on the machine has changed. Sam then says yes, and the setup has to finish. The general permission to install things is gone from the test's own instructions.

- [release_test.py](../../../../engine/release-test/release_test.py)
- [test_release_test.py](../../../../engine/release-test/test_release_test.py)

```json
{
  "evidence": {
    "engine/release-test/release_test.py": "97b5881c25d85052d193422d34ead9363e59a6b1958893a23649e5ed2c50454a",
    "engine/release-test/test_release_test.py": "deae8014c028c7b7fe9886bf11019c8ea4e9bdc2dfb8a2df9ef71ee3cb924fbc"
  },
  "id": "itl-release-test-asks",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "The install page tells agents to ask before they change the user's machine. The release test had no one to answer, so its case that starts from nothing failed when the agent did the right thing. The project owner approved making that case a conversation on 2026-12-22. The agent has to ask before anything on the machine has changed. Sam then says yes, and the setup has to finish. The general permission to install things is gone from the test's own instructions.",
  "title": "The release test expects an agent to ask before it installs Rust"
}
```
