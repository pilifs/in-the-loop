//! Map canonical commitment spans to the v1 signed exchange wire format.
//! The host checks schema continuity, signer identity and signatures.
use itl_engine::canonical::{self, Value};

fn unsigned(value: Value<'_>) -> bool {
    value.bytes.iter().all(u8::is_ascii_digit)
}

pub fn witness(line: &[u8], next: u64, prior: Option<&str>) -> Option<Vec<u8>> {
    let fields = match canonical::select(line, [
        &[], &["body"], &["signature"], &["body", "event"], &["body", "schema"],
        &["body", "sequence"], &["body", "previous"], &["body", "unixNs"], &["body", "witness"],
        &["body", "event", "page"], &["body", "event", "page", "history"],
        &["body", "event", "page", "inputs"],
    ]) {
        Ok(found) => found,
        // The source reader can handle deeper documents. It must check
        // the entire line independently before exposing any part of it.
        Err(canonical::Error::Depth) => return Some(b"null".to_vec()),
        Err(_) => return Some(br#""encoding""#.to_vec()),
    };
    let [Some(root), Some(body), Some(_), Some(event), Some(schema), Some(seq), Some(prev),
         Some(clock), Some(_), page, history, inputs] = fields else {
        return Some(br#""fields""#.to_vec());
    };
    let linked = match (next, prior, prev.bytes) {
        (0, None, b"null") => true,
        (1.., Some(pin), [b'"', value @ .., b'"']) => value == pin.as_bytes(),
        _ => false,
    };
    if root.members != Some(2) || body.members != Some(6) || !schema.bytes.starts_with(b"\"")
        || !linked || !unsigned(clock) || seq.bytes != next.to_string().as_bytes()
    {
        return Some(br#""sequence""#.to_vec());
    }
    let basis = match (next, page, history, inputs) {
        (0, Some(p), Some(h), Some(i)) => Some((p.span(), h.span(), i.span())),
        _ => None,
    };
    serde_json::to_vec(&(body.span(), basis, event.span())).ok()
}
