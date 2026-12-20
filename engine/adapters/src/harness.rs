//! Foreground execution for a single-threaded Linux CLI. No shell, output
//! capture or persistent command metadata. Environment changes are opt-in.

use std::ffi::{OsStr, OsString};
use std::io;
use std::mem;
use std::os::unix::process::CommandExt;
use std::path::Path;
use std::process::{Command, ExitStatus};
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
    // Child exit normally wakes us immediately. Bound the wait in case a
    // concurrent stop/continue notification coalesces with the final SIGCHLD.
    let timeout = libc::timespec { tv_sec: 0, tv_nsec: 100_000_000 };
    loop {
        if let Some(status) = child.try_wait()? {
            return Ok(status);
        }
        // SAFETY: The mask and timeout are valid. Linux siginfo_t permits
        // zero initialization and is populated by sigtimedwait on success.
        let mut info = unsafe { mem::zeroed::<libc::siginfo_t>() };
        let signal = unsafe { libc::sigtimedwait(&signals, &mut info, &timeout) };
        if signal < 0 {
            match io::Error::last_os_error().raw_os_error() {
                Some(libc::EAGAIN | libc::EINTR) => continue,
                _ => return child.wait(),
            }
        }
        if matches!(signal, libc::SIGINT | libc::SIGTERM) {
            // The terminal already sends Ctrl-C to the whole foreground group.
            // SAFETY: The wait succeeded. Until reaped the child's PID cannot
            // be reused, even if it exited between try_wait and kill.
            if info.si_code != libc::SI_KERNEL {
                unsafe { libc::kill(child.id() as libc::pid_t, signal) };
            }
        }
    }
}
