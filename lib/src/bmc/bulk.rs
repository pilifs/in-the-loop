//! Static array operations. Check exceptional outcomes with the unmodified
//! invocation still on the operand stack, then commit exactly one bulk write.
use super::*;

impl Engine<'_> {
    /// Preconditions uses subtraction, so a wrapped positive end is never accepted.
    /// A non-null exception factory is application code and must still execute.
    pub(super) fn checked_range(&mut self, path: &mut Path, member: &crate::classfile::MemberRef, args: &[Val]) -> Option<Step> {
        let (owner, name, desc) = (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str());
        let args = match owner {
            "java/util/Objects" => args,
            "jdk/internal/util/Preconditions" if matches!(args.last(), Some(Val::R(None))) => &args[..args.len()-1],
            _ => return None,
        };
        if !matches!(name, "checkIndex" | "checkFromToIndex" | "checkFromIndexSize")
            || !self.cp.bootstrap_method(owner, name, desc)?.1.is_static() { return None; }
        let words = args.iter().map(|arg| match arg {
            Val::I(bits) | Val::J(bits) => Some(bits),
            _ => None,
        }).collect::<Option<Vec<_>>>()?;
        let bad = match (name, words.as_slice()) {
            ("checkIndex", [i, n]) => {
                let inside = self.b.slt(i, n);
                self.b.or(self.b.negative(i), -inside)
            }
            ("checkFromToIndex", [lo, hi, n]) => {
                let reversed = self.b.slt(hi, lo);
                let past = self.b.slt(n, hi);
                let outside = self.b.or(reversed, past);
                self.b.or(self.b.negative(lo), outside)
            }
            ("checkFromIndexSize", [lo, size, n]) => {
                let room = self.b.sub(n, lo);
                let past = self.b.slt(&room, size);
                let negative = self.b.or(self.b.negative(lo), self.b.negative(size));
                let outside = self.b.or(self.b.negative(n), past);
                self.b.or(negative, outside)
            }
            _ => return None,
        };
        Some(self.branch_exception_or(path, bad, "java/lang/IndexOutOfBoundsException", Self::throw_class_only,
            |engine, valid| { engine.push(valid, args[0].clone()); engine.advance(valid); }))
    }

    pub(super) fn fill_array(&mut self, path: &mut Path, params: &[Type]) -> Step {
        let count = params.len();
        if !matches!(count, 2 | 4) { return unsupported("unknown Arrays.fill overload"); }
        if let Some(step) = self.concrete_ref(path, count - 1) { return step; }
        if let Some(step) = self.concrete_ref(path, 0) { return step; }
        let stack = &path.frames.last().expect("frame").stack;
        let start = stack.len().checked_sub(count).ok_or_else(|| Stop::Unsupported("missing fill arguments".into()))?;
        let args = &stack[start..];
        let Val::R(target) = args[0] else { return unsupported("Arrays.fill needs a resolved array"); };
        let Some(o) = target else { return self.throw_class_only(path, "java/lang/NullPointerException"); };
        if !path.objects[o].is_array() || path.objects[o].assumed {
            return unsupported("Arrays.fill with unknown array type");
        }
        let array = path.objects[o].array.as_ref().unwrap();
        let refs = holds_references(&array.element);
        if !(params[0] == Type::Array(Box::new(array.element.clone()))
            || refs && params[0] == Type::Array(Box::new(Type::Object("java/lang/Object".into())))) {
            return unsupported("Arrays.fill argument differs from runtime component");
        }
        let (from, to) = match args {
            [_, _] => (self.b.constant(0, 32), array.length.clone()),
            [_, Val::I(from), Val::I(to), _] => {
                let reversed = self.b.slt(to, from);
                let beyond = self.b.slt(&array.length, to);
                let outside = self.b.or(self.b.negative(from), beyond);
                for (bad, class) in [(reversed, "java/lang/IllegalArgumentException"),
                                     (outside, "java/lang/ArrayIndexOutOfBoundsException")] {
                    if bad != FALSE && !path.cond.contains(&-bad) {
                        return self.branch_exception_or(path, bad, class, Self::throw_class_only, |_, p| p.resumed = true);
                    }
                }
                (from.clone(), to.clone())
            }
            _ => return unsupported("invalid Arrays.fill range"),
        };
        let value = args.last().unwrap().clone();
        let empty = self.b.eq(&from, &to);
        if empty != TRUE {
            if refs {
                let Val::R(v) = value else { return unsupported("unresolved fill value"); };
                if let Some(v) = v {
                    if !path.objects[v].is_instance(self.cp, &class_of(&array.element)) {
                        if path.objects[v].assumed { return self.of_unknown_class(path, v, "a fill component check"); }
                        // A zero-length range performs no reference store.
                        return self.branch_exception_or(path, -empty, "java/lang/ArrayStoreException", Self::throw_class_only,
                            |engine, p| { p.frames.last_mut().unwrap().stack.truncate(start); engine.advance(p); });
                    }
                }
            }
            self.keeps(path, Some(o), "Arrays.fill writes a pre-existing array")?;
            if path.objects[o].is_large() {
                path.objects[o].content = None;
                let fill = match (&path.objects[o].fill, &value) {
                    (Some(before), Val::I(bits) | Val::J(bits)) if !refs => {
                        let width = cell_width(&path.objects[o].array.as_ref().expect("an array").element);
                        Some(fills::filled(before, &from, &to, &self.b.trunc(bits, width)))
                    }
                    _ => None,
                };
                path.objects[o].fill = fill;
                path.frames.last_mut().unwrap().stack.truncate(start);
                self.advance(path);
                return Ok(None);
            }
            let obj = &mut path.objects[o];
            if obj.unknown && count != 2 { return unsupported("partial fill of summarized cells"); }
            let a = obj.array.as_mut().unwrap();
            let within = |b: &mut Blaster, i| {
                if count == 2 { return TRUE; }
                let index = b.constant(i as i64, 32);
                let before = b.ult(&index, &from);
                let below = b.ult(&index, &to);
                b.and(-before, below)
            };
            if refs {
                for (i, cell) in a.refs.iter_mut().enumerate() {
                    let active = within(&mut self.b, i);
                    *cell = choose(&mut self.b, active, &value, cell)
                        .ok_or_else(|| Stop::Unsupported("opaque Arrays.fill reference".into()))?;
                }
            } else {
                let width = cell_width(&a.element);
                let (Val::I(bits) | Val::J(bits)) = value else { return unsupported("invalid primitive fill"); };
                if bits.len() < width { return unsupported("short primitive fill"); }
                let bits = self.b.trunc(&bits, width);
                for (i, cell) in a.cells.iter_mut().enumerate() {
                    let active = within(&mut self.b, i);
                    *cell = if active == TRUE { bits.clone() } else { self.b.ite_bits(active, &bits, cell) };
                }
            }
            // Only a whole overwrite can recover the contents of a summarized array.
            obj.unknown = false;
            obj.content = None;
        }
        path.frames.last_mut().unwrap().stack.truncate(start);
        self.advance(path);
        Ok(None)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use super::super::tests::{harness, run};

    #[test]
    fn fill_has_no_back_edge_and_only_writes_the_requested_half_open_slice() {
        for (expected, verdict) in [(7, Verdict::Verified), (8, Verdict::Violation)] {
            let cp = harness("()V", |c, w, fail| {
                let fill = w.pool.method_ref("java/util/Arrays", "fill", "([IIII)V");
                c.iconst(64); c.op_u8(0xbc, 10); c.store(Kind::Ref, 0);
                c.load(Kind::Ref, 0); c.iconst(1); c.iconst(63); c.iconst(7); c.op_u16(0xb8, fill);
                for (index, value) in [(0, 0), (1, expected), (62, 7), (63, 0)] {
                    c.load(Kind::Ref, 0); c.iconst(index); c.op(0x2e); c.iconst(value); c.if_icmp(Cond::Ne, fail);
                }
            }).with_default_jdk();
            let result = check(&cp, "Check", "check", &Options { unwind: 2, max_array_length: 64, ..Options::default() }).unwrap();
            assert_eq!(result.verdict, verdict, "{:?}", result.problem);
        }
    }

    #[test]
    fn invalid_reference_fill_skips_empty_stores_and_checks_range_first() {
        let cp = harness("()V", |c, w, fail| {
            let string = w.pool.class("java/lang/String");
            let boxed = w.pool.method_ref("java/lang/Integer", "valueOf", "(I)Ljava/lang/Integer;");
            let fill = w.pool.method_ref("java/util/Arrays", "fill", "([Ljava/lang/Object;IILjava/lang/Object;)V");
            c.iconst(1); c.op_u16(0xbd, string); c.store(Kind::Ref, 0);
            for (lo, hi, thrown) in [(1, 1, None), (3, -1, Some("IllegalArgumentException")),
                                     (0, 2, Some("ArrayIndexOutOfBoundsException")), (0, 1, Some("ArrayStoreException"))] {
                c.load(Kind::Ref, 0); c.iconst(lo); c.iconst(hi); c.iconst(2); c.op_u16(0xb8, boxed);
                let start = c.label();
                c.bind(start); c.op_u16(0xb8, fill);
                if let Some(class) = thrown {
                    let end = c.label(); let caught = c.label();
                    c.bind(end); c.goto(fail); c.bind(caught); c.op(0x57);
                    c.handler(start, end, caught, Some(w.pool.class(&format!("java/lang/{class}"))));
                }
            }
            c.load(Kind::Ref, 0); c.iconst(0); c.op(0x32); c.if_nonnull(fail);
        }).with_default_jdk();
        let result = run(&cp);
        assert_eq!(result.verdict, Verdict::Verified, "{:?}", result.problem);
    }

    #[test]
    fn symbolic_overlapping_copy_uses_the_original_source() {
        let cp = harness("(I)V", |c, w, fail| {
            let copy = w.pool.method_ref("java/lang/System", "arraycopy", "(Ljava/lang/Object;ILjava/lang/Object;II)V");
            c.iconst(5); c.op_u8(0xbc, 10); c.store(Kind::Ref, 1);
            for i in 0..5 {
                c.load(Kind::Ref, 1); c.iconst(i); c.iconst(i+1); c.op(0x4f);
            }
            // i & 1 selects either no displacement or a right shift of one.
            c.load(Kind::Ref, 1); c.iconst(0); c.load(Kind::Ref, 1);
            c.load(Kind::Int, 0); c.iconst(1); c.op(0x7e); c.iconst(4); c.op_u16(0xb8, copy);
            c.load(Kind::Ref, 1); c.iconst(3); c.op(0x2e);
            c.iconst(4); c.load(Kind::Int, 0); c.iconst(1); c.op(0x7e); c.op(0x64);
            c.if_icmp(Cond::Ne, fail);
        });
        let result = run(&cp);
        assert_eq!(result.verdict, Verdict::Verified, "{:?}", result.problem);
    }

    #[test]
    fn checked_range_rejects_a_wrapping_end() {
        let cp = harness("()V", |c, w, fail| {
            let check = w.pool.method_ref("java/util/Objects", "checkFromIndexSize", "(III)I");
            let (start, end, caught) = (c.label(), c.label(), c.label());
            c.iconst(1); c.iconst(1); c.iconst(2); c.op_u16(0xb8, check); c.iconst(1); c.if_icmp(Cond::Ne, fail);
            let large = w.pool.integer(i32::MAX);
            c.ldc(large); c.iconst(1); c.ldc(large);
            c.bind(start); c.op_u16(0xb8, check); c.bind(end); c.goto(fail);
            c.bind(caught); c.op(0x57);
            c.handler(start, end, caught, Some(w.pool.class("java/lang/IndexOutOfBoundsException")));
        }).with_default_jdk();
        let result = run(&cp);
        assert_eq!(result.verdict, Verdict::Verified, "{:?}", result.problem);
    }
}
