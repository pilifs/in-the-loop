//! Bounded StandardCharsets decoding. The encoder visits each byte position
//! once. A consumed continuation cannot start another scalar. A truncated
//! scalar consumes exactly its valid prefix. Surrogate encodings are one
//! malformed group, as in the selected OpenJDK UTF-8 decoder.
use super::*;

fn between(b: &mut Blaster, v: &Bits, lo: i64, hi: i64) -> Lit {
    let below = b.ult(v, &b.constant(lo, 8));
    let above = b.ult(&b.constant(hi, 8), v);
    b.and(-below, -above)
}

fn write(b: &mut Blaster, out: &mut [Bits], cursor: &mut Bits, enabled: Lit, value: &Bits) {
    if enabled == FALSE { return; }
    if let Some(k) = b.constant_value(cursor) {
        if let Some(cell) = out.get_mut(k as usize) {
            *cell = b.ite_bits(enabled, value, cell);
        }
    } else {
        for (k, cell) in out.iter_mut().enumerate() {
            let at = b.eq(cursor, &b.constant(k as i64, 32));
            let store = b.and(at, enabled);
            *cell = b.ite_bits(store, value, cell);
        }
    }
    *cursor = b.add(cursor, &b.zext(&vec![enabled], 32));
}

fn decode(b: &mut Blaster, bytes: &[Bits], size: &Bits, charset: &str) -> (Bits, Vec<Bits>) {
    let replacement = b.constant(0xfffd, 16);
    let zero = b.constant(0, 8);
    if charset != "UTF_8" || bytes.iter().all(|v| v[7] == FALSE) {
        let cells = bytes.iter().map(|v| {
            let unit = b.zext(v, 16);
            if charset == "US_ASCII" { b.ite_bits(v[7], &replacement, &unit) } else { unit }
        }).collect();
        return (size.clone(), cells);
    }
    let mut cells = vec![b.constant(0, 16); bytes.len()];
    let mut cursor = b.constant(0, 32);
    let mut consumed = vec![FALSE; bytes.len() + 3];
    let active: Vec<_> = (0..bytes.len()).map(|i| b.ult(&b.constant(i as i64, 32), size)).collect();
    for (i, a) in bytes.iter().enumerate() {
        let here = b.and(active[i], -consumed[i]);
        if here == FALSE { continue; }
        let byte = |n| bytes.get(i+n).unwrap_or(&zero);
        let (x, y, z) = (byte(1), byte(2), byte(3));
        let two = between(b, a, 0xc2, 0xdf);
        let three = between(b, a, 0xe0, 0xef);
        let four = between(b, a, 0xf0, 0xf4);
        let mut leader = b.or(two, three);
        leader = b.or(leader, four);
        // Exclude overlong forms and scalars above U+10FFFF on byte two.
        for (lead, lo, hi) in [(0xe0, 0xa0, 0xbf), (0xf0, 0x90, 0xbf), (0xf4, 0x80, 0x8f)] {
            let same = b.eq(a, &b.constant(lead, 8));
            let range = between(b, x, lo, hi);
            let valid = b.or(-same, range);
            leader = b.and(leader, valid);
        }
        let mut prefix = b.and(here, leader);
        let mut complete = [FALSE; 3];
        for (k, (v, last)) in [(x, two), (y, three), (z, four)].into_iter().enumerate() {
            let at = i + k + 1;
            prefix = b.all(&[prefix, v[7], -v[6], active.get(at).copied().unwrap_or(FALSE)]);
            consumed[at] = b.or(consumed[at], prefix);
            complete[k] = b.and(prefix, last);
            prefix = b.and(prefix, -last);
        }
        let mut first = b.ite_bits(a[7], &replacement, &b.zext(a, 16));
        let pair = [&x[..6], &a[..5]].concat();
        first = b.ite_bits(complete[0], &b.zext(&pair, 16), &first);
        let triple = [&y[..6], &x[..6], &a[..4]].concat();
        let surrogate = b.eq(&triple[11..].to_vec(), &b.constant(0x1b, 5));
        let bmp = b.and(complete[1], -surrogate);
        first = b.ite_bits(bmp, &triple, &first);
        let scalar = [&z[..6], &y[..6], &x[..6], &a[..3]].concat();
        let shifted = b.sub(&scalar, &b.constant(0x10000, 21));
        let high = [&shifted[10..20], &b.constant(0xd800 >> 10, 6)[..]].concat();
        let low = [&shifted[..10], &b.constant(0xdc00 >> 10, 6)[..]].concat();
        first = b.ite_bits(complete[2], &high, &first);
        write(b, &mut cells, &mut cursor, here, &first);
        write(b, &mut cells, &mut cursor, complete[2], &low);
    }
    (cursor, cells)
}

impl Engine<'_> {
    pub(super) fn decode_bytes(&mut self, path: &mut Path, object: usize, args: &[Val]) -> Option<Step> {
        let (source, range, charset) = match args {
            [Val::R(a), Val::R(c)] => (*a, None, *c),
            [Val::R(a), Val::I(off), Val::I(len), Val::R(c)] => (*a, Some((off, len)), *c),
            _ => return None,
        };
        let (Some(source), Some(charset)) = (source, charset) else {
            return Some(self.throw_class_only(path, "java/lang/NullPointerException"));
        };
        if path.literals.get(&Literal::Charset("UTF_16")) == Some(&charset) {
            return Some(unsupported("String with StandardCharsets.UTF_16 requires a UTF-16 decoder"));
        }
        let encoding = ["UTF_8", "US_ASCII", "ISO_8859_1"].into_iter()
            .find(|key| path.literals.get(&Literal::Charset(key)) == Some(&charset))?;
        if path.objects[source].unknown || path.objects[source].assumed {
            return Some(unsupported("String decoding needs the actual slice cells"));
        }
        let a = path.objects[source].as_array().filter(|a| a.element == Type::Byte)?;
        let zero = self.b.constant(0, 32);
        let (off, size) = range.unwrap_or((&zero, &a.length));
        let left = self.b.sub(&a.length, off);
        let past = self.b.slt(&left, size);
        let neg = self.b.or(self.b.negative(off), self.b.negative(size));
        let bad = self.b.or(neg, past);
        if self.there_before(path, source) && self.b.constant_value(size) != Some(0) {
            if let Err(stop) = self.reads(path, || "String reads an existing byte slice".into()) { return Some(Err(stop)); }
        }
        if let Err(stop) = self.keeps(path, Some(object), "initializes a pre-existing String") { return Some(Err(stop)); }
        let mut sliced = self.b.shift_cells(&a.cells, off, true, &self.b.constant(0, 8));
        if let Some(n) = self.b.constant_value(size) { sliced.truncate(n.max(0) as usize); }
        let (length, cells) = decode(&mut self.b, &sliced, size, encoding);
        Some(self.branch_exception_or(path, bad, "java/lang/StringIndexOutOfBoundsException", Self::throw_class_only,
            move |engine, valid| {
                valid.objects[object].array = Some(Array { element: Type::Char, length, cells, refs: Vec::new() });
                engine.advance(valid);
            }))
    }
}


#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn decoding_matches_utf16_including_partial_and_malformed_groups() {
        let mut b = Blaster::new();
        for (input, want) in [
            (&b"hi"[..], "hi"), (&[0xf0,0x9f,0x8c,0x8d], "🌍"), (&[0xc3,0xa9], "é"),
            (&[0xed,0xa0,0x80], "�"), (&[0xc0,0x80], "��"), (&[0xe0,0x80,0xb0], "���"),
            (&[0xf0,0x9f,0x8c], "�"), (&[0xe2,0x82,0x41], "�A"), (&[0xe2,0x82,0xac], "€"),
            (&[0x80,0xc3,0xa9,0xe2], "�é�"), (&[0xf4,0x90,0x80,0x80], "����"),
        ] {
            let cells: Vec<_> = input.iter().map(|&v| b.constant(v as i64,8)).collect();
            let size = b.constant(input.len() as i64, 32);
            let (n, out) = decode(&mut b, &cells, &size, "UTF_8");
            let got: Vec<u16> = out.iter().take(b.constant_value(&n).unwrap() as usize)
                .map(|v| b.constant_value(v).unwrap() as u16).collect();
            assert_eq!(got, want.encode_utf16().collect::<Vec<_>>(), "{input:?}");
        }
    }

    #[test]
    fn symbolic_slice_uses_its_own_boundaries_and_correct_standard_charset() {
        let mut b = Blaster::new();
        let cells = [0x41,0xc3,0xa9].map(|v| b.constant(v,8));
        let off = b.fresh(32);
        let len = b.fresh(32);
        let bytes = b.shift_cells(&cells, &off, true, &b.constant(0, 8));
        for (name, from, size, expected) in [("UTF_8",1,2,0xe9), ("UTF_8",1,1,0xfffd),
            ("UTF_8",2,1,0xfffd), ("ISO_8859_1",2,1,0xa9), ("US_ASCII",1,1,0xfffd)] {
            let (n, text) = decode(&mut b, &bytes, &len, name);
            let start = b.eq(&off, &b.constant(from,32));
            let count = b.eq(&len, &b.constant(size,32));
            let one = b.eq(&n, &b.constant(1,32));
            let unit = b.eq(&text[0], &b.constant(expected,16));
            let valid = b.and(one, unit);
            assert_eq!(b.solve_with(&[start,count,-valid]), Some(false), "{name} {from} {size}");
            assert_eq!(b.solve_with(&[start,count,valid]), Some(true));
        }
    }
}
