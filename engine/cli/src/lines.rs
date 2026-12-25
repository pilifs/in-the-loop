//! Requests from standard input, one per line. A thread reads ahead while
//! the ones before are written. So a producer hardly ever waits, and more of
//! them share a write.
use crate::Result;
use std::{
    io::{self, Read}, num::NonZero, sync::{atomic::{AtomicUsize, Ordering}, mpsc}, thread,
};

/// The longest line.
pub(crate) const LONGEST: usize = 8 * 1024 * 1024;

/// Work can reply to a complete oversized request with its request ID.
/// An oversized event batch always terminates its stream.
pub(crate) enum Limit { Unfinished, EveryLine }

/// Read lines until the input ends. `each` gets all whole ones that are there at the same time, up to about 8 MiB.
pub(crate) fn lines(limit: Limit, too_long: impl Fn() -> Box<dyn std::error::Error>, mut each: impl FnMut(Vec<&[u8]>) -> Result<()>) -> Result<()> {
    // So much waits here at most, in blocks as large as what a pipe holds.
    let (send, receive) = mpsc::sync_channel(LONGEST >> 16);
    // This ends with the input or with the program.
    thread::spawn(move || {
        let (mut input, mut block) = (io::stdin().lock(), vec![0; 1 << 16]);
        loop {
            let read = input.read(&mut block).map(|n| block[..n].to_vec());
            let last = read.as_ref().map_or(true, Vec::is_empty);
            if send.send(read).is_err() || last { return; }
        }
    });
    let (mut text, mut searched, mut ended) = (Vec::new(), 0, None);
    while ended.is_none() {
        let mut read = receive.recv()?;
        loop {
            match read {
                Ok(block) if !block.is_empty() => text.extend_from_slice(&block),
                last => ended = Some(last.map(drop)),
            }
            if ended.is_some() || text.len() > LONGEST { break; }
            let Ok(more) = receive.try_recv() else { break };
            read = more;
        }
        // Without a line break at the end, the last line ends with the input.
        if matches!(ended, Some(Ok(()))) && text.last().is_some_and(|last| *last != b'\n') { text.push(b'\n'); }
        let Some(end) = memchr::memrchr(b'\n', &text[searched..]).map(|at| searched + at) else {
            searched = text.len();
            if searched > LONGEST { return Err(too_long()); }
            continue;
        };
        let mut from = 0;
        let mut batch = Vec::new();
        for to in memchr::memchr_iter(b'\n', &text[..=end]) {
            if matches!(limit, Limit::EveryLine) && to - from > LONGEST {
                // Deliver the prefix even when its last LF and the error
                // arrived in one read. Never pass later requests to a writer.
                if !batch.is_empty() { each(batch)?; }
                return Err(too_long());
            }
            batch.push(&text[from..to]);
            from = to + 1;
        }
        each(batch)?;
        text.drain(..=end);
        if matches!(limit, Limit::EveryLine) && text.len() > LONGEST { return Err(too_long()); }
        searched = 0;
    }
    Ok(ended.unwrap_or(Ok(()))?)
}

/// Do the same with each of these and keep their order. With much to read, several threads share it.
pub(crate) fn at_once<R: Send>(texts: &[&[u8]], work: impl Fn(&[u8]) -> R + Sync) -> Vec<R> {
    let size: usize = texts.iter().map(|text| text.len()).sum();
    let threads = (1 + size / (128 << 10)).min(8).min(thread::available_parallelism().map_or(1, NonZero::get));
    let next = AtomicUsize::new(0);
    let some = || {
        let mut done = Vec::new();
        while let (n, Some(text)) = { let n = next.fetch_add(1, Ordering::Relaxed); (n, texts.get(n)) } { done.push((n, work(text))); }
        done
    };
    let mut done = thread::scope(|scope| {
        let others: Vec<_> = (1..threads).map(|_| scope.spawn(some)).collect();
        let mut done = some();
        for other in others { done.extend(other.join().expect("reading a request does not panic")); }
        done
    });
    done.sort_unstable_by_key(|(n, _)| *n);
    done.into_iter().map(|(_, done)| done).collect()
}
