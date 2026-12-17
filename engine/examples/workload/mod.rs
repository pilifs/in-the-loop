//! Deterministic lease, retry and accounting workload for both timing paths.
use itl_engine::{At, Rule};

pub fn mix(mut x: u64) -> u64 {
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    x ^ (x >> 31)
}

// The source's global sequence also serves as its logical tick. Partition
// offsets and local state slots must never change an intent ID.
#[derive(PartialEq)]
#[cfg_attr(feature = "journal", derive(serde::Serialize, serde::Deserialize))]
pub struct Tick {
    pub seq: u64,
    pub run: u32,
    value: u64,
}

pub fn generate(seq: u64, runs: usize, hot: usize) -> Tick {
    let v = mix(seq.wrapping_mul(0x9e37_79b9_7f4a_7c15));
    let run = if hot != 0 && mix(v) % 100 < hot as u64 {
        0
    } else {
        (v % runs as u64) as u32
    };
    Tick {
        seq,
        run,
        value: mix(v.wrapping_add(1)),
    }
}

#[derive(Clone, Debug, Default, PartialEq)]
#[cfg_attr(feature = "journal", derive(serde::Serialize, serde::Deserialize))]
pub struct Run {
    last: u64,
    lease: u64,
    ready: u64,
    spent: u64,
    attempts: u64,
    completed: u64,
    failures: u64,
    pub intent: u64,
}

#[derive(Clone, Copy, PartialEq)]
#[cfg_attr(feature = "journal", derive(serde::Serialize))]
pub enum Decision {
    Idle,
    Dispatch,
    Retry,
    Complete,
}

impl Run {
    pub fn step(&mut self, tick: &Tick) -> Decision {
        let now = tick.seq;
        if now <= self.last {
            return Decision::Idle;
        }
        self.last = now;
        if self.lease == 0 {
            if now < self.ready {
                return Decision::Idle;
            }
            self.lease = now + 524_288;
            self.attempts += 1;
            self.intent = mix(u64::from(tick.run) ^ mix(now));
            return Decision::Dispatch;
        }
        self.spent += 1 + (tick.value & 255);
        let retry = (now > self.lease || tick.value & 0x300 == 0) && self.attempts < 4;
        self.lease = 0;
        self.intent = mix(self.intent ^ now ^ ((retry as u64) << 63));
        if retry {
            self.failures += 1;
            self.ready = now + (16_384 << self.attempts);
            Decision::Retry
        } else {
            self.completed += 1;
            self.ready = now;
            self.attempts = 0;
            Decision::Complete
        }
    }

    pub fn digest(&self, id: usize) -> u64 {
        [
            self.last,
            self.lease,
            self.ready,
            self.spent,
            self.attempts,
            self.completed,
            self.failures,
            self.intent,
        ]
        .into_iter()
        .fold(mix(id as u64), |h, x| mix(h.wrapping_add(x)))
    }
}

#[derive(Clone, Copy)]
#[cfg_attr(feature = "journal", derive(serde::Serialize))]
pub struct Scheduler;

impl Rule for Scheduler {
    type State = Run;
    type Input = Tick;
    type Decision = Decision;
    type Effect = u64;

    fn transition(&self, run: &mut Run, _: At, tick: &Tick, effects: &mut Vec<u64>) -> Decision {
        let decision = run.step(tick);
        if decision != Decision::Idle {
            effects.push(run.intent);
        }
        decision
    }
}
