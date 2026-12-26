//! The state back at a loop's head, held against the state that was there ([`super`]).
//!
//! What an iteration writes is read off the two states and not off the code ([`differences`]). Most iterations change
//! numbers. One that puts another object in the place of one of its own (a stream that makes a larger buffer and drops
//! the old) leaves a state of the same structure, where nothing can tell the two objects apart any more, and it wrote
//! numbers too: the new array's length and cells. An iteration that changes what refers to what leaves a state of another
//! structure, with an invariant of its own.

use super::*;

/// What an iteration writes: a local of the loop's frame, a field of an object (by the object's allocation), a
/// static field, the length of an array of numbers where another array takes its place, or its cells.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub(super) enum Place {
    Local(usize),
    Field(u64, String),
    Static(String, String),
    Length(u64),
    Cells(u64),
}

/// Where each object of a path is, by its allocation.
pub(super) fn by_allocation(path: &Path) -> HashMap<u64, usize> {
    path.objects.iter().enumerate().map(|(i, o)| (o.made, i)).collect()
}

/// The objects of `path` that something it can still read holds, by allocation: whatever a frame's locals or
/// operand stack, a static field or an interned literal reaches through fields, cells of references and the
/// objects one is the same as ([`Obj::same`]). An object outside it is one no instruction reads or writes again,
/// such as the arrays a method made and returned without.
pub(in crate::bmc) fn reachable(path: &Path) -> HashSet<u64> {
    let mut seen: HashSet<usize> = HashSet::new();
    let mut queue: Vec<usize> = Vec::new();
    let reach = |v: &Val, seen: &mut HashSet<usize>, queue: &mut Vec<usize>| {
        for (_, target) in v.options().unwrap_or_default() {
            if let Some(o) = target.filter(|o| seen.insert(*o)) {
                queue.push(o);
            }
        }
    };
    for frame in &path.frames {
        reach(&Val::R(frame.thread_local_key), &mut seen, &mut queue);
        frame.locals.iter().flatten().chain(&frame.stack).for_each(|v| reach(v, &mut seen, &mut queue));
    }
    path.statics.values().for_each(|v| reach(v, &mut seen, &mut queue));
    for &o in path.literals.values() {
        if seen.insert(o) {
            queue.push(o);
        }
    }
    while let Some(o) = queue.pop() {
        let obj = &path.objects[o];
        obj.fields.values().for_each(|v| reach(v, &mut seen, &mut queue));
        if let Some(array) = &obj.array {
            array.refs.iter().for_each(|v| reach(v, &mut seen, &mut queue));
        }
        for &(_, same) in &obj.same {
            if seen.insert(same) {
                queue.push(same);
            }
        }
    }
    seen.into_iter().map(|o| path.objects[o].made).collect()
}

/// Which object of one state is which of another, found by walking both heaps in step ([`differences`]).
#[derive(Default)]
pub(super) struct Pairing {
    /// The pairs in the order met, each with where it was met.
    pub(super) met: Vec<(usize, usize, Held)>,
    pub(super) back: HashMap<usize, usize>,
    pub(super) start: HashMap<usize, usize>,
    /// What the path to the later state has decided, where that state has each object by its allocation, and the allocation of each
    /// object of the earlier one.
    decided: HashSet<Lit>,
    there: HashMap<u64, usize>,
    made: Vec<u64>,
}

/// What holds a reference, for a reason.
#[derive(Clone)]
pub(super) enum Held {
    Elsewhere,
    Local(usize),
    Static(String, String),
    Field(usize, String),
    Cell(usize),
}

impl Pairing {
    fn of(start: &Path, back: &Path) -> Pairing {
        Pairing { decided: back.cond.iter().copied().collect(), there: by_allocation(back), made: start.objects.iter().map(|o| o.made).collect(), ..Pairing::default() }
    }

    /// Takes the object `x` of the one state and `y` of the other for one: `false` where either is taken for another
    /// already, or only one of them is null.
    pub(super) fn meet(&mut self, x: Option<usize>, y: Option<usize>, held: &Held) -> bool {
        let (Some(x), Some(y)) = (x, y) else { return x.is_none() && y.is_none() };
        match (self.back.get(&x), self.start.get(&y)) {
            (None, None) => {
                self.back.insert(x, y);
                self.start.insert(y, x);
                self.met.push((x, y, held.clone()));
                true
            }
            (Some(&is), Some(&was)) => is == y && was == x,
            _ => false,
        }
    }

    /// Whether the two values are the same: `None` where they differ and one is a reference.
    pub(super) fn same(&mut self, x: &Val, y: &Val, held: &Held) -> Option<bool> {
        match (x, y) {
            (Val::I(x), Val::I(y)) | (Val::J(x), Val::J(y)) => Some(x == y),
            (Val::R(p), Val::R(q)) => self.meet(*p, *q, held).then_some(true),
            (Val::C(p), Val::C(q)) => (p.0.len() == q.0.len() && p.0.iter().zip(&q.0).all(|((g, p), (h, q))| g == h && self.meet(*p, *q, held))).then_some(true),
            // One of several, each under a condition, which is known since the path came to a branch on it. It is the reference it was.
            // What the others are is to be as it was, too: the state at the head has all of them.
            (Val::C(p), Val::R(q)) => {
                let one = p.0.iter().position(|(g, _)| self.decided.contains(g))?;
                p.0.iter().enumerate().all(|(k, (_, p))| match p {
                    p if k == one => self.meet(*p, *q, held),
                    Some(o) => self.there.get(&self.made[*o]).copied().is_none_or(|there| self.meet(Some(*o), Some(there), held)),
                    None => true,
                }).then_some(true)
            }
            // A handle is what it reaches; a value an observation left out is the one the state already had.
            (Val::Handle(x), Val::Handle(y)) => (x == y).then_some(true),
            (Val::Unobserved(x), Val::Unobserved(y)) => Rc::ptr_eq(x, y).then_some(true),
            _ => None,
        }
    }
}

/// Whether an object an iteration made can take the place of the one that was there: nothing that is kept of the two
/// differs but their fields and cells, which are compared apart.
pub(super) fn interchangeable(o: &Obj, q: &Obj) -> bool {
    o.class == q.class
        && o.bytecode_new == q.bytecode_new
        && o.limit == q.limit
        && o.lambda == q.lambda
        && o.regex == q.regex
        && o.member == q.member
        && o.given == q.given
        && o.before == q.before
        && o.assumed == q.assumed
        && (o.is_array() || o.unknown == q.unknown)
}

/// What a reference of `path` denotes, for a reason: the class of each object it may be, each with the number it was
/// made with, or null.
pub(super) fn held(path: &Path, v: &Val) -> String {
    let one = |t: &Option<usize>| match t {
        Some(o) => format!("{} {}", path.objects[*o].class.replace('/', "."), path.objects[*o].made),
        None => "null".to_string(),
    };
    match v {
        Val::R(t) => one(t),
        Val::C(c) => format!("one of {} by a condition", c.0.iter().map(|(_, t)| one(t)).collect::<Vec<_>>().join(", ")),
        _ => "a number".to_string(),
    }
}

/// The width of a number and whether it is a long.
pub(super) fn kind(v: &Val) -> Option<(usize, bool)> {
    match v {
        Val::I(bits) => Some((bits.len(), false)),
        Val::J(bits) => Some((bits.len(), true)),
        _ => None,
    }
}

/// What an iteration made of the state at its loop's head ([`differences`]).
pub(super) struct Changed {
    /// The places it wrote, each with its kind, by the allocations of the state at the head.
    pub(super) places: Vec<(Place, (usize, bool))>,
    /// By those allocations, where the state back at the head has the object that is now in each one's place.
    pub(super) there: HashMap<u64, usize>,
}

/// What the state `back`, at the back edge of the loop, holds that the state `start` at its head did not, or why the
/// iteration is not one an invariant of numbers covers. A field not written yet is Java's default where `defaulted`
/// says so of the object and the key.
///
/// The two heaps are walked in step from what the state can still read, and each object met in the one is taken for the
/// object met at the same time in the other. With `replaced`, an iteration may have made that object: a stream that
/// throws its buffer away and makes another has the state it had, for no instruction can tell the two apart once nothing
/// holds the first. That is so only where the walk never takes one object for two, and where what holds its identity
/// from outside the heap (an interned literal) is the same on both sides.
pub(super) fn differences(start: &Path, back: &Path, replaced: bool, defaulted: impl Fn(&Obj, &str) -> bool) -> Result<Changed, String> {
    let mut out = Vec::new();
    let mut pairing = Pairing::of(start, back);
    let reference = |what: String| format!("an iteration changes {what}, which holds a reference");
    let told = |held: &Held| match held {
        Held::Elsewhere => "an object".to_string(),
        Held::Local(slot) => format!("local {slot}"),
        Held::Static(class, name) => format!("the static field {}.{name}", class.replace('/', ".")),
        Held::Field(o, key) => format!("the field {key} of a {}", start.objects[*o].class.replace('/', ".")),
        Held::Cell(o) => format!("a cell of a {}[]", start.objects[*o].array.as_ref().map_or(String::new(), |a| a.element.java_name())),
    };
    // What the JVM holds by name is the one object it was.
    for (literal, x) in &start.literals {
        if back.literals.get(literal).is_some_and(|y| !pairing.meet(Some(*x), Some(*y), &Held::Elsewhere)) {
            return Err(reference("a literal".into()));
        }
    }
    // The callers wait: what their frames hold is as it was.
    let callers = start.frames.len() - 1;
    for (f, g) in start.frames[..callers].iter().zip(&back.frames[..callers]) {
        let kept = f.locals.iter().zip(&g.locals).filter_map(|(x, y)| Some((x.as_ref()?, y.as_ref()?))).chain(f.stack.iter().zip(&g.stack)).all(|(x, y)| pairing.same(x, y, &Held::Elsewhere) == Some(true));
        if !kept || f.stack.len() != g.stack.len() || !pairing.meet(f.thread_local_key, g.thread_local_key, &Held::Elsewhere) {
            return Err(reference("a caller's local".into()));
        }
    }
    // The frame's locals, the ones dead at the head apart.
    let (frame, after) = (start.frames.last().expect("a frame"), back.frames.last().expect("a frame"));
    let live = &frame.code.live[frame.at];
    for slot in 0..frame.locals.len().max(after.locals.len()) {
        if !live.get(slot).copied().unwrap_or(true) {
            continue;
        }
        match (frame.locals.get(slot).cloned().flatten(), after.locals.get(slot).cloned().flatten()) {
            (None, None) => {}
            (Some(x), Some(y)) => match pairing.same(&x, &y, &Held::Local(slot)) {
                Some(true) => {}
                Some(false) => out.push((Place::Local(slot), kind(&y).expect("a number"))),
                None => return Err(format!("{} (at the head {}; back at it {})", reference(format!("local {slot}")), held(start, &x), held(back, &y))),
            },
            (x, y) => return Err(format!("local {slot} is set on one way to the loop's head and not on another ({} at the head, {} back at it; live at the back edge: {:?})", if x.is_some() { "set" } else { "unset" }, if y.is_some() { "set" } else { "unset" }, after.code.live[after.at].get(slot))),
        }
    }
    if !after.stack.is_empty() {
        return Err("an iteration leaves a value on the operand stack".into());
    }
    if !pairing.meet(frame.thread_local_key, after.thread_local_key, &Held::Elsewhere) {
        return Err(reference("a caller's local".into()));
    }
    if start.classes != back.classes || start.unheld_statics != back.unheld_statics {
        let new: Vec<String> = back.classes.iter().filter(|(class, state)| start.classes.get(*class) != Some(state)).map(|(class, _)| class.replace('/', ".")).collect();
        return Err(format!("an iteration initializes a class: {}", new.join(", ")));
    }
    for (key, y) in &back.statics {
        let place = || Place::Static(key.0.clone(), key.1.clone());
        let held = Held::Static(key.0.clone(), key.1.clone());
        match start.statics.get(key) {
            Some(x) => match pairing.same(x, y, &held) {
                Some(true) => {}
                Some(false) => out.push((place(), kind(y).expect("a number"))),
                None => return Err(reference(told(&held))),
            },
            None => match kind(y) {
                Some(kind) => out.push((place(), kind)),
                None => return Err(reference(told(&held))),
            },
        }
    }
    let mut next = 0;
    while let Some((x, y, held)) = pairing.met.get(next).cloned() {
        next += 1;
        let (o, q) = (&start.objects[x], &back.objects[y]);
        if (!replaced && o.made != q.made) || !interchangeable(o, q) {
            return Err(reference(told(&held)));
        }
        let class = || o.class.replace('/', ".");
        for (key, y) in &q.fields {
            let place = || Place::Field(o.made, key.clone());
            let held = Held::Field(x, key.clone());
            match o.fields.get(key) {
                Some(x) => match pairing.same(x, y, &held) {
                    Some(true) => {}
                    Some(false) => out.push((place(), kind(y).expect("a number"))),
                    None => return Err(reference(told(&held))),
                },
                None => match kind(y) {
                    Some(kind) if defaulted(o, key) => out.push((place(), kind)),
                    None if matches!(y, Val::R(None)) && defaulted(o, key) => {}
                    _ => return Err(format!("an iteration first writes {} whose previous value is unknown", told(&held))),
                },
            }
        }
        // What the object that was there has and the one in its place has not written.
        for (key, v) in o.fields.iter().filter(|(key, _)| !q.fields.contains_key(*key)) {
            match kind(v) {
                Some(kind) if defaulted(q, key) => out.push((Place::Field(o.made, key.clone()), kind)),
                None if matches!(v, Val::R(None)) && defaulted(q, key) => {}
                _ => return Err(reference(told(&Held::Field(x, key.clone())))),
            }
        }
        if o.same.len() != q.same.len() || !o.same.iter().zip(&q.same).all(|((g, p), (h, r))| g == h && pairing.meet(Some(*p), Some(*r), &Held::Elsewhere)) {
            return Err(format!("an iteration changes what a {} may be the same as", class()));
        }
        match (&o.array, &q.array) {
            (None, None) => {}
            (Some(a), Some(b)) if !o.class.starts_with('[') => {
                if a.length != b.length || a.cells != b.cells {
                    return Err(format!("an iteration changes the content of a {}", class()));
                }
            }
            (Some(a), Some(b)) => {
                let cell = Held::Cell(x);
                if a.refs.len() != b.refs.len() || (holds_references(&a.element) && a.length != b.length) || a.refs.iter().zip(&b.refs).any(|(x, y)| pairing.same(x, y, &cell) != Some(true)) {
                    return Err(reference(told(&cell)));
                }
                let resized = a.length != b.length;
                if resized {
                    out.push((Place::Length(o.made), (a.length.len(), false)));
                }
                // Even unknown cells can have a history. In a pair of versions the same content
                // name gives equal reads. A later loop that changes it needs its own summary.
                let refilled = o.fill.is_some() && (resized || o.fill != q.fill);
                let renamed = o.content.is_some() && o.content != q.content;
                if refilled || renamed || !o.unknown && (resized || q.unknown || a.cells != b.cells) {
                    out.push((Place::Cells(o.made), (cell_width(&a.element), false)));
                }
            }
            _ => return Err(format!("an iteration changes the content of a {}", class())),
        }
    }
    // An object with a name of its own on one side alone is not what stands in its place on the other.
    let named = |literals: &BTreeMap<Literal, usize>, others: &BTreeMap<Literal, usize>, met: &HashMap<usize, usize>| literals.iter().any(|(literal, o)| !others.contains_key(literal) && met.contains_key(o));
    if named(&start.literals, &back.literals, &pairing.back) || named(&back.literals, &start.literals, &pairing.start) {
        return Err(reference("a literal".into()));
    }
    Ok(Changed { places: out, there: pairing.met.iter().map(|&(x, y, _)| (start.objects[x].made, y)).collect() })
}

/// Whether the initialization that took `base` to `path` did nothing but initialize classes and write their static fields:
/// under no condition of its own, and with every object, static field and literal that was there as it was.
pub(super) fn only_added(base: &Path, path: &Path) -> bool {
    let kept = |x: &Val, y: &Val| match (x, y) {
        (Val::I(x), Val::I(y)) | (Val::J(x), Val::J(y)) => x == y,
        (Val::R(x), Val::R(y)) => x == y,
        (Val::C(x), Val::C(y)) => x == y,
        (Val::Handle(x), Val::Handle(y)) => x == y,
        (Val::Unobserved(x), Val::Unobserved(y)) => Rc::ptr_eq(x, y),
        _ => false,
    };
    let new = |class: &String| !base.classes.contains_key(class) && path.classes.get(class) == Some(&ClassState::Done);
    path.frames.len() == base.frames.len()
        && path.cond.starts_with(&base.cond)
        && path.cond[base.cond.len()..].iter().all(|lit| *lit == TRUE)
        && Rc::ptr_eq(&path.unheld_statics, &base.unheld_statics)
        && path.classes.iter().all(|(class, state)| base.classes.get(class) == Some(state) || new(class))
        && base.statics.iter().all(|(key, x)| path.statics.get(key).is_some_and(|y| kept(x, y)))
        && path.statics.keys().all(|key| base.statics.contains_key(key) || new(&key.0))
        && base.literals.iter().all(|(literal, o)| path.literals.get(literal) == Some(o))
        && path.objects.len() >= base.objects.len()
        && base.objects.iter().zip(&path.objects).all(|(o, q)| {
            let same = |x: &Array, y: &Array| x.length == y.length && x.cells == y.cells && x.refs.len() == y.refs.len() && x.refs.iter().zip(&y.refs).all(|(x, y)| kept(x, y));
            o.made == q.made
                && o.class == q.class
                && o.unknown == q.unknown
                && o.fill == q.fill
                && o.same == q.same
                && o.fields.len() == q.fields.len()
                && o.fields.iter().zip(&q.fields).all(|((k, x), (l, y))| k == l && kept(x, y))
                && match (&o.array, &q.array) {
                    (None, None) => true,
                    (Some(x), Some(y)) => same(x, y),
                    _ => false,
                }
        })
}

/// The choices of `path` between several arrays of numbers that nothing but that very choice holds.
pub(super) fn only_there(path: &Path) -> Vec<Rc<Choice>> {
    // What holds each object the path can still read: one choice, in however many places, or something else.
    let mut held: HashMap<usize, Option<Rc<Choice>>> = HashMap::new();
    let mut queue: Vec<usize> = Vec::new();
    let mut choices: Vec<Rc<Choice>> = Vec::new();
    {
        let mut hold = |v: &Val, queue: &mut Vec<usize>| match v {
            Val::R(Some(o)) => {
                if held.insert(*o, None).is_none() {
                    queue.push(*o);
                }
            }
            Val::C(c) => {
                if !choices.iter().any(|had| **had == **c) {
                    choices.push(c.clone());
                }
                for o in c.0.iter().filter_map(|(_, t)| *t) {
                    match held.entry(o) {
                        std::collections::hash_map::Entry::Vacant(entry) => {
                            entry.insert(Some(c.clone()));
                            queue.push(o);
                        }
                        std::collections::hash_map::Entry::Occupied(mut entry) => {
                            if entry.get().as_ref().is_some_and(|had| **had != **c) {
                                entry.insert(None);
                            }
                        }
                    }
                }
            }
            _ => {}
        };
        path.literals.values().for_each(|&o| hold(&Val::R(Some(o)), &mut queue));
        for frame in &path.frames {
            hold(&Val::R(frame.thread_local_key), &mut queue);
            frame.locals.iter().flatten().chain(&frame.stack).for_each(|v| hold(v, &mut queue));
        }
        path.statics.values().for_each(|v| hold(v, &mut queue));
        while let Some(o) = queue.pop() {
            let object = &path.objects[o];
            object.fields.values().chain(object.array.iter().flat_map(|array| &array.refs)).for_each(|v| hold(v, &mut queue));
            object.same.iter().for_each(|(_, same)| hold(&Val::R(Some(*same)), &mut queue));
        }
    }
    choices.retain(|c| {
        let objects: Vec<usize> = c.0.iter().filter_map(|(_, t)| *t).collect();
        let first = &path.objects[objects[0]];
        objects.len() > 1
            && first.class.starts_with('[')
            && first.array.as_ref().is_some_and(|array| !holds_references(&array.element))
            && objects.iter().all(|o| {
                let object = &path.objects[*o];
                held[o].as_ref().is_some_and(|by| **by == **c) && interchangeable(first, object) && !object.given && !object.before && object.fields.is_empty() && object.same.is_empty()
            })
    });
    choices
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A field held the one box or the other, by a condition that the path has come to a branch on since. It holds the box that it
    /// held where it holds the one of the side taken, and only then. What the other box stands for is settled with it.
    #[test]
    fn a_reference_that_the_path_has_decided_on_is_the_one_it_was() {
        const FIRST: Lit = 10;
        let was = Val::C(Rc::new(Choice(vec![(FIRST, Some(0)), (-FIRST, Some(1))])));
        let same = |decided: &[Lit], is: usize| {
            let mut pairing = Pairing { decided: decided.iter().copied().collect(), there: HashMap::from([(71, 0), (72, 1)]), made: vec![71, 72], ..Pairing::default() };
            let same = pairing.same(&was, &Val::R(Some(is)), &Held::Elsewhere);
            (same, pairing.back)
        };
        let each = HashMap::from([(0, 0), (1, 1)]);
        assert_eq!(same(&[4, FIRST], 0), (Some(true), each.clone()));
        assert_eq!(same(&[-FIRST], 1), (Some(true), each));
        assert_eq!(same(&[4, FIRST], 1).0, None, "the other box");
        assert_eq!(same(&[4], 0).0, None, "nothing was decided");
    }
}
