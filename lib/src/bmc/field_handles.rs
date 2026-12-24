//! One executing thread, one raw operation on one instance field: what the atomic classes and the synchronizers of the
//! selected JDK do through `Unsafe` and `VarHandle`. The class's own bytecode runs, its initializer included, which is
//! where it asks for its field by name ([`ClassPath::one_thread_class`]). Only that request and the operation are
//! answered here, so the arithmetic, the branches and the result of `incrementAndGet` or of a read lock's `lock()`
//! are the image's own.
//!
//! With one thread an operation that is atomic, volatile, acquiring or releasing is a read, a write, or both of a plain
//! field, and a compare-and-set succeeds exactly where the values are equal. A weak one may fail for no reason, which
//! this does not follow: it is refused. What another thread could do between two operations is outside the check, which
//! the statement says ([`ONE_THREAD`]).

use super::*;
use crate::classfile::MemberRef;

const UNSAFE: &str = "jdk/internal/misc/Unsafe";
const LOOKUP: &str = "java/lang/invoke/MethodHandles$Lookup";
const HANDLE: &str = byte_views::HANDLE;
const ONE_THREAD: &str = "atomic fields and locks of java.util.concurrent are used by the one executing thread of the check";

/// The field an offset or a handle stands for: its class, name and descriptor, and the bits given for the offset. They
/// are any number, one for each field, as the layout is the VM's own. The classes admitted never look at it.
#[derive(Debug, Clone)]
pub(super) struct FieldHandle {
    class: String,
    name: String,
    descriptor: String,
    offset: Bits,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Operation {
    Read,
    Write,
    Exchange,
    Add,
    Compare,
}

impl Operation {
    /// The operation a method of `VarHandle` is, by name, with how many values it takes after the object.
    fn of_handle(name: &str) -> Option<(Operation, usize)> {
        Some(match name {
            "get" | "getVolatile" | "getAcquire" | "getOpaque" => (Operation::Read, 0),
            "set" | "setVolatile" | "setRelease" | "setOpaque" => (Operation::Write, 1),
            "getAndSet" => (Operation::Exchange, 1),
            "getAndAdd" => (Operation::Add, 1),
            "compareAndSet" => (Operation::Compare, 2),
            _ => return None,
        })
    }

    /// The operation a method of `Unsafe` is, whose name says the kind of value too, with that kind's descriptor.
    fn of_unsafe(name: &str) -> Option<(Operation, usize, char)> {
        for (word, kind) in [("Int", 'I'), ("Long", 'J'), ("Reference", 'L')] {
            let found = match name.split_once(word) {
                Some(("get", "" | "Volatile" | "Acquire" | "Opaque")) => (Operation::Read, 0),
                Some(("put", "" | "Volatile" | "Release" | "Opaque")) => (Operation::Write, 1),
                Some(("getAndSet", "")) => (Operation::Exchange, 1),
                Some(("getAndAdd", "")) if kind != 'L' => (Operation::Add, 1),
                Some(("compareAndSet", "")) => (Operation::Compare, 2),
                _ => continue,
            };
            return Some((found.0, found.1, kind));
        }
        None
    }
}

/// Whether the engine answers the call itself where an admitted class of the image makes it: what the scan for gaps
/// ([`gaps`]) counts among what is reproduced.
pub(super) fn answered(member: &MemberRef) -> bool {
    match member.owner.as_str() {
        UNSAFE => matches!(member.name.as_str(), "getUnsafe" | "objectFieldOffset") || Operation::of_unsafe(&member.name).is_some(),
        HANDLE => Operation::of_handle(&member.name).is_some(),
        LOOKUP => member.name == "findVarHandle",
        "java/lang/invoke/MethodHandles" => member.name == "lookup",
        "jdk/internal/invoke/MhUtil" => member.name == "findVarHandle",
        "java/util/concurrent/locks/LockSupport" => member.name == "getThreadId",
        "java/util/concurrent/atomic/AtomicLong" => member.name == "VMSupportsCS8",
        _ => false,
    }
}

impl Engine<'_> {
    /// The handle of the field `name` that `class` itself declares: the same one each time it is asked for.
    fn field_handle(&mut self, class: &str, name: &str) -> Result<usize, Stop> {
        if let Some(known) = self.field_handles.iter().position(|h| h.class == class && h.name == name) {
            return Ok(known);
        }
        let descriptor = self.cp.state_image_class(class).and_then(|cf| cf.field(name).filter(|f| !f.is_static() && !f.is_final()).map(|f| f.descriptor.clone()))
            .ok_or_else(|| Stop::Unsupported(format!("a handle of {}.{name}, which is no instance field that can be written", class.replace('/', "."))))?;
        let offset = self.b.fresh(64);
        self.field_handles.push(FieldHandle { class: class.into(), name: name.into(), descriptor, offset });
        Ok(self.field_handles.len() - 1)
    }

    /// The static calls an admitted class makes to come by a handle, and for what the platform alone knows.
    pub(super) fn field_handle_factory(&mut self, path: &mut Path, caller: &str, member: &MemberRef) -> Option<Step> {
        if !self.cp.one_thread_class(caller) { return None; }
        match (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str()) {
            (UNSAFE, "getUnsafe", "()Ljdk/internal/misc/Unsafe;") => {
                let o = self.literal(path, Literal::Unsafe, UNSAFE);
                self.push(path, Val::R(Some(o)));
            }
            ("java/lang/invoke/MethodHandles", "lookup", "()Ljava/lang/invoke/MethodHandles$Lookup;") => {
                let o = self.literal(path, Literal::LookupOf(caller.into()), LOOKUP);
                self.push(path, Val::R(Some(o)));
            }
            // Two facts of the machine and the thread, any value and the same one each time: whether the VM has a 64-bit
            // compare-and-set, which only a field updater asks, and the thread's id, which a hold count is kept with.
            ("java/util/concurrent/atomic/AtomicLong", "VMSupportsCS8", "()Z") => {
                let flag = self.fact(path, "VMSupportsCS8", 1);
                self.push(path, Val::I(self.b.zext(&flag, 32)));
            }
            ("java/util/concurrent/locks/LockSupport", "getThreadId", "(Ljava/lang/Thread;)J") => {
                let args = match self.pop_args(path, 1) { Ok(args) => args, Err(stop) => return Some(Err(stop)) };
                let own = path.literals.get(&Literal::Thread).copied();
                if !matches!(args[0], Val::R(Some(thread)) if Some(thread) == own) { return Some(unsupported("the id of another thread")); }
                let id = self.fact(path, "getThreadId", 64);
                self.push(path, Val::J(id));
            }
            ("jdk/internal/invoke/MhUtil", "findVarHandle", "(Ljava/lang/invoke/MethodHandles$Lookup;Ljava/lang/String;Ljava/lang/Class;)Ljava/lang/invoke/VarHandle;") => {
                let args = match self.pop_args(path, 3) { Ok(args) => args, Err(stop) => return Some(Err(stop)) };
                return Some(self.find_handle(path, caller, &args[0], &args[1], &args[2]));
            }
            _ => return None,
        }
        self.advance(path);
        Some(Ok(None))
    }

    /// A fact of the platform that is any value, one for the path.
    fn fact(&mut self, path: &mut Path, name: &'static str, width: usize) -> Bits {
        path.unbound_platform_value = Some(name);
        let bits = path.statics.entry((ONE_THREAD.into(), name.into())).or_insert_with(|| Val::J(self.b.fresh(width))).clone();
        let Val::J(bits) = bits else { unreachable!("a fact is kept as its bits") };
        bits
    }

    /// The descriptor of the type a class literal is the mirror of, a primitive one's included.
    fn type_named(&self, path: &Path, o: usize) -> Option<String> {
        path.literals.iter().find_map(|(literal, &at)| match literal {
            Literal::Class(name) if at == o => Some(Type::object(name).descriptor()),
            Literal::PrimitiveClass(descriptor) if at == o => Some(descriptor.clone()),
            _ => None,
        })
    }

    /// A handle found by name and type in the class `class`, through a lookup that class made.
    fn find_handle(&mut self, path: &mut Path, class: &str, lookup: &Val, name: &Val, ty: &Val) -> Step {
        let own = path.literals.get(&Literal::LookupOf(class.into())).copied();
        let (Val::R(Some(lookup)), Val::R(Some(name)), Val::R(Some(ty))) = (lookup, name, ty) else { return unsupported("a field handle whose lookup, name or type is not known") };
        let (Some(units), Some(ty)) = (self.constant_units(path, *name), self.type_named(path, *ty)) else { return unsupported("a field handle whose name or type is not known") };
        if own != Some(*lookup) { return unsupported("a field handle found through another class's lookup"); }
        let handle = self.field_handle(class, &String::from_utf16_lossy(&units))?;
        let descriptor = &self.field_handles[handle].descriptor;
        if *descriptor != ty { return unsupported("a field handle of another type than the field's"); }
        self.push(path, Val::Handle(ArrayHandle::Field(handle)));
        self.advance(path);
        Ok(None)
    }

    /// A call on the `Unsafe` or the lookup an admitted class was given: a request for a field, or an operation on one.
    pub(super) fn field_handle_call(&mut self, path: &mut Path, caller: &str, o: usize, member: &MemberRef, args: &[Val]) -> Option<Step> {
        if !matches!(member.owner.as_str(), UNSAFE | LOOKUP) || !self.cp.one_thread_class(caller) { return None; }
        if path.literals.get(&Literal::LookupOf(caller.into())) == Some(&o) && member.name == "findVarHandle" {
            let [class, name, ty] = args else { return None };
            let Val::R(Some(mirror)) = class else { return Some(unsupported("a field handle of a class that is not known")) };
            if self.class_named(path, *mirror).as_deref() != Some(caller) { return Some(unsupported("a field handle of another class")); }
            return Some(self.find_handle(path, caller, &Val::R(Some(o)), name, ty));
        }
        if path.literals.get(&Literal::Unsafe) != Some(&o) { return None; }
        if let ("objectFieldOffset", "(Ljava/lang/Class;Ljava/lang/String;)J", [Val::R(Some(mirror)), Val::R(Some(name))]) = (member.name.as_str(), member.descriptor.as_str(), args) {
            let (Some(class), Some(units)) = (self.class_named(path, *mirror), self.constant_units(path, *name)) else { return Some(unsupported("the offset of a field that is not known")) };
            if class != caller { return Some(unsupported("the offset of another class's field")); }
            let handle = match self.field_handle(&class, &String::from_utf16_lossy(&units)) { Ok(handle) => handle, Err(stop) => return Some(Err(stop)) };
            self.push(path, Val::J(self.field_handles[handle].offset.clone()));
            self.advance(path);
            return Some(Ok(None));
        }
        let refused = || Some(unsupported(format!("Unsafe.{}{} from {}", member.name, member.descriptor, caller.replace('/', "."))));
        let Some((operation, values, kind)) = Operation::of_unsafe(&member.name) else { return refused() };
        let [Val::R(target), Val::J(offset), operands @ ..] = args else { return refused() };
        let Some(handle) = self.field_handles.iter().position(|h| h.offset == *offset) else { return refused() };
        if operands.len() != values || !self.field_handles[handle].descriptor.starts_with(kind) && !(kind == 'L' && self.field_handles[handle].descriptor.starts_with('[')) { return refused(); }
        Some(self.field_operation(path, handle, operation, *target, operands))
    }

    /// An access through a `VarHandle` of a field, the handle and the arguments on the stack from `start`.
    pub(super) fn field_handle_access(&mut self, path: &mut Path, handle: usize, member: &MemberRef, desc: &MethodDescriptor, start: usize) -> Step {
        let field = self.field_handles[handle].clone();
        let Some((operation, values)) = Operation::of_handle(&member.name).filter(|_| member.owner == HANDLE) else {
            return unsupported(format!("VarHandle.{}{} of {}.{}", member.name, member.descriptor, field.class.replace('/', "."), field.name));
        };
        // Exactly the field's type at the call: a call of another type is adapted, which this does not follow.
        let ty = Type::parse(&field.descriptor).map_err(|e| Stop::Unsupported(e.to_string()))?;
        let returns = match operation { Operation::Write => Type::Void, Operation::Compare => Type::Boolean, _ => ty.clone() };
        let [Type::Object(class), given @ ..] = desc.params.as_slice() else { return unsupported("a field handle without its object") };
        if !self.cp.is_subtype(class, &field.class) || given.len() != values || given.iter().any(|t| *t != ty) || desc.ret != returns {
            return unsupported(format!("VarHandle.{}{} of {}.{} at another type than the field's", member.name, member.descriptor, field.class.replace('/', "."), field.name));
        }
        let args = path.frames.last().expect("a frame").stack[start + 1..].to_vec();
        let [Val::R(target), operands @ ..] = args.as_slice() else { return unsupported("a field handle on an object that is not known") };
        path.frames.last_mut().expect("a frame").stack.truncate(start);
        self.field_operation(path, handle, operation, *target, operands)
    }

    fn field_operation(&mut self, path: &mut Path, handle: usize, operation: Operation, target: Option<usize>, operands: &[Val]) -> Step {
        let FieldHandle { class, name, descriptor, .. } = self.field_handles[handle].clone();
        let Some(o) = target else { return self.raise(path, "java/lang/NullPointerException") };
        if !path.objects[o].is_instance(self.cp, &class) { return unsupported(format!("a handle of {}.{name} on another object", class.replace('/', "."))); }
        self.assumed.insert(ONE_THREAD.into());
        if operation != Operation::Write { self.reads_field(path, o, &class, &name, &descriptor)?; }
        if operation != Operation::Read { self.keeps(path, Some(o), "writes a field of an object made before it was called")?; }
        let key = self.field_key(path, o, &class, &name, &descriptor)?;
        let old = match path.objects[o].fields.get(&key) {
            Some(v) => v.clone(),
            None => self.default_value(&descriptor)?,
        };
        let new = match (operation, operands) {
            (Operation::Read, []) => None,
            (Operation::Write | Operation::Exchange, [new]) => Some(new.clone()),
            (Operation::Add, [Val::I(by)]) if matches!(old, Val::I(_)) => { let Val::I(now) = &old else { unreachable!("matched") }; Some(Val::I(self.b.add(now, by))) }
            (Operation::Add, [Val::J(by)]) if matches!(old, Val::J(_)) => { let Val::J(now) = &old else { unreachable!("matched") }; Some(Val::J(self.b.add(now, by))) }
            (Operation::Compare, [expected, new]) => {
                let same = match (&old, expected) {
                    (Val::I(x), Val::I(y)) | (Val::J(x), Val::J(y)) => self.b.eq(x, y),
                    (Val::R(_) | Val::C(_), Val::R(_) | Val::C(_)) => {
                        self.compares(path, &old)?;
                        self.compares(path, expected)?;
                        self.same_lit(path, &old, expected)?
                    }
                    _ => return unsupported("a compare-and-set of values of two kinds"),
                };
                let Some(stored) = choose(&mut self.b, same, new, &old) else { return unsupported("a compare-and-set of values of two kinds") };
                path.objects[o].fields.insert(key, stored);
                self.push(path, Val::I(self.b.zext(&vec![same], 32)));
                self.advance(path);
                return Ok(None);
            }
            _ => return unsupported(format!("an operation on {}.{name} with values of another kind", class.replace('/', "."))),
        };
        if let Some(new) = new {
            if !mergeable(&old, &new) { return unsupported(format!("a value of another kind for {}.{name}", class.replace('/', "."))); }
            path.objects[o].fields.insert(key, new);
        }
        if operation != Operation::Write { self.push(path, old); }
        self.advance(path);
        Ok(None)
    }
}
