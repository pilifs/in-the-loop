//! A drop-in policy change using only the dependency-free public surface.
use itl_engine::{At, Event, Owner, Rule};

#[derive(Clone)]
struct Limit(u64);

impl Rule for Limit {
    type State = u64;
    type Input = u64;
    type Decision = bool;
    type Effect = u64;

    fn transition(&self, used: &mut u64, at: At, amount: &u64, effects: &mut Vec<u64>) -> bool {
        if *amount > self.0 - *used { return false; }
        *used += *amount;
        effects.push(at.offset);
        true
    }
}

#[test]
fn a_consumer_can_replay_a_new_policy_without_reusing_the_old_effects() {
    let inputs = [
        Event { run: 1, input: 3 },
        Event { run: 0, input: 1 },
        Event { run: 1, input: 2 },
    ];
    let evaluate = |limit: u64, batch: usize| {
        let mut owner = Owner::new(Limit(limit), 2);
        let mut audit = vec![];
        for chunk in inputs.chunks(batch) {
            owner.replay(owner.next_offset(), chunk, |at, admitted, effects| {
                audit.push((at.run, admitted, effects.to_vec()));
            }).unwrap();
        }
        (audit, *owner.state(1).unwrap())
    };
    assert_eq!(evaluate(4, 1), evaluate(4, 3));
    assert_eq!(evaluate(4, 3), (vec![(1, true, vec![0]), (0, true, vec![1]), (1, false, vec![])], 3));
    assert_eq!(evaluate(5, 2), (vec![(1, true, vec![0]), (0, true, vec![1]), (1, true, vec![2])], 5));
}
