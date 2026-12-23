#!/bin/sh
# Puts the starter of `factory` into ~/.local/bin, once for each machine. A person runs it: sh factory/install.sh
# The starter runs the code of the checkout you stand in, so every workspace uses its own version. It only takes
# checkouts of this one repository: a folder with somebody else's code can't bring a `factory` of its own.
set -e
here=$(cd "$(dirname "$0")" && pwd -P)
repository=$(git -C "$here" rev-parse --path-format=absolute --git-common-dir)
to=${1:-$HOME/.local/bin}/factory
mkdir -p "$(dirname "$to")"
cat > "$to.new" <<STARTER
#!/bin/sh
# Installed by factory/install.sh of $repository
repository=\$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
top=\$(git rev-parse --show-toplevel 2>/dev/null)
if [ "\$repository" != "$repository" ]; then
  echo "factory: stand in a checkout of $(dirname "$repository") first" >&2
  exit 2
fi
if [ ! -f "\$top/factory/__main__.py" ]; then
  echo "factory: \$top has no factory/ yet. Its code is older" >&2
  exit 2
fi
exec python3 "\$top/factory" "\$@"
STARTER
chmod 755 "$to.new"
mv "$to.new" "$to"
echo "installed $to for $repository"
