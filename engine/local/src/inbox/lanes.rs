//! Linux pilot. The worktree is controlled by the producer. Open only
//! registered inodes below a held directory. No mappings of mutable input.
use super::{Observation, Registration, Result, LANES};
use crate::check_private;
use itl_engine::sha256;
use serde::{Deserialize, Serialize};
use std::{
    ffi::CString,
    fs::File,
    io::{self, Write},
    os::{
        fd::{AsRawFd, FromRawFd},
        unix::fs::{FileExt, MetadataExt, OpenOptionsExt},
    },
    path::Path,
    time::{Duration, Instant, UNIX_EPOCH},
};

const MAX_BODY: usize = 1024;
const OVERHEAD: usize = 8 + 32 + 4;
pub(super) const CAP: u64 = 8 << 20;
pub(super) type Position = (u64, [u8; 32]);

#[derive(Serialize, Deserialize, Debug, PartialEq)]
pub(super) struct Pin(u64, u64, Option<u64>);
impl Pin {
    pub(super) fn of(file: &File) -> io::Result<Self> {
        let meta = file.metadata()?;
        // An unlinked lane's inode number can be reused immediately.
        let born = meta.created().ok().and_then(|time| {
            time.duration_since(UNIX_EPOCH).ok()?.as_nanos().try_into().ok()
        });
        Ok(Self(meta.dev(), meta.ino(), born))
    }
}

// openat2(2). Fail closed on old kernels, bind mounts and links.
fn child(dir: &File, name: &str, flags: i32) -> io::Result<File> {
    let name = CString::new(name)?;
    let resolve = 0x08 | 0x04 | 0x01; // BENEATH, NO_SYMLINKS, NO_XDEV
    let flags =
        flags | libc::O_CLOEXEC | libc::O_NOFOLLOW | if flags & libc::O_PATH == 0 { libc::O_NONBLOCK } else { 0 };
    let mode = if flags & libc::O_CREAT != 0 { 0o600 } else { 0 };
    let how: [u64; 3] = [flags as u64, mode, resolve];
    // SAFETY: NUL-terminated component, three u64 open_how fields, live fd.
    let fd = unsafe {
        libc::syscall(
            libc::SYS_openat2,
            dir.as_raw_fd(),
            name.as_ptr(),
            how.as_ptr(),
            std::mem::size_of_val(&how),
        )
    };
    if fd < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: the successful syscall yielded a new owned descriptor.
    Ok(unsafe { File::from_raw_fd(fd as i32) })
}

fn directory(parent: &File, name: &str, create: bool) -> Result<File> {
    if create {
        let c = CString::new(name)?;
        // SAFETY: held parent directory and a live NUL-terminated component.
        if unsafe { libc::mkdirat(parent.as_raw_fd(), c.as_ptr(), 0o700) } != 0 {
            let err = io::Error::last_os_error();
            if name == "inbox-v1" || err.kind() != io::ErrorKind::AlreadyExists {
                return Err(err.into());
            }
        }
        parent.sync_all()?;
    }
    let file = child(parent, name, libc::O_DIRECTORY | libc::O_RDONLY)?;
    if name != ".itl" {
        check_private(&file.metadata()?, true)?;
    }
    Ok(file)
}

pub(super) fn dir(root: &Path, create: bool) -> Result<File> {
    let top = File::options()
        .read(true)
        .custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(root)?;
    let itl = directory(&top, ".itl", create)?;
    let runtime = directory(&itl, "runtime", create)?;
    directory(&runtime, "inbox-v1", create)
}

pub(super) fn name(n: usize) -> String {
    format!("{n:02}.lane")
}

pub(super) fn create(dir: &File) -> Result<Vec<Pin>> {
    let mut pins = Vec::with_capacity(LANES);
    for n in 0..LANES {
        let file = child(
            dir,
            &name(n),
            libc::O_CREAT | libc::O_EXCL | libc::O_RDWR,
        )?;
        check_private(&file.metadata()?, false)?;
        file.sync_all()?;
        pins.push(Pin::of(&file)?);
    }
    dir.sync_all()?;
    Ok(pins)
}

fn registered_path(dir: &File, reg: &Registration, n: usize) -> Result<File> {
    if Pin::of(dir)? != reg.directory {
        return Err("inbox replaced".into());
    }
    let path = child(dir, &name(n), libc::O_PATH)?;
    check_private(&path.metadata()?, false)?;
    if Pin::of(&path)? != reg.files[n] {
        return Err("lane replaced".into());
    }
    Ok(path)
}

pub(super) fn open(dir: &File, reg: &Registration, n: usize, append: bool) -> Result<File> {
    // Check identity first with O_PATH. Reopen that exact inode through
    // our own descriptor, avoiding even a temporary open of a device.
    let path = registered_path(dir, reg, n)?;
    let file = File::options()
        .read(true)
        .append(append)
        .open(format!("/proc/self/fd/{}", path.as_raw_fd()))?;
    check_private(&file.metadata()?, false)?;
    if Pin::of(&file)? != reg.files[n] {
        return Err("lane changed".into());
    }
    Ok(file)
}

// Magic, little endian body length, strict JSON, SHA-256 of prefix and
// body, repeated length. One backward read bounds the producer's work.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Body {
    epoch: String,
    lane: usize,
    start: u64,
    previous: String,
    row: Observation,
}

fn encode(body: &Body) -> Result<Vec<u8>> {
    let bytes = serde_json::to_vec(body)?;
    if bytes.len() > MAX_BODY {
        return Err("oversized frame".into());
    }
    let mut out = Vec::with_capacity(bytes.len() + OVERHEAD);
    let size = (bytes.len() as u32).to_le_bytes();
    out.extend_from_slice(b"ITI1");
    out.extend_from_slice(&size);
    out.extend_from_slice(&bytes);
    let digest = sha256(&out);
    out.extend_from_slice(&digest);
    out.extend_from_slice(&size);
    Ok(out)
}

fn parse_frame(raw: &[u8], reg: &Registration, n: usize, start: u64) -> Result<(Body, Position)> {
    if raw.len() < OVERHEAD {
        return Err("short or oversized lane".into());
    }
    let size = u32::from_le_bytes(raw[4..8].try_into()?) as usize;
    let total = size + OVERHEAD;
    if &raw[..4] != b"ITI1" || size > MAX_BODY || total > raw.len() {
        return Err("invalid frame prefix".into());
    }
    let end = 8 + size;
    let digest = sha256(&raw[..end]);
    if digest != raw[end..end + 32] || raw[4..8] != raw[end + 32..total] {
        return Err("damaged inbox frame".into());
    }
    let body: Body = serde_json::from_slice(&raw[8..end])?;
    if body.epoch != reg.stream
        || body.lane != n
        || body.start != start
        || body.row.lane() != n
        || serde_json::to_vec(&body)? != raw[8..end]
    {
        return Err("inbox frame outside registration".into());
    }
    body.row.validate()?;
    Ok((body, (start + total as u64, digest)))
}

fn frame(file: &File, reg: &Registration, n: usize, start: u64, limit: u64) -> Result<(Body, Position)> {
    if start > limit || limit > CAP || limit - start < OVERHEAD as u64 {
        return Err("short or oversized lane".into());
    }
    let mut buf = [0u8; MAX_BODY + OVERHEAD];
    file.read_exact_at(&mut buf[..8], start)?;
    let size = u32::from_le_bytes(buf[4..8].try_into()?) as usize;
    let total = size + OVERHEAD;
    if &buf[..4] != b"ITI1" || size > MAX_BODY || total as u64 > limit - start {
        return Err("invalid frame prefix".into());
    }
    file.read_exact_at(&mut buf[8..total], start + 8)?;
    parse_frame(&buf[..total], reg, n, start)
}

fn last(file: &File, reg: &Registration, n: usize, end: u64) -> Result<Position> {
    if end == 0 {
        return Ok((0, [0; 32]));
    }
    if end < OVERHEAD as u64 || end > CAP {
        return Err("invalid lane tail".into());
    }
    let mut size = [0; 4];
    file.read_exact_at(&mut size, end - 4)?;
    let body_len = u32::from_le_bytes(size) as usize;
    if body_len > MAX_BODY {
        return Err("invalid frame prefix".into());
    }
    let total = body_len + OVERHEAD;
    let start = end.checked_sub(total as u64).ok_or("truncated lane")?;
    let mut buf = [0u8; MAX_BODY + OVERHEAD];
    file.read_exact_at(&mut buf[..total], start)?;
    let (_, pos) = parse_frame(&buf[..total], reg, n, start)?;
    if pos.0 != end {
        return Err("torn lane tail".into());
    }
    Ok(pos)
}

pub(super) fn extent(file: &File) -> Result<u64> {
    let meta = file.metadata()?;
    check_private(&meta, false)?;
    if meta.len() > CAP {
        return Err("lane exceeds cap".into());
    }
    Ok(meta.len())
}

pub(super) fn next(
    file: &File,
    reg: &Registration,
    n: usize,
    pos: Position,
    end: u64,
) -> Result<(Observation, Position)> {
    let (body, after) = frame(file, reg, n, pos.0, end)?;
    if body.previous != itl_engine::digest_hex(pos.1) {
        return Err("lane discontinuity".into());
    }
    Ok((body.row, after))
}

// On cold open, prove the complete retained prefix up to its private
// receipt. A matching final frame alone cannot detect earlier damage.
pub(super) fn verify_prefix(file: &File, reg: &Registration, n: usize, pos: Position) -> Result<()> {
    if pos.0 > CAP {
        return Err("lane exceeds cap".into());
    }
    if pos.0 == 0 {
        return if pos.1 == [0; 32] {
            Ok(())
        } else {
            Err("lane prefix differs from its receipt".into())
        };
    }
    let mut cursor = (0u64, [0u8; 32]);
    let mut buf = vec![0u8; 64 * 1024];
    let mut base = 0u64;
    let mut valid = 0usize;
    while cursor.0 < pos.0 {
        let offset = (cursor.0 - base) as usize;
        let need = ((pos.0 - cursor.0) as usize).min(MAX_BODY + OVERHEAD);
        if valid - offset < need {
            let keep = valid - offset;
            buf.copy_within(offset..valid, 0);
            base = cursor.0;
            valid = keep;
            let want = ((pos.0 - base) as usize).min(buf.len());
            while valid < want {
                let got = file.read_at(&mut buf[valid..want], base + valid as u64)?;
                if got == 0 {
                    return Err("short or oversized lane".into());
                }
                valid += got;
            }
        }
        let slice_start = (cursor.0 - base) as usize;
        let avail = (valid - slice_start).min((pos.0 - cursor.0) as usize);
        let (body, after) = parse_frame(&buf[slice_start..slice_start + avail], reg, n, cursor.0)?;
        if body.previous != itl_engine::digest_hex(cursor.1) {
            return Err("lane discontinuity".into());
        }
        cursor = after;
    }
    if cursor != pos {
        return Err("lane prefix differs from its receipt".into());
    }
    Ok(())
}

// On a warm pass, verify the boundary again. Never skip a reused offset
// just because the file grew again. Matching the private SHA-256 digest
// proves the boundary frame bytes are unchanged without reparsing JSON.
pub(super) fn check(file: &File, pos: Position, end: u64) -> Result<()> {
    if end < pos.0 {
        return Err("lane regressed or changed, isolate generation".into());
    }
    if pos.0 == 0 {
        return if pos.1 == [0; 32] {
            Ok(())
        } else {
            Err("lane regressed or changed, isolate generation".into())
        };
    }
    if pos.0 < OVERHEAD as u64 || pos.0 > CAP {
        return Err("lane regressed or changed, isolate generation".into());
    }
    let mut size = [0; 4];
    file.read_exact_at(&mut size, pos.0 - 4)?;
    let body_len = u32::from_le_bytes(size) as usize;
    if body_len > MAX_BODY {
        return Err("lane regressed or changed, isolate generation".into());
    }
    let total = body_len + OVERHEAD;
    let start = pos
        .0
        .checked_sub(total as u64)
        .ok_or("lane regressed or changed, isolate generation")?;
    let mut buf = [0u8; MAX_BODY + OVERHEAD];
    file.read_exact_at(&mut buf[..total], start)?;
    let body_end = 8 + body_len;
    if &buf[..4] != b"ITI1"
        || buf[4..8] != size
        || buf[body_end + 32..total] != size
        || buf[body_end..body_end + 32] != pos.1
        || sha256(&buf[..body_end]) != pos.1
    {
        return Err("lane regressed or changed, isolate generation".into());
    }
    Ok(())
}

pub(super) fn append(root: &Path, reg: &Registration, row: Observation, strict: bool) -> Result<()> {
    row.validate()?;
    let n = row.lane();
    let mut file = open(&dir(root, false)?, reg, n, true)?;
    let deadline = Instant::now() + Duration::from_millis(100);
    loop {
        match file.try_lock() {
            Ok(()) => break,
            Err(std::fs::TryLockError::WouldBlock) if Instant::now() < deadline => {
                std::thread::sleep(Duration::from_micros(100))
            }
            Err(e) => return Err(e.into()),
        }
    }
    // A rename while waiting for the lock leaves the open inode intact.
    // Check the current name as well before appending to it.
    registered_path(&dir(root, false)?, reg, n)?;
    let start = extent(&file)?;
    let previous = itl_engine::digest_hex(last(&file, reg, n, start)?.1);
    let buf = encode(&Body {
        epoch: reg.stream.clone(),
        lane: n,
        start,
        previous,
        row,
    })?;
    if start + buf.len() as u64 > CAP {
        return Err("lane full".into());
    }
    file.write_all(&buf)?;
    if strict {
        file.sync_data()?
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use itl_standard::Id;
    use std::{env, fs};

    #[test]
    fn buffered_prefix_and_fast_boundary_check_reject_tampering() -> Result<()> {
        let dir = env::temp_dir().join(format!("itl-lanes-{}", crate::fresh()?));
        crate::folder(&dir)?;
        let path = dir.join("00.lane");
        let mut file = File::options()
            .read(true)
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(&path)?;
        let mut session = Id(1);
        while sha256(&session.0.to_be_bytes())[0] as usize % LANES != 0 {
            session = Id(session.0 + 1);
        }
        let reg = Registration {
            stream: "shadow-lanes-test".into(),
            boot: [0; 32],
            root: Pin(0, 0, None),
            git: Pin(0, 0, None),
            directory: Pin(0, 0, None),
            files: (0..LANES).map(|_| Pin(0, 0, None)).collect(),
        };
        // Write > 64 KiB so verify_prefix exercises multiple chunk refills across frame boundaries.
        let mut pos = (0u64, [0u8; 32]);
        let mut checkpoints = Vec::new();
        for i in 0u64..260 {
            let row = Observation {
                id: format!("{i:064x}"),
                session,
                client: "claude".into(),
                kind: "ToolStarted".into(),
                at_ms: i + 1,
            };
            let bytes = encode(&Body {
                epoch: reg.stream.clone(),
                lane: 0,
                start: pos.0,
                previous: itl_engine::digest_hex(pos.1),
                row,
            })?;
            file.write_all(&bytes)?;
            let digest = sha256(&bytes[..bytes.len() - 36]);
            pos = (pos.0 + bytes.len() as u64, digest);
            checkpoints.push(pos);
        }
        assert!(pos.0 > 70 * 1024);

        // Verify full prefix, intermediate buffer-crossing prefix, and fast boundary check.
        verify_prefix(&file, &reg, 0, (0, [0; 32]))?;
        assert!(verify_prefix(&file, &reg, 0, (0, [1; 32])).is_err());
        verify_prefix(&file, &reg, 0, checkpoints[200])?;
        verify_prefix(&file, &reg, 0, pos)?;
        assert_eq!(last(&file, &reg, 0, pos.0)?, pos);
        check(&file, pos, pos.0)?;
        assert!(check(&file, pos, pos.0 - 1).is_err());
        assert!(check(&file, (0, [1; 32]), pos.0).is_err());

        // Single-byte flip in magic, body, digest, or trailing size of boundary frame must fail check().
        let prev_end = checkpoints[258].0;
        for target in [prev_end, prev_end + 12, pos.0 - 10, pos.0 - 1] {
            let mut byte = [0u8; 1];
            file.read_exact_at(&mut byte, target)?;
            file.write_all_at(&[byte[0] ^ 1], target)?;
            assert!(check(&file, pos, pos.0).is_err(), "accepted tamper at {target}");
            file.write_all_at(&byte, target)?;
        }
        check(&file, pos, pos.0)?;

        // Earlier corruption before buffer refill must still fail verify_prefix().
        let mut first_body = [0u8; 1];
        file.read_exact_at(&mut first_body, 16)?;
        file.write_all_at(&[first_body[0] ^ 1], 16)?;
        assert!(verify_prefix(&file, &reg, 0, pos).is_err());

        fs::remove_dir_all(dir)?;
        Ok(())
    }
}
