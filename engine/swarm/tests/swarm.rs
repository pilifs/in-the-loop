use itl_engine::{Event, Owner};
use itl_swarm::{demo, Decision, Effect, Input, Request, State, Worker, DEFAULT_AGENTS, DEFAULT_PARTITIONS};

#[test]
fn replay_checks_every_partition_including_the_shorter_last_one() {
    assert_eq!(
        demo(DEFAULT_AGENTS, DEFAULT_PARTITIONS).unwrap(),
        "agents=4096 partitions=4 events=13312 completed=3072 exhausted=1024 \
         retries=2048 reconciliations=1024 ignored=2048 restarts=4 replay=verified"
    );
    for partitions in [1, 3, 7] {
        assert_eq!(
            demo(7, partitions).unwrap(),
            format!(
                "agents=7 partitions={partitions} events=23 completed=6 exhausted=1 \
                 retries=3 reconciliations=2 ignored=4 restarts={partitions} replay=verified"
            )
        );
    }
}

#[test]
fn an_uncertain_attempt_needs_a_matching_answer_before_retry() {
    let first = Request { job: 42, attempt: 1 };
    let next = Request { job: 42, attempt: 2 };
    let other = Request { job: 17, attempt: 1 };
    let slot = |input| Event { run: 0, input };
    let mut worker = Owner::new(Worker, 1);
    let mut outcomes = Vec::new();
    let inputs = [
        Input::Start(first.job),
        Input::LostAck(first),
        Input::LostAck(first),
        Input::Failed(other),
        Input::Completed(next),
    ];
    worker
        .replay(0, &inputs.map(slot), |_, decision, effects| {
            outcomes.push((decision, effects.to_vec()));
        })
        .unwrap();
    assert_eq!(
        outcomes,
        [
            (Decision::Started, vec![Effect::Execute(first)]),
            (Decision::Check, vec![Effect::Reconcile(first)]),
            (Decision::Ignored, vec![]),
            (Decision::Ignored, vec![]),
            (Decision::Ignored, vec![]),
        ]
    );
    assert_eq!(worker.state(0), Some(&State::Uncertain(first)));

    let mut confirmed = worker.branch();
    confirmed
        .replay(5, &[slot(Input::Completed(first))], |_, decision, effects| {
            assert_eq!(decision, Decision::Completed);
            assert!(effects.is_empty());
        })
        .unwrap();
    assert_eq!(confirmed.state(0), Some(&State::Done(first)));

    let mut retried = worker.branch();
    outcomes.clear();
    let failed = [Input::Failed(first), Input::Completed(first), Input::Failed(next)];
    retried
        .replay(5, &failed.map(slot), |_, decision, effects| {
            outcomes.push((decision, effects.to_vec()));
        })
        .unwrap();
    assert_eq!(
        outcomes,
        [
            (Decision::Retry, vec![Effect::Execute(next)]),
            (Decision::Ignored, vec![]),
            (Decision::Exhausted, vec![]),
        ]
    );
    assert_eq!(retried.state(0), Some(&State::Exhausted(next)));
    assert_eq!(worker.state(0), Some(&State::Uncertain(first)));
}

#[test]
fn reject_empty_or_oversized_simulations_before_allocation() {
    for (agents, partitions) in [(0, 1), (1, 0), (3, 4), (1025, 1025), (1_000_001, 1)] {
        assert!(demo(agents, partitions).is_err());
    }
}
