# Stage large approved versions for isolated Worker delivery

The opt-in release exercise verifies the complete Q158 session and current Q105 decisions. It checks exact staged gzip objects and consumes the isolated Worker responses in bounded blocks. The live handler and approval limits remain unchanged.

- [session_release_scale.py](../../../../factory/services/session_release_scale.py)
- [session-approval-proposal.md](../../../../factory/session-approval-proposal.md)
- [session-release-scale.md](../../../../factory/session-release-scale.md)
- [session_release_scale_example.py](../../../../factory/session_release_scale_example.py)
- [session_release_stage.mjs](../../../../factory/session_release_stage.mjs)
- [session_release_worker.mjs](../../../../factory/session_release_worker.mjs)
- [test_session_release_scale.py](../../../../factory/test_session_release_scale.py)
- [worker.js](../../../../llm-dlc/infra/cdn/src/worker.js)

```json
{
  "evidence": {
    "factory/services/session_release_scale.py": "69bdabf956aeba50da24f6c2442a264c4efaf568efe63d9a82d326a77804c8cf",
    "factory/session-approval-proposal.md": "b042f7f41a7d6b9c27c7865291f0d0428234c3e6ebc31eb9366a16e3bd9a35d7",
    "factory/session-release-scale.md": "b31b94f4b933c7691dfa865190a1ecaeabf4c95ac9f6fe5e6f3e0587b2c286ca",
    "factory/session_release_scale_example.py": "08784f10f9db2dd000e51cbf7a6a1baf3f87bc0660b2b72042d33fa635f87697",
    "factory/session_release_stage.mjs": "f705d19bb5205b296759eb3b7892e321d6a087e48d5b7885369a535b34ac9087",
    "factory/session_release_worker.mjs": "02fd4abeb09111b539a2f230cb1c61962a107d75c7de7ae1803b2e8785010e38",
    "factory/test_session_release_scale.py": "b8687eaee1416a5f699c8eda9670ab11f6ef77c52b434cbe3e0b880df749396a",
    "llm-dlc/infra/cdn/src/worker.js": "976f94abb00550b7f5cac2b59fa2a25c4b1fd82d7b6e29bce2d599bc459e574e"
  },
  "id": "session-release-scale",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The opt-in release exercise verifies the complete Q158 session and current Q105 decisions. It checks exact staged gzip objects and consumes the isolated Worker responses in bounded blocks. The live handler and approval limits remain unchanged.",
  "title": "Stage large approved versions for isolated Worker delivery"
}
```
