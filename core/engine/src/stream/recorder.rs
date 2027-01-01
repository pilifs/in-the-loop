//! A bounded, single-use capture of an ordered response. No prefix can
//! be exported. Only the last message may retain an openable commitment.
use super::{Commitment, Decision, Signal, State, Stream};
use crate::{At, Rule};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    EmptyLimit,
    Offset,
    CloseInBatch,
}

/// The only export is a closed projection and its corresponding decision.
/// The caller owns signing and persistence. A dropped recorder establishes
/// neither a reply nor a delivery.
pub struct Recorder {
    rule: Stream,
    state: State,
    signals: Vec<Signal>,
    message: Option<usize>,
    limit: usize,
    next: u64,
}

impl Recorder {
    pub fn new(rule: Stream, limit: usize) -> Result<Self, Error> {
        if limit == 0 {
            return Err(Error::EmptyLimit);
        }
        Ok(Self { rule, state: State::default(), signals: Vec::new(), message: None, limit, next: 0 })
    }

    /// Count all consumed transport signals, including a discarded suffix.
    pub fn next_offset(&self) -> u64 {
        self.next
    }

    fn apply(&mut self, offset: usize, input: Signal) -> Decision {
        let at = At { run: 0, offset: offset as u64 };
        self.rule.transition(&mut self.state, at, &input, &mut Vec::new())
    }

    /// Validate framing before consuming any part of a batch. The final
    /// slot is provisional until close. On overflow it becomes Invalid,
    /// so even a complete-looking prefix cannot support a reply.
    pub fn append(&mut self, first: u64, batch: &[Signal]) -> Result<(), Error> {
        if first != self.next {
            return Err(Error::Offset);
        }
        let next = first.checked_add(batch.len() as u64).ok_or(Error::Offset)?;
        if batch.iter().any(|signal| matches!(signal, Signal::Close { .. })) {
            return Err(Error::CloseInBatch);
        }
        for &input in batch {
            let i = self.signals.len();
            if i == self.limit {
                // The suffix could contain a later message. No commitment
                // from this prefix may be presented as a final message.
                if let Some(old) = self.message.take() {
                    self.signals[old] = Signal::Activity;
                    self.state.last = None;
                }
                self.signals[i - 1] = Signal::Invalid;
                break;
            }
            if matches!(input, Signal::Message(_)) {
                if let Some(old) = self.message.replace(i) {
                    // Message and Activity differ only in the final value
                    // retained while running. Supersede it in state as well
                    // as the export, even if this last slot later overflows.
                    self.signals[old] = Signal::Activity;
                    self.state.last = None;
                }
            }
            self.signals.push(input);
            if i + 1 < self.limit {
                self.apply(i, input);
            }
        }
        self.next = next;
        Ok(())
    }

    pub fn finish(mut self, success: bool, answer: Option<Commitment>) -> (Vec<Signal>, Decision) {
        let count = self.signals.len();
        if count == self.limit {
            self.apply(count - 1, self.signals[count - 1]);
        }
        let decision = self.apply(count, Signal::Close { success, answer });
        (self.signals, decision)
    }
}
