//! A projection of an externally committed, hash-linked event stream.
//! The caller verifies the envelope and its interpretation before admission.
//! No external event gains local persistence or dispatch authority here.
use super::{invalid, pending::{Change, Pending}, Head, Recovered, SingleFlight};
use crate::{digest_hex, At, Event, Owner};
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
    stage: Option<Stage<R>>,
}

struct Stage<R: SingleFlight> {
    link: Link,
    run: u32,
    state: R::State,
    decision: R::Decision,
    change: Option<Change<R::Effect>>,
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
        Ok(Recovered::new(Self { owner, head: registration, stage: None }, Pending::default()))
    }
}

impl<R: SingleFlight> Recovered<R, Feed<R>> {
    pub fn head(&self) -> Head {
        Head { next: self.owner().next_offset(), sha256: digest_hex(self.writer.head) }
    }

    fn check_parent(&self, link: Link) -> io::Result<()> {
        if self.writer.stage.is_some() {
            return Err(invalid("unresolved external record"));
        }
        if link.previous != self.writer.head {
            return Err(invalid("external record has a different parent"));
        }
        Ok(())
    }

    /// The only candidate the host may still need to reconcile. It has
    /// no committed state or effect IDs visible through this projection.
    pub fn staged(&self) -> Option<Link> {
        self.writer.stage.as_ref().map(|s| s.link)
    }

    /// Validate one proposed successor before submitting it to an
    /// external conditional store. The adapter must bind the exact event
    /// and position to the proposed digest. Admission is a pure predicate
    /// on a tentative decision. Neither it nor the rule may dispatch.
    ///
    /// Only the affected slot is cloned. Its clone must be independent.
    /// An error leaves both the committed and staged views unchanged.
    pub fn stage(
        &mut self, link: Link, event: Event<R::Input>, admit: impl FnOnce(&R::Decision) -> bool,
    ) -> io::Result<()> where R::State: Clone {
        self.check_parent(link)?;
        let owner = &self.writer.owner;
        super::super::validate(owner.next, owner.states.len(), link.offset, std::slice::from_ref(&event))
            .map_err(|e| invalid(e.to_string()))?;
        let run = event.run;
        let at = At { run, offset: link.offset };
        let mut state = owner.states[run as usize].clone();
        let mut effects = Vec::new();
        let decision = owner.rule.transition(&mut state, at, &event.input, &mut effects);
        let receipt = super::Receipt { at, decision, effects };
        let (decision, change) = self.pending.prepare::<R>(&event.input, receipt, || digest_hex(link.digest))?;
        if !admit(&decision) {
            return Err(invalid("external decision refused by adapter"));
        }
        self.writer.stage = Some(Stage { link, run, state, decision, change });
        Ok(())
    }

    fn take(&mut self, link: Link) -> io::Result<Stage<R>> {
        if self.staged() != Some(link) {
            return Err(invalid("expected the exact staged record"));
        }
        Ok(self.writer.stage.take().expect("checked stage"))
    }

    /// Supply a durable acknowledgement or the exact matching record
    /// from a fenced read. The caller authenticates that confirmation.
    /// On a mismatch leave the proposal unresolved. Never infer absence.
    pub fn confirm(&mut self, link: Link) -> io::Result<R::Decision> {
        let Stage { run, state, decision, change, .. } = self.take(link)?;
        self.writer.owner.states[run as usize] = state;
        self.writer.owner.next = link.offset + 1;
        self.writer.head = link.digest;
        self.pending.install(change);
        Ok(decision)
    }

    /// Discard an unsubmitted proposal or one the external store has
    /// definitively fenced out. A timeout alone is insufficient.
    pub fn cancel(&mut self, link: Link) -> io::Result<()> {
        self.take(link).map(drop)
    }

    /// Accept one verified record in order. A rule refusal occupies its
    /// position and retains pending effects. A broken chain or projection
    /// consumes the view without releasing the new state or decision.
    pub fn accept(mut self, link: Link, event: Event<R::Input>) -> io::Result<(Self, R::Decision)> {
        self.check_parent(link)?;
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
