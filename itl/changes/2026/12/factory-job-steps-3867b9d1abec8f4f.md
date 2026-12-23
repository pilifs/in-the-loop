# Show failure details from the same receipt as the job status

Factory reopened the result file after the pipeline formed its view. Replacing that file between reads could attach another attempt’s step output to the original status. The pipeline now provides the steps from the same read on request, checks the job ID and reuses the result directories found in its initial scan. The display also handles a missing log path. A failed stand-in exercised both text and JSON through the CLI.

- [jobs.py](../../../../factory/commands/jobs.py)
- [test_commands.py](../../../../factory/test_commands.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_view.py](../../../../jobs/test_view.py)

```json
{
  "evidence": {
    "factory/commands/jobs.py": "0c5fc945695c09ee5cd68f0ae092eaa3a588412e79ad6573a341b6af965cff4e",
    "factory/test_commands.py": "501350acdae5b21f607a89d08ff1016de096898600739fc888f83a864c35f878",
    "jobs/pipeline.py": "0970e65c3452b43c620e16d706f32998e0e868b88f8cf41c62163ab60786c03e",
    "jobs/test_view.py": "7286357b7fca50998cf64031aa030269dda6cb0a09be2ab4609a3bad4151490c"
  },
  "id": "factory-job-steps",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "Factory reopened the result file after the pipeline formed its view. Replacing that file between reads could attach another attempt’s step output to the original status. The pipeline now provides the steps from the same read on request, checks the job ID and reuses the result directories found in its initial scan. The display also handles a missing log path. A failed stand-in exercised both text and JSON through the CLI.",
  "title": "Show failure details from the same receipt as the job status"
}
```
