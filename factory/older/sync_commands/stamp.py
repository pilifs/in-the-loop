"""The `sync.py stamp` command."""
from __future__ import annotations

from sync_interfaces import Services

import redaction_rules

import sys


def run(services: Services, args: list[str]) -> int:
    if args == ["--equivalent"]:
        return services.decisions.stamp_equivalent()
    if args not in ([], ["--full"]):
        print("usage: sync.py stamp [--equivalent | --full]", file=sys.stderr)
        return 2
    found = services.decisions.open_findings(services.state.Redactor(), everything=True, full=args == ["--full"])
    for fid, f in sorted(found.items()):
        print(f"{fid[:8]}  {f['level']:5}  {f['kind']}  ×{f['count']}  {services.decisions.shown_mask(f)}  in {', '.join(sorted(f['where']))}")
    blocking = {fid for fid, f in found.items() if f["level"] == "ERROR" or f["kind"] not in services.decisions.ALLOWABLE_KINDS}
    if blocking:
        print(f"refused: {len(blocking)} open error(s) would stop being reported; fix or settle them first", file=sys.stderr)
        return 1
    # Until policy 10 an open warning was carried onto the allow list as a proposal, so that it kept warning. A value
    # of a review kind is now a marker in every log made, and one that stands as found in a log not uploaded yet is
    # marked before its upload (Uploader.resealed): nothing waits for a person, and nothing is proposed for them.
    if waiting := sum(1 for f in found.values() if f["level"] != "ERROR"):
        print(f"note  {waiting} value(s) of review kinds are redacted, or will be before an upload, and nobody has reviewed "
              "them: `sync.py review` lists them, and an approval puts one back")
    redaction_rules.write_stamp()
    print(f"stamped {redaction_rules.source_hash()[:12]}")
    return 0
