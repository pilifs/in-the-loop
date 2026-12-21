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
fn remaining_prices_count_only_live_paths_after_checked_transfers() {
    use itl_engine::dependencies::forks::MatchRequest;
    // 0 edits both files 1 and 2. They meet at 3, whose file 4 is
    // another option. An independent match at 1 makes 5 usable at 2.
    let graph = Graph::new(&[vec![], vec![0], vec![0], vec![1, 2], vec![3],
                             vec![1], vec![], vec![]]).unwrap();
    let files = [1, 2, 4, 5, 6, 7].map(|id| (id, [u8::from(id == 7); 32]));
    let mut index = Forks::new(&graph, &[], &files).unwrap();
    let mut q = MatchRequest { changed: vec![0], withheld: vec![], protect: vec![4],
                               costs: vec![(1, 6), (2, 3), (4, 5)] };
    let paid = index.plan_after(&q, &[(1, 6)]).unwrap().unwrap();
    assert_eq!((paid.cost, paid.outputs), (3, vec![2]));
    assert!(paid.flow.iter().all(|&(_, to, _)| to != 1));
    assert_eq!(index.plan_after(&q, &[(1, 7)]).unwrap().unwrap().cost, 5);
    assert!(index.plan_after(&q, &[(2, 5)]).is_err());
    q.costs.clear();
    let free = index.plan_after(&q, &[(2, 5), (1, 6)]).unwrap().unwrap();
    assert_eq!((free.cost, free.outputs, free.flow), (0, vec![], vec![]));
    assert_eq!(index.plan_matches(&q), Ok(None));
    q.withheld.push(6);
    assert!(index.plan_after(&q, &[(1, 6)]).is_err());
    q.withheld = vec![2];
    assert_eq!(index.plan_after(&q, &[(1, 6)]), Ok(None));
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

#[test]
fn reopening_caps_match_every_subset_even_when_the_best_edits_switch() {
    use itl_engine::dependencies::limits::{Error, Request};
    let graph = Graph::new(&[vec![], vec![], vec![], vec![], vec![], vec![], vec![1, 2], vec![6, 4]]).unwrap();
    let groups = vec![vec![0], vec![1, 3], vec![2], vec![4, 5]];
    // Mix observation and context roots, duplicate links, identical effects
    // and uncharged changes. Compare every breakpoint with subset enumeration.
    for seed in 0..128 {
        let claims: Vec<Vec<_>> = [0, 1, 3, 5, 9, 17].iter().enumerate().map(|(i, k)| {
            let mask = (seed * k + i * 13) & 255;
            (0..8).filter(|&v| mask & (1 << v) != 0).collect()
        }).collect();
        let score = |ids: &[u32]| {
            let changed: Vec<_> = ids.iter().flat_map(|&i| groups[i as usize].iter().map(|&v| (v, 1))).collect();
            let marks = graph.propagate(&changed).unwrap();
            let cost = claims.iter().filter(|row| row.iter().any(|&v| marks[v as usize] != 0)).count();
            (cost as u32, changed.len() as u32)
        };
        let scores: Vec<_> = (0..16).map(|mask| score(&(0..4).filter(|i| mask & (1 << i) != 0)
            .collect::<Vec<_>>())).collect();
        let mut curve = vec![];
        for limit in 0..=6 {
            let value = scores.iter().filter(|&&(hits, _)| hits <= limit).map(|&(_, n)| n).max().unwrap();
            if curve.last().is_none_or(|&(_, best)| best < value) {
                curve.push((limit, value));
            }
            let req = Request { groups: groups.clone(), claims: claims.clone(), limit };
            let answer = graph.under_limit(&req).unwrap();
            assert_eq!(answer.curve, curve);
            assert_eq!(score(&answer.selected), *curve.last().unwrap());
        }
    }
    let query = |groups| graph.under_limit(&Request { groups, claims: vec![], limit: 0 });
    assert_eq!(query(vec![vec![]]), Err(Error::EmptyGroup));
    assert_eq!(query(vec![vec![2], vec![2]]), Err(Error::Repeated(2)));
    assert!(query(vec![vec![8]]).is_err());
}

#[test]
fn cap_search_reports_exhaustion_without_claiming_an_optimum() {
    use itl_engine::dependencies::limits::{Error, Request};
    // Singleton effects have a direct solution even for a generous cap.
    let graph = Graph::new(&vec![vec![]; 700]).unwrap();
    let rows: Vec<_> = (0..700).map(|k| vec![k]).collect();
    let mut request = Request { groups: rows.clone(), claims: rows, limit: 700 };
    assert_eq!(graph.under_limit(&request).unwrap().selected.len(), 700);
    // Unequal costs force a count-state search with too many states.
    request.claims.push(vec![0, 1]);
    assert_eq!(graph.under_limit(&request), Err(Error::SearchLimit));
    request.limit = 2;
    assert_eq!(graph.under_limit(&request).unwrap().curve, [(0, 0), (1, 1), (2, 2)]);
}

#[test]
fn delaying_a_choice_includes_the_whole_group_and_preserves_a_missing_boundary() {
    use itl_engine::selection::{Arrival, Candidate::*, Decision, Order, Selection, Wait};
    let success = |at| Some(Arrival { at, eligible: true });
    let mut query = Wait {
        selection: Selection { order: Order::Earliest, candidates: vec![Pending, Pending, Pending, Pending, Rejected] },
        arrivals: vec![success(10), success(8), Some(Arrival { at: 8, eligible: false }), success(8), None],
        until: Some(2),
    };
    let tied = query.evaluate().unwrap();
    assert_eq!(tied.observed, [1, 2, 3]);
    assert_eq!(tied.remaining, [0]);
    assert_eq!(tied.through, Some(8));
    assert_eq!(tied.decision, Decision::Tie(vec![1, 3]));
    query.selection.order = Order::Listed;
    assert_eq!(query.evaluate().unwrap().decision, Decision::Winner(1));
    query.until = None;
    assert_eq!(query.evaluate().unwrap().decision, Decision::Winner(0));
    query.arrivals[0] = None;
    let open = query.evaluate().unwrap();
    assert_eq!(open.through, None);
    assert_eq!(open.decision, Decision::Unknown);
    for i in [4, 5] {
        query.until = Some(i);
        assert!(query.evaluate().is_err());
    }
    query.until = Some(1);
    query.selection.candidates[4] = Eligible(8);
    assert!(query.evaluate().is_err());
    query.selection.candidates[4] = Eligible(7);
    query.arrivals[4] = success(11);
    assert!(query.evaluate().is_err());
}

#[test]
fn chained_transfers_need_a_grounded_source_and_every_selection_input() {
    // First selection 0 exposes 1. A subsequent candidate 2 reads 1 and
    // supplies 3. A second decision 4 exposes 5. Consumer 6 reads 5.
    let graph = Graph::new(&[vec![], vec![0], vec![1], vec![2], vec![2, 7],
        vec![4], vec![5], vec![], vec![]]).unwrap();
    let files = [(1, [1;32]), (3, [2;32]), (5, [2;32]), (8, [1;32])];
    let mut index = Forks::new(&graph, &[], &files).unwrap();
    let offers = [(4, 5, 3), (0, 1, 8)];
    let chained = index.choices(&[0, 4], &[], &offers).unwrap();
    assert_eq!(chained.transferred, [(1, 8), (5, 3)]);
    assert_eq!(chained.affected, [0, 4]);
    assert_eq!(chained.first, [0, 4]);
    let mut edit = Edit { changed: vec![0, 4], withheld: vec![], replacements: vec![(5, 3), (1, 8)] };
    assert_eq!(index.analyze(&edit).unwrap(), chained);
    for id in [1, 2, 3, 4, 5, 7, 8] {
        let gap = index.choices(&[0, 4], &[id], &offers).unwrap();
        assert!(!gap.transferred.contains(&(5, 3)));
        assert!(gap.affected.contains(&6));
    }
    let mixed = index.choices(&[0, 4, 7], &[], &offers).unwrap();
    assert_eq!(mixed.transferred, [(1, 8)]);
    assert_eq!(mixed.affected, [0, 4, 5, 6, 7]);
    for invalid in [vec![(0, 1, 8); 2], vec![(4, 1, 8)], vec![(0, 1, 90)], vec![(0, 1, 7)]] {
        assert!(index.choices(&[0, 4], &[], &invalid).is_err());
    }
    let same = files.map(|(i, _)| (i, [1;32]));
    let mut index = Forks::new(&graph, &[], &same).unwrap();
    for circular in [vec![(1, 3)], vec![(1, 5), (5, 3)], vec![(5, 1), (1, 5)]] {
        edit.replacements = circular;
        assert!(matches!(index.analyze(&edit), Err(Invalid::Unsupported(_))));
    }
    assert!(index.choices(&[0, 4], &[], &[(0, 1, 5), (4, 5, 3)]).unwrap().transferred.is_empty());
    assert_eq!(index.choices(&[0, 4], &[], &offers).unwrap(), chained);
}

#[test]
fn rank_candidates_only_after_checking_all_required_files() {
    use itl_engine::selection::{Candidate::*, Decision, Filtered, Matching, Order, Selection};
    let mut query = Matching {
        selection: Selection { order: Order::Listed, candidates: vec![Eligible(4), Pending, Eligible(2), Eligible(1)] },
        reference: Some(3),
        files: vec![vec![Some(2), Some(3)], vec![], vec![Some(1), Some(2)], vec![Some(1), Some(2)]],
    };
    let digest = |i| (i < 4).then_some([i as u8; 32]);
    let expected = Filtered { decision: Decision::Winner(2), excluded: vec![(0, vec![0, 1])] };
    assert_eq!(query.evaluate(digest).unwrap(), expected);
    query.selection.order = Order::Earliest;
    assert_eq!(query.evaluate(digest).unwrap().decision, Decision::Winner(3));
    query.selection.candidates[2] = Eligible(1);
    assert_eq!(query.evaluate(digest).unwrap().decision, Decision::Tie(vec![2, 3]));
    for id in [None, Some(9)] {
        query.files[0][1] = id;
        assert_eq!(query.evaluate(digest).unwrap(), Filtered { decision: Decision::Unknown, excluded: vec![] });
    }
    query.files[0].pop();
    assert!(query.evaluate(digest).is_err());
    query.reference = Some(1);
    assert!(query.evaluate(digest).is_err());
    query.reference = None;
    assert_eq!(query.evaluate(digest).unwrap().decision, Decision::Unknown);
}

#[test]
fn one_choice_can_supply_independent_outputs_with_a_shared_prerequisite() {
    // The second file reads the first selected file. File 3 differs.
    // The selection itself requires observation 7 in addition to 8.
    let graph = Graph::new(&[vec![7, 8], vec![0], vec![0], vec![0], vec![], vec![1],
        vec![], vec![], vec![], vec![0, 1], vec![1, 2]]).unwrap();
    let files = [(1, [1;32]), (2, [2;32]), (3, [3;32]), (4, [1;32]), (5, [2;32]), (6, [4;32])];
    let mut index = Forks::new(&graph, &[], &files).unwrap();
    let offers = [(0, 3, 6), (0, 2, 5), (0, 1, 4)];
    let result = index.choices(&[0], &[], &offers).unwrap();
    assert_eq!(result.transferred, [(1, 4), (2, 5)]);
    assert_eq!(result.different, [(3, 6)]);
    assert_eq!(result.affected, [0, 3, 9]);
    let partial = index.choices(&[0], &[5], &offers).unwrap();
    assert_eq!(partial.transferred, [(1, 4)]);
    assert!(partial.affected.contains(&10));
    for missing in [4, 7, 8] {
        assert!(index.choices(&[0], &[missing], &offers).unwrap().transferred.is_empty());
    }
    assert!(index.choices(&[0, 7], &[], &offers).unwrap().transferred.is_empty());
    assert!(matches!(index.choices(&[0], &[], &[(0, 1, 4), (0, 1, 5)]), Err(Invalid::Duplicate(1))));
    assert!(matches!(index.choices(&[0], &[], &[(0, 1, 4), (0, 5, 2)]), Err(Invalid::Unsupported(0))));
    assert_eq!(index.choices(&[0], &[], &offers).unwrap(), result);
}

#[test]
fn each_single_match_must_cover_every_edited_path_and_leave_no_gap() {
    use itl_engine::dependencies::forks::SingleMatches;
    // Declared out of order. Two arms share output 6. Local changes to
    // 2 and 3 each create new paths. Output 0 follows the join.
    let needs = [vec![1, 4], vec![2], vec![6], vec![6], vec![3], vec![], vec![5], vec![0, 8], vec![]];
    let graph = Graph::new(&needs).unwrap();
    let outputs = vec![4, 0, 1, 6];
    let files = outputs.iter().map(|&k| (k, [0; 32])).collect::<Vec<_>>();
    let mut index = Forks::new(&graph, &[8], &files).unwrap();
    let mut q = SingleMatches { changed: vec![], withheld: vec![], outputs,
        claims: vec![vec![1], vec![4], vec![1, 4], vec![1, 1], vec![0], vec![0, 5], vec![7], vec![]] };
    for edits in 0..8 {
        q.changed = [2, 3, 5].into_iter().enumerate()
            .filter_map(|(i, k)| (edits & (1 << i) != 0).then_some(k)).collect();
        for gap in 0..=needs.len() {
            q.withheld = (gap < needs.len()).then_some(gap as u32).into_iter().collect();
            let counts = index.single_matches(&q).unwrap();
            let before = index.analyze(&Edit { changed: q.changed.clone(),
                withheld: q.withheld.clone(), replacements: vec![] }).unwrap();
            for (&output, count) in q.outputs.iter().zip(counts) {
                let mut affected = q.changed.clone();
                loop {
                    let n = affected.len();
                    for (i, parents) in needs.iter().enumerate() {
                        if i as u32 != output && !affected.contains(&(i as u32))
                            && parents.iter().any(|k| affected.contains(k)) { affected.push(i as u32); }
                    }
                    if affected.len() == n { break; }
                }
                assert_eq!(count, q.claims.iter().filter(|row| {
                    row.iter().any(|k| before.affected.contains(k))
                        && row.iter().all(|k| !affected.contains(k) && !before.incomplete.contains(k))
                }).count());
            }
        }
    }
    for outputs in [vec![1, 1], vec![2], vec![100]] {
        q.outputs = outputs;
        assert!(index.single_matches(&q).is_err());
    }
    q.outputs = vec![];
    q.claims.push(vec![8, 99]);
    assert!(index.single_matches(&q).is_err());
    // A long common prefix followed by a bypass to a much earlier output.
    let mut rows = vec![vec![]];
    for i in 0..4096 { rows.push(vec![i]); }
    let graph = Graph::new(&rows).unwrap();
    let files = (1..=4096).map(|id| (id, [0; 32])).collect::<Vec<_>>();
    let mut index = Forks::new(&graph, &[], &files).unwrap();
    let counts = index.single_matches(&SingleMatches { changed: vec![0], withheld: vec![],
        outputs: (1..=4096).collect(), claims: vec![vec![4096, 3], vec![4096]] }).unwrap();
    assert_eq!(counts[..3], [2; 3]);
    assert!(counts[3..].iter().all(|&n| n == 1));
}

#[test]
fn simultaneous_offers_preserve_live_edges_and_drop_redundant_or_circular_sources() {
    // 1 feeds 2 and 3. Both 2 and 3 feed report
    // 4. Supplying 1 makes 2 clean and lets replacement 6 run from 2.
    let graph = Graph::new(&[vec![], vec![0], vec![1], vec![1], vec![2, 3],
        vec![], vec![2], vec![3], vec![]]).unwrap();
    let mut files = (1..=7).map(|i| (i, [0; 32])).collect::<Vec<_>>();
    files.push((8, [1; 32]));
    let mut index = Forks::new(&graph, &[], &files).unwrap();
    let mut q = Edit { changed: vec![0], withheld: vec![], replacements: vec![(1, 5), (2, 6), (3, 7)] };
    let first = index.offers(&q).unwrap();
    assert_eq!(first.transferred, [(1, 5)]);
    assert_eq!(first.affected, [0]);
    // 2 gets its value from 5. Then 6 can justify 1, which
    // apparently restores 2. Dropping 2 → 5 would leave a cycle.
    q.replacements = vec![(1, 6), (2, 5), (3, 7)];
    let witness = index.offers(&q).unwrap();
    assert_eq!(witness.transferred, [(1, 6), (2, 5)]);
    assert_eq!(witness.affected, [0]);
    q.replacements.reverse();
    assert_eq!(index.offers(&q).unwrap(), witness);
    q.withheld = vec![5];
    assert!(index.offers(&q).unwrap().transferred.is_empty());
    q.withheld.clear();
    q.replacements = vec![(2, 7), (3, 6)];
    assert!(index.offers(&q).unwrap().transferred.is_empty());
    q.replacements.push((2, 8));
    assert_eq!(index.offers(&q), Err(Invalid::Duplicate(2)));
    q.replacements = vec![(2, 5), (3, 6)];
    let second = index.offers(&q).unwrap();
    assert_eq!(second.transferred, [(2, 5), (3, 6)]);
    assert_eq!(second.affected, [0, 1]);
    q.replacements.reverse();
    assert_eq!(index.offers(&q).unwrap(), second);
    q.withheld = vec![5];
    assert!(index.offers(&q).unwrap().transferred.is_empty());
    q.withheld.clear();
    q.replacements = vec![(2, 8), (3, 6)];
    let mismatch = index.offers(&q).unwrap();
    assert_eq!(mismatch.different, [(2, 8)]);
    assert!(mismatch.transferred.is_empty());
    q.replacements = vec![(2, 5), (3, 6), (1, 8)];
    assert_eq!(index.offers(&q).unwrap().different, [(1, 8)]);
}

#[test]
fn partition_carries_each_groups_context_and_keeps_the_other_inputs() {
    use itl_engine::dependencies::partition::{Error, Request};
    // A, B, A, B in non-topological inventory order. The second A
    // still needs an independent result from outside the conversation.
    let rows = [vec![3], vec![2], vec![0, 4], vec![], vec![]];
    let g = Graph::new(&rows).unwrap();
    let mut q = Request {
        turns: vec![(3, 0), (0, 1), (2, 0), (1, 1)],
        keep: vec![], edits: (0..130).map(|i| vec![i % 5]).collect(),
        claims: vec![vec![1], vec![2], vec![1, 2], vec![]],
    };
    let result = g.partition(&q).unwrap();
    assert_eq!(result.boundaries, [(0, 3, None), (2, 0, Some(3)), (1, 2, Some(0))]);
    for (i, edit) in q.edits.iter().enumerate() {
        let id = edit[0];
        let bit = |values: &[u64], j: usize| values[i / 64 * 4 + j] & (1 << (i % 64)) != 0;
        assert!(bit(&result.before, 0));
        assert_eq!(bit(&result.after, 0), id <= 1);
        assert_eq!(bit(&result.after, 1), id >= 2);
        assert!(bit(&result.after, 2));
        assert!(!bit(&result.after, 3));
    }
    q.keep.push(2);
    assert_eq!(g.partition(&q).unwrap().after[1] & 31, 29);
    q.keep.push(3);
    assert_eq!(g.partition(&q), Err(Error::InvalidKeep(3)));
    q.keep.clear();
    q.turns[2].0 = 3;
    assert_eq!(g.partition(&q), Err(Error::Repeated(3)));
    q.turns[2].0 = 4;
    assert_eq!(g.partition(&q), Err(Error::InvalidPredecessor(4)));
    q.turns[2].0 = 2;
    assert_eq!(Graph::new(&[vec![3], vec![2], vec![0, 0], vec![]]).unwrap()
        .partition(&Request { claims: vec![], edits: vec![vec![]], ..q }),
        Err(Error::InvalidPredecessor(2)));
}

#[test]
fn a_split_redirects_the_completion_without_confusing_it_with_a_pending_start() {
    use itl_engine::dependencies::partition::{Error, Request};
    // 0 starts, 1 sees only that start, 2 completes 0. Then 3 and 4.
    let g = Graph::new(&[vec![], vec![0], vec![0], vec![2], vec![3], vec![1, 0]]).unwrap();
    let q = Request { turns: vec![(0, 0), (3, 1), (4, 0)], keep: vec![],
        edits: vec![vec![0], vec![2], vec![3]], claims: vec![vec![1], vec![3], vec![4]] };
    assert_eq!(g.partition(&q), Err(Error::InvalidPredecessor(3)));
    let exposure = g.partition_with_receipts(&q, &[(0, 2)]).unwrap();
    assert_eq!(exposure.boundaries, [(3, 0, None), (4, 3, Some(0))]);
    assert_eq!(exposure.before, [1, 7, 7]);
    assert_eq!(exposure.after, [1, 4, 3]);
    for pairs in [vec![(0, 2), (3, 2)], vec![(0, 2), (0, 1)], vec![(0, 2), (1, 5)],
                  vec![(0, 2), (4, 5)], vec![(0, 2), (4, 3)], vec![(0, 2), (4, 99)]] {
        assert!(g.partition_with_receipts(&q, &pairs).is_err());
    }
}

#[test]
fn fresh_starts_minimize_edge_cost_across_branches_and_certify_a_bypass() {
    use itl_engine::dependencies::closure::isolation::{Error, Request};
    // The two leaves share their first continuation. Prices can make two
    // starts cheaper than one. Every hard input to the join still matters.
    let rows = [vec![], vec![0], vec![1], vec![1], vec![2, 3]];
    let g = Graph::new(&rows).unwrap();
    let mut q = Request { changed: vec![0], protect: vec![4],
        costs: vec![(0, 1, 1), (1, 2, 1), (1, 3, 1)] };
    let first = g.isolate(&q).unwrap();
    assert_eq!(first.minimum.unwrap().starts, [1]);
    assert_eq!(first.exposed, [0]);
    q.costs[0].2 = 3;
    let both = g.isolate(&q).unwrap();
    let cut = both.minimum.unwrap();
    assert_eq!(cut.starts, [2, 3]);
    assert_eq!(cut.cost, 2);
    assert!(cut.flow.contains(&(0, 1, 2)));
    assert_eq!(both.exposed, [0, 1]);
    q.costs[0].2 = 1;
    q.changed.push(1);
    assert_eq!(g.isolate(&q).unwrap().minimum.unwrap().starts, [2, 3]);
    q.protect = vec![1];
    assert_eq!(g.isolate(&q).unwrap().bypass, [1]);
    q.changed = vec![3];
    assert_eq!(g.isolate(&q).unwrap().minimum.unwrap().cost, 0);
    q.changed = vec![0];
    q.protect = vec![4];
    let hard = Graph::new(&[vec![], vec![0], vec![1, 5], vec![1], vec![2, 3], vec![0]]).unwrap();
    let blocked = hard.isolate(&q).unwrap();
    assert!(blocked.minimum.is_none());
    assert_eq!(blocked.bypass, [0, 5, 2, 4]);
    assert_eq!(blocked.exposed, [0, 2, 4, 5]);
    for bad in [(0, 2, 1), (1, 2, 0), (1, 2, 1), (0, 5, 1)] {
        q.costs.push(bad);
        assert!(g.isolate(&q).is_err());
        q.costs.pop();
    }
    let double = Graph::new(&[vec![], vec![0, 0], vec![1], vec![1], vec![2, 3]]).unwrap();
    assert_eq!(double.isolate(&q), Err(Error::InvalidOffer(1)));
}

#[test]
fn tied_splits_match_every_subset_even_when_changing_one_forces_another() {
    use itl_engine::dependencies::closure::isolation::Request;
    // B continues C and needs D, which depends on A. A final turn
    // continues F and needs B. Moving B's split can force F's too.
    //        E       A       C       D       B          F       final
    let rows = [vec![], vec![0], vec![0], vec![1], vec![2, 3], vec![0], vec![5, 4]];
    let graph = Graph::new(&rows).unwrap();
    let offers = [(0, 1), (0, 2), (2, 4), (0, 5), (5, 6)];
    for aliases in [&[][..], &[(3, 1)][..]] {
        // If D is A's output, replacing A supplies D directly.
        let owner = |id| if id == 3 && !aliases.is_empty() { 1 } else { id };
        for weights in 0..32 {
            let request = Request { changed: vec![0], protect: vec![6],
                costs: offers.iter().enumerate().map(|(i, &(p, t))| (p, t, 1 + ((weights >> i) & 1))).collect() };
            let result = graph.isolate_with_producers(&request, aliases).unwrap();
            let cut = result.minimum.unwrap();
            let mut candidates = vec![];
            for mask in 0..32 {
                let mut starts = vec![];
                let mut cost = 0u64;
                let mut reached = vec![0];
                for (i, &(_, t, price)) in request.costs.iter().enumerate() {
                    if mask & (1 << i) != 0 {
                        starts.push(t);
                        cost += u64::from(price);
                    }
                }
                for (i, inputs) in rows.iter().enumerate() {
                    let skip = usize::from(starts.contains(&(i as u32)));
                    if inputs[skip..].iter().any(|p| reached.contains(p)) { reached.push(i as u32); }
                }
                if reached.contains(&6) { continue; }
                // Every vertex in this fixture depends on the original edit.
                let blocked = starts.iter().any(|&t| rows[t as usize][1..].iter().any(|&p| !starts.contains(&owner(p))));
                candidates.push((cost, blocked, starts));
            }
            let best = candidates.iter().map(|(cost, blocked, _)| (*cost, *blocked)).min().unwrap();
            assert!(candidates.contains(&(best.0, best.1, cut.starts.clone())));
            assert_eq!(cut.cost, best.0);
            assert_eq!(result.blocked.is_some_and(|b| b.starts == cut.starts), best.1);
        }
    }
}

#[test]
fn a_shared_budget_prices_prerequisites_once_and_can_switch_choices() {
    use itl_engine::dependencies::limits::{fund, Error};
    let rows = vec![vec![0], vec![0], vec![1], vec![1, 2], vec![2, 1, 1], vec![0, 1], vec![]];
    for prices in [[2, 3, 1], [1, 1, 1], [u32::MAX, 3, u32::MAX], [5, 5, 8]] {
        // Enumerate purchases, independently of the solver's outcome groups.
        let mut options = (0..8).map(|mask| {
            let paid = |k: u32| mask & (1 << k) != 0;
            let cost = (0..3u32).filter(|&k| paid(k)).map(|k| u64::from(prices[k as usize])).sum::<u64>();
            let claims = rows.iter().enumerate().filter(|(_, r)| r.iter().all(|&k| paid(k)))
                .map(|(i, _)| i as u32).collect::<Vec<_>>();
            (cost, claims)
        }).collect::<Vec<_>>();
        options.sort_by_key(|(n, c)| (*n, std::cmp::Reverse(c.len())));
        let mut curve = vec![];
        for (limit, goals) in &options {
            if curve.last().is_none_or(|&(_, n)| goals.len() as u32 > n) {
                curve.push((*limit, goals.len() as u32));
            }
            let plan = fund(&rows, &prices, *limit).unwrap();
            assert_eq!(plan.curve, curve);
            assert!(options.contains(&(curve.last().unwrap().0, plan.selected)));
        }
    }
    assert_eq!(fund(&rows, &[2, 3, 1], 2).unwrap().selected, [0, 1, 6]);
    assert_eq!(fund(&rows, &[2, 3, 1], 4).unwrap().selected, [2, 3, 4, 6]);
    assert_eq!(fund(&[], &[], u64::MAX).unwrap().curve, [(0, 0)]);
    assert_eq!(fund(&rows, &[1, 0, 2], 10), Err(Error::ZeroPrice));
    assert!(fund(&rows, &[1, 2], 0).is_err());
    let prices = (0..32).rev().map(|i| 1 << i).collect::<Vec<_>>();
    let separate = (0..32).map(|i| vec![i]).collect::<Vec<_>>();
    let plan = fund(&separate, &prices, 65_535).unwrap();
    assert_eq!(plan.selected, (16..32).collect::<Vec<_>>());
    assert_eq!(plan.curve.len(), 17);
}

#[test]
fn shared_budget_checks_every_combination_after_different_transfers() {
    use itl_engine::dependencies::forks::AllocationRequest;
    // Two edits, each with an output. The joined result can also be
    // supplied independently. A claim reading the join itself needs more.
    let graph = Graph::new(&[vec![], vec![], vec![0], vec![1], vec![2, 3], vec![4],
                             vec![], vec![0], vec![5, 7]]).unwrap();
    let mut index = Forks::new(&graph, &[], &[(2, [1;32]), (3, [2;32]), (5, [3;32]),
                                             (6, [1;32]), (7, [1;32])]).unwrap();
    let mut q = AllocationRequest {
        forecasts: vec![
            Edit { changed: vec![0, 1], replacements: vec![(2, 6)], ..Edit::default() },
            Edit { changed: vec![0], ..Edit::default() },
            Edit { changed: vec![1], replacements: vec![(3, 6)], ..Edit::default() },
            Edit { changed: vec![0, 4], ..Edit::default() },
            Edit { changed: vec![0], withheld: vec![3], ..Edit::default() },
        ],
        claims: vec![vec![2], vec![3], vec![5], vec![4, 5], vec![8, 5], vec![]],
        costs: vec![(5, 5), (3, 4), (2, 3), (7, 1)], budget: 0,
    };
    // Independent simulation from the edits and fixed facts. The presence
    // of a claim in several proposals must never duplicate its price.
    let score = |outputs: &[u32]| {
        let hit = |a: bool, b: bool, join: bool, gap: bool, cuts: &[u32]| {
            let x = a && !cuts.contains(&2);
            let y = b && !cuts.contains(&3);
            let merged = x || y || join;
            let file = merged && !cuts.contains(&5);
            [x, y, !gap && file, !gap && merged, !gap && (file || (a && !cuts.contains(&7)))]
        };
        let count = |cuts: &[u32]| {
            let mut matched = cuts.to_vec();
            matched.push(2);
            [hit(true, true, false, false, &matched), hit(true, false, false, false, cuts),
             hit(false, true, false, false, cuts), hit(true, false, true, false, cuts),
             hit(true, false, false, true, cuts)].into_iter().flatten().filter(|&v| v).count() as u32
        };
        count(&[]) - count(outputs)
    };
    let mut curve = vec![];
    for budget in 0..=13 {
        q.budget = budget;
        let best = (0..16).filter_map(|mask| {
            let mut files = vec![];
            let mut price = 0u64;
            for (i, &(id, cost)) in q.costs.iter().enumerate() {
                if mask & (1 << i) != 0 {
                    files.push(id);
                    price += u64::from(cost);
                }
            }
            (price <= budget).then(|| score(&files))
        }).max().unwrap();
        if curve.last().is_none_or(|&(_, n)| best > n) { curve.push((budget, best)); }
        let answer = index.allocate(&q).unwrap();
        assert_eq!(answer.curve, curve);
        let paid = q.costs.iter().filter(|(id, _)| answer.outputs.contains(id))
            .map(|&(_, p)| u64::from(p)).sum::<u64>();
        assert_eq!((paid, score(&answer.outputs)), *curve.last().unwrap());
    }
    q.forecasts[0].replacements = vec![(2, 7)];
    assert!(index.allocate(&q).is_err()); // 7 depends on the edit
    q.forecasts[0].replacements.clear();
    q.costs.push((2, 3));
    assert!(index.allocate(&q).is_err());
    q.costs.pop();
    q.forecasts[2].changed.push(5);
    assert!(index.allocate(&q).is_err());
}

#[test]
fn experiment_search_limits_only_the_requested_paths_and_recovers() {
    use itl_engine::dependencies::{forks::{AllocationRequest, AllocationError}, limits};
    // Two choices for each arm of a wide join. Expanding every cut for
    // that join is expensive. An independent question stays cheap.
    let mut parents = vec![vec![]];
    for i in 0..24 {
        parents.push(vec![0]);
        parents.push(vec![2*i+1]);
    }
    parents.push((1..=24).map(|k| 2*k).collect());
    let graph = Graph::new(&parents).unwrap();
    let files: Vec<_> = (1..=48).map(|i| (i, [1;32])).collect();
    let mut index = Forks::new(&graph, &[], &files).unwrap();
    let mut q = AllocationRequest {
        forecasts: vec![Edit { changed: vec![0], ..Edit::default() }],
        claims: vec![vec![49]], costs: files.iter().map(|&(i, _)| (i, u32::MAX)).collect(),
        budget: u64::MAX,
    };
    assert_eq!(index.allocate(&q), Err(AllocationError::Limit(limits::Error::SearchLimit)));
    q.claims = vec![vec![1, 3], vec![2, 4]];
    let paid = index.allocate(&q).unwrap();
    assert_eq!(paid.outputs, [1, 3]);
    assert_eq!(paid.curve, [(0, 0), (2*u64::from(u32::MAX), 2)]);
    q.budget = 0;
    assert_eq!(index.allocate(&q).unwrap().curve, [(0, 0)]);
}

#[test]
fn alternative_sources_require_current_evidence_in_each_forecast() {
    use itl_engine::dependencies::forks::{AllocationRequest, SupplyAllocation};
    let graph = Graph::new(&[vec![], vec![0], vec![], vec![], vec![2], vec![3], vec![]]).unwrap();
    let mut index = Forks::new(&graph, &[], &[(1, [1;32]), (4, [2;32]), (6, [2;32])]).unwrap();
    let mut q = AllocationRequest {
        forecasts: vec![
            Edit { changed: vec![0, 2], ..Edit::default() },
            Edit { changed: vec![0, 3], ..Edit::default() },
            Edit { changed: vec![0], ..Edit::default() },
            Edit { changed: vec![0], withheld: vec![2], ..Edit::default() },
            Edit { changed: vec![0, 2], replacements: vec![(4, 6)], ..Edit::default() },
        ],
        claims: vec![vec![1]], costs: vec![(1, 2), (1, 3), (1, 6)], budget: 6,
    };
    // The two partial sources overlap on the unchanged and restored
    // inputs. A file can be supplied twice but each gain counts once.
    let requirements = [vec![4], vec![5], vec![]];
    let answer = index.allocate_from(&q, &requirements).unwrap();
    assert_eq!(answer, SupplyAllocation { selected: vec![0, 1], curve: vec![(0, 0), (2, 3), (3, 4), (5, 5)] });
    q.costs[2].1 = 4;
    assert_eq!(index.allocate_from(&q, &requirements).unwrap().selected, [2]);
    assert!(index.allocate_from(&q, &[vec![4], vec![5]]).is_err());
    assert!(index.allocate_from(&q, &[vec![4], vec![5, 5], vec![]]).is_err());
    assert!(index.allocate_from(&q, &[vec![4], vec![5], vec![7]]).is_err());
    q.forecasts.truncate(1);
    q.costs = vec![(1, 1), (4, 1)];
    assert!(index.allocate_from(&q, &[vec![4], vec![]]).unwrap().selected.is_empty());
}

#[test]
fn competing_returns_can_use_an_earlier_match_but_cannot_qualify_each_other() {
    use itl_engine::dependencies::forks::ReturnStatus::*;
    // 0 edits both files 1 and 2. Source 4 needs file 1. File 8 needs
    // both files and previously had its own independent replacement.
    let graph = Graph::new(&[vec![], vec![0], vec![0], vec![], vec![1], vec![],
                             vec![], vec![], vec![1, 2], vec![8]]).unwrap();
    let files = (1..=8).map(|i| (i, [if i == 5 { 2 } else { 1 }; 32])).collect::<Vec<_>>();
    let mut index = Forks::new(&graph, &[7], &files).unwrap();
    let mut before = Edit { changed: vec![0], withheld: vec![], replacements: vec![(2, 5), (8, 3)] };
    let first = index.returns(&before, &[(1, 3), (2, 4), (2, 7), (8, 5)]).unwrap();
    assert_eq!(first.statuses, [Matched, ChangedSource, IncompleteSource, Unaffected]);
    assert_eq!(first.after.transferred, [(1, 3), (8, 3)]);
    assert_eq!(first.after.different, [(2, 5)]);
    before.replacements.push((1, 3));
    let next = index.returns(&before, &[(2, 5), (2, 4), (2, 6), (2, 5)]).unwrap();
    assert_eq!(next.statuses, [Different, Matched, Matched, Different]);
    assert_eq!(next.after.transferred, [(1, 3), (2, 4)]);
    assert_eq!(next.after.affected, [0]);
    assert!(next.after.different.is_empty());
    for bad in [(1, 0), (0, 3), (9, 1), (2, 99)] {
        assert!(index.returns(&before, &[bad]).is_err());
    }
    before.replacements.clear();
    before.withheld = vec![1];
    assert_eq!(index.returns(&before, &[(1, 3), (2, 4)]).unwrap().statuses, [IncompleteReference, IncompleteSource]);
    before.changed.push(2);
    assert_eq!(index.returns(&before, &[(2, 3)]), Err(Invalid::Unsupported(2)));
}

#[test]
fn requalify_competing_equalities_without_assuming_an_order_or_circular_evidence() {
    // Two sources for 1 both require 2. One independent observation of
    // 2 suffices. Restoring 1 makes 2 appear redundant, but losing 2
    // would take away both sources for 1.
    let graph = Graph::new(&[vec![], vec![0], vec![1], vec![2], vec![2], vec![], vec![], vec![1, 2]]).unwrap();
    let mut files: Vec<_> = (1..=5).map(|k| (k, [0; 32])).collect();
    files.push((6, [1; 32]));
    let mut index = Forks::new(&graph, &[], &files).unwrap();
    let mut edit = Edit { changed: vec![0], withheld: vec![], replacements: vec![(1, 4), (2, 5), (1, 3), (2, 4)] };
    let answer = index.reuse(&edit).unwrap();
    assert_eq!(answer.affected, [0]);
    assert_eq!(answer.transferred, [(1, 3), (2, 5)]);
    edit.replacements.reverse();
    assert_eq!(answer, index.reuse(&edit).unwrap());
    edit.withheld = vec![3];
    assert_eq!(index.reuse(&edit).unwrap().transferred, [(1, 4), (2, 5)]);
    edit.withheld = vec![5];
    assert!(index.reuse(&edit).unwrap().transferred.is_empty());
    edit.withheld.clear();
    edit.changed.push(2);
    assert!(index.reuse(&edit).unwrap().transferred.is_empty());
    edit.changed.pop();
    for pair in [(1, 3), (2, 2), (1, 6), (1, 7), (1, 8)] {
        edit.replacements.push(pair);
        assert!(index.reuse(&edit).is_err());
        edit.replacements.pop();
        assert_eq!(index.reuse(&edit).unwrap(), answer);
    }
}

#[test]
fn refresh_stops_on_each_route_even_after_fan_in_and_late_observations() {
    use itl_engine::inference::{Boundary::*, Lineage, Plan};
    let mut index = Lineage::default();
    assert!(index.append(Derived, &[0]).is_err());
    for (mode, links) in [(External, vec![]), (Derived, vec![0]), (Opaque, vec![0]),
        (Derived, vec![1, 2, 1]), (External, vec![3]), (Gap, vec![3]), (Derived, vec![2])] {
        index.append(mode, &links).unwrap();
    }
    assert_eq!(index.plan(7, &[0], &[]).unwrap(), Plan {
        refresh: vec![1,3], stops: vec![(2,Opaque), (4,External), (5,Gap)], held: vec![]
    });
    assert_eq!(index.plan(4, &[0], &[1]).unwrap(), Plan {
        refresh: vec![], stops: vec![(2,Opaque)], held: vec![1]
    });
    assert_eq!(index.plan(7, &[0,2,3], &[]).unwrap().refresh, vec![1,6]);
    for (edit, hold) in [(0,0), (7,2), (0,5)] {
        assert!(index.plan(7, &[edit], &[hold]).is_err());
    }
}

#[test]
fn explain_uses_a_shortest_path_and_stops_at_the_same_boundaries_as_refresh() {
    use itl_engine::inference::{Boundary::*, Lineage};
    let mut index = Lineage::default();
    for (mode, links) in [
        (External, vec![]), (External, vec![]), (Derived, vec![0, 1]),
        (Derived, vec![1, 1]), (Derived, vec![2]), (Opaque, vec![1]),
        (Gap, vec![1]), (External, vec![1]), (Derived, vec![5, 6, 7]),
        (External, vec![2, 3, 4, 8]), (Derived, vec![9]),
    ] {
        index.append(mode, &links).unwrap();
    }
    let path = |edits: &[u32], hold: &[u32], target| index.explain(11, edits, hold, target).unwrap();
    assert_eq!(path(&[0, 1], &[], 9), [0, 2, 9]);
    assert_eq!(path(&[1, 0], &[], 9), [1, 3, 9]);
    assert_eq!(path(&[1, 0], &[3], 9), [1, 2, 9]);
    assert_eq!(path(&[0, 1, 4], &[], 9), [4, 9]);
    assert_eq!(path(&[1], &[3], 3), [1, 3]);
    assert_eq!(path(&[0, 1], &[], 1), [1]);
    assert_eq!(path(&[1, 6], &[], 8), [6, 8]);
    assert!(path(&[1], &[], 8).is_empty());
    assert!(path(&[1], &[2, 3], 9).is_empty());
    assert!(path(&[1], &[], 10).is_empty());
    assert!(index.explain(9, &[0], &[], 9).is_err());
    assert!(index.explain(11, &[0], &[6], 0).is_err());
    // Check all targets across earlier heads, including after late appends.
    for head in 4..=index.head() {
        for edits in [&[0][..], &[1], &[1, 0]] {
            for hold in [&[][..], &[2], &[2, 3]] {
                let plan = index.plan(head, edits, hold).unwrap();
                let targets: Vec<_> = (0..head).rev().collect();
                let tree = index.routes(head, edits, hold, &targets).unwrap();
                let mut paths = vec![Vec::new(); head as usize];
                for (id, parent) in tree.parents {
                    let mut path = parent.map(|p| paths[p as usize].clone()).unwrap_or_default();
                    path.push(id);
                    assert!(paths[id as usize].is_empty());
                    paths[id as usize] = path;
                }
                for target in 0..head {
                    let found = index.explain(head, edits, hold, target).unwrap();
                    assert_eq!(found, paths[target as usize]);
                    let reached = edits.contains(&target) || plan.refresh.contains(&target)
                        || plan.held.contains(&target) || plan.stops.iter().any(|s| s.0 == target);
                    assert_eq!(!found.is_empty(), reached);
                }
            }
        }
    }
}

#[test]
fn origins_compare_recorded_paths_until_an_opaque_missing_or_held_input() {
    use itl_engine::inference::{Boundary::*, Lineage, Origins};
    let mut index = Lineage::default();
    for (mode, links) in [
        (External, vec![]), (External, vec![]), (Derived, vec![0, 1]),
        (External, vec![0, 0]), (Opaque, vec![1]), (Gap, vec![1]),
        (Derived, vec![4, 5, 0]), (External, vec![3, 2, 0]), (External, vec![6, 3]),
    ] {
        index.append(mode, &links).unwrap();
    }
    // The direct 0 -> 7 wins over two longer paths. Both shortest paths
    // to 8 have length two, so 6 wins by input order.
    let both = index.origins(9, 7, 8, &[]).unwrap();
    assert_eq!(both, Origins {
        inputs: vec![(0,Some(7),Some(6)), (1,Some(2),None), (2,Some(7),None),
                     (3,Some(7),Some(8)), (4,None,Some(6)), (5,None,Some(6)), (6,None,Some(8))],
        stops: vec![(4,Opaque), (5,Gap)], held: vec![],
    });
    let held = index.origins(9, 7, 8, &[6, 2, 4]).unwrap();
    assert_eq!(held.inputs, [(0,Some(7),Some(3)), (2,Some(7),None),
                             (3,Some(7),Some(8)), (6,None,Some(8))]);
    assert_eq!(held.held, [2, 6]);
    assert!(held.stops.is_empty());
    // An earlier target may itself be an input, once, on the other side.
    assert_eq!(index.origins(8, 3, 7, &[2]).unwrap().inputs,
               [(0,Some(3),Some(7)), (2,None,Some(7)), (3,None,Some(7))]);
    assert_eq!(index.origins(7, 6, 6, &[]).unwrap().inputs,
               [(0,Some(6),Some(6)), (4,Some(6),Some(6)), (5,Some(6),Some(6))]);
    let stopped = index.origins(7, 4, 5, &[]).unwrap();
    assert!(stopped.inputs.is_empty());
    assert_eq!(stopped.stops, [(4,Opaque), (5,Gap)]);
    assert!(index.origins(8, 7, 8, &[]).is_err());
    assert!(index.origins(10, 7, 8, &[]).is_err());
    for hold in [&[5][..], &[3,3], &[7], &[8], &[9]] {
        assert!(index.origins(9, 7, 8, hold).is_err());
    }
    for id in 9..=4_096 {
        index.append(Derived, &[id-1, id-1]).unwrap();
    }
    assert_eq!(index.origins(9, 7, 8, &[]).unwrap(), both);
    let deep = index.origins(4_097, 4_095, 4_096, &[]).unwrap();
    assert_eq!(deep.inputs.len(), 4_093); // 1, 2 and 7 are outside the ancestry of 8
    assert_eq!(deep.inputs.last(), Some(&(4_095, None, Some(4_096))));
}

#[test]
fn routes_share_prefixes_and_leave_unrelated_observations_out() {
    use itl_engine::inference::{Boundary::*, Lineage};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    for id in 1..=4096 {
        index.append(Derived, &[id - 1]).unwrap();
    }
    let targets: Vec<_> = (1..=4096).collect();
    let tree = index.routes(4097, &[0], &[], &targets).unwrap();
    assert_eq!(tree.parents.len(), 4097);
    assert_eq!(tree.parents[4096], (4096, Some(4095)));

    index.append(Opaque, &[3]).unwrap();
    index.append(Derived, &[4097]).unwrap();
    index.append(External, &[3]).unwrap();
    index.append(Gap, &[3]).unwrap();
    let targets = [4099, 4098, 4097, 4099, 4096, 2, 4097];
    let routes = index.routes(4101, &[0], &[4], &targets).unwrap();
    assert_eq!(routes.parents, [(0,None), (1,Some(0)), (2,Some(1)), (3,Some(2)),
                                (4099,Some(3)), (4097,Some(3))]);
    assert!(index.routes(4101, &[0], &[], &[]).unwrap().parents.is_empty());
    assert!(index.routes(4101, &[0], &[4100], &[]).is_err());
    assert!(index.routes(4099, &[0], &[], &targets).is_err());
}

#[test]
fn input_prefixes_separate_identity_from_evidence_on_repeated_links() {
    use itl_engine::inference::{Boundary::*, InputPrefix, Lineage};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    index.append(Gap, &[0]).unwrap();
    index.append(Derived, &[0, 0, 1]).unwrap();
    index.append(External, &[0, 0]).unwrap();
    let plain = Some(InputPrefix { left: 3, right: 2, parents: 2, labeled: 2 });
    assert_eq!(index.prefixes(4, &[(2,3)]).unwrap()[0], plain);
    index.append_labeled(Derived, &[0, 0, 1], &[4, 5, 6]).unwrap();
    index.append_labeled(External, &[0, 0, 1], &[4, 6, 5]).unwrap();
    index.append_labeled(Derived, &[0, 1, 1], &[4, 5, 6]).unwrap();
    index.append(Opaque, &[]).unwrap();
    assert_eq!(index.prefixes(8, &[(4,5), (4,6), (2,4), (2,3), (1,2), (7,4), (0,5)]).unwrap(),
        vec![Some(InputPrefix { left: 3, right: 3, parents: 3, labeled: 1 }),
             Some(InputPrefix { left: 3, right: 3, parents: 1, labeled: 1 }),
             Some(InputPrefix { left: 3, right: 3, parents: 3, labeled: 0 }),
             plain, None, None, Some(InputPrefix { left: 0, right: 3, parents: 0, labeled: 0 })]);
    assert!(index.prefixes(4, &[(3,4)]).is_err());
    assert!(index.prefixes(9, &[(0,0)]).is_err());
    assert!(index.prefixes(8, &[]).is_err());
}

#[test]
fn align_matches_direct_inputs_by_occurrence_across_reordering_and_missing_targets() {
    use itl_engine::inference::{Alignment, Boundary::*, Lineage};
    let mut index = Lineage::default();
    for (mode, links) in [
        (External, vec![]), (Derived, vec![0]), (Gap, vec![0]), (Opaque, vec![0]),
        (External, vec![1, 0, 1, 1, 2]), (Derived, vec![0, 0, 1, 3, 1, 2, 0]),
        (Derived, vec![1, 0]), (Derived, vec![0, 1]),
    ] {
        index.append(mode, &links).unwrap();
    }
    let pairs = [(4, 5), (6, 7), (2, 6), (6, 3), (4, 5), (7, 7), (6, 4), (4, 6), (0, 0)];
    let rows = index.align(8, &pairs).unwrap();
    assert_eq!(rows[0], Some(Alignment {
        left: vec![1, 0, 1, 1, 2], right: vec![0, 0, 1, 3, 1, 2, 0],
        positions: vec![Some(2), Some(0), Some(4), None, Some(5)], added: vec![1, 3, 6],
    }));
    assert_eq!(rows[1], Some(Alignment {
        left: vec![1, 0], right: vec![0, 1], positions: vec![Some(1), Some(0)], added: vec![],
    }));
    assert_eq!(rows[2..4], [None, None]);
    assert_eq!(rows[0], rows[4]);
    assert_eq!(rows[5].as_ref().unwrap().positions, [Some(0), Some(1)]);
    assert_eq!(rows[6].as_ref().unwrap().added, [2, 3, 4]);
    assert_eq!(rows[7].as_ref().unwrap().positions, [Some(0), Some(1), None, None, None]);
    assert!(rows[8].as_ref().unwrap().positions.is_empty());
    assert!(index.align(8, &[]).is_err());
    assert!(index.align(9, &pairs).is_err());
    index.append(External, &[5, 7]).unwrap();
    assert!(index.align(8, &[(4, 5), (8, 1)]).is_err());
    assert!(index.align(8, &[(2, 8)]).is_err());
    assert_eq!(index.align(8, &pairs).unwrap(), rows);
}

#[test]
fn frontier_keeps_nearest_boundaries_separate_at_joins_and_missing_targets() {
    use itl_engine::inference::{Boundary::*, Frontier, Lineage};
    let mut index = Lineage::default();
    for (mode, links) in [
        (External, vec![]), (Derived, vec![]), (Gap, vec![0]), (Opaque, vec![0]),
        (Derived, vec![2, 1, 0, 0]), (External, vec![4]), (Derived, vec![5, 3]),
        (External, vec![6, 5]), (External, vec![6, 4]),
    ] {
        index.append(mode, &links).unwrap();
    }
    // 5 feeds both 7 and 8, but only 8 can reach its inputs another way.
    // Asking about 5 at the same time must not let 7 see through it.
    let before = index.frontier(9, &[8, 7, 5, 0], &[]).unwrap();
    assert_eq!(before, Frontier {
        inputs: vec![vec![0, 1, 2, 3, 5], vec![3, 5], vec![0, 1, 2], vec![]],
        stops: vec![(0, External), (1, Derived), (2, Gap), (3, Opaque), (5, External)],
        held: vec![],
    });
    assert_eq!(index.frontier(9, &[8, 7], &[5, 4, 1]).unwrap(), Frontier {
        inputs: vec![vec![3, 4, 5], vec![3, 5]],
        stops: vec![(3, Opaque)], held: vec![4, 5],
    });
    assert_eq!(index.frontier(4, &[2, 3], &[]).unwrap(), Frontier {
        inputs: vec![vec![], vec![]], stops: vec![(2, Gap), (3, Opaque)], held: vec![],
    });
    for hold in [&[2][..], &[3, 3], &[7], &[9]] {
        assert!(index.frontier(9, &[7], hold).is_err());
    }
    assert!(index.frontier(9, &[], &[]).is_err());
    assert!(index.frontier(9, &[7, 7], &[]).is_err());
    assert!(index.frontier(8, &[8], &[]).is_err());
    assert!(index.frontier(10, &[8], &[]).is_err());
    index.append(External, &[7, 8]).unwrap();
    assert_eq!(index.frontier(9, &[8, 7, 5, 0], &[]).unwrap(), before);
}

#[test]
fn frontier_carries_distinct_targets_across_blocks_of_shared_history() {
    use itl_engine::inference::{Boundary::*, Lineage};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    index.append(External, &[]).unwrap();
    index.append(Derived, &[0]).unwrap();
    for id in 3..=4096 {
        index.append(Derived, &[id - 1, id - 1]).unwrap();
    }
    let targets: Vec<_> = (0..129).map(|i| {
        index.append(External, if i % 3 == 0 { &[4096, 1] } else { &[4096] }).unwrap()
    }).collect();
    let result = index.frontier(index.head(), &targets, &[]).unwrap();
    assert_eq!(result.inputs.len(), targets.len());
    for (i, row) in result.inputs.iter().enumerate() {
        let expected: &[u32] = if i % 3 == 0 { &[0, 1] } else { &[0] };
        assert_eq!(row, expected);
    }
    assert_eq!(result.stops, [(0, External), (1, External)]);
}

#[test]
fn consumers_keep_each_edit_separate_at_cuts_bypasses_and_late_arrivals() {
    use itl_engine::inference::{Boundary::*, Consumers, Lineage};
    let mut index = Lineage::default();
    for (mode, links) in [
        (External, vec![]), (Derived, vec![0]), (Derived, vec![0, 1, 1]),
        (Opaque, vec![2]), (Gap, vec![2]), (External, vec![2, 1]),
        (External, vec![3, 4, 5]), (Derived, vec![3, 5]), (External, vec![1, 7]),
        (Derived, vec![1]),
    ] {
        index.append(mode, &links).unwrap();
    }
    // 0 reaches 8 directly through 1. Naming 3, 4 and 5 as independent
    // replacements cannot give 0 a path past any of them to 6.
    let sources = [5, 0, 4, 2, 3, 9];
    let before = index.consumers(10, &sources, &[]).unwrap();
    assert_eq!(before, Consumers {
        consumers: vec![vec![6, 8], vec![3, 4, 5, 8], vec![6], vec![3, 4, 5], vec![6, 8], vec![]],
        stops: vec![(3, Opaque), (4, Gap), (5, External), (6, External), (8, External)],
        held: vec![],
    });
    assert_eq!(index.consumers(10, &[0, 3], &[5, 2, 9]).unwrap(), Consumers {
        consumers: vec![vec![2, 5, 8, 9], vec![6, 8]],
        stops: vec![(6, External), (8, External)], held: vec![2, 5, 9],
    });
    assert_eq!(index.consumers(3, &[0], &[]).unwrap().consumers, [Vec::<u32>::new()]);
    for hold in [&[4][..], &[3, 3], &[0], &[10]] {
        assert!(index.consumers(10, &[0], hold).is_err());
    }
    assert!(index.consumers(10, &[], &[]).is_err());
    assert!(index.consumers(10, &[0, 0], &[]).is_err());
    assert!(index.consumers(9, &[9], &[]).is_err());
    assert!(index.consumers(11, &[9], &[]).is_err());
    index.append(External, &[0, 9]).unwrap();
    assert_eq!(index.consumers(10, &sources, &[]).unwrap(), before);
    assert_eq!(index.consumers(11, &[0, 9], &[]).unwrap().consumers, [vec![3, 4, 5, 8, 10], vec![10]]);
}

#[test]
fn consumers_match_single_edit_plans_across_shared_blocks() {
    use itl_engine::inference::{Boundary::*, Lineage};
    let mut index = Lineage::default();
    let sources: Vec<_> = (0..129).map(|_| index.append(External, &[]).unwrap()).collect();
    let mut joint = index.append(Derived, &sources).unwrap();
    for _ in 0..256 {
        joint = index.append(Derived, &[joint, joint]).unwrap();
    }
    index.append(External, &[joint]).unwrap();
    let cut = index.append(Derived, &sources.iter().step_by(3).copied().collect::<Vec<_>>()).unwrap();
    index.append(External, &[cut]).unwrap();
    let result = index.consumers(index.head(), &sources, &[cut]).unwrap();
    assert_eq!(result.consumers.len(), sources.len());
    for (&source, row) in sources.iter().zip(&result.consumers) {
        let plan = index.plan(index.head(), &[source], &[cut]).unwrap();
        let expected: Vec<_> = plan.stops.iter().map(|p| p.0).chain(plan.held).collect();
        assert_eq!(row, &expected);
    }
}

#[test]
fn bypass_agrees_with_individual_handoffs_across_shared_paths_and_cuts() {
    use itl_engine::inference::{Boundary::*, Lineage};
    let mut index = Lineage::default();
    for (mode, links) in [
        (External, vec![]), (Gap, vec![0]), (Opaque, vec![0]), (External, vec![0, 1, 2]),
        (Derived, vec![0, 2]), (Derived, vec![3]), (External, vec![5, 4, 0, 5]),
        (Derived, vec![1, 3, 4]), (External, vec![6, 7]),
    ] {
        index.append(mode, &links).unwrap();
    }
    let sample = [(0, 3, 6), (1, 3, 6), (0, 2, 4), (0, 3, 2), (1, 3, 6)];
    assert_eq!(index.bypass(7, &sample, &[]).unwrap(),
               [(true,true), (true,false), (false,true), (false,false), (true,false)]);
    // A held source still reaches the target, even though its ancestors
    // cannot cross it. Include queries where the source is later as well.
    for hold in [&[][..], &[3, 4]] {
        let (mut triples, mut expected) = (Vec::new(), Vec::new());
        for target in 0..9 {
            for handoff in 0..9 {
                if target == handoff || hold.contains(&handoff) || hold.contains(&target) { continue; }
                let via = index.via(9, target, handoff, hold).unwrap();
                for source in 0..9 {
                    if source == handoff || source == target { continue; }
                    triples.push((source, handoff, target));
                    expected.push(via.inputs.iter().find(|r| r.0 == source)
                        .map_or((false, false), |r| (r.2.is_some(), r.1.is_some())));
                }
            }
        }
        assert_eq!(index.bypass(9, &triples, hold).unwrap(), expected);
        let paths = index.bypass_witnesses(9, &triples, hold, &[]).unwrap();
        assert_eq!(paths.len(), expected.len());
        for (((through, around), found), (s, h, t)) in paths.iter().zip(expected).zip(triples) {
            assert_eq!((!through.ids.is_empty(), !around.ids.is_empty()), found);
            for (path, crossed) in [(through, true), (around, false)] {
                if path.ids.is_empty() { continue; }
                assert_eq!((path.ids[0], path.ids.last()), (s, Some(&t)));
                assert_eq!(path.ids.contains(&h), crossed);
                assert_eq!(path.labels, vec![0; path.ids.len()-1]);
            }
        }
    }
    for hold in [&[1][..], &[3], &[6], &[4, 4], &[9]] {
        assert!(index.bypass(9, &[(0, 3, 6)], hold).is_err());
    }
    for row in [(0, 0, 6), (0, 3, 0), (0, 3, 3), (0, 3, 9), (0, 9, 6), (9, 3, 6)] {
        assert!(index.bypass(9, &[sample[0], row], &[]).is_err());
    }
    assert!(index.bypass(10, &sample, &[]).is_err());
    assert!(index.bypass(9, &[], &[]).is_err());
}

#[test]
fn handoffs_partition_requested_sources_and_match_explicit_triples() {
    use itl_engine::inference::{Boundary::*, HandoffCounts, Lineage, SourceCount};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    index.append(Gap, &[0]).unwrap();
    index.append(Opaque, &[0]).unwrap();
    index.append(External, &[]).unwrap();
    index.append_labeled(Derived, &[0, 1, 3], &[10, 11, 13]).unwrap();
    index.append_labeled(External, &[4, 0, 2, 2], &[54, 50, 52, 53]).unwrap();
    index.append(External, &[4]).unwrap();
    let sources = [6, 3, 0, 2, 1];
    let pairs = [(4, 5), (5, 4), (4, 5)];
    let before = index.handoffs(7, &[6, 3, 0, 2, 1, 3], &pairs, &[]).unwrap();
    assert_eq!(before[0], HandoffCounts {
        through_only: SourceCount { count: 2, example: Some(3) },
        bypass_only: SourceCount { count: 1, example: Some(2) },
        both: SourceCount { count: 1, example: Some(0) },
        neither: SourceCount { count: 1, example: Some(6) },
    });
    assert_eq!(before[0], before[2]);
    assert_eq!(index.handoffs(7, &[3, 0], &[(4, 2)], &[]).unwrap()[0].neither.count, 2);
    for hold in [&[][..], &[0], &[3]] {
        for labels in [&[][..], &[50], &[54, 52], &[10, 13, 52, 53]] {
            let rows = index.handoffs_excluding(7, &sources, &pairs, hold, labels).unwrap();
            for ((h, t), row) in pairs.into_iter().zip(rows) {
                let triples = sources.map(|s| (s, h, t));
                let flags = index.bypass_excluding(7, &triples, hold, labels).unwrap();
                let group = |both| {
                    let ids: Vec<_> = sources.iter().copied().zip(&flags)
                        .filter_map(|(s, &p)| (p == both).then_some(s)).collect();
                    SourceCount { count: ids.len() as u32, example: ids.first().copied() }
                };
                assert_eq!(row, HandoffCounts {
                    through_only: group((true, false)), bypass_only: group((false, true)),
                    both: group((true, true)), neither: group((false, false)),
                });
            }
        }
    }
    index.append(External, &[5, 6]).unwrap();
    assert_eq!(index.handoffs(7, &sources, &pairs, &[]).unwrap(), before);
    for hold in [&[1][..], &[3, 3], &[4], &[5], &[7]] {
        assert!(index.handoffs(7, &sources, &pairs, hold).is_err());
    }
    for pair in [(4, 4), (1, 5), (4, 6), (4, 7), (7, 5)] {
        assert!(index.handoffs(7, &sources, &[pairs[0], pair], &[]).is_err());
    }
    assert!(index.handoffs(7, &[], &pairs, &[]).is_err());
    assert!(index.handoffs(7, &[7], &pairs, &[]).is_err());
    assert!(index.handoffs(7, &sources, &[], &[]).is_err());
    assert!(index.handoffs(9, &sources, &pairs, &[]).is_err());
    assert!(index.handoffs_excluding(7, &sources, &pairs, &[], &[0]).is_err());
}

#[test]
fn handoff_blocks_match_separate_walks_across_cuts_and_repeated_pairs() {
    use itl_engine::inference::{Boundary::*, Lineage, SourceCount};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    index.append(Derived, &[0]).unwrap();
    index.append(External, &[1]).unwrap();
    index.append(Derived, &[2]).unwrap(); // source 3 depends on source 2
    index.append(Opaque, &[2]).unwrap();
    index.append(Gap, &[3]).unwrap();
    index.append(External, &[]).unwrap();
    index.append_labeled(Derived, &[3, 4, 5], &[13, 14, 15]).unwrap();
    index.append_labeled(External, &[7, 7, 6], &[17, 27, 16]).unwrap();
    index.append(Opaque, &[8]).unwrap();
    index.append(Gap, &[8]).unwrap();
    let mut pairs = Vec::new();
    for i in 0..65 {
        let t = index.append_labeled(External, &[8, 2 + i % 5, 9, 10], &[18, 20 + i % 3, 19, 30]).unwrap();
        pairs.push((8, t));
    }
    let late = index.append(External, &[8]).unwrap();
    let all = index.append(External, &[8, late]).unwrap();
    // Include a target before every source, a handoff after a reachable
    // target, a node in both roles and a query that reaches every source.
    pairs.extend([(8, 1), (0, 11), (75, 11), (11, 12), (8, 10), (9, 11), (8, all), (8, 11), (8, 75)]);
    let sources = [4, 6, 3, 2, late, 5];
    let head = index.head();
    index.append(External, &[late]).unwrap();
    for hold in [&[][..], &[3], &[7, 6]] {
        for labels in [&[][..], &[17], &[17, 27, 21], &[18, 22]] {
            let rows = index.handoffs_excluding(head, &[4, 6, 4, 3, 2, late, 5, 2], &pairs, hold, labels).unwrap();
            assert_eq!(rows.len(), pairs.len());
            for (&(h, t), row) in pairs.iter().zip(rows) {
                let single = index.handoffs_excluding(head, &sources, &[(h, t)], hold, labels).unwrap();
                assert_eq!(row, single[0]);
                let triples = sources.map(|s| (s, h, t));
                let flags = index.bypass_excluding(head, &triples, hold, labels).unwrap();
                for (cell, expected) in [(row.through_only, (true, false)), (row.bypass_only, (false, true)),
                                         (row.both, (true, true)), (row.neither, (false, false))] {
                    let mut ids = sources.iter().zip(&flags).filter_map(|(&s, &f)| (f == expected).then_some(s));
                    let count = ids.clone().count() as u32;
                    assert_eq!(cell, SourceCount { count, example: ids.next() });
                }
            }
        }
    }
}

#[test]
fn handoff_witnesses_take_the_shortest_eligible_route_and_keep_its_labels() {
    use itl_engine::inference::{Boundary::*, Lineage, Witness};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    index.append_labeled(External, &[0], &[10]).unwrap();
    index.append_labeled(Derived, &[0], &[20]).unwrap();
    index.append_labeled(External, &[1, 0, 0], &[31, 30, 32]).unwrap();
    index.append_labeled(External, &[3], &[43]).unwrap();
    index.append_labeled(External, &[4, 2, 1, 3], &[54, 52, 51, 53]).unwrap();
    // Prefer a later direct link over an earlier detour. The equally short
    // paths avoiding 3 use the order at the target, even on a held source.
    let triples = [(0, 3, 5), (1, 3, 5), (0, 3, 5)];
    let before = index.bypass_witnesses(6, &triples, &[0], &[]).unwrap();
    assert_eq!(before[0].0, Witness { ids: vec![0,3,5], labels: vec![30,53] });
    assert_eq!(before[0].1, Witness { ids: vec![0,2,5], labels: vec![20,52] });
    assert_eq!(before[1].0, Witness { ids: vec![1,3,5], labels: vec![31,53] });
    assert_eq!(before[1].1, Witness { ids: vec![1,5], labels: vec![51] });
    assert_eq!(before[0], before[2]);
    let cut = index.bypass_witnesses(6, &triples, &[2], &[30,53]).unwrap();
    assert_eq!(cut[0].0, Witness { ids: vec![0,3,4,5], labels: vec![32,43,54] });
    assert_eq!(cut[0].1, Witness { ids: vec![0,1,5], labels: vec![10,51] });
    index.append(External, &[0, 3]).unwrap();
    assert_eq!(index.bypass_witnesses(6, &triples, &[0], &[]).unwrap(), before);
    assert!(index.bypass_witnesses(5, &triples, &[], &[]).is_err());
    assert!(index.bypass_witnesses(6, &triples, &[3], &[]).is_err());
    assert!(index.bypass_witnesses(6, &triples, &[], &[0]).is_err());
}

#[test]
fn excluding_link_labels_matches_a_filtered_history_without_changing_refresh() {
    use itl_engine::inference::{Boundary::*, Lineage};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    index.append(External, &[0]).unwrap();
    assert!(index.append_labeled(External, &[0], &[]).is_err());
    assert!(index.append_labeled(External, &[0], &[0]).is_err());
    assert!(index.append_labeled(External, &[2], &[1]).is_err());
    assert_eq!(index.head(), 2);
    // Keep the second occurrence of 0, drop the only occurrence of 1.
    index.append_labeled(Derived, &[0, 1, 0], &[1, 1, 2]).unwrap();
    index.append(Gap, &[0]).unwrap();
    index.append_labeled(External, &[1, 2, 3], &[2, 1, 3]).unwrap();
    index.append(External, &[2, 4]).unwrap();
    let mut expected = Lineage::default();
    expected.append(External, &[]).unwrap();
    expected.append(External, &[0]).unwrap();
    expected.append(Derived, &[0]).unwrap();
    expected.append(Gap, &[0]).unwrap();
    expected.append(External, &[1]).unwrap();
    expected.append(External, &[2, 4]).unwrap();
    let before = index.plan(6, &[1], &[]).unwrap();
    let labels = &[1, 3];
    for hold in [&[][..], &[1], &[2]] {
        for head in [5, 6] {
            let target = head - 1;
            let triples = [(0, target-1, target); 65];
            assert_eq!(index.bypass_excluding(head, &triples, hold, labels).unwrap(),
                       expected.bypass(head, &triples, hold).unwrap());
            assert_eq!(index.via_excluding(head, target, target-1, hold, labels).unwrap(),
                       expected.via(head, target, target-1, hold).unwrap());
            assert_eq!(index.origins_excluding(head, target, 4, hold, labels).unwrap(),
                       expected.origins(head, target, 4, hold).unwrap());
        }
    }
    assert_eq!(index.bypass_excluding(6, &[(0, 4, 5)], &[], labels).unwrap(), [(true, true)]);
    assert!(index.bypass_excluding(6, &[(0, 4, 5)], &[], &[0]).is_err());
    assert_eq!(index.plan(6, &[1], &[]).unwrap(), before);
    assert_ne!(expected.plan(6, &[1], &[]).unwrap(), before);
}

#[test]
fn handoff_separates_shared_origins_from_paths_around_it() {
    use itl_engine::inference::{Boundary::*, Lineage, Origins};
    let mut index = Lineage::default();
    for (mode, links) in [
        (External, vec![]), (Gap, vec![]), (Opaque, vec![0]), (External, vec![0, 1, 2]),
        (Derived, vec![0, 2]), (Derived, vec![3]), (External, vec![5, 4, 0, 5]),
    ] {
        index.append(mode, &links).unwrap();
    }
    let before = index.via(7, 6, 3, &[]).unwrap();
    assert_eq!(before, Origins {
        inputs: vec![(0,Some(6),Some(3)), (1,None,Some(3)), (2,Some(4),Some(3)),
                     (3,Some(5),None), (4,Some(6),None), (5,Some(6),None)],
        stops: vec![(1,Gap),(2,Opaque)], held: vec![],
    });
    // The only way through 3 is cut. Neither 3 nor its hidden gap should appear.
    let cut = index.via(7, 6, 3, &[5]).unwrap();
    assert_eq!(cut.inputs, [(0,Some(6),None),(2,Some(4),None),(4,Some(6),None),(5,Some(6),None)]);
    assert_eq!(cut.held, [5]);
    assert_eq!(cut.stops, [(2,Opaque)]);
    assert_eq!(index.via(7, 6, 2, &[]).unwrap().inputs[0], (0,Some(6),None));
    assert!(index.via(7, 6, 6, &[]).is_err());
    assert!(index.via(7, 6, 3, &[3]).is_err());
    assert!(index.via(6, 5, 6, &[]).is_err());
    index.append(Derived, &[6]).unwrap();
    assert_eq!(index.via(7, 6, 3, &[]).unwrap(), before);
}

#[test]
fn input_change_counts_respect_repeats_unknowns_and_scope() {
    use itl_engine::inference::{Boundary::*, InputCount, Lineage};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    index.append(Gap, &[0]).unwrap();
    index.append(Derived, &[0, 1]).unwrap();
    index.append(Derived, &[1, 0, 1]).unwrap();
    index.append(Derived, &[0, 0, 1]).unwrap();
    index.append(Derived, &[0, 1, 1]).unwrap();
    index.append(Derived, &[1, 0, 1, 0]).unwrap();
    index.append(Opaque, &[]).unwrap();
    let before = index.input_changes(8, &[2, 2], &[1, 7, 2, 3, 4, 5, 6, 0]).unwrap();
    assert_eq!(before["unknown"], InputCount { pairs: 4, example: (0,0) });
    assert_eq!(before["same"], InputCount { pairs: 2, example: (0,2) });
    assert_eq!(before["inserted"], InputCount { pairs: 6, example: (0,3) });
    assert_eq!(before["replaced"], InputCount { pairs: 2, example: (0,6) });
    assert_eq!(before["removed"], InputCount { pairs: 2, example: (0,7) });
    index.append_labeled(External, &[0, 1], &[2, 3]).unwrap();
    let later = index.input_changes(9, &[2, 8, 4], &[8, 2]).unwrap();
    assert_eq!(later["relabeled"], InputCount { pairs: 2, example: (0,0) });
    assert_eq!(later["same"], InputCount { pairs: 2, example: (0,1) });
    assert_eq!(later["removed"], InputCount { pairs: 2, example: (2,0) });
    assert_eq!(index.input_changes(8, &[2, 2], &[1, 7, 2, 3, 4, 5, 6, 0]).unwrap(), before);
    assert!(index.input_changes(8, &[8], &[1]).is_err());
    assert!(index.input_changes(8, &[1], &[]).is_err());
    assert!(index.input_changes(10, &[1], &[1]).is_err());
}

#[test]
fn sparse_input_changes_match_explicit_splices_in_query_order() {
    use itl_engine::inference::{Boundary::*, InputCount, Lineage};
    use std::collections::BTreeMap;
    let mut index = Lineage::default();
    let mut lists = Vec::new();
    for _ in 0..3 {
        index.append(External, &[]).unwrap();
        lists.push(vec![]);
    }
    for n in 1..=4 {
        for k in 0..3u32.pow(n) {
            let list: Vec<_> = (0..n).map(|j| (k / 3u32.pow(j)) % 3).collect();
            index.append(Derived, &list).unwrap();
            lists.push(list);
        }
    }
    let gap = index.append(Gap, &[0]).unwrap();
    let opaque = index.append(Opaque, &[]).unwrap();
    let mut right: Vec<_> = (0..index.head()).map(|j| (j*13) % index.head()).collect();
    right.extend([0, 6, 6, gap, opaque]);
    for left in right.clone() {
        right.rotate_left(1);
        let mut expected = BTreeMap::new();
        for (j,&r) in right.iter().enumerate() {
            let label = if left >= gap || r >= gap {
                "unknown"
            } else {
                let a = &lists[left as usize];
                let b = &lists[r as usize];
                let (s,l) = if a.len() < b.len() { (a,b) } else { (b,a) };
                if a == b { "same" }
                else if (0..=s.len()).any(|i| l[..i] == s[..i] && l[l.len()-(s.len()-i)..] == s[i..]) {
                    if a.len() < b.len() { "inserted" } else { "removed" }
                } else { "replaced" }
            };
            expected.entry(label).or_insert(InputCount { pairs: 0, example: (0,j) }).pairs += 1;
        }
        assert_eq!(index.input_changes(index.head(), &[left], &right).unwrap(), expected);
        let pairs: Vec<_> = right.iter().map(|&r| (left,r)).collect();
        let counts = index.input_diff_counts(index.head(), &pairs).unwrap();
        assert_eq!(counts.len(), expected.len());
        for (change,row) in expected {
            assert_eq!((counts[change].pairs, counts[change].example), (row.pairs, row.example.1));
        }
    }
}

#[test]
fn paired_diffs_trim_matching_occurrences_and_preserve_label_changes() {
    use itl_engine::inference::{Boundary::*, InputDiff, InputWindow, Lineage, PairCount};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    index.append(Gap, &[]).unwrap();
    index.append(Opaque, &[0]).unwrap();
    index.append(Derived, &[1,1]).unwrap();
    index.append(Derived, &[1,1,1]).unwrap();
    let plain = index.input_diffs(5, &[(3,4)]).unwrap();
    let window = |width,first| InputWindow { width,first };
    // Longest prefix first, even when the extra occurrence could go anywhere.
    assert_eq!(plain, [Some(InputDiff {
        change:"inserted", prefix:2, suffix:0,
        left:window(0,None), right:window(1,Some((1,0))),
    })]);
    index.append_labeled(External, &[1,0,1], &[2,3,4]).unwrap();
    index.append_labeled(External, &[1,0,1], &[2,5,4]).unwrap();
    index.append_labeled(External, &[1,1], &[2,4]).unwrap();
    index.append_labeled(External, &[1,1], &[2,3]).unwrap();
    assert_eq!(index.input_diffs(5, &[(3,4)]).unwrap(), plain);
    let pairs = [(5,6),(7,5),(5,8),(6,6),(1,5),(5,2),(0,5),(0,0),(3,7),(5,6)];
    let rows = index.input_diffs(index.head(), &pairs).unwrap();
    let diff = |change,prefix,suffix,left,right| Some(InputDiff { change,prefix,suffix,left,right });
    assert_eq!(rows[0], diff("relabeled",1,1,window(1,Some((0,3))),window(1,Some((0,5)))));
    assert_eq!(rows[1], diff("inserted",1,1,window(0,None),window(1,Some((0,3)))));
    // The right-hand 1 survives the deletion but its label was renumbered.
    assert_eq!(rows[2], diff("removed",1,0,window(2,Some((0,3))),window(1,Some((1,3)))));
    assert_eq!(rows[3], diff("same",3,0,window(0,None),window(0,None)));
    assert_eq!(&rows[4..6], &[None,None]);
    assert_eq!(rows[6], diff("inserted",0,0,window(0,None),window(3,Some((1,2)))));
    assert_eq!(rows[7], diff("same",0,0,window(0,None),window(0,None)));
    assert_eq!(rows[8], diff("relabeled",0,0,window(2,Some((1,0))),window(2,Some((1,2)))));
    assert_eq!(rows[9], rows[0]);
    let counts = index.input_diff_counts(index.head(), &pairs).unwrap();
    assert_eq!(counts["relabeled"], PairCount { pairs:3, example:0 });
    assert_eq!(counts["inserted"], PairCount { pairs:2, example:1 });
    assert_eq!(counts["removed"], PairCount { pairs:1, example:2 });
    assert_eq!(counts["same"], PairCount { pairs:2, example:3 });
    assert_eq!(counts["unknown"], PairCount { pairs:2, example:4 });
    assert!(index.input_diff_counts(8, &pairs).is_err());
    for ((left,right), row) in pairs.iter().zip(rows) {
        let counts = index.input_changes(index.head(), &[*left], &[*right]).unwrap();
        assert_eq!(counts[row.map_or("unknown", |r| r.change)].pairs, 1);
    }
    assert!(index.input_diffs(8, &pairs).is_err());
    assert!(index.input_diffs(10, &pairs).is_err());
    assert!(index.input_diffs(9, &[]).is_err());
}

#[test]
fn direct_occurrences_count_repeated_links_but_deduplicate_both_scopes() {
    use itl_engine::inference::{Boundary::*, Lineage, Occurrences};
    let mut index = Lineage::default();
    index.append(External, &[]).unwrap();
    index.append(Gap, &[0]).unwrap();
    index.append(Opaque, &[1]).unwrap();
    index.append(Derived, &[0, 1, 0]).unwrap();
    let targets = [2, 1, 3, 3, 2, 0];
    let earlier = index.occurrences(4, &[0, 0, 2], &targets, false).unwrap();
    assert_eq!(earlier, Occurrences {
        counts: vec![(0, 2), (2, 0)],
        unknown: vec![(2, Opaque), (1, Gap)],
        matches: Some(vec![(3, vec![(0, 0, 0), (0, 2, 0)])]),
    });
    index.append_labeled(External, &[1, 3, 1, 2], &[4, 3, 9, 4]).unwrap();
    assert_eq!(index.occurrences(4, &[0, 2], &targets, false).unwrap(), earlier);
    let sources = [2, 0, 1, 1];
    let targets = [4, 3, 2, 1, 4];
    // Source 0 reaches 4 only through 3. The links to 1 and 2 have
    // observable positions even though their inputs are unavailable.
    let mut expected = Occurrences {
        counts: vec![(2, 1), (0, 2), (1, 3)],
        unknown: vec![(2, Opaque), (1, Gap)],
        matches: Some(vec![
            (4, vec![(1, 0, 4), (1, 2, 9), (2, 3, 4)]),
            (3, vec![(0, 0, 0), (1, 1, 0), (0, 2, 0)]),
        ]),
    };
    assert_eq!(index.occurrences(5, &sources, &targets, false).unwrap(), expected);
    expected.matches = None;
    assert_eq!(index.occurrences(5, &sources, &targets, true).unwrap(), expected);
    assert!(index.occurrences(4, &[4], &[1], false).is_err());
    assert!(index.occurrences(4, &[1], &[4], false).is_err());
    assert!(index.occurrences(6, &[1], &[3], true).is_err());
    assert!(index.occurrences(5, &[1], &[], true).is_err());
    assert!(index.occurrences(5, &[], &[1], true).is_err());

    for _ in 0..20 { index.append(External, &[]).unwrap(); }
    index.append(External, &[24, 1, 0, 0]).unwrap();
    let sparse = index.occurrences(26, &[0, 24], &[25], false).unwrap();
    assert_eq!(sparse.counts, [(0, 2), (24, 1)]);
    assert_eq!(sparse.matches.unwrap()[0].1, [(24, 0, 0), (0, 2, 0), (0, 3, 0)]);
}

#[test]
fn source_paths_match_witnesses_and_keep_only_requested_sides() {
    use itl_engine::inference::{Boundary::*, Lineage, Witness};

    let mut index = Lineage::default();
    let mut incoming = Vec::new();
    for (mode, parents, labels) in [
        (External, vec![], vec![]),
        (Opaque, vec![0], vec![1]),
        (Derived, vec![1], vec![2]),
        (Derived, vec![1], vec![3]),
        (Derived, vec![2, 2, 3], vec![4, 5, 6]),
        (Derived, vec![3, 4], vec![7, 8]),
        (Gap, vec![1], vec![9]),
        (Opaque, vec![1], vec![10]),
        (External, vec![6, 7], vec![11, 12]),
        (External, vec![4], vec![13]),
        (Derived, vec![1], vec![14]),
        (External, vec![10], vec![15]),
        (External, vec![3, 10], vec![16, 17]),
    ] {
        index.append_labeled(mode, &parents, &labels).unwrap();
        incoming.push(labels);
    }
    let head = index.head();
    let targets = [12, 9, 5, 8, 7, 6, 5, 2, 1, 0];
    let paths = index.source_paths(head, 1, Some(2), &targets, &[4]).unwrap();
    assert_eq!(paths, vec![
        (2, None, Some((1, 0))),
        (3, Some((1, 0)), None),
        (4, Some((3, 2)), Some((2, 1))),
        (5, Some((3, 0)), Some((4, 1))),
        (9, Some((4, 0)), Some((4, 0))),
        (12, Some((3, 0)), None),
    ]);

    let triples: Vec<_> = targets.iter().copied()
        .filter(|&target| target != 2 && target != 1)
        .map(|target| (1, 2, target)).collect();
    let witnesses = index.bypass_witnesses(head, &triples, &[], &[4]).unwrap();
    for ((_, _, target), expected) in triples.into_iter().zip(witnesses) {
        let trace = |mut through| {
            let mut node = target;
            let mut witness = Witness::default();
            while node != 1 {
                let Some((_, bypass, via)) = paths.iter().find(|row| row.0 == node) else {
                    return Witness::default();
                };
                let Some((parent, position)) = (if through { via } else { bypass }) else {
                    return Witness::default();
                };
                witness.ids.push(node);
                witness.labels.push(incoming[node as usize][*position as usize]);
                if node == 2 { through = false; }
                node = *parent;
            }
            witness.ids.push(1);
            witness.ids.reverse();
            witness.labels.reverse();
            witness
        };
        assert_eq!((trace(true), trace(false)), expected, "target {target}");
    }

    assert_eq!(index.source_paths(head, 1, Some(2), &[5], &[4]).unwrap(), vec![
        (2, None, Some((1, 0))),
        (3, Some((1, 0)), None),
        (4, None, Some((2, 1))),
        (5, Some((3, 0)), Some((4, 1))),
    ]);
    assert_eq!(index.source_paths(head, 1, None, &[5], &[4]).unwrap(), vec![
        (3, Some((1, 0)), None),
        (5, Some((3, 0)), None),
    ]);
    assert!(index.source_paths(head, 1, Some(0), &[], &[]).unwrap().is_empty());
    assert!(index.source_paths(head, 1, Some(1), &[], &[]).is_err());
    assert!(index.source_paths(head, 1, Some(head), &[], &[]).is_err());
    assert!(index.source_paths(head, head, None, &[], &[]).is_err());
    assert!(index.source_paths(head + 1, 1, None, &[], &[]).is_err());
    assert!(index.source_paths(head - 1, 1, None, &[head - 1], &[]).is_err());
    assert!(index.source_paths(head, 1, None, &[], &[0]).is_err());
}
