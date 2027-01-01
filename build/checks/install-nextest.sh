#!/usr/bin/env bash
# Install cargo-nextest from its prebuilt release on github.com, pinned by sha256, into ~/.cargo/bin.
# Run: bash lib/tools/install-nextest.sh   (does nothing when that version is already installed)
#
# To move to a newer release, take the new version's x86_64-unknown-linux-gnu tarball hash from the release's
# .sha256 asset, check it against GitHub's own asset digest
# (https://api.github.com/repos/nextest-rs/nextest/releases), and update toolchains.toml.
set -euo pipefail

root=$(cd "$(dirname "$0")/../.." && pwd)
read -r VERSION SHA256 url < <(python3 - "$root" <<'PYTHON'
import sys
from pathlib import Path

root = Path(sys.argv[1])
sys.path.insert(0, str(root / "lib/tools"))
import toolchains

spec = toolchains.read(root)["tools"]["nextest"]
pin = spec[toolchains.PLATFORM]
print(spec["exact"], pin["sha256"], pin["url"])
PYTHON
)
TARGET=x86_64-unknown-linux-gnu
BIN_DIR="${CARGO_HOME:-$HOME/.cargo}/bin"

if [ "$(uname -sm)" != "Linux x86_64" ]; then
    echo "install-nextest.sh: pinned for $TARGET only, not $(uname -sm)" >&2
    exit 1
fi
if [ -x "$BIN_DIR/cargo-nextest" ] && "$BIN_DIR/cargo-nextest" nextest --version 2>/dev/null | grep -q "cargo-nextest $VERSION "; then
    echo "cargo-nextest $VERSION already installed in $BIN_DIR"
    exit 0
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
curl -sSfL --proto '=https' -o "$work/nextest.tar.gz" "$url"
echo "$SHA256  $work/nextest.tar.gz" | sha256sum --check --quiet
tar -xzf "$work/nextest.tar.gz" -C "$work" cargo-nextest
mkdir -p "$BIN_DIR"
install -m 0755 "$work/cargo-nextest" "$BIN_DIR/cargo-nextest"
"$BIN_DIR/cargo-nextest" nextest --version
