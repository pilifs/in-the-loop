//! One executing thread, one instruction on the exact Object[] selected by a bound array-element handle.
//! Volatile and atomic modes here describe the thread's value and heap effects. Cross-thread ordering
//! needs a separate schedule and memory-model argument.
use super::*;
use crate::classfile::MemberRef;

const OBJECT_ARRAY: &str = "[Ljava/lang/Object;";
pub(super) const ATOMIC: &str = "java/util/concurrent/atomic/AtomicReferenceArray";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Access {
    Read,
    Write,
    Exchange,
    Compare,
}

impl Access {
    fn at(member: &MemberRef, desc: &MethodDescriptor) -> Option<Self> {
        let [Type::Array(component), Type::Int, values @ ..] = desc.params.as_slice() else { return None };
        if member.owner != byte_views::HANDLE || member.interface
            || !matches!(component.as_ref(), Type::Object(name) if name == "java/lang/Object")
            || !values.iter().all(holds_references) {
            return None;
        }
        match (member.name.as_str(), values.len(), &desc.ret) {
            ("getVolatile", 0, ret) if holds_references(ret) => Some(Self::Read),
            ("getAndSet", 1, ret) if holds_references(ret) => Some(Self::Exchange),
            ("compareAndSet", 2, Type::Boolean) => Some(Self::Compare),
            _ => None,
        }
    }
}

impl Engine<'_> {
    /// A fresh, exact receiver executes the selected constructor and accessors.
    /// Its private final field is the real array, initially full of nulls.
    pub(super) fn atomic_array_call(&mut self, path: &mut Path, o: usize, member: &MemberRef,
                                    args: &[Val], special: bool) -> Option<Step> {
        let object = &path.objects[o];
        if member.owner != ATOMIC || member.interface || object.class != ATOMIC || !object.bytecode_new
            || object.unknown || object.assumed || object.given || self.gap_mode != GapMode::Strict
            || !self.contracts.is_empty() || !self.cp.atomic_array_image() { return None; }
        match (special, member.name.as_str(), member.descriptor.as_str()) {
            (true, "<init>", "(I)V") if !object.fields.contains_key("array")
                && matches!(args, [Val::I(n)] if self.b.constant_value(n).is_some()) => {}
            (false, "length", "()I") | (false, "get", "(I)Ljava/lang/Object;")
            | (false, "set", "(ILjava/lang/Object;)V")
            | (false, "getAndSet", "(ILjava/lang/Object;)Ljava/lang/Object;") => {
                let Val::R(Some(array)) = object.fields.get("array")? else { return None };
                let storage = &path.objects[*array];
                if storage.class != OBJECT_ARRAY || storage.assumed || storage.as_array().is_none() { return None; }
            }
            _ => return None,
        }
        let (class, method) = self.cp.bootstrap_method(ATOMIC, &member.name, &member.descriptor)?;
        let mut full = vec![Val::R(Some(o))];
        full.extend_from_slice(args);
        Some(self.enter_method(path, ATOMIC, class, method, full))
    }

    pub(super) fn reference_array_handle(&mut self, path: &mut Path, args: &[Val]) -> Step {
        match args {
            [Val::R(Some(mirror))] if self.class_named(path, *mirror).as_deref() == Some(OBJECT_ARRAY) => {
                self.push(path, Val::Handle(ArrayHandle::ObjectElements));
                self.advance(path);
                Ok(None)
            }
            [Val::R(None)] => self.throw_class_only(path, "java/lang/NullPointerException"),
            _ => unsupported("arrayElementVarHandle needs the bound Object[].class mirror"),
        }
    }

    pub(super) fn reference_array_access(&mut self, path: &mut Path, member: &MemberRef,
                                         desc: &MethodDescriptor, start: usize, special: bool) -> Step {
        let frame = path.frames.last().expect("a frame");
        // Only the selected setter on its private array admits this mode.
        // Keep all operands intact through a bounds check or an index split.
        let access = if frame.class.name == ATOMIC && frame.method == "set" && !member.interface
            && member.owner == byte_views::HANDLE && member.name == "setVolatile"
            && member.descriptor == "([Ljava/lang/Object;ILjava/lang/Object;)V" && self.cp.atomic_array_image() {
            Some(Access::Write)
        } else { Access::at(member, desc) };
        let Some(mode) = access.filter(|_| !special
            && matches!(frame.code.insns[frame.at], Insn::InvokeVirtual(_))) else {
            return unsupported(format!("unsupported reference-array VarHandle access {}{} at {}.{} bytecode {}",
                                       member.name, member.descriptor, frame.class.name, frame.method, frame.pc()));
        };
        if path.probing.is_some() || path.loose {
            return unsupported("a reference-array VarHandle access inside a loop summary");
        }
        for ty in desc.params.iter().chain([&desc.ret]) {
            let mut component = ty;
            while let Type::Array(element) = component { component = element; }
            if let Type::Object(name) = component {
                if self.cp.load(name).ok().flatten().is_none() {
                    return unsupported(format!("unresolved reference-array VarHandle descriptor class {name}"));
                }
            }
        }
        if let Some(step) = self.concrete_ref(path, desc.params.len() - 1) {
            return step;
        }
        let stack = &path.frames.last().expect("a frame").stack;
        let (Val::R(array), Val::I(index)) = (&stack[start + 1], &stack[start + 2]) else {
            return unsupported("reference-array VarHandle needs an array reference and an int index");
        };
        let Some(array) = *array else { return self.throw_class_only(path, "java/lang/NullPointerException") };
        let object = &path.objects[array];
        let Some(storage) = object.as_array().filter(|_| object.class == OBJECT_ARRAY && !object.assumed) else {
            return unsupported("reference-array VarHandle needs exact Object[] storage");
        };
        let fits = self.b.ult(index, &storage.length);
        if fits != TRUE && !path.cond.contains(&fits) {
            // Leave the operands on the successful path and run the invocation there again.
            return self.branch_exception_or(path, -fits, "java/lang/ArrayIndexOutOfBoundsException",
                                            Self::throw_class_only, |_, valid| valid.resumed = true);
        }
        let Some(cell) = self.b.constant_value(index) else {
            return self.split_index(path, index.clone(), start + 2, storage.refs.len());
        };
        let Some((cell, previous)) = usize::try_from(cell).ok().and_then(|i| storage.refs.get(i).cloned().map(|v| (i, v))) else {
            return self.throw_class_only(path, "java/lang/ArrayIndexOutOfBoundsException");
        };
        if !matches!(previous, Val::R(_) | Val::C(_)) {
            return unsupported("reference-array VarHandle needs a cell with bound reference identities");
        }
        if self.there_before(path, array) {
            self.reads(path, || "reads an existing reference-array cell through its handle".into())?;
        }
        let operands = &stack[start + 3..];
        if !operands.iter().all(|v| matches!(v, Val::R(_) | Val::C(_))) {
            return unsupported("reference-array VarHandle needs reference operands of known identity");
        }
        let value = match mode {
            Access::Read => previous,
            Access::Write | Access::Exchange => {
                self.keeps(path, Some(array), "exchanges an existing reference-array cell")?;
                let new = operands[0].clone();
                path.objects[array].array.as_mut().expect("an exact Object[]").refs[cell] = new;
                previous
            }
            Access::Compare => {
                let [expected, new] = operands else { unreachable!("checked CAS descriptor") };
                self.compares(path, &previous)?;
                self.compares(path, expected)?;
                let same = self.same_lit(path, &previous, expected)?;
                if same != FALSE {
                    self.keeps(path, Some(array), "updates an existing reference-array cell on successful CAS")?;
                    let stored = choose(&mut self.b, same, new, &previous).expect("two bound references");
                    path.objects[array].array.as_mut().expect("an exact Object[]").refs[cell] = stored;
                }
                Val::I(self.b.zext(&vec![same], 32))
            }
        };
        path.frames.last_mut().expect("a frame").stack.truncate(start);
        if mode == Access::Write {
            self.advance(path);
            return Ok(None);
        }
        if mode != Access::Compare && desc.ret != Type::Object("java/lang/Object".into()) {
            // An inexact invocation casts the returned reference *after* an exchange has written the cell.
            let target = class_of(&desc.ret);
            let mut failing = Vec::new();
            for (guard, object) in value.options().expect("an Object[] cell") {
                if let Some(o) = object.filter(|o| !path.objects[*o].is_instance(self.cp, &target)) {
                    if path.objects[o].assumed { return self.of_unknown_class(path, o, "a VarHandle return cast"); }
                    failing.push(guard);
                }
            }
            let fails = self.any(&failing);
            return self.branch_exception_or(path, fails, "java/lang/ClassCastException", Self::throw_class_only,
                |engine, valid| { engine.push(valid, value); engine.advance(valid); });
        }
        self.push(path, value);
        self.advance(path);
        Ok(None)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reference_array_mode_checks_every_coordinate_and_the_return_descriptor() {
        let mode = |name, descriptor| {
            let member = MemberRef::new(byte_views::HANDLE, name, descriptor);
            Access::at(&member, &MethodDescriptor::parse(descriptor).unwrap())
        };
        let cas = "([Ljava/lang/Object;ILjava/lang/Void;Ljava/lang/String;)Z";
        assert_eq!(mode("compareAndSet", cas), Some(Access::Compare));
        assert_eq!(mode("getVolatile", "([Ljava/lang/Object;I)Ljava/lang/String;"), Some(Access::Read));
        assert_eq!(mode("getAndSet", "([Ljava/lang/Object;ILjava/lang/Object;)Ljava/lang/Object;"), Some(Access::Exchange));
        for name in ["weakCompareAndSet", "compareAndExchange", "getAndSetAcquire"] {
            assert_eq!(mode(name, cas), None);
        }
        for descriptor in ["([Ljava/lang/String;I)Ljava/lang/Object;", "([Ljava/lang/Object;J)Ljava/lang/Object;",
                           "([Ljava/lang/Object;I)I", "([I)Ljava/lang/Object;"] {
            assert_eq!(mode("getVolatile", descriptor), None);
        }
        assert_eq!(mode("getAndSet", "([Ljava/lang/Object;II)Ljava/lang/Object;"), None);
        let mut member = MemberRef::new("demo/LookAlike", "compareAndSet", cas);
        let desc = MethodDescriptor::parse(cas).unwrap();
        assert_eq!(Access::at(&member, &desc), None);
        member.owner = byte_views::HANDLE.into();
        member.interface = true;
        assert_eq!(Access::at(&member, &desc), None);
    }
}
