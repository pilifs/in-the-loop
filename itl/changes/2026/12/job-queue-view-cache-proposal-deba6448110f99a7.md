# pipeline.py view takes 7.8 s and 2.7 GB: its cache holds every job id once a head, 934 MB (proposal, not applied)

recorded-heads-cache.json holds 15.6 million job ids for 4,096 heads that record 157 different sets; every view, status and runner scan decodes it (2.7 s, 2,674 MB peak) and writes it whole at a new head. A trial keyed by the results folder's tree gives the same answer on the 211 real heads from a 14.7 MB file in 0.15 s and about 100 MB, and passes jobs/test_view.py in an export. Not applied: jobs/pipeline.py is a file the events run changes. The patch is in the results page.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "5e9744ec7fc29e05e630801c82f54c88d475e44496118fae20f55851e64f2655"
  },
  "id": "job-queue-view-cache-proposal",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "recorded-heads-cache.json holds 15.6 million job ids for 4,096 heads that record 157 different sets; every view, status and runner scan decodes it (2.7 s, 2,674 MB peak) and writes it whole at a new head. A trial keyed by the results folder's tree gives the same answer on the 211 real heads from a 14.7 MB file in 0.15 s and about 100 MB, and passes jobs/test_view.py in an export. Not applied: jobs/pipeline.py is a file the events run changes. The patch is in the results page.",
  "title": "pipeline.py view takes 7.8 s and 2.7 GB: its cache holds every job id once a head, 934 MB (proposal, not applied)"
}
```
