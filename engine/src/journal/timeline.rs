//! Read-only outstanding effects at any verified v1 journal boundary.
use super::copies::{Cut, Plan, Tree};
use super::{check_header, invalid, pending::{Change, Pending}, require_end, scan_frames,
            EffectId, Group, Head, Identity, Owner, Projection, SingleFlight};
use super::digest::Sha256;
use crate::series::Series;
use std::collections::BTreeMap;
use std::io::{self, Read};

/// Audit all copies against their own retained journal heads. Every
/// distinct maximal path must reproduce the same pinned rule. No writer
/// or dispatch authority is created, even for a single consistent path.
/// The budget bounds the sum of expanded file lengths. Choose a trusted
/// slot count. Each replay initializes all slots and retains a separate
/// history of heads and request changes, including any shared prefix.
pub fn audit<R: SingleFlight>(
    series: &Series<'_>, budget: u64, id: Identity<'_>, mut rule: R, heads: &[Head],
) -> io::Result<Timeline<R::Effect>> {
    if series.entries().len() != heads.len() {
        return Err(invalid("expected one journal head per copy"));
    }
    series.audit(budget).map_err(|e| invalid(format!("series audit failed: {e:?}")))?;
    let copies = series.entries().iter().map(|e| Cut { bytes: e.bytes as u64, sha256: e.sha256 }).collect();
    let mut plan = Plan::new(copies).map_err(|_| invalid("empty journal copy"))?;
    let mut paths = BTreeMap::new();
    while let Some(i) = plan.next_copy() {
        let mut reader = Stream {
            pieces: series.pieces(i, 0), rest: &[], hash: Sha256::default(), bytes: 0,
        };
        let header = check_header(&mut reader, id, &rule)?;
        let mut owner = Owner::new(rule, id.slots as usize);
        let mut cuts = vec![reader.cut()];
        let mut path = Path {
            heads: vec![Head { next: 0, sha256: header.clone() }], changes: BTreeMap::new(),
        };
        scan_frames(&mut reader, &mut owner.playback(), header, Some(&heads[i]),
                    Some(&mut path), |r| cuts.push(r.cut()))?;
        require_end(&mut reader)?;
        plan.accept(i, &cuts).map_err(|e| invalid(format!("inconsistent journal copies: {e:?}")))?;
        paths.insert(i, path);
        rule = owner.rule;
    }
    let tree = plan.finish().map_err(|_| invalid("incomplete journal audit"))?;
    let result = Timeline { tree, paths };
    // A covered file has its own independent pin too. Byte equality at
    // a verified boundary alone cannot establish the requested head.
    for (i, &point) in result.tree.copies.iter().enumerate() {
        if result.at(point).unwrap().head() != &heads[i] {
            return Err(invalid(format!("wrong journal head for copy {i}")));
        }
    }
    Ok(result)
}

// Read directly across literal boundaries. Only the journal's bounded
// frame buffer needs contiguous storage, never an entire expanded copy.
struct Stream<'a, I> {
    pieces: I,
    rest: &'a [u8],
    hash: Sha256,
    bytes: u64,
}

impl<I> Stream<'_, I> {
    fn cut(&self) -> Cut {
        Cut { bytes: self.bytes, sha256: self.hash.finish() }
    }
}

impl<'a, I: Iterator<Item = &'a [u8]>> Read for Stream<'a, I> {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        if self.rest.is_empty() {
            self.rest = self.pieces.next().unwrap_or_default();
        }
        let n = self.rest.read(buf)?;
        self.hash.update(&buf[..n]);
        self.bytes += n as u64;
        Ok(n)
    }
}

struct Path<E> {
    heads: Vec<Head>,
    changes: BTreeMap<u32, Vec<(usize, Change<E>)>>,
}

impl<R: SingleFlight> Projection<R> for Path<R::Effect> {
    fn retain(&mut self, (events, group): Group<R>) -> io::Result<()> {
        let record = self.heads.len();
        self.heads.push(group.head);
        for (event, receipt) in events.iter().zip(group.receipts) {
            let (_, change) = Pending::change::<R>(
                &event.input, receipt, || self.heads[record].sha256.clone(),
                |run| self.changes.get(&run).and_then(|rows| rows.last()).is_some_and(|(_, c)| c.open()),
            )?;
            if let Some(change) = change {
                let rows = self.changes.entry(event.run).or_default();
                // A later event can settle and replace an effect in
                // the same frame. Only the final change is observable.
                if rows.last().is_some_and(|&(at, _)| at == record) {
                    rows.pop();
                }
                rows.push((record, change));
            }
        }
        Ok(())
    }
}

/// One sparse list of changes per touched slot on each replayed path.
pub struct Timeline<E> {
    tree: Tree,
    paths: BTreeMap<usize, Path<E>>,
}

impl<E> Timeline<E> {
    pub fn tree(&self) -> &Tree {
        &self.tree
    }

    /// Select a point in the tree. Use `tree.copies[i]` for input file i,
    /// or a fork's parent to inspect the last common outstanding requests.
    pub fn at(&self, point: usize) -> Option<View<'_, E>> {
        let p = self.tree.points.get(point)?;
        Some(View { path: &self.paths[&p.copy], record: p.records - 1 })
    }
}

/// No subsequent reply or settlement on another branch affects this view.
pub struct View<'a, E> {
    path: &'a Path<E>,
    record: usize,
}

impl<'a, E> View<'a, E> {
    pub fn head(&self) -> &'a Head {
        &self.path.heads[self.record]
    }

    fn latest(&self, rows: &'a [(usize, Change<E>)]) -> Option<&'a Change<E>> {
        let n = rows.partition_point(|&(at, _)| at <= self.record);
        rows[..n].last().map(|(_, change)| change)
    }

    /// Outstanding slots in order. Visit only slots with changes on this path.
    pub fn slots(&self) -> impl Iterator<Item = u32> + '_ {
        self.path.changes.iter().filter_map(|(&run, rows)| {
            self.latest(rows).is_some_and(Change::open).then_some(run)
        })
    }

    /// Find the latest change at or before this group in logarithmic time.
    /// Even an outstanding request may have reached its external sink.
    pub fn requests(&self, run: u32) -> impl Iterator<Item = (EffectId<'a>, &'a E)> {
        self.path.changes.get(&run).and_then(|rows| self.latest(rows))
            .into_iter().flat_map(Change::requests)
    }
}
