//! From the repository root run
//! `python3 core/engine/timeout_oracle.py | cargo run --offline --manifest-path core/engine/Cargo.toml --example timeout`.

use itl_engine::timeout::{Input, Reading, SampleRequest, State, StepProgress, Stop, Timeline, Trace, Trial};
use itl_engine::{Event, Owner};
use std::io;

// The oracle preserves the distinction between no sample and a missing CPU reading.
type Sample = (u64, Option<f64>, u64);
type Progress = (f64, u64, f64);
type Row = (f64, Option<Sample>, Option<u64>, Option<String>, bool, f64, Option<Progress>);
type History = ([f64; 3], Vec<Row>);

fn check(owner: &mut Owner<StepProgress>, offset: u64, input: Input, expected: State) {
    let event = Event { run: 0, input };
    owner
        .replay(offset, &[event], |at, decision, effects| {
            assert_eq!(at.offset, offset);
            assert_eq!(decision, Ok(expected.stopped), "decision at {at:?}");
            if let Some(requested_at) = expected.pending {
                let request = SampleRequest {
                    requested_at,
                    elapsed: expected.checked,
                };
                assert_eq!(effects, &[request], "sample at {at:?}");
            } else {
                assert!(effects.is_empty(), "unexpected sample at {at:?}");
            }
        })
        .expect("ordered replay");
    assert_eq!(owner.state(0), Some(&expected), "state at {offset}");
}

fn main() -> serde_json::Result<()> {
    let histories: Vec<History> = serde_json::from_reader(io::stdin().lock())?;
    assert!(!histories.is_empty(), "expected oracle histories");
    let mut events = 0;
    for ([timeout, ceiling, window], rows) in &histories {
        let rule = StepProgress::new(*timeout, *ceiling, *window).expect("valid limits");
        let mut owner = Owner::new(rule, 1);
        for &(elapsed, sample, pending, ref stop, overran, checked, progress) in rows {
            let input = match sample {
                Some((requested_at, cpu, bytes)) => Input::Sample {
                    requested_at,
                    cpu,
                    bytes,
                },
                None => Input::Poll(elapsed),
            };
            let stopped = match stop.as_deref() {
                None => None,
                Some("ceiling") => Some(Stop::Ceiling),
                Some("stalled") => Some(Stop::Stalled),
                Some(other) => panic!("unknown runner decision {other}"),
            };
            let expected = State {
                last_poll: Some(elapsed),
                pending,
                stopped,
                overran,
                checked,
                progress,
            };
            let offset = owner.next_offset();
            check(&mut owner, offset, input, expected);
        }
        let state = owner.state(0).unwrap();
        state.finish().expect("complete observations");
        assert!(state.stopped.is_some(), "incomplete synthetic history");
        let trace = Trace {
            timeout: *timeout,
            samples: rows.iter().filter_map(|(elapsed, sample, ..)| {
                sample.map(|(_, cpu, bytes)| Reading(*elapsed, cpu, bytes))
            }).collect(),
            last: state.last_poll,
        };
        assert_eq!(&trace.replay(*ceiling, *window).unwrap(), state, "compressed replay");
        let polls = rows.iter().filter(|r| r.1.is_none()).map(|r| r.0).collect();
        let samples = trace.samples.len();
        let (clock, checked) = Timeline::verify(polls, *ceiling, *window, &[trace]).unwrap();
        assert_eq!(checked, [*state]);
        let stop = state.stopped.map(|reason| (clock.polls().len() - 1, reason));
        assert_eq!(clock.replay(*timeout, *window), Ok(Trial::Complete { samples, stop }));
        events += owner.next_offset();
    }
    println!(
        "Matched Python decisions, sample requests and state for {} steps, {events} events",
        histories.len()
    );
    Ok(())
}
