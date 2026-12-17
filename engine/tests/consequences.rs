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
