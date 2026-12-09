# Proof storage on the runner

The machine configuration selects a dedicated data folder and a separate private journal. On an unconfigured runner existing jobs use their original stores. Bind an empty pilot folder before directing a runner to it. A missing binding or a different inode at the configured path holds admission.

```toml
[runner]
data_root = "~/.local/share/in-the-loop/proof-data"
storage_journal = "~/.local/state/in-the-loop/proof-storage"
storage_purge = false
```

```sh
python3 jobs/pipeline.py storage init
python3 jobs/pipeline.py storage scratch --owner my-run --case T05 --purpose "Retain the failed caller for review"
python3 jobs/pipeline.py storage explain --project github.com/spring-projects/spring-boot --pr 51505
python3 jobs/pipeline.py storage explain --job JOB
python3 jobs/pipeline.py storage explain --key KEY
```

Scratch output includes the private writable directory and allocation ID. Keep the ID at handoff. The worker's checkout determines its access scope. The public reference names the digest and file totals. The machine journal tracks paths, holders and deadlines. [Storage classes](storage-policy.json)

Inspect the report with `python3 jobs/pipeline.py storage plan`. Record the producer's disposition with `storage review ID --disposition TEXT`. Release a reviewed allocation with `storage release ID --generation GENERATION`. A lease taken since the plan holds it. Use `storage undo ID` during the fourteen-day grace period. An occupied destination keeps both copies. Quarantine stays on the same filesystem and frees zero blocks. Purge requires the machine setting and a fresh eligibility check.

The watcher can run the daily report directly. The supplied user timer catches up after a missed day. The service reads the default checkout and writes the report to the user journal. [Service](systemd/proof-storage-report.service) · [Timer](systemd/proof-storage-report.timer)
