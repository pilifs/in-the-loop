# Verify selected offline skills and limit fixture workspace writes

The offline adapter checks selected read-only skills against pinned files, the native resource list and the model context. Auto and read-only keep the fixture workspace read-only. Workspace-write adds only a disposable work directory. The real checkout and journal stay outside the grant. Client release testing is still outstanding.

- [agent_client.py](../../../../factory/clients/agent_client.py)
- [managed_worker.py](../../../../factory/clients/managed_worker.py)
- [offline_policy.py](../../../../factory/clients/offline_policy.py)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [harness_fixture.py](../../../../factory/harness_fixture.py)
- [harness_trial.py](../../../../factory/harness_trial.py)
- [test_offline_policy.py](../../../../llm-dlc/tools/test_offline_policy.py)

```json
{
  "evidence": {
    "factory/clients/agent_client.py": "821aa2daac52931ca68d65de53eabbcd9972892266cabce6eac80c085e12d5ee",
    "factory/clients/managed_worker.py": "2b4348d4ec163cbf6091685f540deb88673578e1bf4b38ed0e434542761ff3de",
    "factory/clients/offline_policy.py": "a47b5ff95d7be11e5a866c0409d56251ec399ac79afedeeebff49af9344fb3fb",
    "factory/clients/trial_transport.py": "50a025db0c865fd0d79c8711b8a4fafeabd8c43564a420c93d8f3bb6a7c325f2",
    "factory/harness_fixture.py": "c49bd706bfda3e2a7b881f7c73ef5929a41b85c8f76eb7972845736aa726106f",
    "factory/harness_trial.py": "583ab37e19b8e2b38a7532ae255a92f07e5b6cb1f1d7487ba5df3a5138a13fe3",
    "llm-dlc/tools/test_offline_policy.py": "cff512f50c46893fbd5172e9f6e08afb03d45c19a231f34b4ac43967ea3348f8"
  },
  "id": "offline-worker-permissions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The offline adapter checks selected read-only skills against pinned files, the native resource list and the model context. Auto and read-only keep the fixture workspace read-only. Workspace-write adds only a disposable work directory. The real checkout and journal stay outside the grant. Client release testing is still outstanding.",
  "title": "Verify selected offline skills and limit fixture workspace writes"
}
```
