# Measure a complete review and an independently checked exception

Three hundred proposals on 4,031 jobs took a median 768 ms through the CLI with cached files. A separate reader verified the first crossing from 2,701 bytes and returned one exception. The Git source check reproduced the same private receipt across two imports.

- [throughput.rs](../../../../engine/examples/throughput.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [progress.md](../../../../llm-dlc/tools/loop_review/progress.md)
- [sharing.md](../../../../llm-dlc/tools/loop_review/sharing.md)
- [replay_workflows.py](../../../../verification/replay/replay_workflows.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/examples/throughput.rs": "ae4b3fb039f498895b128be3423f57e15fb2f790850d8cfb8a54d3aaf5dc64fd",
    "engine/review_benchmark.py": "8b50c67a5539240f4a442f8c56ab6f38faff635c15a4d6ff178973884bcf7b0c",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "a0939c7589385360fa2bb8ee101963f777bf7e6ab3ba59631ba36df056dc6e0e",
    "llm-dlc/tools/loop_review/progress.md": "86d28240b45991129da1571616db27dc138ebbc0af8189a5b8e3fe843de9abbb",
    "llm-dlc/tools/loop_review/sharing.md": "bd034b94e3442f50653fed6872eab1b40e95d6aec62d2ec787168113475306d6",
    "verification/replay/replay_workflows.py": "9077a66f20f96a0dede404e80e843530c12c09946d6580a05f220abb06a22302"
  },
  "id": "first-change-review-results",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Three hundred proposals on 4,031 jobs took a median 768 ms through the CLI with cached files. A separate reader verified the first crossing from 2,701 bytes and returned one exception. The Git source check reproduced the same private receipt across two imports.",
  "title": "Measure a complete review and an independently checked exception"
}
```
