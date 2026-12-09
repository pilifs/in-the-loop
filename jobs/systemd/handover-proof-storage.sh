#!/usr/bin/env bash
# Run from the operator's login terminal after the Spring rollback and final binding are verified.
set -euo pipefail
rev=$(git rev-parse --verify "${1:?pass the approved storage service revision}^{commit}")
root=/srv/in-the-loop/proof-data
journal="$HOME/.local/share/in-the-loop/current-drive-pilot/journal"
account=itl-proof-cleanup
release="/opt/in-the-loop-proof/releases/$rev"
config=/etc/itl-proof-storage/pilot.toml
test "$(id -un)" = filip
exec {mount_fd}</srv/in-the-loop
mount_id=$(awk '$1=="mnt_id:" {print $2}' "/proc/$$/fdinfo/$mount_fd")
read -r observed_target observed_uuid < <(findmnt -rn --id "$mount_id" -o TARGET,UUID)
test "$observed_target" = /srv/in-the-loop
test "$observed_uuid" = ec939b2e-3289-4f32-90ad-2db84899bffc
test -f "$root/.volume"
if ! command -v setfacl >/dev/null; then sudo apt-get install acl; fi
getent group "$account" >/dev/null || sudo groupadd --system "$account"
getent passwd "$account" >/dev/null || sudo useradd --system --gid "$account" --home-dir /var/lib/itl-proof-cleanup --no-create-home --shell /usr/sbin/nologin "$account"
test "$(id -u "$account")" -ne 0
test "$(id -u "$account")" -ne "$(id -u)"
test "$(id -gn "$account")" = "$account"
test "$(getent passwd "$account" | cut -d: -f7)" = /usr/sbin/nologin
if ! sudo test -f "$release/.storage-installed"; then
    sudo install -d -m 0755 "$release"
    git archive "$rev" | sudo tar --no-same-owner -x -C "$release"
    sudo touch "$release/.storage-installed"
fi
sudo ln -sfnT "$release" /opt/in-the-loop-proof/current
sudo install -d -m 0755 /etc/itl-proof-storage
sed -e "s@~/.local/share/in-the-loop/current-drive-pilot/journal@$journal@" \
    "$release/verification/storage/two-drives/pilot.toml" | sudo tee "$config" >/dev/null
printf 'state_dir = "%s"\n' "$HOME/code/in-the-loop/verification/.state" | sudo tee -a "$config" >/dev/null
sudo install -d -o "$account" -g "$account" -m 0700 /srv/in-the-loop/proof-cleanup-drills
for dir in "$HOME" "$HOME/.local" "$HOME/.local/share" "$HOME/.local/share/in-the-loop" "$(dirname "$journal")" "$journal" "$root"; do
    sudo setfacl -m "u:$account:--x" "$dir"
done
sudo setfacl -m "u:$account:r--" "$root/.volume" "$journal/binding.json" "$journal/inventory.sqlite"
sudo setfacl -m "u:$account:r-x" "$root/recycle"
for file in itl-proof-prepare@.service itl-proof-storage@.service itl-proof-storage-report.timer itl-proof-storage-drill.timer itl-proof-cleanup-exercise.service; do
    sudo install -m 0644 "$release/jobs/systemd/$file" "/etc/systemd/system/$file"
done
sudo systemctl daemon-reload
sudo systemctl start itl-proof-cleanup-exercise.service
for duty in report drill; do
    timer="itl-proof-storage-$duty.timer"
    service="itl-proof-storage@$duty.service"
    sudo systemctl start "$service"
    test "$(systemctl show "$service" -p Result --value)" = success
    sudo journalctl --no-pager -o cat "_SYSTEMD_UNIT=$service" "_UID=$(id -u "$account")" -n 1 |
        python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["executedBy"]["user"]=="itl-proof-cleanup" and d["duty"]==sys.argv[1]; print(d)' "$duty"
    mapfile -t active < <(systemctl --user list-units --state=active --type=timer --no-legend --plain "proof-storage-$duty@*.timer" | awk '{print $1}')
    if ((${#active[@]} > 1)); then echo "Multiple user timers for $duty. Select the original before handover." >&2; exit 1; fi
    if ((${#active[@]} == 1)); then
        sudo -v
        systemctl --user disable --now "${active[0]}"
    fi
    if ! sudo systemctl enable --now "$timer" || ! systemctl is-active --quiet "$timer"; then
        sudo systemctl disable --now "$timer"
        if ((${#active[@]} == 1)); then systemctl --user enable --now "${active[0]}"; fi
        exit 1
    fi
    test -z "$(systemctl --user list-units --state=active --type=timer --no-legend --plain "proof-storage-$duty@*.timer")"
    systemctl show "$timer" -p ActiveState -p NextElapseUSecRealtime
done
sudo journalctl --no-pager -o cat _SYSTEMD_UNIT=itl-proof-cleanup-exercise.service "_UID=$(id -u "$account")" -n 1 |
    python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["executedBy"]["user"]=="itl-proof-cleanup" and d["quarantineFreedBytes"]==0 and d["purgedExclusiveBytes"]>0; print(d)'
