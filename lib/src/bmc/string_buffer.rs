//! The JDK StringBuffer operations called by StringWriter, PrintWriter and Appendable.
//! Read and write the real backing byte array for both concrete and bounded symbolic
//! UTF-16 ranges. A compact buffer stays Latin-1 when every possible unit fits in 8 bits.
//! Otherwise reserve UTF-16 storage. The original JDK methods handle the lock and
//! invalidate or reuse the toString cache.

use super::*;
use crate::classfile::MemberRef;

const BUFFER: &str = "java/lang/StringBuffer";
const BASE: &str = "java/lang/AbstractStringBuilder";
const UPPER_COUNT: &str = "<jvmcontract:upperCount>";

struct BufferState {
    storage: usize,
    coder: usize,
    big_endian: bool,
    backing: Array,
    content: Array,
}

impl Engine<'_> {
    fn read_string_buffer(&mut self, path: &mut Path, buffer: usize) -> Option<Result<BufferState, Step>> {
        let obj = &path.objects[buffer];
        if obj.class != BUFFER || obj.assumed || obj.unknown { return None; }
        let big_endian = self.cp.string_buffer_byte_order()?;
        let Val::R(Some(storage)) = *obj.fields.get("value")? else { return None };
        let coder = match obj.fields.get("coder") {
            Some(Val::I(w)) => usize::try_from(self.b.constant_value(w)?).ok()?,
            None => 0,
            _ => return None,
        };
        let count_bits = match obj.fields.get("count") {
            Some(Val::I(w)) => w.clone(),
            None => self.b.constant(0, 32),
            _ => return None,
        };
        let upper_hint = match obj.fields.get(UPPER_COUNT) {
            Some(Val::I(w)) => self.b.constant_value(w).and_then(|v| usize::try_from(v).ok()),
            _ => None,
        };
        let backing = path.objects[storage].as_array()?.clone();
        if coder > 1 || backing.element != Type::Byte || self.b.constant_value(&backing.length)? != backing.cells.len() as i64 {
            return None;
        }
        let width = 1 << coder;
        let capacity = backing.cells.len() / width;
        if capacity > strings::MOST_BUILDER_CONTENT { return None; }
        let max_units = if let Some(exact) = self.b.constant_value(&count_bits) {
            let exact = usize::try_from(exact).ok()?;
            if exact > capacity { return None; }
            exact
        } else {
            upper_hint.filter(|&u| u <= capacity).unwrap_or(capacity)
        };
        if self.there_before(path, buffer) || self.there_before(path, storage) {
            if let Err(stop) = self.reads(path, || "reads the StringBuffer and its backing bytes".into()) {
                return Some(Err(Err(stop)));
            }
        }
        let cells = backing.cells[..max_units * width].chunks_exact(width).map(|bytes| {
            if width == 1 { return self.b.zext(&bytes[0], 16); }
            let [lo, hi] = if big_endian { [&bytes[1], &bytes[0]] } else { [&bytes[0], &bytes[1]] };
            [lo.as_slice(), hi.as_slice()].concat()
        }).collect();
        let content = Array { element: Type::Char, length: count_bits, cells, refs: Vec::new() };
        Some(Ok(BufferState { storage, coder, big_endian, backing, content }))
    }

    pub(super) fn string_buffer_units(&mut self, path: &mut Path, buffer: usize) -> Option<Result<Array, Step>> {
        Some(self.read_string_buffer(path, buffer)?.map(|state| state.content))
    }

    fn write_string_buffer(&mut self, path: &mut Path, buffer: usize, state: BufferState, joined: Array) -> Step {
        if joined.cells.len() > strings::MOST_BUILDER_CONTENT {
            return unsupported(format!("a StringBuffer of more than {} code units", strings::MOST_BUILDER_CONTENT));
        }
        let ff = self.b.constant(0xff, 16);
        let needs_utf16 = state.coder == 1 || joined.cells.iter().any(|u| self.b.ult(&ff, u) != FALSE);
        let new_coder = usize::from(needs_utf16);
        let old_width = 1 << state.coder;
        let old_capacity = state.backing.cells.len() / old_width;
        let new_width = 1 << new_coder;
        let needed_units = joined.cells.len();
        let needed_bytes = needed_units * new_width;
        let mut data = state.backing;
        self.keeps(path, Some(buffer), "appends to a StringBuffer")?;
        let dest = if new_coder != state.coder || needed_units > old_capacity {
            // Growth is in characters. Inflation alone doubles the byte width, not the capacity.
            let cap_units = if needed_units > old_capacity {
                needed_units.max(2 * old_capacity + 2)
            } else {
                old_capacity
            };
            let bytes = cap_units * new_width;
            data.length = self.b.constant(bytes as i64, 32);
            self.new_array_cells(path, &data.length)?;
            data.cells = vec![self.b.constant(0, 8); bytes];
            let fresh = self.alloc(path, "[B");
            path.objects[buffer].fields.insert("value".into(), Val::R(Some(fresh)));
            fresh
        } else {
            self.keeps(path, Some(state.storage), "writes the StringBuffer backing array")?;
            let zero8 = self.b.constant(0, 8);
            for cell in &mut data.cells[needed_bytes..] {
                *cell = zero8.clone();
            }
            state.storage
        };
        let zero16 = self.b.constant(0, 16);
        for (i, (raw, cells)) in joined.cells.iter().zip(data.cells[..needed_bytes].chunks_exact_mut(new_width)).enumerate() {
            let live = self.b.ult(&self.b.constant(i as i64, 32), &joined.length);
            let unit = self.b.ite_bits(live, raw, &zero16);
            if new_width == 1 {
                cells[0] = self.b.trunc(&unit, 8);
            } else {
                let lo = unit[..8].to_vec();
                let hi = unit[8..16].to_vec();
                let [b0, b1] = if state.big_endian { [hi, lo] } else { [lo, hi] };
                cells[0] = b0;
                cells[1] = b1;
            }
        }
        path.objects[dest].array = Some(data);
        if new_coder != state.coder {
            path.objects[buffer].fields.insert("coder".into(), Val::I(self.b.constant(new_coder as i64, 32)));
        }
        path.objects[buffer].fields.insert("count".into(), Val::I(joined.length));
        path.objects[buffer].fields.insert(UPPER_COUNT.into(), Val::I(self.b.constant(needed_units as i64, 32)));
        self.push(path, Val::R(Some(buffer)));
        self.advance(path);
        Ok(None)
    }

    pub(super) fn string_buffer_copy(&mut self, path: &mut Path, o: usize, m: &MemberRef, args: &[Val]) -> Option<Step> {
        let (owner, name, desc) = (m.owner.as_str(), m.name.as_str(), m.descriptor.as_str());
        if (owner, name, desc) == (STRING, "<init>", "(Ljava/lang/AbstractStringBuilder;Ljava/lang/Void;)V") {
            let [Val::R(Some(b)), Val::R(None)] = args else { return None };
            let state = match self.read_string_buffer(path, *b)? {
                Ok(state) => state,
                Err(step) => return Some(step),
            };
            if let Err(stop) = self.keeps(path, Some(o), "initializes a String from a StringBuffer") {
                return Some(Err(stop));
            }
            path.objects[o].array = Some(state.content);
            self.advance(path);
            return Some(Ok(None));
        }
        if owner != BASE || path.objects[o].class != BUFFER { return None; }
        match (name, desc, args) {
            ("charAt", "(I)C", [Val::I(index)]) => {
                let state = match self.read_string_buffer(path, o)? {
                    Ok(state) => state,
                    Err(step) => return Some(step),
                };
                let inside = self.b.ult(index, &state.content.length);
                let unit = self.unit_at(&state.content, index);
                let value = self.b.zext(&unit, 32);
                Some(self.branch_throw(path, -inside, "java/lang/StringIndexOutOfBoundsException", Val::I(value)))
            }
            ("substring", "(II)Ljava/lang/String;", [Val::I(begin), Val::I(end)]) => {
                let state = match self.read_string_buffer(path, o)? {
                    Ok(state) => state,
                    Err(step) => return Some(step),
                };
                let bad = self.bad_range(begin, end, &state.content.length);
                let value = self.range(path, &state.content, begin, end, None);
                Some(self.branch_throw(path, bad, "java/lang/StringIndexOutOfBoundsException", value))
            }
            ("append", "(Ljava/lang/String;)Ljava/lang/AbstractStringBuilder;"
                | "(Ljava/lang/CharSequence;)Ljava/lang/AbstractStringBuilder;"
                | "(Ljava/lang/StringBuffer;)Ljava/lang/AbstractStringBuilder;"
                | "(Ljava/lang/AbstractStringBuilder;)Ljava/lang/AbstractStringBuilder;", [Val::R(source)]) => {
                let piece = match self.char_sequence_units(path, *source, (BUFFER, name, desc))? {
                    Ok(t) => t,
                    Err(step) => return Some(step),
                };
                let state = match self.read_string_buffer(path, o)? {
                    Ok(state) => state,
                    Err(step) => return Some(step),
                };
                let joined = self.joined(&state.content, &piece);
                Some(self.write_string_buffer(path, o, state, joined))
            }
            ("append", "(Ljava/lang/CharSequence;II)Ljava/lang/AbstractStringBuilder;", [Val::R(source), Val::I(begin), Val::I(end)]) => {
                let text = match self.char_sequence_units(path, *source, (BUFFER, name, desc))? {
                    Ok(t) => t,
                    Err(step) => return Some(step),
                };
                let state = match self.read_string_buffer(path, o)? {
                    Ok(state) => state,
                    Err(step) => return Some(step),
                };
                let invalid = self.bad_range(begin, end, &text.length);
                if invalid == TRUE {
                    return Some(self.raise(path, "java/lang/IndexOutOfBoundsException"));
                }
                let slice = self.sliced_units(&text, begin, end);
                if state.content.cells.len() + slice.cells.len() > strings::MOST_BUILDER_CONTENT {
                    return Some(unsupported(format!("a StringBuffer of more than {} code units", strings::MOST_BUILDER_CONTENT)));
                }
                let joined = self.joined(&state.content, &slice);
                if invalid == FALSE {
                    return Some(self.write_string_buffer(path, o, state, joined));
                }
                let mut err: Option<Stop> = None;
                let step = self.branch_throw_or(path, invalid, "java/lang/IndexOutOfBoundsException", |engine, p| {
                    if let Err(stop) = engine.write_string_buffer(p, o, state, joined) {
                        err = Some(stop);
                    }
                });
                Some(match err {
                    Some(stop) => Err(stop),
                    None => step,
                })
            }
            ("append", "(C)Ljava/lang/AbstractStringBuilder;", [Val::I(ch)]) => {
                let state = match self.read_string_buffer(path, o)? {
                    Ok(state) => state,
                    Err(step) => return Some(step),
                };
                let piece = Array { element: Type::Char, length: self.b.constant(1, 32), cells: vec![self.b.trunc(ch, 16)], refs: Vec::new() };
                let joined = self.joined(&state.content, &piece);
                Some(self.write_string_buffer(path, o, state, joined))
            }
            ("append", "(I)Ljava/lang/AbstractStringBuilder;" | "(J)Ljava/lang/AbstractStringBuilder;", [Val::I(w) | Val::J(w)]) => {
                let state = match self.read_string_buffer(path, o)? {
                    Ok(state) => state,
                    Err(step) => return Some(step),
                };
                let (length, cells) = self.decimal(w);
                let piece = Array { element: Type::Char, length, cells, refs: Vec::new() };
                let joined = self.joined(&state.content, &piece);
                Some(self.write_string_buffer(path, o, state, joined))
            }
            ("append", "([CII)Ljava/lang/AbstractStringBuilder;", [Val::R(chars), Val::I(start), Val::I(count)]) => {
                let Some(chars) = *chars else {
                    return Some(self.raise(path, "java/lang/NullPointerException"));
                };
                let array = path.objects[chars].as_array()?.clone();
                if array.element != Type::Char { return None; }
                if self.there_before(path, chars) {
                    if let Err(e) = self.reads(path, || "reads a character array slice".into()) {
                        return Some(Err(e));
                    }
                }
                let state = match self.read_string_buffer(path, o)? {
                    Ok(state) => state,
                    Err(step) => return Some(step),
                };
                let neg_start = self.b.negative(start);
                let neg_count = self.b.negative(count);
                let max_count = self.b.sub(&array.length, start);
                let over = self.b.slt(&max_count, count);
                let neg_either = self.b.or(neg_start, neg_count);
                let invalid = self.b.or(neg_either, over);
                if invalid == TRUE {
                    return Some(self.raise(path, "java/lang/IndexOutOfBoundsException"));
                }
                let end = self.b.add(start, count);
                let slice = self.sliced_units(&array, start, &end);
                if state.content.cells.len() + slice.cells.len() > strings::MOST_BUILDER_CONTENT {
                    return Some(unsupported(format!("a StringBuffer of more than {} code units", strings::MOST_BUILDER_CONTENT)));
                }
                let joined = self.joined(&state.content, &slice);
                if invalid == FALSE {
                    return Some(self.write_string_buffer(path, o, state, joined));
                }
                let mut err: Option<Stop> = None;
                let step = self.branch_throw_or(path, invalid, "java/lang/IndexOutOfBoundsException", |engine, p| {
                    if let Err(stop) = engine.write_string_buffer(p, o, state, joined) {
                        err = Some(stop);
                    }
                });
                Some(match err {
                    Some(stop) => Err(stop),
                    None => step,
                })
            }
            _ => None,
        }
    }
}
