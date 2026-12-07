"""The `sync.py init` command."""
from __future__ import annotations

import json


def run(sync) -> None:
    sync.jj("config", "set", "--repo", "snapshot.max-new-file-size", "100MiB")
    # `jj trace-push [ARGS]` from anywhere in the workspace.
    sync.jj("config", "set", "--repo", "aliases.trace-push", json.dumps(
        ["util", "exec", "--", "bash", "-c",
         'exec python3 "$JJ_WORKSPACE_ROOT/llm-dlc/tools/sync.py" push "$@"', "--"]))
    sync.jj("config", "set", "--repo", "aliases.trace-commit", json.dumps(
        ["util", "exec", "--", "bash", "-c",
         'exec python3 "$JJ_WORKSPACE_ROOT/llm-dlc/tools/sync.py" commit "$@"', "--"]))
    print("jj repo config set: snapshot.max-new-file-size=100MiB, aliases trace-commit, trace-push")
    r = sync.subprocess.run([sync.shutil.which("npm") or "npm", "ci", "--no-fund", "--no-audit"], cwd=sync.CDN_DIR)
    print("llm-dlc/infra/cdn: pinned wrangler installed" if r.returncode == 0 else "llm-dlc/infra/cdn: npm ci failed")
