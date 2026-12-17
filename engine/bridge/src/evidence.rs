//! Wire adapter for canonical lowercase application commitments. Keep
//! presentation, policy meanings and signer identity outside the index.
use itl_engine::evidence::{Disclosure, Error, Index, Node, Record, Root, Selection};
use super::digest;

pub type Pair = (u64, String);
type Rows = Vec<(u64, u64, String)>;
pub type Proof = ((u64, Pair), Rows, Vec<Pair>);
pub type Packets = ((u64, Pair), Vec<(Rows, Vec<Pair>)>);
pub type Revision = ((u64, Pair), Rows, Vec<u64>);

pub fn prepare(rows: Vec<Pair>) -> Option<Index> {
    if rows.is_empty() {
        return None;
    }
    rows.into_iter().map(|(labels, hash)| Some(Record { labels, digest: digest(&hash)? })).collect()
}

fn pair(node: Node) -> Pair {
    (node.labels, itl_engine::digest_hex(node.digest))
}

fn decode((labels, hash): Pair) -> Option<Node> {
    Some(Node { labels, digest: digest(&hash)? })
}

pub fn select(index: &Index, mask: u64, positions: Option<&[u64]>) -> Option<Vec<u8>> {
    let root = index.root().ok()?;
    let selection = match positions {
        Some(positions) => index.select(mask, positions),
        None => index.first(mask),
    }.ok()?;
    encode(root, selection)
}

pub fn encode(root: Root, selection: Selection) -> Option<Vec<u8>> {
    let hidden: Vec<_> = selection.hidden.into_iter().map(pair).collect();
    serde_json::to_vec(&((root.count, pair(root.node)), selection.positions, hidden)).ok()
}

fn rows(records: Rows) -> Option<Vec<(u64, Record)>> {
    records.into_iter().map(|(pos, labels, hash)| {
        Some((pos, Record { labels, digest: digest(&hash)? }))
    }).collect()
}

fn path(records: Rows, proof: Vec<Pair>) -> Option<(Vec<(u64, Record)>, Vec<Node>)> {
    let hidden = proof.into_iter().map(decode).collect::<Option<Vec<_>>>()?;
    Some((rows(records)?, hidden))
}

pub fn disclose(((count, head), packets): Packets) -> Option<Disclosure> {
    let mut view = Disclosure::new(Root { count, node: decode(head)? }).ok()?;
    for (records, proof) in packets {
        let (shown, hidden) = path(records, proof)?;
        view.include(&shown, &hidden).ok()?;
    }
    Some(view)
}

pub fn narrow(view: &Disclosure, mask: u64, positions: Option<&[u64]>) -> Option<Vec<u8>> {
    let result = match positions {
        Some(positions) => view.select(mask, positions),
        None => view.first(mask),
    };
    match result {
        Ok(selection) => encode(view.root(), selection),
        Err(Error::Withheld { start, len }) => serde_json::to_vec(&[start, len]).ok(),
        Err(_) => None,
    }
}

pub fn advance(view: &mut Disclosure, mask: u64, ((count, head), records, proof): Proof) -> Option<()> {
    let root = Root { count, node: decode(head)? };
    let (shown, hidden) = path(records, proof)?;
    view.advance(root, mask, &shown, &hidden).ok()
}

pub fn revise(view: &Disclosure, ((count, head), edits, totals): Revision) -> Option<Vec<u8>> {
    let parent = Root { count, node: decode(head)? };
    if view.root() != parent { return None; }
    match view.revise(&rows(edits)?, &totals) {
        Ok((root, revised)) => serde_json::to_vec(&((root.count, pair(root.node)), revised)).ok(),
        Err(Error::Withheld { start, len }) => serde_json::to_vec(&[start, len]).ok(),
        Err(_) => None,
    }
}

pub fn select_after(
    view: &Disclosure, ((count, head), edits, totals): Revision, mask: u64, first: bool,
) -> Option<Vec<u8>> {
    let parent = Root { count, node: decode(head)? };
    if view.root() != parent { return None; }
    match view.select_after(&rows(edits)?, &totals, mask, first) {
        Ok(result) => {
            let hidden: Vec<_> = result.proof.hidden.into_iter().map(pair).collect();
            let root = (result.root.count, pair(result.root.node));
            serde_json::to_vec(&(root, result.totals, result.matches, result.proof.positions, hidden)).ok()
        }
        Err(Error::Withheld { start, len }) => serde_json::to_vec(&[start, len]).ok(),
        Err(_) => None,
    }
}

pub fn verify(((count, head), records, proof): Proof, first: Option<u64>) -> Option<u64> {
    let root = Root { count, node: decode(head)? };
    let (shown, hidden) = path(records, proof)?;
    match first {
        Some(mask) => root.verify_first(mask, &shown, &hidden),
        None => root.verify(&shown, &hidden),
    }.ok()
}

pub type Side = ((u64, Pair), Option<Pair>, Vec<Pair>);

pub fn boundary(position: u64, left: Side, right: Side) -> Option<bool> {
    fn side(((count, node), entry, path): Side) -> Option<(Root, Option<Record>, Vec<Node>)> {
        let root = Root { count, node: decode(node)? };
        let record = match entry {
            None => None,
            Some((labels, hash)) => Some(Record { labels, digest: digest(&hash)? }),
        };
        Some((root, record, path.into_iter().map(decode).collect::<Option<_>>()?))
    }
    use itl_engine::evidence::Boundary;
    let (a, x, before) = side(left)?;
    let (b, y, after) = side(right)?;
    Some(a.verify_boundary(
        b, position, Boundary { record: x, hidden: &before }, Boundary { record: y, hidden: &after },
    ).is_ok())
}

use itl_engine::continuity::{Log, Occurrence};

pub type Entries<'a> = Vec<(Occurrence<&'a str>, u64)>;

pub fn append(log: &std::sync::Mutex<Log>, first: usize, rows: Entries<'_>) -> Option<Vec<u8>> {
    fn optional(value: Option<&str>) -> Option<Option<[u8; 32]>> {
        value.map_or(Some(None), |s| digest(s).map(Some))
    }

    let entries = rows.into_iter().map(|(row, labels)| {
        Some((Occurrence {
            receipt: digest(row.receipt)?,
            issuer: digest(row.issuer)?,
            stream: digest(row.stream)?,
            position: row.position,
            parent: optional(row.parent)?,
            resume: optional(row.resume)?,
            observed: optional(row.observed)?,
            complete: row.complete,
        }, labels))
    }).collect::<Option<Vec<_>>>()?;
    let result = log.lock().ok()?.append(first, &entries);
    serde_json::to_vec(&result).ok()
}

pub fn read(log: &std::sync::Mutex<Log>, count: u64, since: u64, mask: u64) -> Option<Vec<u8>> {
    let (root, selection) = {
        let guard = log.lock().ok()?;
        let index = guard.index();
        if count != index.count() { return None; }
        let selection = if since == 0 { index.select(mask, &[]) } else { index.since(since, mask) };
        (index.root().ok()?, selection.ok()?)
    };
    encode(root, selection)
}
