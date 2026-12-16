//! Wire adapter for canonical lowercase application commitments. Keep
//! presentation, policy meanings and signer identity outside the index.
use itl_engine::evidence::{Index, Node, Record, Root};
use super::digest;

pub type Pair = (u64, String);
pub type Proof = ((u64, Pair), Vec<(u64, u64, String)>, Vec<Pair>);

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

pub fn select(index: &Index, mask: u64, positions: &[u64]) -> Option<Vec<u8>> {
    let root = index.root().ok()?;
    let selection = index.select(mask, positions).ok()?;
    let hidden: Vec<_> = selection.hidden.into_iter().map(pair).collect();
    serde_json::to_vec(&((root.count, pair(root.node)), selection.positions, hidden)).ok()
}

pub fn verify(((count, head), records, proof): Proof) -> Option<u64> {
    let root = Root { count, node: decode(head)? };
    let shown = records.into_iter().map(|(pos, labels, hash)| {
        Some((pos, Record { labels, digest: digest(&hash)? }))
    }).collect::<Option<Vec<_>>>()?;
    let hidden = proof.into_iter().map(decode).collect::<Option<Vec<_>>>()?;
    root.verify(&shown, &hidden).ok()
}
