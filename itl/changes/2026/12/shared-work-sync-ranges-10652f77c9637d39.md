# Bound journal rewrites and count actual sync failures

A save beyond the segment could panic before the first read. Bound the range and rewrite in 64 KiB chunks. Count a simulated failure only after observing it. In a test of init, 16 of 24 planned failures were newly created directories whose sync succeeded. The eight regular file failures now account for all trials.

- [work.rs](../../../../engine/cli/tests/work.rs)
- [segments.rs](../../../../engine/src/journal/segments.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)
- [power_cut.py](../../../../engine/tools/power_cut.py)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/cli/tests/work.rs": "975cd2de4e0ca8c56aae05b1aec84c679d5a12c1d136bc7a5e6d1f7d782131a2",
    "engine/src/journal/segments.rs": "fa06bf445d9fec1d234264ac3f61aeda770a937b79e49366daaf57e07fda322d",
    "engine/tests/event_engine.rs": "293ea8b847e4f4ad66816bc73853debf7012000e68700afcce8c0099cb3474ae",
    "engine/tools/power_cut.py": "3ab44578fbefd07539aff9e2c075cb22cc178646d65054afb5dabacb3d4c11f2",
    "engine/work/README.md": "e0ca178ed839479edd5b080558112b17af434e6b7b73af078cb4f888083103e4"
  },
  "id": "shared-work-sync-ranges",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A save beyond the segment could panic before the first read. Bound the range and rewrite in 64 KiB chunks. Count a simulated failure only after observing it. In a test of init, 16 of 24 planned failures were newly created directories whose sync succeeded. The eight regular file failures now account for all trials.",
  "title": "Bound journal rewrites and count actual sync failures"
}
```
