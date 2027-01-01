//! Borrow selected values from the compact, sorted, ASCII JSON used in
//! review commitments. Validate the entire input, including unselected
//! siblings and the spelling of each number. Nothing is normalized.
//!
//! Object keys are ordered by Unicode code point. Strings use lowercase
//! UTF-16 escapes outside printable ASCII, with short escapes where
//! available. Integers are arbitrary precision, floats use the shortest
//! round-tripping binary64 spelling with the Python exponent convention.
//! This encoding distinguishes 1, 1.0 and true. It is not RFC 8785.

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    Invalid,
    Depth,
    TooManyPaths,
}

/// One intact value. Both offsets refer to the input of [select].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Value<'a> {
    pub bytes: &'a [u8],
    pub start: usize,
    /// Number of distinct fields for an object, None for other values.
    pub members: Option<usize>,
}

impl Value<'_> {
    pub fn span(self) -> (usize, usize) {
        (self.start, self.start + self.bytes.len())
    }
}

/// Check one document and return exact spans for up to 64 paths through
/// objects. An empty path selects the root. Missing fields and paths
/// through arrays or scalars give None, distinct from a JSON null.
/// Bounds nesting at 128 containers. No per-element storage or callbacks.
pub fn select<'a, const N: usize>(
    input: &'a [u8], paths: [&[&str]; N],
) -> Result<[Option<Value<'a>>; N], Error> {
    if N > 64 {
        return Err(Error::TooManyPaths);
    }
    let mut scan = Scan { input, at: 0, paths, found: [None; N] };
    scan.value(0, 1u64.checked_shl(N as u32).unwrap_or(0).wrapping_sub(1))?;
    if scan.at != input.len() {
        return Err(Error::Invalid);
    }
    Ok(scan.found)
}

struct Scan<'a, 'p, const N: usize> {
    input: &'a [u8],
    at: usize,
    paths: [&'p [&'p str]; N],
    found: [Option<Value<'a>>; N],
}

use Error::Invalid;

// Only visit paths still reachable through the current enclosing objects.
fn bits(mut mask: u64) -> impl Iterator<Item = usize> {
    std::iter::from_fn(move || {
        if mask == 0 {
            return None;
        }
        let index = mask.trailing_zeros() as usize;
        mask &= mask - 1;
        Some(index)
    })
}

impl<'a, const N: usize> Scan<'a, '_, N> {
    fn take(&mut self, byte: u8) -> bool {
        if self.input.get(self.at) != Some(&byte) {
            return false;
        }
        self.at += 1;
        true
    }

    fn value(&mut self, depth: usize, active: u64) -> Result<(), Error> {
        let start = self.at;
        let mut members = None;
        match self.input.get(start).ok_or(Invalid)? {
            b'{' | b'[' if depth == 128 => return Err(Error::Depth),
            b'{' => {
                self.at += 1;
                let mut count = 0;
                if !self.take(b'}') {
                    let mut last: Option<Key> = None;
                    loop {
                        let name = self.string()?;
                        if last.is_some_and(|key| !key.before(name)) || !self.take(b':') {
                            return Err(Invalid);
                        }
                        last = Some(name);
                        let mut matched = 0;
                        for i in bits(active) {
                            if self.paths[i].get(depth).is_some_and(|field| name.matches(field)) {
                                matched |= 1 << i;
                            }
                        }
                        self.value(depth + 1, matched)?;
                        count += 1;
                        if !self.take(b',') {
                            break;
                        }
                    }
                    self.take(b'}').then_some(()).ok_or(Invalid)?;
                }
                members = Some(count);
            }
            b'[' => {
                self.at += 1;
                if !self.take(b']') {
                    loop {
                        self.value(depth + 1, 0)?;
                        if !self.take(b',') {
                            break;
                        }
                    }
                    self.take(b']').then_some(()).ok_or(Invalid)?;
                }
            }
            b'"' => { self.string()?; }
            b'-' | b'0'..=b'9' => self.number()?,
            b't' if self.input[start..].starts_with(b"true") => self.at += 4,
            b'f' if self.input[start..].starts_with(b"false") => self.at += 5,
            b'n' if self.input[start..].starts_with(b"null") => self.at += 4,
            _ => return Err(Invalid),
        }
        for i in bits(active) {
            if self.paths[i].len() == depth {
                self.found[i] = Some(Value { start, bytes: &self.input[start..self.at], members });
            }
        }
        Ok(())
    }

    fn string(&mut self) -> Result<Key<'a>, Error> {
        if !self.take(b'"') {
            return Err(Invalid);
        }
        let start = self.at;
        let mut plain = true;
        loop {
            match self.input.get(self.at) {
                Some(b'"') => {
                    let bytes = &self.input[start..self.at];
                    self.at += 1;
                    return Ok(Key { bytes, plain });
                }
                Some(b'\\') => {
                    plain = false;
                    self.at += 1;
                    escape(self.input, &mut self.at).ok_or(Invalid)?;
                }
                Some(32..=126) => self.at += 1,
                _ => return Err(Invalid),
            }
        }
    }

    fn number(&mut self) -> Result<(), Error> {
        let start = self.at;
        let negative = self.take(b'-');
        let zero = self.take(b'0');
        if !zero {
            let first = self.at;
            while self.input.get(self.at).is_some_and(u8::is_ascii_digit) {
                self.at += 1;
            }
            if self.at == first {
                return Err(Invalid);
            }
        }
        if !matches!(self.input.get(self.at), Some(b'.' | b'e')) {
            return if negative && zero { Err(Invalid) } else { Ok(()) };
        }
        while matches!(self.input.get(self.at), Some(b'0'..=b'9' | b'.' | b'e' | b'+' | b'-')) {
            self.at += 1;
        }
        float(&self.input[start..self.at]).then_some(()).ok_or(Invalid)
    }
}

fn escape(input: &[u8], at: &mut usize) -> Option<u16> {
    let kind = *input.get(*at)?;
    *at += 1;
    Some(match kind {
        b'"' | b'\\' => u16::from(kind),
        b'b' => 8,
        b't' => 9,
        b'n' => 10,
        b'f' => 12,
        b'r' => 13,
        b'u' => {
            let mut unit = 0;
            for &c in input.get(*at..*at + 4)? {
                unit = unit << 4 | u16::from(match c {
                    b'0'..=b'9' => c - b'0',
                    b'a'..=b'f' => c - b'a' + 10,
                    _ => return None,
                });
            }
            *at += 4;
            if matches!(unit, 8..=10 | 12 | 13 | 32..=126) {
                return None;
            }
            unit
        }
        _ => return None,
    })
}

#[derive(Clone, Copy)]
struct Key<'a> {
    bytes: &'a [u8],
    plain: bool,
}

impl Key<'_> {
    // Decode escapes only when key ordering or selection needs them.
    // An unpaired surrogate compares as its own code point in this format.
    fn points(&self) -> impl Iterator<Item = u32> + '_ {
        let mut i = 0;
        let units = std::iter::from_fn(move || {
            let c = *self.bytes.get(i)?;
            i += 1;
            if c == b'\\' { escape(self.bytes, &mut i) } else { Some(c.into()) }
        });
        char::decode_utf16(units).map(|c| c.map_or_else(|e| e.unpaired_surrogate() as u32, u32::from))
    }

    fn before(self, other: Self) -> bool {
        if self.plain && other.plain {
            self.bytes < other.bytes
        } else {
            self.points().lt(other.points())
        }
    }

    fn matches(self, expected: &str) -> bool {
        if self.plain {
            self.bytes == expected.as_bytes()
        } else {
            self.points().eq(expected.chars().map(u32::from))
        }
    }
}

fn float(raw: &[u8]) -> bool {
    // The longest finite binary64 representation fits in 24 bytes.
    if raw.len() > 24 {
        return false;
    }
    let Some(n) = std::str::from_utf8(raw).ok().and_then(|s| s.parse::<f64>().ok()) else {
        return false;
    };
    if !n.is_finite() {
        return false;
    }
    let mut buf = [0; 32];
    let mut out = &mut buf[..];
    if serde_json::to_writer(&mut out, &n).is_err() {
        return false;
    }
    let len = 32 - out.len();
    let text = &buf[..len];
    // The pinned serializer and Python use the same shortest digits.
    // The former prints exponent -5 in fixed notation, and uses one
    // digit for exponents -6 through -9. Check the wire spelling directly.
    let skip = usize::from(n.is_sign_negative());
    if let Some(digits) = text[skip..].strip_prefix(b"0.0000") {
        let Some((&first, rest)) = digits.split_first() else { return false };
        let Some(mantissa) = raw[skip..].strip_suffix(b"e-05") else { return false };
        return mantissa.first() == Some(&first) && if rest.is_empty() {
            mantissa.len() == 1
        } else {
            mantissa[1..].strip_prefix(b".") == Some(rest)
        };
    }
    if let [head @ .., b'e', b'-', digit] = text {
        return raw.strip_prefix(head).is_some_and(|suffix| suffix == [b'e', b'-', b'0', *digit]);
    }
    raw == text
}
