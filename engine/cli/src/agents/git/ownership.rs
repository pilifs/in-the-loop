//! A group-write bit on Linux can refer to the owner's private group.
//! Check both kinds of membership and the ACL mask before relying on it.
use super::{path, uid};
use crate::Result;
use std::{fs::{self, File}, os::unix::fs::MetadataExt, sync::OnceLock};

fn private_group(owner: u32, accounts: &str, groups: &str) -> Option<u32> {
    let mut users = Vec::new();
    for line in accounts.lines().filter(|s| !s.is_empty() && !s.starts_with('#')) {
        let mut fields = line.split(':');
        let name = fields.next()?;
        let uid = fields.nth(1)?.parse::<u32>().ok()?;
        let gid = fields.next()?.parse::<u32>().ok()?;
        users.push((name, uid, gid));
    }
    let mut matches = users.iter().filter(|(_, uid, _)| *uid == owner);
    let &(name, _, primary) = matches.next()?;
    if name.is_empty() || matches.next().is_some()
        || users.iter().any(|&(user, uid, group)| uid != owner && (user == name || group == primary)) {
        return None;
    }
    let mut found = false;
    for line in groups.lines().filter(|s| !s.is_empty() && !s.starts_with('#')) {
        let mut fields = line.split(':');
        if fields.nth(2)?.parse::<u32>().ok()? != primary { continue; }
        if found || fields.next()?.split(',').any(|member| !member.is_empty() && member != name) { return None; }
        found = true;
    }
    found.then_some(primary)
}

// Consult only local account files. A remote membership source would
// prevent us from proving that the local group has no other members.
fn local_group(owner: u32) -> Option<u32> {
    let config = fs::read_to_string("/etc/nsswitch.conf").ok()?;
    for db in ["passwd", "group"] {
        let mut sources = config.lines().filter_map(|line| line.split('#').next()?.split_once(':'))
            .filter_map(|(key, value)| (key.trim() == db).then_some(value));
        let mut providers = sources.next()?.split_whitespace();
        if providers.next()? != "files" || providers.any(|name| name != "systemd") || sources.next().is_some() {
            return None;
        }
    }
    private_group(owner, &fs::read_to_string("/etc/passwd").ok()?, &fs::read_to_string("/etc/group").ok()?)
}

#[cfg(target_os = "linux")]
fn no_access_acl(file: &File) -> bool {
    use std::os::fd::AsRawFd;
    // SAFETY: The descriptor is live. A zero-size query returns only the
    // attribute length, with no access to the buffer pointer.
    let size = unsafe {
        libc::fgetxattr(file.as_raw_fd(), c"system.posix_acl_access".as_ptr(), std::ptr::null_mut(), 0)
    };
    size < 0 && matches!(std::io::Error::last_os_error().raw_os_error(), Some(libc::ENODATA | libc::ENOTSUP))
}

#[cfg(not(target_os = "linux"))]
fn no_access_acl(_: &File) -> bool { false }

pub(super) fn safe(file: &File) -> Result<bool> {
    let meta = file.metadata()?;
    let owner = uid()?;
    if meta.uid() != owner || meta.mode() & 0o002 != 0 { return Ok(false); }
    if meta.mode() & 0o020 == 0 { return Ok(true); }
    if fs::read_link(path(file))?.ancestors().skip(1).any(|p|
        p.symlink_metadata().is_ok_and(|m| m.is_dir() && m.uid() == owner && m.mode() & 0o077 == 0)) {
        return Ok(true);
    }
    static GROUP: OnceLock<Option<u32>> = OnceLock::new();
    Ok(*GROUP.get_or_init(|| local_group(owner)) == Some(meta.gid()) && no_access_acl(file))
}

#[test]
fn a_primary_group_must_exclude_other_primary_and_supplementary_members() {
    let user = "alex:x:101:201:";
    let group = "alex:x:201:";
    assert_eq!(private_group(101, user, group), Some(201));
    assert_eq!(private_group(101, user, &format!("{group}alex")), Some(201));
    assert_eq!(private_group(101, user, &format!("{group}sam")), None);
    assert_eq!(private_group(101, &format!("{user}\nsam:x:102:201:"), group), None);
    assert_eq!(private_group(101, user, "another:x:202:"), None);
    assert_eq!(private_group(101, user, ""), None);
}
