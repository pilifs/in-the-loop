use itl_engine::dependencies::{forks::{Edit, Forks, Invalid}, Graph};

#[test]
fn sparse_forks_agree_with_full_propagation_over_joins_and_independent_gaps() {
    let graph = Graph::new(&[vec![2, 3], vec![3], vec![4], vec![], vec![], vec![0, 1]]).unwrap();
    let mut index = Forks::new(&graph, &[2], &[]).unwrap();
    let ids = |mask: i32| (0..6).filter(|i| mask & (1 << i) != 0).collect::<Vec<_>>();
    for i in 0..64 {
        for j in 0..64 {
            let edit = Edit { changed: ids(i), withheld: ids(j), ..Edit::default() };
            let result = index.analyze(&edit).unwrap();
            let seeds: Vec<_> = edit.changed.iter().map(|&id| (id, 1))
                .chain(edit.withheld.iter().map(|&id| (id, 2))).chain([(2, 2)]).collect();
            let marks = graph.propagate(&seeds).unwrap();
            let matching = |mask: u16, expected| (0..6u32)
                .filter(|&id| marks[id as usize] & mask == expected).collect::<Vec<_>>();
            assert_eq!(result.affected, matching(1, 1));
            assert_eq!(result.incomplete, matching(2, 2));
            assert_eq!(result.first, matching(257, 1));
        }
    }
}

#[test]
fn independent_bytes_can_converge_while_context_and_mixed_consumers_stay_open() {
    let graph = Graph::new(&[vec![], vec![0], vec![1], vec![0, 1], vec![], vec![4], vec![0]]).unwrap();
    let mut index = Forks::new(&graph, &[], &[(1, [1; 32]), (4, [2; 32]), (5, [1; 32]), (6, [1; 32])]).unwrap();
    let mut edit = Edit { changed: vec![0], replacements: vec![(1, 5)], withheld: vec![] };
    let answer = index.analyze(&edit).unwrap();
    assert_eq!(answer.transferred, [(1, 5)]);
    assert_eq!(answer.affected, [0, 3, 6]);
    for gap in [0, 1, 4, 5] {
        edit.withheld = vec![gap];
        assert!(matches!(index.analyze(&edit), Err(Invalid::Unsupported(_))));
    }
    edit.withheld.clear();
    for source in [0, 1, 2, 3, 6, 100] {
        edit.replacements = vec![(1, source)];
        assert!(index.analyze(&edit).is_err());
    }
    edit.replacements = vec![(1, 4)];
    let result = index.analyze(&edit).unwrap();
    assert_eq!(result.affected, [0, 1, 2, 3, 6]);
    assert_eq!(result.different, [(1, 4)]);
    edit.replacements = vec![(1, 5)];
    assert_eq!(index.analyze(&edit).unwrap(), answer);
}

#[test]
fn replacement_requires_a_live_path_even_after_an_earlier_match() {
    let graph = Graph::new(&[vec![], vec![0], vec![1], vec![], vec![]]).unwrap();
    let mut index = Forks::new(&graph, &[], &[(1, [1; 32]), (2, [2; 32]), (3, [1; 32]), (4, [2; 32])]).unwrap();
    for replacement in [3, 4] {
        let edit = Edit { changed: vec![0], replacements: vec![(1, 3), (2, replacement)], withheld: vec![] };
        assert_eq!(index.analyze(&edit), Err(Invalid::Unaffected(2)));
    }
    assert!(index.analyze(&Edit::default()).unwrap().affected.is_empty());
}

#[test]
fn cheapest_shared_observations_agree_with_all_subsets_and_joins() {
    use itl_engine::dependencies::forks::MatchRequest;
    // A single upstream match can protect two independent consumers.
    // A second edit at one consumer bypasses that shared observation.
    let parents = [vec![], vec![0], vec![1], vec![1], vec![2], vec![3], vec![4, 5]];
    let graph = Graph::new(&parents).unwrap();
    let mut index = Forks::new(&graph, &[], &[(1, [1;32]), (4, [2;32]), (5, [3;32])]).unwrap();
    for edits in 0..8 {
        for eligible in 0..8 {
            for targets in 0..8 {
                let changed: Vec<_> = [0, 2, 3].into_iter().enumerate()
                    .filter_map(|(i, k)| (edits & (1 << i) != 0).then_some(k)).collect();
                let protect: Vec<_> = [2, 4, 6].into_iter().enumerate()
                    .filter_map(|(i, k)| (targets & (1 << i) != 0).then_some(k)).collect();
                let costs: Vec<_> = [(1, 5), (4, 3), (5, 4)].into_iter().enumerate()
                    .filter_map(|(i, k)| (eligible & (1 << i) != 0).then_some(k)).collect();
                let query = MatchRequest { changed, withheld: vec![], protect, costs };
                let simulate = |outputs: &[u32]| {
                    let mut hit = vec![false; parents.len()];
                    for (i, needs) in parents.iter().enumerate() {
                        hit[i] = query.changed.contains(&(i as u32)) || (!outputs.contains(&(i as u32))
                            && needs.iter().any(|&p| hit[p as usize]));
                    }
                    query.protect.iter().all(|&p| !hit[p as usize])
                };
                let best = (0..1 << query.costs.len()).filter_map(|mask| {
                    let mut cut = vec![];
                    let mut cost = 0u64;
                    for (i, &(id, price)) in query.costs.iter().enumerate() {
                        if mask & (1 << i) != 0 {
                            cost += u64::from(price);
                            cut.push(id);
                        }
                    }
                    simulate(&cut).then_some(cost)
                }).min();
                let result = index.plan_matches(&query).unwrap();
                assert_eq!(result.as_ref().map(|p| p.cost), best);
                if let Some(plan) = result {
                    assert!(simulate(&plan.outputs));
                }
            }
        }
    }
    let mut query = MatchRequest { changed: vec![0], withheld: vec![2], protect: vec![6], costs: vec![(1, 3)] };
    assert_eq!(index.plan_matches(&query), Ok(None));
    query.withheld.clear();
    for price in [vec![(2, 3)], vec![(1, 0)], vec![(1, 1), (1, 1)], vec![(99, 2)]] {
        query.costs = price;
        assert!(index.plan_matches(&query).is_err());
    }
}

#[test]
fn the_deciding_order_is_explicit_and_a_missing_candidate_never_loses_by_default() {
    use itl_engine::selection::{Candidate::*, Decision, Order, Selection};
    let states = [Pending, Rejected, Eligible(0), Eligible(1), Eligible(u64::MAX), Missing];
    for mut mask in 0..states.len().pow(5) {
        let candidates: Vec<_> = (0..5).map(|_| {
            let state = states[mask % states.len()];
            mask /= states.len();
            state
        }).collect();
        let mut eligible = candidates.iter().enumerate().filter_map(|(i, c)| match c {
            Eligible(key) => Some((key, i)), _ => None,
        }).collect::<Vec<_>>();
        let mut listed = eligible.first().map_or(Decision::Empty, |&(_, i)| Decision::Winner(i));
        eligible.sort();
        let mut earliest = match eligible.as_slice() {
            [] => Decision::Empty,
            [(a, _), (b, _), ..] if a == b => Decision::Tie(eligible.iter()
                .take_while(|(k, _)| k == a).map(|&(_, i)| i).collect()),
            [(_, i), ..] => Decision::Winner(*i),
        };
        if candidates.contains(&Missing) {
            listed = Decision::Unknown;
            earliest = Decision::Unknown;
        }
        for (order, expected) in [(Order::Earliest, earliest), (Order::Listed, listed)] {
            assert_eq!(Selection { order, candidates: candidates.clone() }.decide(), expected);
        }
    }
}
