#!/bin/sh
# Puts the starter of `factory` into ~/.local/bin, once for each machine. A person runs it: sh factory/install.sh
# The starter runs the code of the checkout you stand in, so every workspace uses its own version. It only takes
# checkouts of this one repository: a folder with somebody else's code can't bring a `factory` of its own.
set -e
here=$(cd "$(dirname "$0")" && pwd -P)
repository=$(git -C "$here" rev-parse --path-format=absolute --git-common-dir)
to=${1:-$HOME/.local/bin}/factory
mkdir -p "$(dirname "$to")"
starter=$(mktemp "$to.XXXXXXXX")
trap 'rm -f "$starter"' EXIT
expected=$(python3 -c 'import shlex, sys; print(shlex.quote(sys.argv[1]))' "$repository")
cat > "$starter" <<STARTER
#!/bin/sh
# Installed by factory/install.sh
expected=$expected
STARTER
cat >> "$starter" <<'STARTER'
repository=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
top=$(git rev-parse --show-toplevel 2>/dev/null)
if [ -z "$top" ] || [ "$repository" != "$expected" ]; then
  printf 'factory: stand in a checkout of %s first\n' "${expected%/*}" >&2
  exit 2
fi
if [ ! -f "$top/factory/__main__.py" ]; then
  printf 'factory: %s has no factory/ yet. Its code is older\n' "$top" >&2
  exit 2
fi
exec python3 "$top/factory" "$@"
STARTER
chmod 755 "$starter"
mv "$starter" "$to"
printf 'installed %s for %s\n' "$to" "$repository"
