//! Words read from and written to a byte array: plain, unaligned VarHandle accesses, and the accessors of a heap
//! `ByteBuffer` and its views, on the bound OpenJDK images. The value of a handle holds only its view type and byte
//! order. Object identity, access-mode adaptation and atomic operations cannot be inferred from this representation.
//!
//! A buffer's accessors run as the image's own bytecode down to `ScopedMemoryAccess`, which takes the array and
//! `address + position`. `address` starts at the VM's offset of the first byte, a value no claim may depend on. The
//! step here takes that value away again and needs the rest to be a place in the array. The sums of the two words
//! ([`super::sums`]) make the difference a constant where the position is one, whatever the VM's layout.
use super::*;
use crate::classfile::MemberRef;

pub(super) const HANDLES: &str = "java/lang/invoke/MethodHandles";
pub(super) const FACTORY: &str = "(Ljava/lang/Class;Ljava/nio/ByteOrder;)Ljava/lang/invoke/VarHandle;";
pub(super) const HANDLE: &str = "java/lang/invoke/VarHandle";
const ORDER: &str = "java/nio/ByteOrder";
/// What the accessors of a heap buffer read and write memory with.
pub(super) const RAW: &str = "jdk/internal/misc/ScopedMemoryAccess";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct ByteView {
    component: u8,
    little: bool,
}

impl Engine<'_> {
    pub(super) fn byte_view_factory(&mut self, path: &mut Path, args: &[Val]) -> Step {
        let [Val::R(Some(class)), Val::R(Some(order))] = args else {
            return unsupported("byteArrayViewVarHandle requires a bound array class and byte order");
        };
        let mirror = self.class_named(path, *class);
        let Some([b'[', component @ (b'S' | b'C' | b'I' | b'J' | b'F' | b'D')]) = mirror.as_deref().map(str::as_bytes) else {
            return unsupported("byteArrayViewVarHandle requires a supported primitive view array class");
        };
        let is_order = |field: &str| matches!(path.statics.get(&(ORDER.into(), field.into())), Some(Val::R(Some(o))) if o == order);
        let little = match (is_order("LITTLE_ENDIAN"), is_order("BIG_ENDIAN")) {
            (true, false) => true,
            (false, true) => false,
            _ => return unsupported("byte-array view order is not a bound ByteOrder singleton"),
        };
        self.push(path, Val::Handle(ArrayHandle::ByteView(ByteView { component: *component, little })));
        self.advance(path);
        Ok(None)
    }

    pub(super) fn byte_view_access(&mut self, path: &mut Path, view: ByteView, m: &MemberRef, start: usize, special: bool) -> Step {
        let (load, width, read_desc, write_desc) = match view.component {
            b'S' => (ArrayKind::Short, 2, "([BI)S", "([BIS)V"),
            b'C' => (ArrayKind::Char, 2, "([BI)C", "([BIC)V"),
            b'I' => (ArrayKind::Int, 4, "([BI)I", "([BII)V"),
            b'J' => (ArrayKind::Long, 8, "([BI)J", "([BIJ)V"),
            _ => return unsupported("a floating-point byte-array view access"),
        };
        let write = match (m.name.as_str(), m.descriptor.as_str()) {
            ("get", d) if d == read_desc => false,
            ("set", d) if d == write_desc => true,
            _ => return unsupported(format!("unsupported byte-array VarHandle access {}{}", m.name, m.descriptor)),
        };
        if special || m.owner != HANDLE {
            return unsupported("a call outside the plain byte-array VarHandle access methods");
        }
        if let Some(step) = self.concrete_ref(path, if write { 2 } else { 1 }) {
            return step;
        }
        let stack = &path.frames.last().expect("a frame").stack;
        let (Val::R(o), Val::I(index)) = (&stack[start + 1], &stack[start + 2]) else {
            return unsupported("byte-array VarHandle requires byte[] and int coordinates");
        };
        let Some(o) = *o else { return self.raise(path, "java/lang/NullPointerException") };
        let Some(array) = path.objects[o].as_array().filter(|a| a.element == Type::Byte) else {
            return unsupported("byte-array VarHandle needs concrete byte-array storage");
        };
        if path.probing.is_some() || path.loose {
            return unsupported("a byte-array VarHandle access inside a loop summary");
        }
        let cells = array.cells.len();
        let length = array.length.clone();
        let Some(i) = self.b.constant_value(index) else {
            // split_index resumes this instruction with the chosen offset still on the stack.
            let starts = cells.checked_sub(width).map_or(0, |last| last + 1);
            return self.split_index(path, index.clone(), start + 2, starts);
        };
        let Some(i) = usize::try_from(i).ok().filter(|i| i.checked_add(width).is_some_and(|end| end <= cells)) else {
            return self.raise(path, "java/lang/ArrayIndexOutOfBoundsException");
        };
        let stored = if write {
            self.keeps(path, Some(o), "writes a byte-array view of an existing array")?;
            match (&stack[start + 3], load) {
                (Val::J(bits), ArrayKind::Long) => Some(bits.clone()),
                (Val::I(bits), ArrayKind::Short | ArrayKind::Char | ArrayKind::Int) => Some(bits.clone()),
                _ => return unsupported("incorrect byte-array view store operand"),
            }
        } else {
            if self.there_before(path, o) { self.reads(path, || "reads a byte-array view of an existing array".into())?; }
            None
        };
        let end = self.b.constant((i + width) as i64, 32);
        let short = self.b.ult(&length, &end);
        path.frames.last_mut().expect("a frame").stack.truncate(start);
        self.branch_throw_or(path, short, "java/lang/ArrayIndexOutOfBoundsException", |engine, path| {
            let cells = &mut path.objects[o].array.as_mut().expect("bound byte array").cells[i..i + width];
            let mut read = Vec::with_capacity(width * 8);
            for j in 0..width {
                let cell = &mut cells[if view.little { j } else { width - 1 - j }];
                if let Some(bits) = &stored {
                    cell.copy_from_slice(&bits[8*j..8*j+8]);
                } else {
                    read.extend_from_slice(cell);
                }
            }
            if !write {
                let v = match load {
                    ArrayKind::Short => Val::I(engine.b.sext(&read, 32)),
                    ArrayKind::Char => Val::I(engine.b.zext(&read, 32)),
                    ArrayKind::Long => Val::J(read),
                    _ => Val::I(read),
                };
                engine.push(path, v);
            }
            engine.advance(path);
        })
    }

    /// `ScopedMemoryAccess.getIntUnaligned` and its like, called from the bytecode of a heap buffer or of a view of
    /// one: the bytes from `offset` on, in the order the last argument says. Without a session, and within a known
    /// byte array. The buffer has checked its index before, so anything else is refused and never thrown.
    pub(super) fn raw_word_access(&mut self, path: &mut Path, m: &MemberRef, start: usize) -> Step {
        const TAKES: &str = "(Ljdk/internal/foreign/MemorySessionImpl;Ljava/lang/Object;J";
        let access = [("Short", 'S', 2), ("Char", 'C', 2), ("Int", 'I', 4), ("Long", 'J', 8)].into_iter().find_map(|(word, kind, width)| {
            if m.name == format!("get{word}Unaligned") && m.descriptor == format!("{TAKES}Z){kind}") { return Some((false, kind, width)); }
            (m.name == format!("put{word}Unaligned") && m.descriptor == format!("{TAKES}{kind}Z)V")).then_some((true, kind, width))
        });
        let Some((write, kind, width)) = access else {
            return unsupported(format!("raw memory access {}{} of a heap buffer", m.name, m.descriptor));
        };
        if let Some(step) = self.concrete_ref(path, if write { 3 } else { 2 }) {
            return step;
        }
        let stack = path.frames.last().expect("a frame").stack[start..].to_vec();
        let (session, array, offset, stored, big) = match stack.as_slice() {
            [_, session, array, Val::J(offset), Val::I(big)] if !write => (session, array, offset, None, big),
            [_, session, array, Val::J(offset), Val::I(word) | Val::J(word), Val::I(big)] if write && word.len() >= 8 * width =>
                (session, array, offset, Some(word), big),
            _ => return unsupported("a heap buffer's word access with other arguments"),
        };
        let (Val::R(None), Val::R(Some(o))) = (session, array) else {
            return unsupported("a heap buffer's word access with a memory session or without its array");
        };
        let o = *o;
        let object = &path.objects[o];
        let Some(array) = object.as_array().filter(|a| a.element == Type::Byte && !object.assumed && !object.unknown) else {
            return unsupported("a heap buffer's word access needs known byte array storage");
        };
        if path.probing.is_some() || path.loose {
            return unsupported("a heap buffer's word access inside a loop summary");
        }
        let (cells, length) = (array.cells.clone(), array.length.clone());
        let Some(Val::J(first)) = path.statics.get(&("java/nio/HeapByteBuffer".into(), "ARRAY_BASE_OFFSET".into())).cloned() else {
            return unsupported("a heap buffer's word access before any heap buffer was made");
        };
        let place = self.b.sub(offset, &first);
        let (zero, long) = (self.b.constant(0, 64), self.b.zext(&length, 64));
        let last = self.b.constant(width as i64, 64);
        let last = self.b.sub(&long, &last);
        let (before, after) = (self.b.slt(&place, &zero), self.b.slt(&last, &place));
        let outside = self.b.or(before, after);
        if !matches!(self.sides(path, outside)?, Sides::Else) {
            return unsupported("a heap buffer's word access that is not known to stay within its array");
        }
        if outside != FALSE { path.cond.push(-outside); }
        if write {
            self.keeps(path, Some(o), "writes a word of an existing array through a buffer")?;
        } else if self.there_before(path, o) {
            self.reads(path, || "reads a word of an existing array through a buffer".into())?;
        }
        let place = self.b.narrowed(&place);
        let big = big[0];
        let places: Vec<Bits> = (0..width).map(|j| {
            let j = self.b.constant(j as i64, 32);
            self.b.add(&place, &j)
        }).collect();
        // The order is a constant for a view and most buffers, and a choice after paths of both orders were merged.
        let ordered = |engine: &mut Self, bytes: &[Bits]| -> Vec<Bits> {
            (0..width).map(|j| engine.b.ite_bits(big, &bytes[width - 1 - j], &bytes[j])).collect()
        };
        let value = if let Some(word) = stored {
            let bytes: Vec<Bits> = (0..width).map(|j| word[8 * j..8 * j + 8].to_vec()).collect();
            let bytes = ordered(self, &bytes);
            let mut cells = cells;
            match self.b.constant_value(&place) {
                Some(i) => cells[i as usize..i as usize + width].clone_from_slice(&bytes),
                None => for (at, byte) in places.iter().zip(&bytes) {
                    for (i, cell) in cells.iter_mut().enumerate() {
                        let here = self.b.constant(i as i64, 32);
                        let is = self.b.eq(at, &here);
                        *cell = self.b.ite_bits(is, byte, cell);
                    }
                },
            }
            path.objects[o].array.as_mut().expect("bound byte array").cells = cells;
            None
        } else {
            let bytes: Vec<Bits> = places.iter().map(|at| self.b.select_cell(&cells, at, 8)).collect();
            let word = ordered(self, &bytes).concat();
            Some(match kind {
                'S' => Val::I(self.b.sext(&word, 32)),
                'C' => Val::I(self.b.zext(&word, 32)),
                'J' => Val::J(word),
                _ => Val::I(word),
            })
        };
        path.frames.last_mut().expect("a frame").stack.truncate(start);
        if let Some(value) = value { self.push(path, value); }
        self.advance(path);
        Ok(None)
    }
}
