//! The ordered checks and prefix writes of System.arraycopy on bounded arrays.

use super::*;

pub(super) fn is_call(owner: &str, name: &str, descriptor: &str) -> bool {
    (owner, name, descriptor) == ("java/lang/System", "arraycopy", "(Ljava/lang/Object;ILjava/lang/Object;II)V")
}

#[cfg(test)]
mod tests {
    use super::*;
    use super::super::tests::{harness, run};

    #[test]
    fn symbolic_reference_ranges_keep_only_the_compatible_prefix() {
        // Every combination of the two offsets and a length of one or two.
        // The array itself in the middle slot cannot be stored into String[].
        for (bad_control, expected) in [(false,Verdict::Verified),(true,Verdict::Violation)] {
            let cp = harness("(III)V", |c,w,fail| {
                let object = w.pool.class("java/lang/Object");
                let string = w.pool.class("java/lang/String");
                let store = w.pool.class("java/lang/ArrayStoreException");
                let copy = w.pool.method_ref("java/lang/System","arraycopy","(Ljava/lang/Object;ILjava/lang/Object;II)V");
                c.iconst(3); c.op_u16(0xbd,object); c.store(Kind::Ref,3);
                c.iconst(3); c.op_u16(0xbd,string); c.store(Kind::Ref,4);
                let value = w.pool.string("ok");
                for i in 0..3 {
                    c.load(Kind::Ref,3); c.iconst(i);
                    if i==1 { c.load(Kind::Ref,3); } else { c.ldc(value); }
                    c.op(0x53);
                }
                for i in 0..3 {
                    c.load(Kind::Int,i); c.iconst(1); c.op(0x7e); c.store(Kind::Int,i);
                }
                let (start,end,caught,done,empty)=(c.label(),c.label(),c.label(),c.label(),c.label());
                c.bind(start);
                c.load(Kind::Ref,3); c.load(Kind::Int,0);
                c.load(Kind::Ref,4); c.load(Kind::Int,1);
                c.load(Kind::Int,2); c.iconst(1); c.op(0x60);
                c.op_u16(0xb8,copy);
                c.bind(end);
                c.load(Kind::Int,0); c.if_zero(Cond::Ne,fail);
                c.load(Kind::Int,2); c.if_zero(Cond::Ne,fail);
                c.goto(done);
                c.bind(caught); c.op(0x57);
                c.load(Kind::Int,0); c.if_zero(Cond::Ne,empty);
                c.load(Kind::Int,2); c.if_zero(Cond::Eq,fail);
                c.bind(done);
                c.load(Kind::Ref,4); c.load(Kind::Int,1); c.op(0x32); c.ldc(value); c.if_acmpne(fail);
                c.bind(empty);
                c.load(Kind::Ref,4); c.load(Kind::Int,1); c.load(Kind::Int,0); c.iconst(1); c.op(0x82); c.op(0x60); c.op(0x32);
                if bad_control { c.if_null(fail); } else { c.if_nonnull(fail); }
                c.handler(start,end,caught,Some(store));
            });
            let outcome = run(&cp);
            assert_eq!(outcome.verdict,expected,"{:?}",outcome.problem);
        }
    }

    #[test]
    fn bounds_and_component_checks_precede_only_the_writes_the_jvm_has_not_made() {
        let cp = harness("()V", |code, w, fail| {
            let object = w.pool.class("java/lang/Object");
            let string = w.pool.class("java/lang/String");
            let store = w.pool.class("java/lang/ArrayStoreException");
            let copy = w.pool.method_ref("java/lang/System", "arraycopy", "(Ljava/lang/Object;ILjava/lang/Object;II)V");
            let boxed = w.pool.method_ref("java/lang/Integer", "valueOf", "(I)Ljava/lang/Integer;");
            let a = w.pool.string("A");
            code.iconst(2); code.op_u16(0xbd, object); code.store(Kind::Ref, 0);
            code.iconst(2); code.op_u16(0xbd, string); code.store(Kind::Ref, 1);
            code.load(Kind::Ref, 0); code.iconst(0); code.ldc(a); code.op(0x53);
            code.load(Kind::Ref, 0); code.iconst(1); code.iconst(1); code.op_u16(0xb8, boxed); code.op(0x53);
            let (start, end, caught) = (code.label(), code.label(), code.label());
            code.bind(start);
            code.load(Kind::Ref, 0); code.iconst(0); code.load(Kind::Ref, 1); code.iconst(0); code.iconst(2);
            code.op_u16(0xb8, copy);
            code.bind(end); code.goto(fail);
            code.bind(caught); code.op(0x57);
            code.load(Kind::Ref, 1); code.iconst(0); code.op(0x32); code.ldc(a); code.if_acmpne(fail);
            code.load(Kind::Ref, 1); code.iconst(1); code.op(0x32); code.if_nonnull(fail);
            code.handler(start,end,caught,Some(store));
        });
        assert_eq!(run(&cp).verdict, Verdict::Verified);
    }
}

impl Engine<'_> {
    /// Only the pinned public put overloads reach this helper, after their original
    /// identity, read-only, cursor and bounds checks. They update the cursors on return.
    pub(super) fn heap_byte_buffer_copy(&mut self, path: &mut Path, start: usize) -> Step {
        let args = &path.frames.last().expect("a frame").stack[start..];
        let [Val::R(Some(dst)), Val::I(dst_pos), Val::R(Some(src)), Val::I(src_pos), Val::I(len)] = args else {
            return unsupported("heap ByteBuffer transfer requires two bound buffers");
        };
        let backing = |o: usize| {
            let b = &path.objects[o];
            if b.assumed || b.unknown || b.given || !matches!(b.fields.get("segment"), None | Some(Val::R(None))) {
                return None;
            }
            let Some(Val::R(Some(array))) = b.fields.get("hb") else { return None };
            let offset = match b.fields.get("offset") {
                None => 0,
                Some(Val::I(offset)) => self.b.constant_value(offset)?,
                _ => return None,
            };
            let data = path.objects[*array].as_array()?;
            (data.element == Type::Byte && !path.objects[*array].assumed && offset >= 0)
                .then_some((*array, offset, data.cells.len(), data.length.clone()))
        };
        if path.objects[*dst].class != "java/nio/HeapByteBuffer"
            || !matches!(path.objects[*src].class.as_str(), "java/nio/HeapByteBuffer" | "java/nio/HeapByteBufferR") {
            return unsupported("ByteBuffer transfer requires ordinary heap storage");
        }
        let (Some((src, src_base, src_cap, src_len)), Some((dst, dst_base, dst_cap, dst_len))) =
            (backing(*src), backing(*dst)) else { return unsupported("unbound heap ByteBuffer storage or session") };
        // Split on the public call's stack. A resumed path must still have buffer arguments.
        let symbolic = [(3, src_pos, src_cap), (1, dst_pos, dst_cap), (4, len, src_cap.min(dst_cap))]
            .into_iter().find(|(_, value, _)| self.b.constant_value(value).is_none())
            .map(|(slot, value, cap)| (start + slot, value.clone(), cap + 1));
        if let Some((slot, value, limit)) = symbolic {
            return self.split_index(path, value, slot, limit);
        }
        let from = src_base + self.b.constant_value(src_pos).unwrap();
        let into = dst_base + self.b.constant_value(dst_pos).unwrap();
        let count = self.b.constant_value(len).unwrap();
        if from < 0 || into < 0 || count < 0 || from + count > src_cap as i64 || into + count > dst_cap as i64 {
            return unsupported("heap ByteBuffer range outside the bound backing arrays");
        }
        let end_src = self.b.constant(from + count, 32);
        let end_dst = self.b.constant(into + count, 32);
        let short_src = self.b.ult(&src_len, &end_src);
        let short_dst = self.b.ult(&dst_len, &end_dst);
        let outside = self.b.or(short_src, short_dst);
        if !matches!(self.sides(path, outside)?, Sides::Else) {
            return unsupported("heap ByteBuffer transfer lacks valid backing-array ranges");
        }
        // Arraycopy can now finish in this instruction. Its snapshot handles overlap
        // and its ordinary read/write checks keep the caller's mutable-heap boundary.
        if outside != FALSE { path.cond.push(-outside); }
        let frame = path.frames.last_mut().expect("a frame");
        frame.stack.truncate(start);
        frame.stack.extend([Val::R(Some(src)), Val::I(self.b.constant(from,32)), Val::R(Some(dst)),
                            Val::I(self.b.constant(into,32)), Val::I(self.b.constant(count,32))]);
        self.array_copy(path)
    }

    pub(super) fn array_copy(&mut self, path: &mut Path) -> Step {
        for depth in [4, 2] {
            if let Some(step) = self.concrete_ref(path, depth) { return step; }
        }
        let stack = &path.frames.last().expect("a frame").stack;
        let start = stack.len().checked_sub(5).ok_or_else(|| Stop::Unsupported("arraycopy arguments".into()))?;
        let [Val::R(src), Val::I(src_pos), Val::R(dst), Val::I(dst_pos), Val::I(len)] = &stack[start..] else {
            return unsupported("invalid arraycopy arguments");
        };
        let (src_pos, dst_pos, len) = (src_pos.clone(), dst_pos.clone(), len.clone());
        let (Some(src), Some(dst)) = (*src, *dst) else { return self.raise(path, "java/lang/NullPointerException") };
        if path.objects[src].assumed || path.objects[dst].assumed {
            return unsupported("arraycopy with an unknown runtime array type");
        }
        if !path.objects[src].is_array() || !path.objects[dst].is_array() {
            return self.raise(path, "java/lang/ArrayStoreException");
        }
        if path.objects[src].is_large() || path.objects[dst].is_large() {
            return self.large_copy(path, (src, src_pos), (dst, dst_pos), len);
        }
        for o in [src, dst] {
            if path.objects[o].unknown {
                if !path.loose { return unsupported("arraycopy needs a loop summary for unknown cells"); }
                // Reify exactly the loose reader's cells. Repeated reads of a named
                // content use the same tie. A fresh cell never supplies a proof of
                // a particular value. Keep the path loose for witness qualification.
                let array = path.objects[o].array.as_ref().unwrap();
                if holds_references(&array.element) { return unsupported("summarized reference copy"); }
                let (width, count) = (cell_width(&array.element), array.cells.len());
                let mut cells = Vec::with_capacity(count);
                for i in 0..count {
                    let index = self.b.constant(i as i64, 32);
                    cells.push(self.loose_read(path, o, &index, width));
                }
                let object = &mut path.objects[o];
                object.array.as_mut().unwrap().cells = cells;
                object.unknown = false;
                object.content = None;
            }
        }
        let source = path.objects[src].as_array().unwrap();
        let dest = path.objects[dst].as_array().unwrap();
        if source.element != dest.element && !(holds_references(&source.element) && holds_references(&dest.element)) {
            return self.throw_class_only(path, "java/lang/ArrayStoreException");
        }
        if [&src_pos, &dst_pos, &len].iter().any(|v| self.b.constant_value(v).is_none()) {
            return self.symbolic_copy(path, src, dst, &src_pos, &dst_pos, &len);
        }
        let src_capacity = source.refs.len().max(source.cells.len());
        let dst_capacity = dest.refs.len().max(dest.cells.len());
        let source_index = self.b.constant_value(&src_pos).expect("concrete index");
        let dest_index = self.b.constant_value(&dst_pos).expect("concrete index");
        let length = self.b.constant_value(&len).expect("concrete length");
        if source_index < 0 || dest_index < 0 || length < 0 || source_index + length > src_capacity as i64 || dest_index + length > dst_capacity as i64 {
            return self.raise(path, "java/lang/ArrayIndexOutOfBoundsException");
        }
        let end_src = self.b.constant(source_index + length, 32);
        let end_dst = self.b.constant(dest_index + length, 32);
        let short_src = self.b.ult(&source.length, &end_src);
        let short_dst = self.b.ult(&dest.length, &end_dst);
        let outside = self.b.or(short_src, short_dst);
        if outside != FALSE && !path.cond.contains(&-outside) {
            // Leave all arguments in place. A valid path re-enters after recording its bounds check.
            return self.branch_throw_or(path, outside, "java/lang/ArrayIndexOutOfBoundsException", |_, valid| valid.resumed = true);
        }
        let (from, into, count) = (source_index as usize, dest_index as usize, length as usize);
        let mut copied = count;
        if holds_references(&source.element) {
            let target = class_of(&dest.element);
            for (i, cell) in source.refs[from..from + count].iter().enumerate() {
                let options = cell.options().expect("a reference array");
                let mut compatible = false;
                let mut incompatible = false;
                for (_, object) in options {
                    if let Some(o) = object.filter(|o| !path.objects[*o].is_instance(self.cp, &target)) {
                        if path.objects[o].assumed { return self.of_unknown_class(path, o, "an arraycopy component check"); }
                        incompatible = true;
                    } else {
                        compatible = true;
                    }
                }
                if incompatible && compatible {
                    let Val::C(choice) = cell else { unreachable!("mixed reference types require a choice") };
                    return self.split_choice(path, &choice.clone());
                }
                if incompatible {
                    copied = i;
                    break;
                }
            }
        }
        if count != 0 && self.there_before(path, src) {
            self.reads(path, || "arraycopy reads an array that existed before the call".into())?;
        }
        if copied != 0 {
            self.keeps(path, Some(dst), "arraycopy writes a destination that existed before the call")?;
            if holds_references(&source.element) {
                let values = source.refs[from..from + copied].to_vec();
                path.objects[dst].array.as_mut().unwrap().refs[into..into + copied].clone_from_slice(&values);
            } else {
                let values = source.cells[from..from + copied].to_vec();
                path.objects[dst].array.as_mut().unwrap().cells[into..into + copied].clone_from_slice(&values);
            }
        }
        path.frames.last_mut().expect("a frame").stack.truncate(start);
        if copied != count { return self.raise(path, "java/lang/ArrayStoreException"); }
        self.advance(path);
        Ok(None)
    }

    /// A copy from or into an array of which the engine has no cells ([`Engine::new_large_array`]). Its ranges are checked like
    /// any copy's. What it writes into such an array, and what it takes from one, is as far known as what that holds is
    /// ([`fills`]).
    fn large_copy(&mut self, path: &mut Path, (src, from): (usize, Bits), (dst, into): (usize, Bits), n: Bits) -> Step {
        let array = |o: usize| path.objects[o].array.as_ref().expect("an array");
        let (source, dest) = (array(src), array(dst));
        if source.element != dest.element {
            return self.throw_class_only(path, "java/lang/ArrayStoreException");
        }
        let (element, lengths) = (dest.element.clone(), [source.length.clone(), dest.length.clone()]);
        let mut outside = self.b.negative(&n);
        for (length, at) in lengths.iter().zip([&from, &into]) {
            let negative = self.b.negative(at);
            // A length and a count that is not negative differ by no more than an int holds.
            let room = self.b.sub(length, &n);
            let short = self.b.slt(&room, at);
            let beyond = self.b.or(negative, short);
            outside = self.b.or(outside, beyond);
        }
        if outside != FALSE && !path.cond.contains(&-outside) {
            return self.branch_throw_or(path, outside, "java/lang/ArrayIndexOutOfBoundsException", |_, valid| valid.resumed = true);
        }
        if self.there_before(path, src) {
            self.reads(path, || "arraycopy reads an array that existed before the call".into())?;
        }
        self.keeps(path, Some(dst), "arraycopy writes a destination that existed before the call")?;
        path.objects[dst].content = None;
        // What the source held before the copy, which may be one within an array.
        let source = path.objects[src].filling().filter(|_| self.previous.is_none());
        self.buffered(path, src, dst, &from, &into);
        if !path.objects[dst].unknown {
            let cells = path.objects[dst].array.as_ref().expect("an array").cells.clone();
            let width = cell_width(&element);
            let cells = cells.iter().enumerate().map(|(i, cell)| {
                let here = self.b.constant(i as i64, 32);
                let past = self.b.sub(&here, &into);
                let (before, inside) = (self.b.slt(&here, &into), self.b.slt(&past, &n));
                let written = self.b.and(-before, inside);
                let taken = match &source {
                    Some(source) if written != FALSE => {
                        let there = self.b.add(&from, &past);
                        self.filled_at(path, source, &there, width)
                    }
                    _ => self.b.fresh(width),
                };
                self.b.ite_bits(written, &taken, cell)
            }).collect();
            path.objects[dst].array.as_mut().expect("an array").cells = cells;
        } else {
            path.objects[dst].fill = match (&path.objects[dst].fill, &source) {
                (Some(before), Some(source)) if path.objects[dst].is_large() => Some(fills::copied(before, &into, &n, source, &from)),
                _ => None,
            };
        }
        let stack = &mut path.frames.last_mut().expect("a frame").stack;
        stack.truncate(stack.len() - 5);
        self.advance(path);
        Ok(None)
    }

    /// How many cells a copy of `n` of the source's `cells` moves at most. Of a stream's buffer of thousands of bytes a few
    /// are moved, and a question to the solver costs less than a comparison for each cell.
    fn most_copied(&mut self, path: &Path, n: &Bits, cells: usize) -> Result<usize, Stop> {
        for most in [8, 64, 512] {
            if cells <= most * 8 {
                break;
            }
            let mut beyond = path.cond.clone();
            beyond.push(self.b.slt(&self.b.constant(most as i64, 32), n));
            if !self.solve(&beyond)? {
                return Ok(most);
            }
        }
        Ok(cells)
    }

    /// Source and destination positions and the length may all vary. Subtract
    /// the length before comparing to avoid accepting signed overflow. Shifts
    /// build a snapshot before committing any destination cells, including aliasing.
    fn symbolic_copy(&mut self, path: &mut Path, src: usize, dst: usize, from: &Bits, into: &Bits, n: &Bits) -> Step {
        let source = path.objects[src].as_array().unwrap();
        let dest = path.objects[dst].as_array().unwrap();
        let src_room = self.b.sub(&source.length, n);
        let dst_room = self.b.sub(&dest.length, n);
        let too_far = self.b.slt(&src_room, from);
        let too_long = self.b.slt(&dst_room, into);
        let valid = self.b.all(&[-self.b.negative(n), -self.b.negative(from), -self.b.negative(into), -too_far, -too_long]);
        if valid != TRUE && !path.cond.contains(&valid) {
            return self.branch_exception_or(path, -valid, "java/lang/ArrayIndexOutOfBoundsException",
                Self::throw_class_only, |_, p| p.resumed = true);
        }
        if self.b.constant_value(n) != Some(0) {
            if self.there_before(path, src) {
                self.reads(path, || "arraycopy reads a pre-existing array".into())?;
            }
            self.keeps(path, Some(dst), "arraycopy writes a pre-existing array")?;
            if holds_references(&source.element) {
                return self.symbolic_reference_copy(path, src, dst, from, into, n);
            }
            let most = self.most_copied(path, n, path.objects[src].array.as_ref().expect("an array").cells.len())?;
            let source = path.objects[src].as_array().unwrap();
            let dest = path.objects[dst].as_array().unwrap();
            let pad = self.b.constant(0, cell_width(&source.element));
            let mut segment = self.b.shift_cells(&source.cells, from, true, &pad);
            segment.resize(dest.cells.len(), pad.clone());
            let aligned = self.b.shift_cells(&segment, into, false, &pad);
            let end = self.b.add(into, n);
            // The copy reaches no further than its position and its count, however long the target is.
            let (first, last) = match self.b.constant_value(into).and_then(|at| usize::try_from(at).ok()) {
                Some(at) => (at, at.saturating_add(most)),
                None => (0, usize::MAX),
            };
            let cells = &mut path.objects[dst].array.as_mut().unwrap().cells;
            for (i, (cell, value)) in cells.iter_mut().zip(aligned).enumerate().take(last).skip(first) {
                let index = self.b.constant(i as i64, 32);
                let before = self.b.ult(&index, into);
                let inside = self.b.ult(&index, &end);
                let write = self.b.and(-before, inside);
                *cell = self.b.ite_bits(write, &value, cell);
            }
        }
        let stack = &mut path.frames.last_mut().unwrap().stack;
        stack.truncate(stack.len() - 5);
        self.advance(path);
        Ok(None)
    }

    /// Snapshot references before the first store, then compute a guard for
    /// each destination in increasing order. A bad store suppresses that one
    /// and every later write. An exception handler sees the successful prefix.
    fn symbolic_reference_copy(&mut self, path: &mut Path, src: usize, dst: usize,
                               from: &Bits, into: &Bits, n: &Bits) -> Step {
        let source = path.objects[src].as_array().unwrap();
        let dest = path.objects[dst].as_array().unwrap();
        let target = class_of(&dest.element);
        let mut aligned = source.refs.clone();
        for (amount, right) in [(from,true), (into,false)] {
            if !right { aligned.resize(dest.refs.len(),Val::R(None)); }
            let size = aligned.len();
            for (bit, &lit) in amount.iter().enumerate() {
                let distance = 1usize << bit;
                if distance >= size { break; }
                if lit == FALSE { continue; }
                for i in 0..size {
                    let at = if right { i } else { size-1-i };
                    let slot = if right { at+distance } else { at.wrapping_sub(distance) };
                    let shifted = aligned.get(slot).unwrap_or(&Val::R(None));
                    aligned[at] = choose(&mut self.b, lit, shifted, &aligned[at])
                        .ok_or_else(|| Stop::Unsupported("unresolved arraycopy reference".into()))?;
                }
            }
        }
        let mut written = dest.refs.clone();
        let end = self.b.add(into,n);
        let mut failed = FALSE;
        for (i,value) in aligned.iter().enumerate() {
            let index = self.b.constant(i as i64,32);
            let before = self.b.ult(&index,into);
            let inside = self.b.ult(&index,&end);
            let attempt = self.b.all(&[-before,inside,-failed]);
            if attempt == FALSE { continue; }
            let mut incompatible = FALSE;
            for (guard, object) in value.options().ok_or_else(||Stop::Unsupported("opaque arraycopy cell".into()))? {
                if let Some(o) = object.filter(|&o| !path.objects[o].is_instance(self.cp,&target)) {
                    if path.objects[o].assumed { return self.of_unknown_class(path,o,"an arraycopy component check"); }
                    incompatible = self.b.or(incompatible,guard);
                }
            }
            let reject = self.b.and(attempt,incompatible);
            failed = self.b.or(failed,reject);
            let store = self.b.and(attempt,-incompatible);
            written[i] = choose(&mut self.b,store,value,&written[i])
                .ok_or_else(||Stop::Unsupported("opaque arraycopy destination".into()))?;
        }
        path.objects[dst].array.as_mut().unwrap().refs = written;
        let stack = &mut path.frames.last_mut().unwrap().stack;
        stack.truncate(stack.len()-5);
        self.branch_throw_or(path,failed,"java/lang/ArrayStoreException",|engine,valid| engine.advance(valid))
    }
}
