//! A projection of an externally committed, hash-linked event stream.
//! The caller verifies the envelope and its interpretation before admission.
//! No external event gains local persistence or dispatch authority here.
use super::{invalid, pending::Pending, Head, Recovered, SingleFlight};
use crate::{digest_hex, Event, Owner};
use std::io;

/// Identity of an authenticated external record. The previous commitment
/// covers the complete prior record, including any signature.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Link {
    pub offset: u64,
    pub previous: [u8; 32],
    pub digest: [u8; 32],
}

/// One externally ordered partition. Record zero binds the registration,
/// including the issuer and initial context. The caller pins the rule
/// revision and slot mapping appropriate to this registration.
/// The remaining records each carry one typed event. A link's digest is
/// the batch identity for every effect issued by that event.
pub struct Feed<R: SingleFlight> {
    owner: Owner<R>,
    head: [u8; 32],
}

impl<R: SingleFlight> AsRef<Owner<R>> for Feed<R> {
    fn as_ref(&self) -> &Owner<R> {
        &self.owner
    }
}

impl<R: SingleFlight> Feed<R> {
    /// Begin from the verified commitment of the registration, never from
    /// a later record pretending that no requests were outstanding.
    pub fn open(rule: R, slots: u32, registration: [u8; 32]) -> io::Result<Recovered<R, Self>> {
        if slots == 0 {
            return Err(invalid("missing feed slots"));
        }
        let mut owner = Owner::new(rule, slots as usize);
        owner.next = 1;
        Ok(Recovered::new(Self { owner, head: registration }, Pending::default()))
    }
}

impl<R: SingleFlight> Recovered<R, Feed<R>> {
    pub fn head(&self) -> Head {
        Head { next: self.owner().next_offset(), sha256: digest_hex(self.writer.head) }
    }

    /// Accept one verified record in order. A rule refusal occupies its
    /// position and retains pending effects. A broken chain or projection
    /// consumes the view without releasing the new state or decision.
    pub fn accept(mut self, link: Link, event: Event<R::Input>) -> io::Result<(Self, R::Decision)> {
        if link.previous != self.writer.head {
            return Err(invalid("external record has a different parent"));
        }
        let mut result = None;
        let owner = &mut self.writer.owner;
        super::replay(&owner.rule, &mut owner.states, &mut owner.next, &mut owner.scratch,
                      link.offset, std::slice::from_ref(&event), |at, decision, effects| {
            let row = super::Receipt { at, decision, effects: effects.drain(..).collect() };
            result = Some(self.pending.observe::<R>(&event.input, row, || digest_hex(link.digest)));
        }).map_err(|e| invalid(e.to_string()))?;
        let decision = result.expect("one event was applied")?;
        self.writer.head = link.digest;
        Ok((self, decision))
    }
}
