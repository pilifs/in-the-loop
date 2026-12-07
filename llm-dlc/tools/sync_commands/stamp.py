"""The `sync.py stamp` command."""
from __future__ import annotations

import sys


def run(sync, args: list[str]) -> int:
    """After a change to the rules: apply them to everything, then record that, so that the files
    of this moment aren't scanned again. Findings in those files stop being reported at that point.
    An open error refuses the stamp, since it must be fixed or settled first. An open warning does
    not: it goes on the allow list as a proposal, unless it is there already, and `check` warns
    about the proposal until a person approves or drops it. With --equivalent, the rules keep the
    date of their last stamp instead, if they give the same results as the stamped ones."""
    if args == ["--equivalent"]:
        return sync.stamp_equivalent()
    if args not in ([], ["--full"]):
        print("usage: sync.py stamp [--equivalent | --full]", file=sys.stderr)
        return 2
    found = sync.open_findings(sync.Redactor(), everything=True, full=args == ["--full"])
    for fid, f in sorted(found.items()):
        print(f"{fid[:8]}  {f['level']:5}  {f['kind']}  ×{f['count']}  {sync.shown_mask(f)}  in {', '.join(sorted(f['where']))}")
    blocking = {fid for fid, f in found.items() if f["level"] == "ERROR" or f["kind"] not in sync.ALLOWABLE_KINDS}
    if blocking:
        print(f"refused: {len(blocking)} open error(s) would stop being reported; fix or settle them first", file=sys.stderr)
        return 1
    # Until policy 10 an open warning was carried onto the allow list as a proposal, so that it kept warning. A value
    # of a review kind is now a marker in every log made, and one that stands as found in a log not uploaded yet is
    # marked before its upload (Uploader.resealed): nothing waits for a person, and nothing is proposed for them.
    if waiting := sum(1 for f in found.values() if f["level"] != "ERROR"):
        print(f"note  {waiting} value(s) of review kinds are redacted, or will be before an upload, and nobody has reviewed "
              "them: `sync.py review` lists them, and an approval puts one back")
    sync.redaction_rules.write_stamp()
    print(f"stamped {sync.redaction_rules.source_hash()[:12]}")
    return 0
