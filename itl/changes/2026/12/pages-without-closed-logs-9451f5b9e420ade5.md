# Render a session's pages without a log that nobody may read any more

The redaction rules refused the log of one subagent on 23 December. The metrics page of its session asked for it and stopped, and with it every render of the metrics since then. A withdrawn or refused log now counts for nothing: the subagent is left out and named, a commit shows no work and passes it on to the next, and a session whose current log is closed keeps its page. The manifest stays as it is. A missing log still stops the render. The page check holds the named subagents against the manifest and against what this machine knows, and its cache notices a later withdrawal.

- [sync.py](../../../../factory/older/sync.py)
- [specification.md](../../../../llm-dlc/specification.md)
- [test_capture_store.py](../../../../llm-dlc/tools/test_capture_store.py)
- [trace_publisher.py](../../../../llm-dlc/tools/trace_publisher.py)

```json
{
  "evidence": {
    "factory/older/sync.py": "4bb2f302413a144aa2b7980a54575a4bf8a6573dfa3dc6379907a4fea3a6f956",
    "llm-dlc/specification.md": "afa980efa8a279545fa8e7882af678e95ee2bfc40a891fd2446d2e808745959d",
    "llm-dlc/tools/test_capture_store.py": "d841d331b5950b28d10856c5dbe39e9be15a11c7c269fd3a421df5ae592df388",
    "llm-dlc/tools/trace_publisher.py": "79670385d40180f868d9d169de691c8f1f0faac3d9d4d9f0972d1986367dd928"
  },
  "id": "pages-without-closed-logs",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The redaction rules refused the log of one subagent on 23 December. The metrics page of its session asked for it and stopped, and with it every render of the metrics since then. A withdrawn or refused log now counts for nothing: the subagent is left out and named, a commit shows no work and passes it on to the next, and a session whose current log is closed keeps its page. The manifest stays as it is. A missing log still stops the render. The page check holds the named subagents against the manifest and against what this machine knows, and its cache notices a later withdrawal.",
  "title": "Render a session's pages without a log that nobody may read any more"
}
```
