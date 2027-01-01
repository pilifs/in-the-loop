//! Sequential reservations in integer units. Each account can have one
//! outstanding reservation. A refusal ends its measured history.
use crate::{At, Rule};
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Ledger {
    pub limit: u64,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Account {
    pub spent: u64,
    /// Request offset and reserved amount. Zero is a valid amount.
    pub pending: Option<(u64, u64)>,
    pub refused: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Input {
    Reserve(u64),
    Settle { request: u64, charge: u64 },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Decision {
    Admit,
    Refuse,
    Settled,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Invalid {
    Closed,
    Pending,
    WrongRequest,
    Overdrawn,
    Baseline(usize),
    Unavailable,
}

impl Ledger {
    /// Invalid inputs leave the reservation intact for reconciliation.
    pub fn apply(self, state: &mut Account, offset: u64, input: Input) -> Result<Decision, Invalid> {
        if state.refused { return Err(Invalid::Closed); }
        let remaining = self.limit.checked_sub(state.spent).ok_or(Invalid::Overdrawn)?;
        match input {
            Input::Reserve(_) if state.pending.is_some() => Err(Invalid::Pending),
            Input::Reserve(amount) if amount > remaining => {
                state.refused = true;
                Ok(Decision::Refuse)
            }
            Input::Reserve(amount) => {
                state.pending = Some((offset, amount));
                Ok(Decision::Admit)
            }
            Input::Settle { request, charge } => {
                let Some((id, amount)) = state.pending else { return Err(Invalid::WrongRequest) };
                if id != request || offset <= id { return Err(Invalid::WrongRequest); }
                if charge > amount || amount > remaining { return Err(Invalid::Overdrawn); }
                state.spent += charge;
                state.pending = None;
                Ok(Decision::Settled)
            }
        }
    }
}

/// A committed reservation awaiting a matching charge. Its journal
/// position identifies the request. This payload conveys no permission
/// to make a call or repeat an operation after a crash.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Reservation {
    pub amount: u64,
}

impl Rule for Ledger {
    type State = Account;
    type Input = Input;
    type Decision = Result<Decision, Invalid>;
    type Effect = Reservation;

    fn transition(&self, state: &mut Account, at: At, input: &Input, out: &mut Vec<Reservation>) -> Self::Decision {
        let decision = self.apply(state, at.offset, *input)?;
        if let (Input::Reserve(amount), Decision::Admit) = (*input, decision) {
            out.push(Reservation { amount });
        }
        Ok(decision)
    }
}

impl crate::journal::SingleFlight for Ledger {
    fn settles(_: &Input, decision: &Self::Decision) -> bool {
        *decision == Ok(Decision::Settled)
    }
}

/// A complete observation. None records a refusal, never an unsettled request.
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Entry(pub u64, pub Option<u64>);

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Change {
    Stopped,
    Fresh,
    Unmeasured,
}

/// If there is a change, its zero-based position is the kept prefix length.
/// No charge at or after that position can be retained.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct Prefix {
    pub kept: usize,
    pub retained: u64,
    pub change: Option<Change>,
}

/// Inclusive bounds for a maximal interval of equivalent proposals.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct Range {
    pub start: u64,
    pub end: u64,
    pub prefix: Prefix,
}

pub struct Index {
    // Prior spend for each position and final spend after the last charge.
    spent: Vec<u64>,
    // Minimum ceiling and earliest position for each new high.
    peaks: Vec<(u64, usize)>,
    refused: bool,
    affordable: Option<u64>,
}

impl Index {
    /// Reproduce every request before considering any candidate. A missing
    /// settlement on an admitted request invalidates this complete baseline.
    pub fn new(limit: u64, rows: &[Entry]) -> Result<Self, Invalid> {
        let ledger = Ledger { limit };
        let mut account = Account::default();
        let mut spent = vec![0];
        let mut peaks = Vec::new();
        let mut affordable = None;
        for (i, &Entry(reserve, charge)) in rows.iter().enumerate() {
            let bad = |_| Invalid::Baseline(i);
            let request = 2 * i as u64;
            let decision = ledger.apply(&mut account, request, Input::Reserve(reserve)).map_err(bad)?;
            let need = account.spent.checked_add(reserve);
            match (decision, charge) {
                (Decision::Admit, Some(charge)) => {
                    let need = need.ok_or(Invalid::Baseline(i))?;
                    if need > peaks.last().map_or(0, |&(peak, _)| peak) {
                        peaks.push((need, i));
                    }
                    ledger.apply(&mut account, request + 1, Input::Settle { request, charge }).map_err(bad)?;
                    spent.push(account.spent);
                }
                // Overflow here means no representable proposal admits it.
                (Decision::Refuse, None) => affordable = need,
                _ => return Err(Invalid::Baseline(i)),
            }
        }
        Ok(Self { spent, peaks, refused: account.refused, affordable })
    }

    fn prefix(&self, limit: u64, peak: usize) -> Prefix {
        if let Some(&(_, kept)) = self.peaks.get(peak) {
            return Prefix { kept, retained: self.spent[kept], change: Some(Change::Stopped) };
        }
        let paid = self.spent.len() - 1;
        let fresh = self.affordable.is_some_and(|cost| limit >= cost);
        Prefix {
            kept: paid + usize::from(self.refused && !fresh),
            retained: self.spent[paid],
            change: fresh.then_some(Change::Fresh),
        }
    }

    /// An input change invalidates the measurement before testing it against
    /// the proposed limit. It cannot be applied behind an earlier change.
    pub fn compare(&self, limit: u64, changed: Option<usize>) -> Result<Prefix, Invalid> {
        let peak = self.peaks.partition_point(|&(cost, _)| cost <= limit);
        let result = self.prefix(limit, peak);
        let Some(at) = changed else { return Ok(result) };
        if at > result.kept || at >= self.spent.len() - 1 { return Err(Invalid::Unavailable); }
        Ok(Prefix { kept: at, retained: self.spent[at], change: Some(Change::Unmeasured) })
    }

    /// Each strict prefix maximum removes one possible first stop. A
    /// terminal refusal can supply exactly one more boundary.
    pub fn ranges(&self, through: u64) -> Vec<Range> {
        let mut out = Vec::new();
        let cuts = self.peaks.iter().map(|&(cost, _)| cost).chain(self.affordable);
        let mut start = 0;
        for cost in cuts.take_while(|&cost| cost <= through) {
            out.push(Range { start, end: cost - 1, prefix: self.prefix(start, out.len()) });
            start = cost;
        }
        out.push(Range { start, end: through, prefix: self.prefix(start, out.len()) });
        out
    }
}
