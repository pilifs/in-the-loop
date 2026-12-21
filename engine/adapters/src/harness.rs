//! Foreground execution for a single-threaded Linux CLI. No shell or
//! persistent command metadata. Environment and stdout changes are opt-in.

use std::ffi::{OsStr, OsString};
use std::io::{self, Read, Write};
use std::mem;
use std::os::fd::{AsFd, AsRawFd, FromRawFd, OwnedFd};
use std::os::unix::process::{CommandExt, ExitStatusExt};
use std::path::Path;
use std::process::{Child, Command, ExitStatus, Stdio};
use std::ptr;

/// Only these two exact basenames get a distinct label.
pub fn kind(program: &OsStr) -> &'static str {
    match Path::new(program).file_name().and_then(OsStr::to_str) {
        Some("codex") => "codex",
        Some("claude") => "claude",
        _ => "other",
    }
}

struct Mask(libc::sigset_t);

impl Drop for Mask {
    fn drop(&mut self) {
        // SAFETY: Restore the saved mask on the same thread that blocked it.
        unsafe { libc::pthread_sigmask(libc::SIG_SETMASK, &self.0, ptr::null_mut()) };
    }
}

/// Run the requested executable verbatim in the caller's foreground group.
/// Call from the main thread before starting other threads. SIGINT/SIGTERM
/// addressed to the wrapper are forwarded to the direct child. The caller
/// decides how to report the exact exit status, including signal deaths.
pub fn run(program: &OsStr, args: &[OsString]) -> io::Result<ExitStatus> {
    run_with_env(program, args, &[])
}

/// Same foreground execution, with explicit overrides only on the child.
pub fn run_with_env(program: &OsStr, args: &[OsString], overrides: &[(&str, &OsStr)]) -> io::Result<ExitStatus> {
    execute(program, args, overrides, None).map(|(status, _)| status)
}

/// Relay binary stdout to the caller while retaining at most `limit` bytes.
/// A relay or size error is separate from the direct child's exit status.
/// The child sees a pipe. Its descendants must not keep stdout open.
pub fn run_with_stdout(program: &OsStr, args: &[OsString], overrides: &[(&str, &OsStr)], limit: usize)
    -> io::Result<(ExitStatus, io::Result<Vec<u8>>)>
{
    execute(program, args, overrides, Some(limit))
}

fn execute(program: &OsStr, args: &[OsString], overrides: &[(&str, &OsStr)], limit: Option<usize>)
    -> io::Result<(ExitStatus, io::Result<Vec<u8>>)>
{
    // Wait synchronously rather than installing a signal handler with a global
    // PID. A signal arriving during spawn stays pending until we know the PID.
    // SAFETY: Linux sigset_t is an integer bitset. Initialize the entire
    // storage, including any words beyond the native kernel signal set.
    let (signals, prior) = unsafe {
        let mut set = mem::zeroed();
        libc::sigemptyset(&mut set);
        for signal in [libc::SIGINT, libc::SIGTERM, libc::SIGCHLD] {
            libc::sigaddset(&mut set, signal);
        }
        let mut old = mem::zeroed();
        let err = libc::pthread_sigmask(libc::SIG_BLOCK, &set, &mut old);
        if err != 0 {
            return Err(io::Error::from_raw_os_error(err));
        }
        (set, Mask(old))
    };

    let mut cmd = Command::new(program);
    cmd.args(args).envs(overrides.iter().copied());
    let relay = if limit.is_some() {
        cmd.stdout(Stdio::piped());
        Some(Relay::new(&signals)?)
    } else { None };
    let original = prior.0;
    // SAFETY: Only async-signal-safe mask restoration between fork and exec.
    unsafe {
        cmd.pre_exec(move || {
            if libc::sigprocmask(libc::SIG_SETMASK, &original, ptr::null_mut()) != 0 {
                return Err(io::Error::last_os_error());
            }
            Ok(())
        });
    }
    let mut child = cmd.spawn()?;
    let capture = match (limit, relay) {
        (Some(limit), Some(relay)) => relay.mirror(&mut child, &signals, limit),
        _ => Ok(Vec::new()),
    };
    Ok((wait(&mut child, &signals)?, capture))
}

fn wait(child: &mut Child, signals: &libc::sigset_t) -> io::Result<ExitStatus> {
    // Child exit normally wakes us immediately. Bound the wait in case a
    // concurrent stop/continue notification coalesces with the final SIGCHLD.
    let timeout = libc::timespec { tv_sec: 0, tv_nsec: 100_000_000 };
    loop {
        if let Some(status) = child.try_wait()? {
            return Ok(status);
        }
        if let Err(error) = receive(signals, &timeout, Some(child)) {
            if !matches!(error.raw_os_error(), Some(libc::EAGAIN | libc::EINTR)) {
                return child.wait();
            }
        }
    }
}

// Return true on an interrupt, including a terminal interrupt sent to the
// entire foreground group. Never signal a PID after the child is reaped.
fn receive(signals: &libc::sigset_t, timeout: &libc::timespec, child: Option<&Child>) -> io::Result<bool> {
    // SAFETY: Both inputs are valid and Linux siginfo_t admits zero initialization.
    let mut info = unsafe { mem::zeroed::<libc::siginfo_t>() };
    let signal = unsafe { libc::sigtimedwait(signals, &mut info, timeout) };
    if signal < 0 { return Err(io::Error::last_os_error()); }
    if !matches!(signal, libc::SIGINT | libc::SIGTERM) { return Ok(false); }
    if let Some(child) = child.filter(|_| info.si_code != libc::SI_KERNEL) {
        // SAFETY: The unreaped child's PID cannot have been reused.
        unsafe { libc::kill(child.id() as libc::pid_t, signal) };
    }
    Ok(true)
}

struct Relay {
    wake: OwnedFd,
    stdout: std::fs::File,
}

impl Relay {
    fn new(signals: &libc::sigset_t) -> io::Result<Self> {
        // Use signalfd only for readiness. The same sigtimedwait path as
        // ordinary runs consumes signals and forwards them to the child.
        let stdout = io::stdout().as_fd().try_clone_to_owned()?.into();
        // SAFETY: signals is initialized, blocked and live during this call.
        let fd = unsafe { libc::signalfd(-1, signals, libc::SFD_CLOEXEC) };
        if fd < 0 { return Err(io::Error::last_os_error()); }
        // SAFETY: A successful creation gives us sole ownership.
        Ok(Self { wake: unsafe { OwnedFd::from_raw_fd(fd) }, stdout })
    }

    fn mirror(mut self, child: &mut Child, signals: &libc::sigset_t, limit: usize) -> io::Result<Vec<u8>> {
        let mut input = child.stdout.take().unwrap();
        let mut bytes = Vec::new();
        let mut oversized = false;
        let mut queued = None;
        let mut interrupted = false;
        // POLLOUT on a Linux pipe guarantees room for a PIPE_BUF write.
        // Keep the signal descriptor in the wait even under backpressure.
        let mut buf = [0; libc::PIPE_BUF];
        let mut pending: &[u8] = &[];
        loop {
            let status = child.try_wait()?;
            let reading = pending.is_empty();
            let (fd, events) = if reading { (input.as_raw_fd(), libc::POLLIN) }
                               else { (self.stdout.as_raw_fd(), libc::POLLOUT) };
            let mut fds = [
                libc::pollfd { fd: self.wake.as_raw_fd(), events: libc::POLLIN, revents: 0 },
                libc::pollfd { fd, events, revents: 0 },
            ];
            // Check once without waiting when a descendant may have inherited
            // stdout, or a killed child's last write cannot be forwarded.
            let timeout = if status.is_some_and(|s| reading || interrupted || s.signal().is_some()) { 0 } else { 100 };
            // SAFETY: All live descriptors and the pollfd array outlive poll.
            if unsafe { libc::poll(fds.as_mut_ptr(), 2, timeout) } < 0 {
                let error = io::Error::last_os_error();
                if error.kind() == io::ErrorKind::Interrupted { continue; }
                return Err(error);
            }
            if fds[0].revents != 0 {
                let now = libc::timespec { tv_sec: 0, tv_nsec: 0 };
                interrupted |= receive(signals, &now, status.is_none().then_some(child))?;
                if interrupted && status.is_some() && !reading && fds[1].revents == 0 {
                    return Err(io::Error::other("stdout relay interrupted"));
                }
                continue;
            }
            if !reading {
                if fds[1].revents != 0 {
                    self.stdout.write_all(pending)?;
                    pending = &[];
                } else if timeout == 0 {
                    return Err(io::Error::other("stdout blocked after signal"));
                }
                continue;
            }
            if status.is_some() && queued.is_none() && fds[1].revents & libc::POLLHUP == 0 {
                // A descendant still owns a writer. Forward only bytes already
                // queued at exit. A prefix is not a complete recording.
                let mut n: libc::c_int = 0;
                // SAFETY: input is a pipe and n is writable for one integer.
                if unsafe { libc::ioctl(input.as_raw_fd(), libc::FIONREAD, &mut n) } < 0 {
                    return Err(io::Error::last_os_error());
                }
                queued = Some(n as usize);
            }
            if queued == Some(0) { return Err(io::Error::other("stdout still open after child exit")); }
            if fds[1].revents == 0 { continue; }
            let size = queued.unwrap_or(buf.len()).min(buf.len());
            let n = input.read(&mut buf[..size])?;
            if n == 0 { break; }
            if let Some(left) = &mut queued { *left -= n; }
            pending = &buf[..n];
            if n > limit - bytes.len() { oversized = true; }
            if !oversized { bytes.extend_from_slice(pending); }
        }
        if oversized { return Err(io::Error::new(io::ErrorKind::InvalidData, "stdout exceeds capture limit")); }
        Ok(bytes)
    }
}
