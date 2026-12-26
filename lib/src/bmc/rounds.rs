//! Loops whose end follows from one round: one that takes the twos out of a number, and one that finds the greatest common
//! divisor of two odd numbers by subtracting and halving.
//!
//! `while ((t & 1) == 0) t /= 2;` goes round once for each two in `t` and leaves its odd part. The binary algorithm puts the
//! odd part of the difference of two odd numbers in the place of the larger one until they are equal: some sixty rounds for two
//! ints, each with such a loop in it. Unwound, these are more paths than can be followed.
//!
//! Neither loop is told by how it is written. One round is run on numbers that can be anything, as circuits, and the solver has
//! to show that it does just that step for all of them ([`Engine::halving`], [`Engine::subtracting`]). Every round is then such a
//! step, so the state the loop comes to is known, and the path goes on from there:
//!
//! - The number and its odd part have the same odd divisors, and the shift is by as many places as the number ends in zeros.
//! - No odd number divides the two numbers of a step and not the two that it leaves, or the other way round. The larger one gets
//!   smaller each time, so they are equal in the end, and that is their greatest common divisor. Where one of the two is one of
//!   a few constants, it is one of the odd divisors of that, and a division by each tells which ([`super::divisors`]).
//!
//! A round that does anything but compute with ints and longs is none of these, nor is one that leaves anything else changed that
//! is read later. Two numbers that can both be anything are left to the loop.

use super::bits::{gcd, some_of, Tries};
use super::sums::Note;
use super::*;

/// The most instructions run for one round, over all its ways, and the most ways.
const STEPS: usize = 600;
const WAYS: usize = 16;
/// How many numbers a place in a loop is tried with before it is proved to be one.
const TRIED: usize = 256;

/// A way from an instruction of a loop back to it, or out of the loop.
struct Way {
    given: Vec<Lit>,
    locals: BTreeMap<u16, Bits>,
    back: bool,
}

/// A loop that halves a local while it is even.
#[derive(Debug, Clone, PartialEq)]
pub(super) struct Halving {
    local: u16,
    /// Whether its sign is shifted in, and not a zero.
    signed: bool,
    /// The locals that count the rounds, and by how much.
    counted: Vec<(u16, i64)>,
}

/// A loop each round of which puts the odd part of the difference of two odd numbers in the place of the larger one.
#[derive(Debug, Clone, PartialEq)]
pub(super) struct Subtracting {
    numbers: (u16, u16),
    /// Whether it does for two negative numbers, whose larger one is the one further from zero, and for two positive ones.
    negative: bool,
    positive: bool,
}

/// What is known of a method's loops, by its code and an instruction.
#[derive(Default)]
pub(super) struct Rounds {
    halving: HashMap<(usize, usize), Option<Halving>>,
    subtracting: HashMap<(usize, usize), Option<Subtracting>>,
    /// Where such a loop is known by its step, by its code and its head. Every round comes there, so no other place is tried.
    places: HashMap<(usize, u32), usize>,
    /// The code that is meant above, which has to stay where it is.
    codes: Vec<Rc<Decoded>>,
    /// The numbers that some words are the odd parts of, by a shift that takes the sign along or not.
    odd_parts: HashMap<Bits, (Bits, bool)>,
    /// The number that a word was made from by dividing by two so many times. On another path the two can have nothing to do
    /// with each other: half of `2 * n` is `n` only where that does not wrap.
    halves: HashMap<Bits, (Bits, Bits)>,
}

impl Rounds {
    /// What is noted of odd parts for every path ([`Engine::hold_notes`]).
    pub(super) fn notes(&self) -> Vec<Note> {
        self.odd_parts.iter().map(|(odd, (x, signed))| {
            let (signed, width) = (*signed, x.len());
            Note::new("an odd part", vec![odd.clone(), x.clone()], move |v| v[0] == odd_part_of(v[1], width, signed))
        }).collect()
    }
}

/// A number without its twos, by a shift that takes the sign along or not.
fn odd_part_of(x: i64, width: usize, signed: bool) -> i64 {
    computed(if signed { ArithOp::Shr } else { ArithOp::Ushr }, width, x, x.trailing_zeros().into())
}

/// The int or long that an instruction loads as it is, and how many bits it has.
fn constant(class: &ClassFile, insn: &Insn) -> Option<(i64, usize)> {
    match insn {
        Insn::IConst(v) => Some((i64::from(*v), 32)),
        Insn::LConst(v) => Some((*v, 64)),
        Insn::Ldc(i) => match class.pool.loadable(*i).ok()? {
            BootstrapArg::Int(v) => Some((i64::from(v), 32)),
            BootstrapArg::Long(v) => Some((v, 64)),
            _ => None,
        },
        _ => None,
    }
}

/// The locals that the instructions of a loop read or write, with whether each is a long. `None` where they do anything but
/// compute with ints and longs, or use a local for both.
fn numbers(class: &ClassFile, code: &Decoded, (head, last): (u32, u32)) -> Option<BTreeMap<u16, bool>> {
    use Insn::*;
    let mut locals = BTreeMap::new();
    for (insn, _) in code.insns.iter().zip(&code.pcs).filter(|(_, pc)| (head..=last).contains(pc)) {
        let (local, long) = match insn {
            Load(kind @ (Kind::Int | Kind::Long), local) | Store(kind @ (Kind::Int | Kind::Long), local) => (*local, *kind == Kind::Long),
            IInc(local, _) => (*local, false),
            Nop | Goto(_) | If(..) | IfICmp(..) | InvokeStatic(_) => continue,
            Arith(_, Kind::Int | Kind::Long) | Convert(Kind::Int, Narrow::To(Kind::Long)) | Convert(Kind::Long, Narrow::To(Kind::Int)) => continue,
            Cmp(op) if op.kind == Kind::Long => continue,
            other if constant(class, other).is_some() => continue,
            _ => return None,
        };
        if *locals.entry(local).or_insert(long) != long {
            return None;
        }
    }
    // A long has the next local too.
    let taken = locals.iter().any(|(local, long)| *long && locals.contains_key(&(local + 1)));
    (!taken).then_some(locals)
}

/// Numbers of every size for the locals, each taken through `as_given`.
fn some_for(locals: &BTreeMap<u16, Bits>, as_given: impl Fn(u16, i64) -> i64) -> Tries {
    let words: Vec<(Bits, Vec<i64>)> = locals.iter().map(|(&local, word)| {
        let end = 1i128 << (word.len() - 1);
        (word.clone(), some_of((-end, end - 1), TRIED, u64::from(local)).into_iter().map(|v| as_given(local, v)).collect())
    }).collect();
    Tries::of(&words)
}

/// The smallest loop with this instruction in it.
fn loop_around(code: &Decoded, pc: u32) -> Option<(u32, u32)> {
    code.loops.iter().copied().filter(|(head, last)| (*head..=*last).contains(&pc)).min_by_key(|(head, last)| last - head)
}

impl Engine<'_> {
    /// Notes that `part` was made from `x` by dividing it by two that many times.
    pub(super) fn halved(&mut self, part: &Bits, x: &Bits, times: &Bits) {
        if part != x && self.b.constant_value(part).is_none() {
            self.rounds.halves.entry(part.clone()).or_insert_with(|| (x.clone(), times.clone()));
        }
    }

    /// Whether nothing makes these literals true together.
    fn never(&mut self, lits: &[Lit]) -> Result<bool, Stop> {
        Ok(lits.contains(&FALSE) || lits.iter().any(|l| lits.contains(&-l)) || self.probe(lits)? == Some(false))
    }

    /// `x` without its twos, which is zero for zero, and how many it has.
    fn odd_part(&mut self, x: &Bits, signed: bool) -> (Bits, Bits) {
        let (many, _) = integers::Method::TrailingZeros.circuit(&mut self.b, std::slice::from_ref(x), true);
        let odd = if signed { self.b.shr(x, &many) } else { self.b.ushr(x, &many) };
        self.is_odd_part(&odd, x, signed);
        (odd, many)
    }

    fn is_odd_part(&mut self, odd: &Bits, x: &Bits, signed: bool) {
        if odd != x && self.b.constant_value(odd).is_none() {
            self.rounds.odd_parts.entry(odd.clone()).or_insert_with(|| (x.clone(), signed));
        }
    }

    /// Notes what a shift to the right by `by` places leaves of `x`: its odd part where the places are its zeros, or some half
    /// of it.
    pub(super) fn shifted(&mut self, part: &Bits, x: &Bits, by: &Bits, signed: bool) {
        if self.b.takes_terms() || self.b.constant_value(x).is_some() {
            return;
        }
        if self.b.constant_value(by).is_none() && integers::Method::TrailingZeros.circuit(&mut self.b, std::slice::from_ref(x), true).0 == *by {
            self.is_odd_part(part, x, signed);
        } else {
            self.halved(part, x, by);
        }
    }

    /// Whether nothing makes these literals true together, where some numbers may show at once that something does. Or, where
    /// that is `enough`, whether none of these does.
    fn never_of(&mut self, some: &mut Tries, enough: bool, lits: &[Lit]) -> Result<bool, Stop> {
        Ok(!some.make(&self.b, lits) && (enough || self.never(lits)?))
    }

    /// The ways from the instruction `at` until it is reached again or the loop is left, from these locals and under these
    /// conditions. A loop inside that halves is done at once. `None` where a round does something else than computing. `some`
    /// has numbers for the locals. Where they are `enough`, the ways are the ones that these take.
    fn round(&mut self, class: &ClassFile, code: &Rc<Decoded>, at: usize, around: (u32, u32), locals: BTreeMap<u16, Bits>, given: Vec<Lit>, (some, enough): (&mut Tries, bool)) -> Result<Option<Vec<Way>>, Stop> {
        let (mut open, mut ways, mut steps) = (vec![(at, Vec::new(), locals, given)], Vec::new(), 0);
        while let Some((mut here, mut stack, mut locals, mut given)) = open.pop() {
            loop {
                steps += 1;
                if steps > STEPS || open.len() + ways.len() > WAYS {
                    return Ok(None);
                }
                if here != at {
                    if let Some(halving) = self.halving(class, code, here)? {
                        let Some(x) = locals.get(&halving.local).cloned() else { return Ok(None) };
                        let zero = self.b.is_zero(&x);
                        if !given.contains(&x[0]) && halving.counted.is_empty() && self.never_of(some, enough, &[&given[..], &[zero]].concat())? {
                            let (odd, _) = self.odd_part(&x, halving.signed);
                            given.push(odd[0]);
                            locals.insert(halving.local, odd);
                        }
                    }
                }
                let mut next = Some(here + 1);
                let mut branch = None;
                macro_rules! pop {
                    () => {
                        match stack.pop() {
                            Some(word) => word,
                            None => return Ok(None),
                        }
                    };
                }
                match &code.insns[here] {
                    Insn::Nop => {}
                    insn @ (Insn::IConst(_) | Insn::LConst(_) | Insn::Ldc(_)) => match constant(class, insn) {
                        Some((v, width)) => stack.push(self.b.constant(v, width)),
                        None => return Ok(None),
                    },
                    Insn::Load(_, local) => match locals.get(local) {
                        Some(word) => stack.push(word.clone()),
                        None => return Ok(None),
                    },
                    Insn::Store(_, local) => {
                        let word = pop!();
                        locals.insert(*local, word);
                    }
                    Insn::IInc(local, by) => {
                        let Some(word) = locals.get(local).cloned() else { return Ok(None) };
                        let by = self.b.constant(i64::from(*by), 32);
                        locals.insert(*local, self.b.add(&word, &by));
                    }
                    Insn::Arith(ArithOp::Neg, _) => {
                        let x = pop!();
                        stack.push(self.b.neg(&x));
                    }
                    Insn::Arith(op, _) => {
                        let (y, x) = (pop!(), pop!());
                        let by = self.b.constant_value(&y);
                        stack.push(match op {
                            ArithOp::Add => self.b.add(&x, &y),
                            ArithOp::Sub => self.b.sub(&x, &y),
                            ArithOp::And => self.b.and_bits(&x, &y),
                            ArithOp::Or => self.b.or_bits(&x, &y),
                            ArithOp::Xor => self.b.xor_bits(&x, &y),
                            ArithOp::Shl => self.b.shl(&x, &y),
                            ArithOp::Shr => self.b.shr(&x, &y),
                            ArithOp::Ushr => self.b.ushr(&x, &y),
                            ArithOp::Mul if by.is_some() => self.b.mul(&x, &y),
                            ArithOp::Div | ArithOp::Rem if by == Some(2) => {
                                let (quotient, left) = self.b.sdivrem(&x, &y);
                                if *op == ArithOp::Div { quotient } else { left }
                            }
                            _ => return Ok(None),
                        });
                    }
                    Insn::Convert(Kind::Int, _) => {
                        let x = pop!();
                        stack.push(self.b.sext(&x, 64));
                    }
                    Insn::Convert(..) => {
                        let x = pop!();
                        stack.push(self.b.trunc(&x, 32));
                    }
                    Insn::Cmp(_) => {
                        let (y, x) = (pop!(), pop!());
                        // The branch after it compares what this leaves with zero.
                        let (value, _) = integers::Method::Compare.circuit(&mut self.b, &[x, y], true);
                        stack.push(value);
                    }
                    Insn::If(cond, target) => {
                        let (x, zero) = (pop!(), self.b.constant(0, 32));
                        branch = Some((self.compare(*cond, &x, &zero), *target));
                    }
                    Insn::IfICmp(cond, target) => {
                        let (y, x) = (pop!(), pop!());
                        branch = Some((self.compare(*cond, &x, &y), *target));
                    }
                    Insn::Goto(target) => next = code.index.get(target).copied(),
                    Insn::InvokeStatic(i) => {
                        let Ok(m) = class.pool.member(*i) else { return Ok(None) };
                        let Some(method) = integers::method(&m.owner, &m.name, &m.descriptor).filter(|_| !self.cp.is_application(&m.owner)) else { return Ok(None) };
                        let Ok(descriptor) = MethodDescriptor::parse(&m.descriptor) else { return Ok(None) };
                        let Some(first) = stack.len().checked_sub(descriptor.params.len()) else { return Ok(None) };
                        let args = stack.split_off(first);
                        let (value, throws) = method.circuit(&mut self.b, &args, descriptor.ret != Type::Long);
                        if throws != FALSE {
                            return Ok(None);
                        }
                        stack.push(value);
                    }
                    _ => return Ok(None),
                }
                if let Some((taken, target)) = branch {
                    let there = code.index.get(&target).copied();
                    let [jumps, falls] = [taken, -taken].map(|side| [&given[..], &[side]].concat());
                    match (self.never_of(some, enough, &jumps)?, self.never_of(some, enough, &falls)?) {
                        (true, true) => break,
                        (true, false) => given = falls,
                        (false, true) => (next, given) = (there, jumps),
                        (false, false) => {
                            match there {
                                Some(there) if there != at && (around.0..=around.1).contains(&target) => open.push((there, stack.clone(), locals.clone(), jumps)),
                                Some(there) => ways.push(Way { given: jumps, locals: locals.clone(), back: there == at && stack.is_empty() }),
                                None => return Ok(None),
                            }
                            given = falls;
                        }
                    }
                }
                let Some(to) = next.filter(|&to| to < code.insns.len()) else { return Ok(None) };
                if to == at || !(around.0..=around.1).contains(&code.pcs[to]) {
                    ways.push(Way { given, locals, back: to == at && stack.is_empty() });
                    break;
                }
                here = to;
            }
        }
        Ok(Some(ways))
    }

    /// The loop with its head at this instruction, if it halves the number that it reads first while that is even.
    fn halving(&mut self, class: &ClassFile, code: &Rc<Decoded>, at: usize) -> Result<Option<Halving>, Stop> {
        let key = (Rc::as_ptr(code) as usize, at);
        if let Some(known) = self.rounds.halving.get(&key) {
            return Ok(known.clone());
        }
        self.rounds.halving.insert(key, None);
        self.rounds.codes.push(code.clone());
        let Insn::Load(kind @ (Kind::Int | Kind::Long), local) = code.insns[at] else { return Ok(None) };
        let Some(around) = code.loops.iter().copied().find(|(head, _)| *head == code.pcs[at]) else { return Ok(None) };
        let Some(uses) = numbers(class, code, around) else { return Ok(None) };
        let halves = |insn: &Insn| matches!(insn, Insn::Arith(ArithOp::Div | ArithOp::Shr | ArithOp::Ushr, of) if *of == kind);
        if !code.insns.iter().zip(&code.pcs).any(|(insn, pc)| (around.0..=around.1).contains(pc) && halves(insn)) {
            return Ok(None);
        }
        let locals: BTreeMap<u16, Bits> = uses.iter().map(|(&l, &long)| (l, self.b.fresh(if long { 64 } else { 32 }))).collect();
        let x = locals[&local].clone();
        let zero = self.b.is_zero(&x);
        let mut some = some_for(&locals, |of, v| if of == local { v & !1 } else { v });
        let one = self.b.constant(1, 32);
        let half = [true, false].map(|signed| if signed { self.b.shr(&x, &one) } else { self.b.ushr(&x, &one) });
        let mut found: Option<Halving> = None;
        // On the numbers first. Most loops do something else, which these show at little cost.
        for enough in [true, false] {
            found = None;
            let Some(ways) = self.round(class, code, at, around, locals.clone(), vec![-x[0], -zero], (&mut some, enough))? else { return Ok(None) };
            for way in &ways {
                if !way.back {
                    return Ok(None);
                }
                let [signed, unsigned] = [&half[0], &half[1]].map(|half| self.b.eq(&way.locals[&local], half));
                let signed = if self.never_of(&mut some, enough, &[&way.given[..], &[-signed]].concat())? {
                    true
                } else if self.never_of(&mut some, enough, &[&way.given[..], &[-unsigned]].concat())? {
                    false
                } else {
                    return Ok(None);
                };
                let mut counted = Vec::new();
                for (&other, before) in locals.iter().filter(|(l, _)| **l != local) {
                    let after = &way.locals[&other];
                    if after == before || !code.live[at].get(usize::from(other)).copied().unwrap_or(true) {
                        continue;
                    }
                    // A count of the rounds, which one more makes one more.
                    let more = self.b.sub(after, before);
                    match self.b.constant_value(&more) {
                        Some(more) => counted.push((other, more)),
                        None => return Ok(None),
                    }
                }
                let this = Halving { local, signed, counted };
                if found.as_ref().is_some_and(|f| *f != this) {
                    return Ok(None);
                }
                found = Some(this);
            }
        }
        self.rounds.halving.insert(key, found.clone());
        Ok(found)
    }

    /// The loop around this instruction, if a round of it from here does a step of the binary algorithm.
    fn subtracting(&mut self, class: &ClassFile, code: &Rc<Decoded>, at: usize) -> Result<Option<Subtracting>, Stop> {
        let key = (Rc::as_ptr(code) as usize, at);
        if let Some(known) = self.rounds.subtracting.get(&key) {
            return Ok(known.clone());
        }
        self.rounds.subtracting.insert(key, None);
        self.rounds.codes.push(code.clone());
        let Some(around) = loop_around(code, code.pcs[at]).filter(|(head, _)| !self.rounds.places.contains_key(&(key.0, *head))) else { return Ok(None) };
        let Some(uses) = numbers(class, code, around) else { return Ok(None) };
        let inside = || code.insns.iter().zip(&code.pcs).filter(|(_, pc)| (around.0..=around.1).contains(pc)).map(|(insn, _)| insn);
        let has = |wanted: fn(&Insn) -> bool| inside().any(wanted);
        if !has(|i| matches!(i, Insn::Arith(ArithOp::Sub, _))) || !has(|i| matches!(i, Insn::Arith(ArithOp::Div | ArithOp::Shr | ArithOp::Ushr, _))) {
            return Ok(None);
        }
        // The numbers that a round changes and that are read after it.
        let written = |local: u16| inside().any(|insn| matches!(insn, Insn::Store(_, l) | Insn::IInc(l, _) if *l == local));
        let live = |local: u16| code.live[at].get(usize::from(local)).copied().unwrap_or(true);
        let changed: Vec<(u16, bool)> = uses.iter().map(|(&l, &long)| (l, long)).filter(|&(l, _)| written(l) && live(l)).collect();
        let [(p, long), (q, other)] = changed[..] else { return Ok(None) };
        if long != other {
            return Ok(None);
        }
        let width = if long { 64 } else { 32 };
        let locals: BTreeMap<u16, Bits> = uses.iter().map(|(&l, &long)| (l, self.b.fresh(if long { 64 } else { 32 }))).collect();
        let (a, b) = (locals[&p].clone(), locals[&q].clone());
        let equal = self.b.eq(&a, &b);
        // Two numbers of one sign have a difference that fits, and none that is odd if they are not.
        let difference = self.b.sub(&a, &b);
        let size = self.b.abs(&difference);
        let (odd, _) = self.odd_part(&size, true);
        let less = self.b.slt(&a, &b);
        let mut both = [false; 2];
        for (negative, does) in [true, false].into_iter().zip(&mut both) {
            let sign = |bits: &Bits| if negative { bits[width - 1] } else { -bits[width - 1] };
            let given = vec![a[0], b[0], sign(&a), sign(&b), -equal];
            let mut some = some_for(&locals, |local, v| match [p, q].contains(&local) {
                true => if (v < 0) == negative { v | 1 } else { -(v | 1) },
                false => v,
            });
            let stays = if negative { self.b.ite_bits(less, &b, &a) } else { self.b.ite_bits(less, &a, &b) };
            let left = if negative { self.b.neg(&odd) } else { odd.clone() };
            // On the numbers first, as above: at most places a round does something else.
            for enough in [true, false] {
                let Some(ways) = self.round(class, code, at, around, locals.clone(), given.clone(), (&mut some, enough))? else { return Ok(None) };
                *does = !ways.is_empty() && ways.iter().all(|way| way.back);
                for way in &ways {
                    let [mut one, mut two] = [FALSE; 2];
                    for (side, (first, second)) in [(&mut one, (&stays, &left)), (&mut two, (&left, &stays))] {
                        let (first, second) = (self.b.eq(&way.locals[&p], first), self.b.eq(&way.locals[&q], second));
                        *side = self.b.and(first, second);
                    }
                    let step = self.b.or(one, two);
                    *does = *does && !some.make(&self.b, &[&way.given[..], &[-step]].concat());
                    // For as many twos as the difference can have, one after the other: the shifts are by constants then.
                    let mut twos = way.given.clone();
                    for i in 0..width {
                        if enough || !*does {
                            break;
                        }
                        *does = self.never(&[&twos[..], &[difference[i], -step]].concat())?;
                        twos.push(-difference[i]);
                    }
                }
                if !*does {
                    break;
                }
            }
        }
        let found = both.contains(&true).then_some(Subtracting { numbers: (p, q), negative: both[0], positive: both[1] });
        if found.is_some() {
            self.rounds.places.insert((key.0, around.0), at);
        }
        self.rounds.subtracting.insert(key, found.clone());
        Ok(found)
    }

    /// Whether loops are done at once here at all.
    fn at_once(&self, path: &Path) -> bool {
        self.loops_at_once && path.probing.is_none() && !path.loose && self.pure.is_none() && self.frame.is_none() && !self.b.takes_terms()
    }

    /// Takes the twos out of a number at once, where the path is at the head of a loop that does it.
    pub(super) fn halve_at_once(&mut self, path: &mut Path) -> Result<(), Stop> {
        let frame = path.frames.last().expect("a frame");
        let (at, Insn::Load(_, local)) = (frame.at, &frame.code.insns[frame.at]) else { return Ok(()) };
        let Some(Some(Val::I(x) | Val::J(x))) = frame.locals.get(usize::from(*local)) else { return Ok(()) };
        if !self.at_once(path) || self.b.constant_value(x).is_some() || x[0] == TRUE || path.cond.contains(&x[0]) || !frame.code.loops.iter().any(|(head, _)| *head == frame.pc()) {
            return Ok(());
        }
        let (class, code, x) = (frame.class.clone(), frame.code.clone(), x.clone());
        let Some(found) = self.halving(&class, &code, at)? else { return Ok(()) };
        let zero = self.b.is_zero(&x);
        if !self.implied(path, -zero)? {
            return Ok(());
        }
        let (odd, many) = self.odd_part(&x, found.signed);
        self.hold(&path.cond, "an odd part", &[&odd, &x], |v| v[0] == odd_part_of(v[1], odd.len(), found.signed));
        for (counter, by) in &found.counted {
            let slot = &mut path.frames.last_mut().expect("a frame").locals[usize::from(*counter)];
            let Some(Val::I(before) | Val::J(before)) = slot.clone() else { return unsupported("a count of rounds that is no number") };
            let width = before.len();
            let (by, many) = (self.b.constant(*by, width), self.b.zext(&many, width));
            let more = self.b.mul(&many, &by);
            let after = self.b.add(&before, &more);
            *slot = Some(if width == 64 { Val::J(after) } else { Val::I(after) });
        }
        if odd[0] != TRUE {
            path.cond.push(odd[0]);
        }
        path.frames.last_mut().expect("a frame").locals[usize::from(found.local)] = Some(if odd.len() == 64 { Val::J(odd) } else { Val::I(odd) });
        self.odd_parts += 1;
        Ok(())
    }

    /// Finds the common divisor of two odd numbers at once, where the path is in a loop that does it by subtracting and halving.
    pub(super) fn subtract_at_once(&mut self, path: &mut Path) -> Result<(), Stop> {
        let frame = path.frames.last().expect("a frame");
        let at = frame.at;
        if !frame.stack.is_empty() || frame.code.loops.is_empty() || !self.at_once(path) {
            return Ok(());
        }
        let (class, code) = (frame.class.clone(), frame.code.clone());
        let Some(found) = self.subtracting(&class, &code, at)? else { return Ok(()) };
        let word = |local: u16| match &path.frames.last().expect("a frame").locals[usize::from(local)] {
            Some(Val::I(word) | Val::J(word)) => Some(word.clone()),
            _ => None,
        };
        let (Some(a), Some(b)) = (word(found.numbers.0), word(found.numbers.1)) else { return Ok(()) };
        if a == b {
            return Ok(());
        }
        let odd = |value: i64| value & 1 == 1;
        let (few, values, other) = match self.few_values(path, &b, odd)? {
            Some(values) => (b.clone(), values, a.clone()),
            None => match self.few_values(path, &a, odd)? {
                Some(values) => (a.clone(), values, b.clone()),
                None => return Ok(()),
            },
        };
        let (negative, width) = (values.first().is_some_and(|v| *v < 0), other.len());
        let does = if negative { found.negative } else { found.positive };
        if !does || self.b.constant_value(&other).is_some() {
            return Ok(());
        }
        // Both are odd and of one sign, as the numbers of the round were.
        for word in [&few, &other] {
            let sign = if negative { word[width - 1] } else { -word[width - 1] };
            if !self.implied(path, word[0])? || !self.implied(path, sign)? {
                return Ok(());
            }
        }
        let before = self.before_halving(path, &other)?;
        let Some(common) = self.common_with(path, &few, &values, &before)? else { return Ok(()) };
        let common = if negative { self.b.neg(&common) } else { common };
        self.hold(&path.cond, "a common divisor", &[&common, &a, &b], |v| i128::from(v[0]).abs() == gcd(v[1].into(), v[2].into()).abs() && (v[0] < 0) == negative);
        let frame = path.frames.last_mut().expect("a frame");
        for local in [found.numbers.0, found.numbers.1] {
            frame.locals[usize::from(local)] = Some(if width == 64 { Val::J(common.clone()) } else { Val::I(common.clone()) });
        }
        self.common_divisors += 1;
        Ok(())
    }

    /// A number with the same odd divisors that this one came from by halving it while it was even, or by a change of sign.
    fn before_halving(&mut self, path: &mut Path, x: &Bits) -> Result<Bits, Stop> {
        let mut x = x.clone();
        for _ in 0..x.len() {
            let sum = self.b.sum_of(&x);
            if let (&[(id, -1)], 0) = (sum.terms(), sum.constant()) {
                let turned = self.b.word_of(id);
                if turned.len() == x.len() && turned != x {
                    x = turned;
                    continue;
                }
            }
            if let Some((whole, signed)) = self.rounds.odd_parts.get(&x).cloned() {
                // Without its sign a negative number is another one.
                let negative = self.b.negative(&whole);
                if signed || self.implied(path, -negative)? {
                    x = whole;
                    continue;
                }
            }
            if let Some((whole, times)) = self.rounds.halves.get(&x).cloned() {
                let part = self.b.shr(&whole, &times);
                let back = self.b.shl(&part, &times);
                let (half, exact) = (self.b.eq(&part, &x), self.b.eq(&back, &whole));
                if self.implied(path, half)? && self.implied(path, exact)? {
                    x = whole;
                    continue;
                }
            }
            break;
        }
        Ok(x)
    }
}
