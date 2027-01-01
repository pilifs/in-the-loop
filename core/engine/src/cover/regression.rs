//! Reduce an ordered experiment to intact groups for regression replay.
//! Coverage targets can substitute for each other across groups. A first
//! occurrence is evidence about a particular event and cannot move.
use std::collections::HashSet;

#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct Reduction {
    /// Positions in the input group table, in increasing order.
    pub groups: Vec<u32>,
    /// Positions of the first witness for each category in event order.
    pub witnesses: Vec<usize>,
}

/// Groups contain interchangeable coverage labels. Keep required groups
/// and the first group witnessing each category in the ordered list of
/// (group, category) pairs. The two label namespaces are independent.
///
/// Cover rarer labels first, breaking ties by label, then prefer the group
/// covering the most outstanding labels, breaking ties by group position.
/// Discard redundant choices in reverse selection order. The result is
/// irredundant subject to the fixed groups. Use [super::minimum] for a
/// different objective requiring an exact optimum.
///
/// An unknown group rejects even a repeated witness. After indexing, each
/// distinct incidence is visited a constant number of times.
pub fn regression(
    mut groups: Vec<Vec<u32>>, required: &[u32], events: &[(u32, u32)],
) -> Option<Reduction> {
    u32::try_from(groups.len()).ok()?;
    let mut keep = vec![false; groups.len()];
    for &i in required {
        *keep.get_mut(i as usize)? = true;
    }
    let mut seen = HashSet::new();
    let mut witnesses = Vec::new();
    for (pos, &(i, label)) in events.iter().enumerate() {
        let fixed = keep.get_mut(i as usize)?;
        if seen.insert(label) {
            *fixed = true;
            witnesses.push(pos);
        }
    }
    let providers = super::incidence(&mut groups);
    let mut left: Vec<_> = groups.iter().map(Vec::len).collect();
    let mut count = vec![0usize; providers.len()];
    let mut order = Vec::new();
    {
        let select = |i: usize, count: &mut [usize], left: &mut [usize]| {
            for &target in &groups[i] {
                let n = &mut count[target as usize];
                if *n == 0 {
                    for &provider in &providers[target as usize] {
                        left[provider] -= 1;
                    }
                }
                *n += 1;
            }
        };
        for (i, &required) in keep.iter().enumerate() {
            if required { select(i, &mut count, &mut left); }
        }
        for (target, options) in providers.iter().enumerate() {
            if count[target] == 0 {
                let &i = options.iter().min_by_key(|&&i| (std::cmp::Reverse(left[i]), i))?;
                select(i, &mut count, &mut left);
                order.push(i);
            }
        }
    }
    for i in order.into_iter().rev() {
        if groups[i].iter().any(|&t| count[t as usize] == 1) {
            keep[i] = true;
        } else {
            for &t in &groups[i] {
                count[t as usize] -= 1;
            }
        }
    }
    let groups = keep.iter().enumerate().filter_map(|(i, &k)| k.then_some(i as u32)).collect();
    Some(Reduction { groups, witnesses })
}
