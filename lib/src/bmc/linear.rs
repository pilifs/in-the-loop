//! What the comparisons of a question say of its numbers, worked out as arithmetic.
//!
//! That a copy of `n` places from `at + done` on stays inside an array follows from a few inequalities. A solver over bits has to find
//! it carry by carry, and takes seconds where there are three sums in a row. Here the numbers are the unknowns of a system of
//! linear inequalities, and a question whose inequalities have no solution among the rational numbers has no model either.
//!
//! What a number was made of and what a literal says of two numbers is noted while the circuits are built ([`Made`]). Some facts are
//! one of several things ([`Item`]): a sum of machine integers is the sum of the numbers, or two to its width more or less, one of
//! two numbers that differ is the lesser, and the lowest bits of a number are that number where it fits. The numbers that the
//! inequalities allow say which of these facts to look at: one that holds there is left alone, and of one that does not each thing it
//! may be is tried ([`Question::search`]). How a number was made is looked at only once such a thing speaks of it: where paths were
//! joined, most numbers are of ones that were not taken.
//!
//! Of the choices that a contradiction rests on one is wrong. That is remembered as a clause of what they stand for
//! ([`Question::learn`]), the search goes on from where all but the last of them were made, and a choice that many contradictions
//! rested on is made first from then on.
//!
//! Numbers that all of it holds of are a model as far as it was followed, and are handed on as such ([`Point`]): whoever asked sees
//! whether they are one. A refutation is a row of the tableau ([`Tableau`]) whose sides cannot be equal
//! within the bounds of its unknowns. That the row follows from the facts is checked anew against the forms as they were given
//! ([`Tableau::clash`]), so that a mistake in the search refutes nothing. All numbers are exact. One that outgrows its 128 bits
//! ends the work without an answer, as so many steps do ([`MOST_STEPS`]), and no clock is asked, so that an answer is the same on
//! every machine.
//!
//! One question mostly begins as the one before it did, with what holds on a path, so that what was worked out for that is kept
//! ([`Kept`]).

use super::bits::{Bits, GateHasher, Lit, FALSE, TRUE};
use std::hash::BuildHasherDefault;
use std::rc::Rc;

/// Every key here is a literal or an unknown, or is made of some, and a question looks up millions of them.
type HashMap<K, V> = std::collections::HashMap<K, V, BuildHasherDefault<GateHasher>>;
type HashSet<K> = std::collections::HashSet<K, BuildHasherDefault<GateHasher>>;

/// How many steps a question has at first: how often the tableau is asked, and turned to answer.
pub(super) const FIRST_STEPS: u32 = 50_000;

/// The most steps for a question that is asked again.
pub(super) const MOST_STEPS: u32 = 400_000;

/// The steps for one of many statements ([`implied`]).
const FEW_STEPS: u32 = 300;

/// The most numbers and the most literals that are looked at for one question.
const MOST_NUMBERS: usize = 2048;
const MOST_LITERALS: usize = 8192;

/// How often the tableau is turned for some numbers before the order is one that is sure to end ([`Tableau::enters`]).
const MOST_CHOSEN: u32 = 40;

/// How many facts are looked at before one is chosen to try each thing it may be.
const MOST_WEIGHED: usize = 16;

/// How far a literal is followed through the gates it is made of, to see whether it holds of some numbers.
const MOST_DEEP: u32 = 12;

/// How a number was made of others, modulo two to its width.
#[derive(Debug, Clone, PartialEq, Eq)]
pub(super) enum Of {
    Sum(Bits, Bits),
    Difference(Bits, Bits),
    /// The first where the literal holds, and the second elsewhere.
    Choice(Lit, Bits, Bits),
    /// What an array that may hold anything holds at a place: one value for one place.
    Read(u64, Bits),
    /// The lowest bits of a wider number, which are that number where it fits.
    Low(Bits),
}

/// What a literal says of two numbers of one width.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Says {
    /// The first is less than the second.
    Less,
    /// The same of the two read without a sign.
    Under,
    Same,
}

/// What the numbers were made of, by their bits, and what the literals say. A number is known by its bits without the sign said again
/// ([`stripped`]), and with the width it was made at.
#[derive(Debug, Default)]
pub(super) struct Made {
    /// Narrower numbers are not noted.
    least: usize,
    numbers: HashMap<Rc<[Lit]>, (Of, usize)>,
    /// The number whose sign a literal is.
    signs: HashMap<Lit, Rc<[Lit]>>,
    says: HashMap<Lit, (Says, Bits, Bits)>,
}

fn known(l: Lit) -> bool {
    l == TRUE || l == FALSE
}

/// The bits without the top ones that say the sign again: the same number as a signed one.
fn stripped(bits: &[Lit]) -> &[Lit] {
    let mut width = bits.len();
    while width > 1 && bits[width - 1] == bits[width - 2] {
        width -= 1;
    }
    &bits[..width]
}

/// The signed number of bits that are all known.
fn number(bits: &[Lit]) -> Option<i128> {
    let top = bits.len() - 1;
    let of = |(i, &l): (usize, &Lit)| if l != TRUE { 0 } else if i == top { -(1i128 << i) } else { 1i128 << i };
    bits.iter().all(|&l| known(l)).then(|| bits.iter().enumerate().map(of).sum())
}

/// The bits of two numbers that `says` speaks of. Two that were widened without a sign are the same where they were before.
fn narrowed<'b>(says: Says, a: &'b [Lit], b: &'b [Lit]) -> (&'b [Lit], &'b [Lit]) {
    let (mut a, mut b) = (stripped(a), stripped(b));
    while says == Says::Same && a.len() == b.len() && a.len() > 1 && (a.last(), b.last()) == (Some(&FALSE), Some(&FALSE)) {
        (a, b) = (&a[..a.len() - 1], &b[..b.len() - 1]);
    }
    (a, b)
}

impl Made {
    pub(super) fn of_width(least: usize) -> Made {
        Made { least, ..Made::default() }
    }

    /// Notes that `out` was made so.
    pub(super) fn number(&mut self, out: &Bits, of: impl FnOnce() -> Of) {
        // The arithmetic encoding uses signed i128 powers of two for wraparound.
        // Only JVM-sized words enter it. Wider intermediate circuits stay with SAT.
        if out.len() > 64 || out.len() < self.least || out.iter().all(|&l| known(l)) {
            return;
        }
        let key = stripped(out);
        if self.numbers.contains_key(key) {
            return;
        }
        let of = of();
        // A zipped circuit can be narrower than an operand. Its full value
        // cannot be used as an operand at the width of the result.
        if let Of::Sum(a, b) | Of::Difference(a, b) | Of::Choice(_, a, b) = &of {
            if a.len() != out.len() || b.len() != out.len() {
                return;
            }
        }
        // One that folded to its operand is no new number.
        let folded = match &of {
            Of::Sum(a, b) | Of::Difference(a, b) | Of::Choice(_, a, b) => out == a || out == b,
            Of::Low(of) => stripped(of) == key,
            Of::Read(..) => false,
        };
        if !folded {
            let key: Rc<[Lit]> = key.into();
            self.signs.entry(key[key.len() - 1]).or_insert_with(|| key.clone());
            self.numbers.insert(key, (of, out.len()));
        }
    }

    /// Notes what `lit` says.
    pub(super) fn says(&mut self, lit: Lit, says: Says, a: &Bits, b: &Bits) {
        if a.len() > 64 || a.len() != b.len() || a.len() < self.least || known(lit) || self.says.contains_key(&lit) {
            return;
        }
        if says == Says::Less && a.last() == Some(&lit) && b.iter().all(|&bit| bit == FALSE) {
            self.signs.entry(lit).or_insert_with(|| stripped(a).into());
        } else {
            self.says.insert(lit, (says, a.clone(), b.clone()));
        }
    }

    /// Whether the sign of a number, which `gate` says more of, says nothing but that. One that was put together bit by bit is negative
    /// where one of several bits is set, say, and one that is minus one or a byte is so by what the choice was made on.
    fn plain(&self, number: &[Lit], gate: &Gate) -> bool {
        match self.numbers.get(number) {
            None => false,
            Some((Of::Choice(first, ..), _)) => matches!(gate, Gate::Ite(own, ..) if own.abs() == first.abs()),
            Some(_) => true,
        }
    }

    /// What `lit` says of two numbers, and whether it says that or the opposite.
    fn said(&self, lit: Lit) -> Option<(bool, &(Says, Bits, Bits))> {
        self.says.get(&lit).map(|said| (true, said)).or_else(|| self.says.get(&-lit).map(|said| (false, said)))
    }

    /// The number whose sign `lit` is, and whether it says that it is negative or the opposite.
    fn sign(&self, lit: Lit) -> Option<(bool, &Rc<[Lit]>)> {
        self.signs.get(&lit).map(|number| (true, number)).or_else(|| self.signs.get(&-lit).map(|number| (false, number)))
    }
}

/// What a gate over two literals is, as far as it is followed here.
pub(super) enum Gate {
    And(Lit, Lit),
    Ite(Lit, Lit, Lit),
    Other,
}

/// What ends the work on what is known.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Stop {
    /// It contradicts itself, which rests on these choices ([`Choices`]).
    Clash(Choices),
    /// It is more than is worked out here.
    Enough,
}

/// Which of the choices that are open something rests on, by how many there were before each.
type Choices = u128;

/// The most choices that are open at once.
const MOST_OPEN: u32 = 128;

/// Numbers that everything holds of that was followed: the ones that were made of no others, and what the arrays that were read hold at
/// which places. And the literals that were taken to hold with them.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub(super) struct Point {
    pub(super) lits: Vec<Lit>,
    pub(super) numbers: Vec<(Bits, i64)>,
    pub(super) places: Vec<(u64, i64, i64)>,
}

/// What the numbers of a question say of it.
#[derive(Debug, PartialEq, Eq)]
pub(super) enum Answer {
    /// The literals cannot hold together.
    Refuted,
    /// A model, unless something that was not followed stands against it.
    Fits(Point),
    Open,
}

/// What was worked out for a question, for the next one.
#[derive(Default)]
pub(super) struct Kept {
    /// Its literals, each with what there was before it and how many lessons.
    lits: Vec<(Lit, Mark, usize)>,
    known: Known,
    /// How many numbers there were for the first one.
    numbers: usize,
}

/// What the literals say of numbers together, as far as `most` steps go. `gate` says what a variable is. A question that is asked again
/// goes on where it was left.
pub(super) fn ask(kept: &mut Option<Kept>, made: &Made, gate: &dyn Fn(usize) -> Gate, lits: &[Lit], most: u32) -> Answer {
    let mut had = kept.take().unwrap_or_default();
    let mut shared = had.lits.iter().zip(lits).take_while(|((had, ..), lit)| had == *lit).count();
    // Numbers that no question speaks of any more are not forgotten one by one.
    if shared == 0 || had.known.unknowns.len() > had.numbers + 128 {
        (had, shared) = (Kept::default(), 0);
    }
    let mut question = Question { made, gate, known: had.known };
    if let Some(&(_, mark, lessons)) = had.lits.get(shared) {
        question.back_to(mark);
        question.forget(lessons);
    }
    had.lits.truncate(shared);
    question.tableau.tidy();
    question.steps = most;
    question.found = None;
    // The last one is what is asked, mostly, and the ones before it hold for the next question too. Some numbers for those, and what
    // comes to one thing with them, are found once.
    let found = (shared..lits.len()).try_for_each(|k| {
        if k + 1 == lits.len() && k > shared {
            match question.search() {
                Err(Stop::Enough) if !question.tableau.broken => {}
                other => other?,
            }
            question.steps = most;
        }
        had.lits.push((lits[k], question.mark(), question.lessons.len()));
        question.assume(lits[k], 0)
    }).and_then(|()| question.search());
    let point = question.found.take();
    had.known = question.known;
    if had.numbers == 0 {
        had.numbers = had.known.unknowns.len();
    }
    if !had.known.tableau.broken {
        // What contradicts itself is no beginning.
        if matches!(found, Err(Stop::Clash(_))) {
            if let Some((_, mark, lessons)) = had.lits.pop() {
                let mut question = Question { made, gate, known: had.known };
                question.back_to(mark);
                question.forget(lessons);
                had.known = question.known;
            }
        }
        *kept = Some(had);
    }
    match found {
        Err(Stop::Clash(_)) => Answer::Refuted,
        Err(Stop::Enough) => Answer::Open,
        Ok(()) => point.map_or(Answer::Open, Answer::Fits),
    }
}

/// Of the literals in `order`, the ones that follow, by what they say of numbers, from `kept` and those before them that do not.
pub(super) fn implied(made: &Made, gate: &dyn Fn(usize) -> Gate, kept: &[Lit], order: &[Lit]) -> HashSet<Lit> {
    let mut found = HashSet::default();
    // Two statements may be one literal, which does not say itself.
    let mut seen: HashSet<Lit> = kept.iter().copied().collect();
    let mut question = Question { made, gate, known: Known::default() };
    question.steps = FIRST_STEPS;
    let _ = kept.iter().try_for_each(|&lit| question.assume(lit, 0)).and_then(|()| {
        order.iter().filter(|&&lit| seen.insert(lit)).try_for_each(|&lit| {
            question.meet(lit)?;
            // Some numbers that all so far holds of are where the search for others begins. Nothing is said of a state that there is
            // none of.
            question.steps = FEW_STEPS;
            question.tableau.tidy();
            match question.search() {
                Err(Stop::Enough) if !question.tableau.broken => {}
                other => other?,
            }
            question.steps = FEW_STEPS;
            match question.tried(-lit) {
                Err(Stop::Clash(_)) => {
                    found.insert(lit);
                    Ok(())
                }
                Err(Stop::Enough) if question.tableau.broken => Err(Stop::Enough),
                _ => question.assume(lit, 0),
            }
        })
    });
    found
}

/// `coefficients · unknowns + constant`.
#[derive(Debug, Clone, Default)]
struct Form {
    of: Vec<(usize, i128)>,
    constant: i128,
}

impl Form {
    fn constant(constant: i128) -> Form {
        Form { of: Vec::new(), constant }
    }

    fn unknown(x: usize) -> Form {
        Form { of: vec![(x, 1)], constant: 0 }
    }

    fn less(&self, other: &Form) -> Result<Form, Stop> {
        self.plus(other, -1)
    }

    fn plus(&self, other: &Form, times: i128) -> Result<Form, Stop> {
        let sum = || {
            let mut of = self.of.clone();
            for &(x, by) in &other.of {
                let by = by.checked_mul(times)?;
                match of.iter_mut().find(|(y, _)| *y == x) {
                    Some((_, had)) => *had = had.checked_add(by)?,
                    None => of.push((x, by)),
                }
            }
            of.retain(|(_, by)| *by != 0);
            Some(Form { of, constant: self.constant.checked_add(other.constant.checked_mul(times)?)? })
        };
        sum().ok_or(Stop::Enough)
    }
}

/// One of the things that a fact may be. Where the literal `by` holds, so do the others, and the forms are zero or less. How the unknown
/// `asks` was made is looked at then, and not before: where paths were joined most numbers are of ones that were not taken.
#[derive(Debug, Clone)]
struct Side {
    by: Lit,
    lits: Vec<Lit>,
    forms: Vec<Form>,
    asks: Option<usize>,
}

impl Side {
    fn all(&self) -> impl Iterator<Item = &Lit> {
        std::iter::once(&self.by).chain(&self.lits)
    }
}

/// The first literal that stands for a thing that a fact may be and is said by no literal of the question ([`Question::named`]).
const NAMES: Lit = 1 << 30;

/// What such a thing is of. It is the same whenever it is met again.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
enum What {
    /// An expression recorded once for this word in Made::numbers.
    Number(usize),
    /// A zero extension inferred before an expression for the same bits was recorded.
    ZeroExtension(usize),
    /// Two reads of an array.
    Reads(usize, usize),
    /// A gate's branches and the alternatives of a comparison can describe
    /// the same literal. A later comparison may also describe its opposite.
    Gate(Lit),
    Comparison(Lit, bool),
    /// An unknown, and the whole number below what it was.
    Part(usize, i128),
}

/// That one form is less than the other, of whole numbers.
fn under(one: &Form, other: &Form) -> Result<Form, Stop> {
    one.less(other)?.plus(&Form::constant(1), 1)
}

/// That two forms are the same.
fn same(one: &Form, other: &Form) -> Result<Vec<Form>, Stop> {
    Ok(vec![one.less(other)?, other.less(one)?])
}

/// A fact that is one of several things, the likeliest first.
#[derive(Debug)]
struct Item {
    sides: Vec<Side>,
    /// Whether it says what a sum is. What the numbers at hand are says little while that is open.
    sum: bool,
    /// What it rests on.
    why: Choices,
}

/// What was added, to be taken back.
enum Added {
    Held(Lit),
    Met(usize),
    Read,
    Waiting,
    Settled(usize),
}

/// How much there was, of what is known and of the bounds.
type Mark = (usize, usize);

/// What is known, and what may be tried on top of it.
struct Question<'a> {
    made: &'a Made,
    gate: &'a dyn Fn(usize) -> Gate,
    known: Known,
}

impl std::ops::Deref for Question<'_> {
    type Target = Known;

    fn deref(&self) -> &Known {
        &self.known
    }
}

impl std::ops::DerefMut for Question<'_> {
    fn deref_mut(&mut self) -> &mut Known {
        &mut self.known
    }
}

#[derive(Default)]
struct Known {
    tableau: Tableau,
    /// The unknown of each number, by its bits, and the ones whose sign a literal is.
    unknowns: HashMap<Bits, usize>,
    bits: HashMap<usize, Rc<[Lit]>>,
    signs: HashMap<Lit, Vec<usize>>,
    /// The literals that hold and what each rests on, the numbers whose making was looked at, and the reads among them: of which array,
    /// at which place, and what is there.
    hold: HashMap<Lit, Choices>,
    met: HashSet<usize>,
    reads: Vec<(u64, Form, usize)>,
    /// The facts that are one of several things, and whether one of these was taken.
    wait: Vec<(Rc<Item>, bool)>,
    /// The facts that are out of one of these things where a literal does not hold, by that literal.
    needs: HashMap<Lit, Vec<usize>>,
    /// The literals that stand for those things.
    names: HashMap<(What, usize), Lit>,
    /// What was learnt of the choices that led to a contradiction: one of these literals holds. And which speak of a literal.
    lessons: Vec<Vec<Lit>>,
    speak: HashMap<Lit, Vec<usize>>,
    /// How often a choice was one that a contradiction rested on, a late one more than one before it, and what the next one adds.
    heat: HashMap<Lit, u64>,
    warms: u64,
    /// The ones that were not looked at yet with the literals that hold.
    new: Vec<usize>,
    trail: Vec<Added>,
    /// How many choices are open.
    open: u32,
    steps: u32,
    /// The numbers that were found last.
    found: Option<Point>,
}

impl Question<'_> {
    fn mark(&self) -> Mark {
        (self.trail.len(), self.tableau.trail.len())
    }

    /// The literal that stands for the `n`-th thing that a fact may be.
    fn named(&mut self, what: What, n: usize) -> Lit {
        let next = NAMES + self.names.len() as Lit;
        *self.names.entry((what, n)).or_insert(next)
    }

    fn side(&mut self, what: What, n: usize, forms: Vec<Form>) -> Side {
        Side { by: self.named(what, n), lits: Vec::new(), forms, asks: None }
    }

    fn waits(&mut self, sides: Vec<Side>, sum: bool, why: Choices) {
        let k = self.wait.len();
        for &lit in sides.iter().flat_map(|side| side.all()) {
            self.needs.entry(lit).or_default().push(k);
        }
        self.new.push(k);
        self.wait.push((Rc::new(Item { sides, sum, why }), false));
        self.trail.push(Added::Waiting);
    }

    /// Takes in what the fact at `k` may be where the literals that hold leave one thing. Its literals are handed on.
    fn left(&mut self, k: usize, todo: &mut Vec<(Lit, Choices)>) -> Result<(), Stop> {
        let (item, taken) = &self.wait[k];
        if *taken {
            return Ok(());
        }
        let (mut why, mut only) = (item.why, None);
        for side in &item.sides {
            match side.all().find_map(|lit| if *lit == FALSE { Some(0) } else { self.hold.get(&-lit).copied() }) {
                Some(because) => why |= because,
                None if only.is_some() => return Ok(()),
                None => only = Some(side.clone()),
            }
        }
        let Some(side) = only else { return Err(Stop::Clash(why)) };
        self.settle(k);
        todo.extend(side.all().map(|&lit| (lit, why)));
        side.forms.iter().try_for_each(|form| self.at_most_zero(form, why))?;
        side.asks.map_or(Ok(()), |unknown| self.look(unknown))
    }

    fn settle(&mut self, k: usize) {
        self.wait[k].1 = true;
        self.trail.push(Added::Settled(k));
    }

    /// Takes back what was added since.
    fn back_to(&mut self, (mark, bounds): Mark) {
        while self.trail.len() > mark {
            match self.trail.pop().expect("one is left") {
                Added::Held(lit) => {
                    self.hold.remove(&lit);
                }
                Added::Met(unknown) => {
                    self.met.remove(&unknown);
                }
                Added::Read => {
                    self.reads.pop();
                }
                Added::Waiting => {
                    let (item, _) = self.wait.pop().expect("one was added");
                    for lit in item.sides.iter().flat_map(|side| side.all()) {
                        self.needs.get_mut(lit).expect("it was noted").pop();
                    }
                }
                Added::Settled(k) => self.wait[k].1 = false,
            }
        }
        let waiting = self.wait.len();
        self.new.retain(|&k| k < waiting);
        self.tableau.back_to(bounds);
    }

    /// The unknown that is the number of these bits, signed, or the number that they are.
    fn unknown(&mut self, bits: &[Lit]) -> Result<Result<usize, i128>, Stop> {
        if !(1..=64).contains(&bits.len()) {
            return Err(Stop::Enough);
        }
        let key = stripped(bits);
        let top = key.len() - 1;
        if let Some(number) = number(key) {
            return Ok(Err(number));
        }
        let unknown = match self.unknowns.get(key) {
            Some(&unknown) => unknown,
            None => {
                if self.unknowns.len() >= MOST_NUMBERS {
                    return Err(Stop::Enough);
                }
                let (lo, hi) = (-(1i128 << top), (1i128 << top) - 1);
                let unknown = self.tableau.unknown(if key[top] == FALSE { 0 } else { lo }, if key[top] == TRUE { -1 } else { hi });
                self.unknowns.insert(key.to_vec(), unknown);
                self.bits.insert(unknown, key.into());
                self.signs.entry(key[top]).or_default().push(unknown);
                unknown
            }
        };
        if let Some(&why) = self.hold.get(&key[top]) {
            self.tableau.bound(unknown, true, -1, why)?;
        }
        if let Some(&why) = self.hold.get(&-key[top]) {
            self.tableau.bound(unknown, false, 0, why)?;
        }
        Ok(Ok(unknown))
    }

    /// The number of these bits, signed, as a form, and as nothing but that.
    fn bare(&mut self, bits: &[Lit]) -> Result<Form, Stop> {
        Ok(self.unknown(bits)?.map_or_else(Form::constant, Form::unknown))
    }

    /// The same, with what it was made of.
    fn form(&mut self, bits: &[Lit]) -> Result<Form, Stop> {
        let of = self.unknown(bits)?;
        if let Ok(unknown) = of {
            self.look(unknown)?;
        }
        Ok(of.map_or_else(Form::constant, Form::unknown))
    }

    /// Looks at what a number was made of, once. It is so whatever else holds.
    fn look(&mut self, unknown: usize) -> Result<(), Stop> {
        if !self.met.insert(unknown) {
            return Ok(());
        }
        self.trail.push(Added::Met(unknown));
        let (key, made) = (self.bits[&unknown].clone(), self.made);
        let (is, top) = (Form::unknown(unknown), key.len() - 1);
        if let Some((of, width)) = made.numbers.get(&key[..]) {
            self.look_at(unknown, of, *width)?;
        } else if key[top] == FALSE && made.numbers.contains_key(stripped(&key[..top])) {
            // A number that was widened without a sign is what it was, or two to its width more where that was negative.
            let was = self.form(&key[..top])?;
            let mut plain = same(&is, &was)?;
            plain.push(Form::default().less(&was)?);
            let mut more = same(&is, &was.plus(&Form::constant(1i128 << top), 1)?)?;
            more.push(was.plus(&Form::constant(1), 1)?);
            let what = What::ZeroExtension(unknown);
            let sides = vec![self.side(what, 0, plain), self.side(what, 1, more)];
            self.waits(sides, false, 0);
        }
        Ok(())
    }

    /// Takes in how a number was made.
    fn look_at(&mut self, unknown: usize, of: &Of, width: usize) -> Result<(), Stop> {
        let (is, what) = (&Form::unknown(unknown), What::Number(unknown));
        match of {
            Of::Sum(a, b) | Of::Difference(a, b) => {
                let sum = self.form(a)?.plus(&self.form(b)?, if matches!(of, Of::Sum(..)) { 1 } else { -1 })?;
                // Two numbers of a width are no further out than twice as far, so that a sum that is too great or too small is once so.
                let (half, whole) = (1i128 << (width - 1), Form::constant(1i128 << width));
                let mut over = same(is, &sum.less(&whole)?)?;
                over.push(Form::constant(half).less(&sum)?);
                let mut under = same(is, &sum.plus(&whole, 1)?)?;
                under.push(sum.plus(&Form::constant(half + 1), 1)?);
                let sides = vec![self.side(what, 0, same(is, &sum)?), self.side(what, 1, over), self.side(what, 2, under)];
                self.waits(sides, true, 0);
            }
            // Of one that does not fit nothing is said.
            Of::Low(of) => {
                let (wide, half) = (self.form(of)?, 1i128 << (width - 1));
                let (over, under) = (Form::constant(half).less(&wide)?, wide.plus(&Form::constant(half + 1), 1)?);
                let sides = vec![self.side(what, 0, same(is, &wide)?), self.side(what, 1, vec![over]), self.side(what, 2, vec![under])];
                self.waits(sides, true, 0);
            }
            Of::Choice(first, a, b) => {
                let (one, other) = (self.bare(a)?, self.bare(b)?);
                // The lesser or the greater of two is bounded by both, whichever it is.
                let made = self.made;
                let order = match made.said(*first) {
                    Some((holds, (Says::Less, x, y))) => Some(if holds { (x, y) } else { (y, x) }),
                    _ => None,
                };
                let are = |(x, y): (&Bits, &Bits), a: &Bits, b: &Bits| stripped(x) == stripped(a) && stripped(y) == stripped(b);
                let lesser = order.and_then(|order| if are(order, a, b) { Some(1) } else if are(order, b, a) { Some(-1) } else { None });
                if let Some(times) = lesser {
                    for (bound, bits) in [(&one, a), (&other, b)] {
                        self.at_most_zero(&Form::default().plus(is, times)?.plus(bound, -times)?, 0)?;
                        self.form(bits)?;
                    }
                }
                let side = |by: Lit, form: &Form| Ok(Side { by, lits: Vec::new(), forms: same(is, form)?, asks: form.of.first().map(|(unknown, _)| *unknown) });
                self.waits(vec![side(*first, &one)?, side(-first, &other)?], false, 0);
            }
            Of::Read(of, place) => {
                let place = self.form(place)?;
                for (_, at, other) in self.reads.iter().filter(|(other, ..)| other == of).cloned().collect::<Vec<_>>() {
                    let what = What::Reads(unknown, other);
                    let sides = vec![self.side(what, 0, vec![under(&place, &at)?]), self.side(what, 1, vec![under(&at, &place)?]), self.side(what, 2, same(is, &Form::unknown(other))?)];
                    self.waits(sides, false, 0);
                }
                self.reads.push((*of, place, unknown));
                self.trail.push(Added::Read);
            }
        }
        Ok(())
    }

    /// What a literal's variable is, as far as it is followed.
    fn gate_of(&self, lit: Lit) -> Gate {
        if lit.abs() < NAMES { (self.gate)(lit.unsigned_abs() as usize) } else { Gate::Other }
    }

    /// Takes in the numbers that a literal speaks of, and not what it says of them.
    fn meet(&mut self, lit: Lit) -> Result<(), Stop> {
        let (made, mut todo, mut seen) = (self.made, vec![lit], HashSet::default());
        while let Some(lit) = todo.pop() {
            if known(lit) || !seen.insert(lit.abs()) {
                continue;
            }
            if seen.len() >= MOST_LITERALS {
                return Err(Stop::Enough);
            }
            if let Some((_, (_, a, b))) = made.said(lit) {
                self.form(a)?;
                self.form(b)?;
            } else {
                let gate = self.gate_of(lit);
                if let Some((_, number)) = made.sign(lit) {
                    self.form(number)?;
                    if made.plain(number, &gate) {
                        continue;
                    }
                }
                match gate {
                    Gate::And(a, b) => todo.extend([a, b]),
                    Gate::Ite(first, a, b) => todo.extend([first, a, b]),
                    Gate::Other => {}
                }
            }
        }
        Ok(())
    }

    /// Takes a literal to hold, with what it says.
    fn assume(&mut self, lit: Lit, why: Choices) -> Result<(), Stop> {
        let (made, mut todo) = (self.made, vec![(lit, why)]);
        loop {
            let Some((lit, why)) = todo.pop() else {
                let Some(k) = self.new.pop() else { return Ok(()) };
                self.left(k, &mut todo)?;
                continue;
            };
            if lit == TRUE || self.hold.contains_key(&lit) {
                continue;
            }
            if lit == FALSE {
                return Err(Stop::Clash(why));
            }
            if let Some(other) = self.hold.get(&-lit) {
                return Err(Stop::Clash(why | other));
            }
            if self.hold.len() >= MOST_LITERALS {
                return Err(Stop::Enough);
            }
            self.hold.insert(lit, why);
            self.trail.push(Added::Held(lit));
            // The sign of a number is asked for when the number is met, which it is here. That one of several is negative is said
            // of the bits of them all.
            let sign = made.sign(lit).map(|(_, number)| number);
            if let Some(number) = sign {
                self.form(number)?;
            }
            let gate = self.gate_of(lit);
            if let Some((holds, (says, a, b))) = made.said(lit) {
                self.told(lit, *says, a, b, holds, why)?;
            } else if sign.is_none_or(|number| !made.plain(number, &gate)) {
                let as_said = |other: Lit| if lit > 0 { other } else { -other };
                match gate {
                    Gate::And(a, b) if lit > 0 => todo.extend([(a, why), (b, why)]),
                    Gate::And(a, b) => self.waits([-a, -b].map(|by| Side { by, lits: Vec::new(), forms: Vec::new(), asks: None }).into(), false, why),
                    Gate::Ite(first, a, b) => {
                        let what = What::Gate(lit);
                        let sides = [[first, as_said(a)], [-first, as_said(b)]].into_iter().enumerate();
                        let sides = sides.map(|(n, lits)| Side { lits: lits.into(), ..self.side(what, n, Vec::new()) }).collect();
                        self.waits(sides, false, why);
                    }
                    Gate::Other => {}
                }
            }
            // It may be the sign of a number met before. One met later asks for it.
            for (sign, negative) in [(lit, true), (-lit, false)] {
                for unknown in self.signs.get(&sign).cloned().unwrap_or_default() {
                    self.tableau.bound(unknown, negative, if negative { -1 } else { 0 }, why)?;
                }
            }
            for k in self.needs.get(&-lit).cloned().unwrap_or_default() {
                self.left(k, &mut todo)?;
            }
            for k in self.speak.get(&-lit).cloned().unwrap_or_default() {
                self.taught(k, &mut todo)?;
            }
        }
    }

    /// Takes in what a lesson says where the literals that hold leave one of its own.
    fn taught(&mut self, k: usize, todo: &mut Vec<(Lit, Choices)>) -> Result<(), Stop> {
        let (mut why, mut only) = (0, None);
        for &lit in &self.lessons[k] {
            match self.hold.get(&-lit) {
                Some(because) => why |= because,
                None if only.is_some() || self.hold.contains_key(&lit) => return Ok(()),
                None => only = Some(lit),
            }
        }
        todo.push((only.ok_or(Stop::Clash(why))?, why));
        Ok(())
    }

    fn learn(&mut self, lesson: Vec<Lit>) {
        let (k, warms) = (self.lessons.len(), self.warms + self.warms / 16 + 16);
        self.warms = warms;
        for lit in &lesson {
            *self.heat.entry(-lit).or_default() += warms;
        }
        if warms > 1 << 40 {
            self.warms >>= 24;
            self.heat.values_mut().for_each(|heat| *heat >>= 24);
        }
        for &lit in &lesson {
            self.speak.entry(lit).or_default().push(k);
        }
        self.lessons.push(lesson);
    }

    /// Forgets all but so many lessons: the others were learnt of more than is known now.
    fn forget(&mut self, but: usize) {
        while self.lessons.len() > but {
            for lit in self.lessons.pop().expect("one is left") {
                self.speak.get_mut(&lit).expect("it was noted").pop();
            }
        }
    }

    /// Takes in what `says` says of two numbers, or its opposite.
    fn told(&mut self, lit: Lit, says: Says, a: &Bits, b: &Bits, holds: bool, why: Choices) -> Result<(), Stop> {
        let (a, b) = narrowed(says, a, b);
        let (a, b, zero) = (self.form(a)?, self.form(b)?, Form::default());
        let sides = match (says, holds) {
            (Says::Less, true) => vec![vec![under(&a, &b)?]],
            (Says::Less, false) => vec![vec![b.less(&a)?]],
            (Says::Same, true) => vec![same(&a, &b)?],
            (Says::Same, false) => vec![vec![under(&a, &b)?], vec![under(&b, &a)?]],
            // Read without a sign, a negative number is more than one that is not.
            (Says::Under, true) => vec![vec![zero.less(&a)?, under(&a, &b)?], vec![under(&b, &zero)?]],
            (Says::Under, false) => vec![vec![zero.less(&b)?, b.less(&a)?], vec![under(&a, &zero)?]],
        };
        if let [forms] = &sides[..] {
            return forms.iter().try_for_each(|form| self.at_most_zero(form, why));
        }
        let sides = sides.into_iter().enumerate().map(|(n, forms)| self.side(What::Comparison(lit, holds), n, forms)).collect();
        self.waits(sides, false, why);
        Ok(())
    }

    /// Bounds the form by zero from above.
    fn at_most_zero(&mut self, form: &Form, why: Choices) -> Result<(), Stop> {
        self.tableau.at_most(&form.of, form.constant.checked_neg().ok_or(Stop::Enough)?, why)
    }

    /// Takes a fact to be one of the things that it may be, for good.
    fn choose(&mut self, side: &Side, why: Choices) -> Result<(), Stop> {
        self.take(side, why)?;
        side.asks.map_or(Ok(()), |unknown| self.look(unknown))
    }

    /// Takes in what one of the things says that a fact may be.
    fn take(&mut self, side: &Side, why: Choices) -> Result<(), Stop> {
        side.forms.iter().try_for_each(|form| self.at_most_zero(form, why))?;
        side.all().try_for_each(|&lit| self.assume(lit, why))
    }

    /// Searches with a literal on top of what is known, which stays as it is.
    fn tried(&mut self, lit: Lit) -> Result<(), Stop> {
        let (mark, lessons) = (self.mark(), self.lessons.len());
        let found = self.assume(lit, 0).and_then(|()| self.search());
        self.back_to(mark);
        self.forget(lessons);
        found
    }

    /// What it rests on that the inequalities allow no such side, where they do not.
    fn against(&mut self, side: &Side, why: Choices) -> Result<Option<Choices>, Stop> {
        let mark = self.mark();
        let fits = self.take(side, why).and_then(|()| self.fit());
        self.back_to(mark);
        match fits {
            Err(Stop::Clash(clash)) => Ok(Some(clash)),
            other => other.map(|()| None),
        }
    }

    fn fit(&mut self) -> Result<(), Stop> {
        let known = &mut self.known;
        known.steps = known.steps.checked_sub(1).ok_or(Stop::Enough)?;
        known.tableau.fit(&mut known.steps)
    }

    /// Looks for numbers that all that is known holds of, as far as it is followed here. What has to be chosen for that is taken back
    /// at the end. Of the choices that a contradiction rests on one is wrong, which is remembered, and the search goes on from where all
    /// but the last of them were made.
    fn search(&mut self) -> Result<(), Stop> {
        // What each choice was, with what there was before it.
        let mut chosen: Vec<(Lit, Mark)> = Vec::new();
        let found = loop {
            let step = self.next().and_then(|next| {
                let Some((k, side)) = next else { return Ok(true) };
                chosen.push((side.by, self.mark()));
                self.settle(k);
                self.open += 1;
                self.choose(&side, 1 << (self.open - 1)).map(|()| false)
            });
            let mut clash = match step {
                Ok(true) => break Ok(()),
                Ok(false) => continue,
                Err(Stop::Clash(clash)) => clash,
                Err(stop) => break Err(stop),
            };
            let back = loop {
                if clash == 0 {
                    break Err(Stop::Clash(0));
                }
                let last = clash.ilog2();
                let rest = clash & !(1 << last);
                self.learn((0..=last).filter(|n| clash >> n & 1 == 1).map(|n| -chosen[n as usize].0).collect());
                let wrong = chosen[last as usize].0;
                let before = rest.checked_ilog2().map_or(0, |n| n as usize + 1);
                self.back_to(chosen[before].1);
                chosen.truncate(before);
                self.open = before as u32;
                match self.assume(-wrong, rest) {
                    Err(Stop::Clash(next)) => clash = next,
                    other => break other,
                }
            };
            if let Err(stop) = back {
                break Err(stop);
            }
        };
        if let Some(&(_, mark)) = chosen.first() {
            self.back_to(mark);
        }
        self.open = 0;
        found
    }

    /// Gives a fact that is one of several things, and one of these to try, or nothing where numbers were found that all of it holds of.
    /// The numbers that the inequalities allow say what to look at: a fact that they are none of the things of. Where the inequalities
    /// allow but one of them, that one is known.
    fn next(&mut self) -> Result<Option<(usize, Side)>, Stop> {
        loop {
            self.assume(TRUE, 0)?;
            self.fit()?;
            // What the numbers at hand are is looked at closer.
            let asks = |item: &Item| item.sides.iter().find(|side| self.is(side)).and_then(|side| side.asks).filter(|unknown| !self.met.contains(unknown));
            let asked: Vec<usize> = self.wait.iter().filter(|(_, taken)| !taken).filter_map(|(item, _)| asks(item)).collect();
            if !asked.is_empty() {
                asked.into_iter().try_for_each(|unknown| self.look(unknown))?;
                continue;
            }
            // Those first that contradictions rested on. Of what was asked last more follows for the question than of what was known before.
            let heat = |side: &Side| self.heat.get(&side.by).copied().unwrap_or(0);
            let rank = |k: usize| (self.wait[k].0.sides.iter().map(heat).max(), self.wait[k].0.sum, k);
            let mut open: Vec<_> = (0..self.wait.len()).filter(|&k| !self.wait[k].1 && !self.wait[k].0.sides.iter().any(|side| self.is(side))).map(rank).collect();
            open.sort_unstable_by(|a, b| b.cmp(a));
            if self.open >= MOST_OPEN {
                return Err(Stop::Enough);
            }
            let own = 1 << self.open;
            // The fact with the fewest things left.
            let (mut chosen, mut more): (Option<(usize, usize, Side)>, bool) = (None, false);
            for &(.., k) in open.iter().take(MOST_WEIGHED) {
                // What an earlier one brought out may say this one.
                let (item, taken) = self.wait[k].clone();
                if more && (taken || item.sides.iter().any(|side| self.is(side))) {
                    continue;
                }
                let (mut left, mut out) = (Vec::with_capacity(item.sides.len()), Vec::new());
                for side in item.sides.iter().filter(|side| !self.hold.contains_key(&-side.by)).collect::<Vec<_>>() {
                    match self.against(side, own)? {
                        Some(clash) if clash & own == 0 => return Err(Stop::Clash(clash)),
                        Some(clash) => out.push((-side.by, clash & !own)),
                        None => left.push(side),
                    }
                }
                if !out.is_empty() {
                    out.into_iter().try_for_each(|(lit, why)| self.assume(lit, why))?;
                    self.fit()?;
                    more = true;
                } else if let Some(first) = left.first() {
                    if chosen.as_ref().is_none_or(|(_, had, _)| left.len() < *had) {
                        chosen = Some((k, left.len(), Side::clone(first)));
                    }
                }
            }
            if more {
                continue;
            }
            if let Some((k, _, side)) = chosen {
                return Ok(Some((k, side)));
            }
            // A number that is not whole is no more than the whole one below it, or no less than the next.
            let part = (0..self.tableau.value.len()).find(|x| self.met.contains(x) && self.tableau.value[*x].under != 1);
            let Some(x) = part else {
                self.known.found = self.point();
                return Ok(None);
            };
            let value = self.tableau.value[x];
            let below = value.over.div_euclid(value.under);
            let (is, below, what) = (Form::unknown(x), Form::constant(below), What::Part(x, below));
            let above = below.plus(&Form::constant(1), 1)?;
            let sides = vec![self.side(what, 0, vec![is.less(&below)?]), self.side(what, 1, vec![above.less(&is)?])];
            self.waits(sides, false, 0);
        }
    }

    /// The numbers at hand, where they are whole.
    fn point(&self) -> Option<Point> {
        let whole = |value: Fraction| i64::try_from(value.over).ok().filter(|_| value.under == 1);
        let mut numbers: Vec<(usize, Bits, i64)> = Vec::new();
        for (bits, &unknown) in &self.unknowns {
            if self.met.contains(&unknown) && !self.made.numbers.contains_key(&bits[..]) {
                numbers.push((unknown, bits.clone(), whole(self.tableau.value[unknown])?));
            }
        }
        numbers.sort_unstable();
        let places = self.reads.iter().map(|(of, place, value)| Some((*of, whole(self.tableau.at(place)?)?, whole(self.tableau.value[*value])?))).collect::<Option<_>>()?;
        let lits = self.hold.keys().copied().filter(|lit| lit.abs() < NAMES).collect();
        Some(Point { lits, numbers: numbers.into_iter().map(|(_, bits, value)| (bits, value)).collect(), places })
    }

    /// Whether the numbers at hand are what the side says.
    fn is(&self, side: &Side) -> bool {
        !self.hold.contains_key(&-side.by)
            && side.forms.iter().all(|form| self.tableau.at(form).is_some_and(|at| at.over <= 0))
            && side.all().all(|&lit| lit >= NAMES || self.says_so(lit, MOST_DEEP))
    }

    /// Whether a literal holds, or the numbers at hand are what it says. Of one that is not followed here only the first is known.
    fn says_so(&self, lit: Lit, deep: u32) -> bool {
        if lit == TRUE || self.hold.contains_key(&lit) {
            return true;
        }
        if lit == FALSE || self.hold.contains_key(&-lit) || deep == 0 {
            return false;
        }
        let at = |bits: &[Lit]| {
            let key = stripped(bits);
            number(key).map(Fraction::whole).or_else(|| self.unknowns.get(key).filter(|unknown| self.met.contains(unknown)).map(|&unknown| self.tableau.value[unknown]))
        };
        if let Some((holds, (says, a, b))) = self.made.said(lit) {
            let (one, other) = narrowed(*says, a, b);
            let (Some(one), Some(other)) = (at(one), at(other)) else { return false };
            let unsigned = |value: Fraction| if value.over < 0 { value.plus(Fraction::whole(1i128 << a.len())) } else { Some(value) };
            let less = |one: Fraction, other: Fraction| one.less(other).map(|by| by.over < 0);
            let is = match says {
                Says::Less => less(one, other),
                Says::Under => unsigned(one).zip(unsigned(other)).and_then(|(one, other)| less(one, other)),
                Says::Same => Some(one == other),
            };
            return is == Some(holds);
        }
        let gate = self.gate_of(lit);
        let sign = self.made.sign(lit).map(|(negative, number)| (self.made.plain(number, &gate), at(number).is_some_and(|value| (value.over < 0) == negative)));
        if let Some((true, is) | (_, is @ false)) = sign {
            return is;
        }
        let as_said = |other: Lit| if lit > 0 { other } else { -other };
        let so = |lit: Lit| self.says_so(lit, deep - 1);
        match gate {
            Gate::And(a, b) if lit > 0 => so(a) && so(b),
            Gate::And(a, b) => so(-a) || so(-b),
            Gate::Ite(first, a, b) => so(first) && so(as_said(a)) || so(-first) && so(as_said(b)),
            Gate::Other => sign.is_some(),
        }
    }
}

/// A fraction in lowest terms, with a positive denominator.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Fraction {
    over: i128,
    under: i128,
}

fn common(mut a: i128, mut b: i128) -> i128 {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a.abs()
}

impl Fraction {
    const ZERO: Fraction = Fraction { over: 0, under: 1 };

    fn whole(value: i128) -> Fraction {
        Fraction { over: value, under: 1 }
    }

    fn new(over: i128, under: i128) -> Option<Fraction> {
        if under == 0 || under == i128::MIN || over == i128::MIN {
            return None;
        }
        let by = if under < 0 { -common(over, under) } else { common(over, under) };
        Some(Fraction { over: over / by, under: under / by })
    }

    fn plus(self, other: Fraction) -> Option<Fraction> {
        if self.under == 1 && other.under == 1 {
            return Some(Fraction::whole(self.over.checked_add(other.over)?));
        }
        Fraction::new(self.over.checked_mul(other.under)?.checked_add(other.over.checked_mul(self.under)?)?, self.under.checked_mul(other.under)?)
    }

    fn times(self, other: Fraction) -> Option<Fraction> {
        if self.under == 1 && other.under == 1 {
            return Some(Fraction::whole(self.over.checked_mul(other.over)?));
        }
        Fraction::new(self.over.checked_mul(other.over)?, self.under.checked_mul(other.under)?)
    }

    fn less(self, other: Fraction) -> Option<Fraction> {
        self.plus(Fraction { over: other.over.checked_neg()?, under: other.under })
    }

    fn by(self, other: Fraction) -> Option<Fraction> {
        self.times(Fraction::new(other.under, other.over)?)
    }

    /// Whether this is under `value`.
    fn below(self, value: i128) -> Option<bool> {
        Some(self.over < if self.under == 1 { value } else { value.checked_mul(self.under)? })
    }

    fn above(self, value: i128) -> Option<bool> {
        Some(self.over > if self.under == 1 { value } else { value.checked_mul(self.under)? })
    }
}

/// A coefficient of a row, a fraction in lowest terms with a positive denominator. Most are one, or one less than zero.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Times {
    over: i32,
    under: i32,
}

impl Times {
    const ZERO: Times = Times { over: 0, under: 1 };
    const ONE: Times = Times { over: 1, under: 1 };

    fn new(over: i64, under: i64) -> Option<Times> {
        let small = |over: i64, under: i64| Some(Times { over: i32::try_from(over).ok()?, under: i32::try_from(under).ok()? });
        if under == 1 {
            return small(over, 1);
        }
        let by = common(over.into(), under.into()) as i64;
        if by == 0 { None } else if under < 0 { small(-over / by, -under / by) } else { small(over / by, under / by) }
    }

    /// This and so many times another.
    fn and(self, other: Times, times: Times) -> Option<Times> {
        let (over, under) = (i64::from(other.over) * i64::from(times.over), i64::from(other.under) * i64::from(times.under));
        if self.under == 1 && under == 1 {
            return Times::new(over.checked_add(self.over.into())?, 1);
        }
        Times::new(i64::from(self.over).checked_mul(under)?.checked_add(over.checked_mul(self.under.into())?)?, under.checked_mul(self.under.into())?)
    }

    /// This and the other way round, over another.
    fn less_over(self, by: Times) -> Option<Times> {
        Times::new(-i64::from(self.over) * i64::from(by.under), i64::from(self.under) * i64::from(by.over))
    }

    fn of(self, value: Fraction) -> Option<Fraction> {
        value.times(Fraction { over: self.over.into(), under: self.under.into() })
    }
}

/// Which rows an unknown is in.
#[derive(Debug, Clone, Default)]
struct Rows(Vec<u64>);

impl Rows {
    fn put(&mut self, r: usize) {
        if self.0.len() <= r / 64 {
            self.0.resize(r / 64 + 1, 0);
        }
        self.0[r / 64] |= 1 << (r % 64);
    }

    fn take(&mut self, r: usize) {
        self.0[r / 64] &= !(1 << (r % 64));
    }

    fn take_any(&mut self, r: usize) {
        if let Some(some) = self.0.get_mut(r / 64) {
            *some &= !(1 << (r % 64));
        }
    }

    fn many(&self) -> u32 {
        self.0.iter().map(|some| some.count_ones()).sum()
    }

    fn each(&self) -> impl Iterator<Item = usize> + '_ {
        self.0.iter().enumerate().flat_map(|(k, &some)| {
            let mut left = some;
            std::iter::from_fn(move || {
                let r = left.trailing_zeros() as usize;
                (left != 0).then(|| {
                    left &= left - 1;
                    k * 64 + r
                })
            })
        })
    }
}

type Row = Vec<(u32, Times)>;

/// A bound of an unknown, and what it rests on.
type Bound = Option<(i128, Choices)>;

/// Unknowns between bounds, some of which are said by others: the simplex method for a system of bounds that are added and taken back
/// (Dutertre and de Moura, "A fast linear-arithmetic solver for DPLL(T)", 2006). A form that is bounded is an unknown of its own.
#[derive(Debug, Default)]
struct Tableau {
    lo: Vec<Bound>,
    hi: Vec<Bound>,
    value: Vec<Fraction>,
    /// What a form's unknown stands for, over the unknowns that were made as such. `None` for one of those.
    stands: Vec<Option<Vec<(usize, i128)>>>,
    forms: HashMap<Vec<(usize, i128)>, usize>,
    /// The unknowns that a row says, and the row, over those that none does, in their order.
    said: Vec<usize>,
    rows: Vec<Row>,
    row_of: Vec<Option<usize>>,
    /// The rows that each unknown is in.
    within: Vec<Rows>,
    /// Room for a row that is made.
    spare: Row,
    /// The bounds that were replaced, the upper ones where the flag is set.
    trail: Vec<(usize, bool, Bound)>,
    /// Whether a number was too large in the middle of the work, so that what is here says nothing any more.
    broken: bool,
}

impl Tableau {
    fn add(&mut self, lo: Bound, hi: Bound, value: Fraction) -> usize {
        self.lo.push(lo);
        self.hi.push(hi);
        self.value.push(value);
        self.stands.push(None);
        self.row_of.push(None);
        self.within.push(Rows::default());
        self.lo.len() - 1
    }

    /// A new unknown between the two, whatever else holds.
    fn unknown(&mut self, lo: i128, hi: i128) -> usize {
        self.add(Some((lo, 0)), Some((hi, 0)), Fraction::whole(0.clamp(lo, hi)))
    }

    /// What a form is, of the values at hand.
    fn at(&self, form: &Form) -> Option<Fraction> {
        form.of.iter().try_fold(Fraction::whole(form.constant), |at, &(x, by)| at.plus(self.value[x].times(Fraction::whole(by))?))
    }

    /// Takes back the bounds given since.
    fn back_to(&mut self, mark: usize) {
        while self.trail.len() > mark {
            let (x, upper, was) = self.trail.pop().expect("one is left");
            if upper {
                self.hi[x] = was;
            } else {
                self.lo[x] = was;
            }
        }
    }

    /// Forgets the rows of forms that nothing bounds any more: each costs a little whenever a number moves.
    fn tidy(&mut self) {
        let mut r = 0;
        while r < self.rows.len() {
            let x = self.said[r];
            let Some(form) = self.stands[x].take_if(|_| self.lo[x].is_none() && self.hi[x].is_none()) else {
                r += 1;
                continue;
            };
            self.forms.remove(&form);
            self.row_of[x] = None;
            let last = self.rows.len() - 1;
            for (y, _) in &self.rows[r] {
                self.within[*y as usize].take(r);
            }
            if r < last {
                for (y, _) in &self.rows[last] {
                    self.within[*y as usize].take(last);
                    self.within[*y as usize].put(r);
                }
            }
            self.rows.swap_remove(r);
            self.said.swap_remove(r);
            if let Some(&moved) = self.said.get(r) {
                self.row_of[moved] = Some(r);
            }
        }
    }

    /// The outcome of some arithmetic, without which nothing more is worked out here.
    fn whole<T>(&mut self, outcome: Option<T>) -> Result<T, Stop> {
        self.broken |= outcome.is_none();
        outcome.ok_or(Stop::Enough)
    }

    /// Bounds a form from above.
    fn at_most(&mut self, form: &[(usize, i128)], most: i128, why: Choices) -> Result<(), Stop> {
        let mut form = form.to_vec();
        form.sort_unstable();
        let Some(&(first, by)) = form.first() else { return if most < 0 { Err(Stop::Clash(why)) } else { Ok(()) } };
        // Forms that are multiples of one another are one unknown, bounded from below where the multiple is negative.
        let shared = form.iter().fold(0, |shared, (_, by)| common(shared, *by));
        for (_, one) in &mut form {
            *one /= if by < 0 { -shared } else { shared };
        }
        let x = if form.len() == 1 { first } else { self.standing_for(form)? };
        if by > 0 {
            self.bound(x, true, most.div_euclid(shared), why)
        } else {
            self.bound(x, false, -most.div_euclid(shared), why)
        }
    }

    /// The unknown that stands for a form.
    fn standing_for(&mut self, form: Vec<(usize, i128)>) -> Result<usize, Stop> {
        if let Some(&x) = self.forms.get(&form) {
            return Ok(x);
        }
        let said = form.iter().try_fold((Row::new(), Fraction::ZERO), |(row, value), &(y, by)| {
            let own = [(y as u32, Times::ONE)];
            let mut out = Row::new();
            sum(&row, self.row_of[y].map_or(&own[..], |r| &self.rows[r]), Times::new(i64::try_from(by).ok()?, 1)?, &mut out)?;
            Some((out, value.plus(self.value[y].times(Fraction::whole(by))?)?))
        });
        let (row, value) = self.whole(said)?;
        let x = self.add(None, None, value);
        self.stands[x] = Some(form.clone());
        self.row_of[x] = Some(self.rows.len());
        for (y, _) in &row {
            self.within[*y as usize].put(self.rows.len());
        }
        self.rows.push(row);
        self.said.push(x);
        self.forms.insert(form, x);
        Ok(x)
    }

    /// Bounds an unknown, from above where `upper` is set.
    fn bound(&mut self, x: usize, upper: bool, to: i128, why: Choices) -> Result<(), Stop> {
        let had = if upper { self.hi[x] } else { self.lo[x] };
        if had.is_some_and(|(had, _)| if upper { had <= to } else { had >= to }) {
            return Ok(());
        }
        if let Some((other, because)) = if upper { self.lo[x] } else { self.hi[x] } {
            if if upper { other > to } else { other < to } {
                return Err(Stop::Clash(why | because));
            }
        }
        self.trail.push((x, upper, had));
        if upper {
            self.hi[x] = Some((to, why));
        } else {
            self.lo[x] = Some((to, why));
        }
        let outside = if upper { self.value[x].above(to) } else { self.value[x].below(to) };
        if self.whole(outside)? && self.row_of[x].is_none() {
            let moved = self.move_to(x, Fraction::whole(to));
            self.whole(moved)?;
        }
        Ok(())
    }

    /// Gives an unknown that no row says another value, and with it those whose rows it is in.
    fn move_to(&mut self, x: usize, to: Fraction) -> Option<()> {
        let by = to.less(self.value[x])?;
        self.value[x] = to;
        for r in self.within[x].each() {
            let said = self.said[r];
            self.value[said] = self.value[said].plus(times(&self.rows[r], x)?.of(by)?)?;
        }
        Some(())
    }

    /// Gives the unknowns values within their bounds, where there are some.
    fn fit(&mut self, steps: &mut u32) -> Result<(), Stop> {
        for turn in 0u32.. {
            let out = self.outside();
            let Some((r, low)) = self.whole(out)? else { return Ok(()) };
            *steps = steps.checked_sub(1).ok_or(Stop::Enough)?;
            let enters = self.enters(r, low, turn >= MOST_CHOSEN);
            match self.whole(enters)? {
                Some((y, by)) => {
                    let turned = self.pivot(r, y, by, low);
                    self.whole(turned)?;
                }
                None => {
                    let clash = self.clash(r, low);
                    return Err(Stop::Clash(self.whole(clash)?));
                }
            }
        }
        unreachable!("the steps end")
    }

    /// The row of the first unknown that is outside its bounds, and whether it is below them.
    fn outside(&self) -> Option<Option<(usize, bool)>> {
        let mut out: Option<(usize, usize, bool)> = None;
        for (r, &x) in self.said.iter().enumerate() {
            if out.is_some_and(|(first, ..)| first < x) {
                continue;
            }
            let low = match self.lo[x] { Some((lo, _)) => self.value[x].below(lo)?, None => false };
            if low || match self.hi[x] { Some((hi, _)) => self.value[x].above(hi)?, None => false } {
                out = Some((x, r, low));
            }
        }
        Some(out.map(|(_, r, low)| (r, low)))
    }

    /// An unknown in a row that can move what it says up, or down: the one in the fewest rows, each of which is made anew. With the
    /// first one, for the first one that is outside, no order comes twice (Bland's rule).
    fn enters(&self, r: usize, low: bool, first: bool) -> Option<Option<(usize, Times)>> {
        let mut best: Option<(u32, usize, Times)> = None;
        for &(y, by) in &self.rows[r] {
            let y = y as usize;
            let free = if (by.over > 0) == low {
                match self.hi[y] { Some((hi, _)) => self.value[y].below(hi)?, None => true }
            } else {
                match self.lo[y] { Some((lo, _)) => self.value[y].above(lo)?, None => true }
            };
            if free {
                if first {
                    return Some(Some((y, by)));
                }
                let many = self.within[y].many();
                if best.is_none_or(|(had, ..)| many < had) {
                    best = Some((many, y, by));
                }
            }
        }
        Some(best.map(|(_, y, by)| (y, by)))
    }

    /// Moves the unknown that the row `r` says to its bound by moving `y`, and has the row say `y` from here on.
    fn pivot(&mut self, r: usize, y: usize, by: Times, low: bool) -> Option<()> {
        let x = self.said[r];
        let (to, _) = if low { self.lo[x]? } else { self.hi[x]? };
        let moved = self.value[y].plus(Fraction::whole(to).less(self.value[x])?.by(Fraction { over: by.over.into(), under: by.under.into() })?)?;
        self.move_to(y, moved)?;
        // y = (x - the others) / by
        let mut row = Row::with_capacity(self.rows[r].len());
        for &(z, times) in &self.rows[r] {
            self.within[z as usize].take(r);
            if z as usize != y {
                row.push((z, times.less_over(by)?));
            }
        }
        row.insert(row.partition_point(|(z, _)| (*z as usize) < x), (x as u32, Times::new(by.under.into(), by.over.into())?));
        let others = std::mem::take(&mut self.within[y]);
        let mut out = std::mem::take(&mut self.spare);
        for other in others.each() {
            let k = self.rows[other].binary_search_by_key(&(y as u32), |(z, _)| *z).ok()?;
            let (_, times) = self.rows[other].remove(k);
            out.clear();
            sum(&self.rows[other], &row, times, &mut out)?;
            // Of what the row said, only what the other one says can have come in or gone.
            for (z, _) in &row {
                if out.binary_search_by_key(z, |(z, _)| *z).is_ok() {
                    self.within[*z as usize].put(other);
                } else {
                    self.within[*z as usize].take_any(other);
                }
            }
            std::mem::swap(&mut self.rows[other], &mut out);
        }
        self.spare = out;
        for (z, _) in &row {
            self.within[*z as usize].put(r);
        }
        self.rows[r] = row;
        self.said[r] = y;
        self.row_of[x] = None;
        self.row_of[y] = Some(r);
        Some(())
    }

    /// What it rests on that the row `r` cannot reach the lower bound of the unknown it says, or the upper one, within the bounds of the
    /// others. The row is taken for nothing: that it says what the forms say is worked out from the forms themselves, and `None` is
    /// the answer where one of the two is not so.
    fn clash(&self, r: usize, low: bool) -> Option<Choices> {
        let x = self.said[r];
        let mut left: HashMap<usize, Fraction> = HashMap::default();
        let mut count = |of: usize, times: Fraction| -> Option<()> {
            let own = [(of, 1)];
            for &(z, by) in self.stands[of].as_deref().unwrap_or(&own) {
                let had = left.entry(z).or_insert(Fraction::ZERO);
                *had = had.plus(times.times(Fraction::whole(by))?)?;
            }
            Some(())
        };
        count(x, Fraction::whole(-1))?;
        // The furthest that the others can take it.
        let (bound, mut why) = if low { self.lo[x]? } else { self.hi[x]? };
        let mut furthest = Fraction::ZERO;
        for &(y, by) in &self.rows[r] {
            let y = y as usize;
            count(y, Fraction { over: by.over.into(), under: by.under.into() })?;
            let (at, because) = if (by.over > 0) == low { self.hi[y]? } else { self.lo[y]? };
            furthest = furthest.plus(by.of(Fraction::whole(at))?)?;
            why |= because;
        }
        let short = if low { furthest.below(bound)? } else { furthest.above(bound)? };
        (short && left.values().all(|by| by.over == 0)).then_some(why)
    }
}

/// How many times a row has an unknown that is in it.
fn times(row: &[(u32, Times)], x: usize) -> Option<Times> {
    row.binary_search_by_key(&(x as u32), |(y, _)| *y).ok().map(|k| row[k].1)
}

/// One row and another so many times, both in the order of their unknowns, added to `out`.
fn sum(one: &[(u32, Times)], other: &[(u32, Times)], times: Times, out: &mut Row) -> Option<()> {
    let (mut i, mut k) = (0, 0);
    while i < one.len() && k < other.len() {
        let ((x, a), (y, b)) = (one[i], other[k]);
        if x < y {
            out.push((x, a));
            i += 1;
        } else {
            let by = if x == y { a } else { Times::ZERO }.and(b, times)?;
            if by.over != 0 {
                out.push((y, by));
            }
            i += usize::from(x == y);
            k += 1;
        }
    }
    out.extend_from_slice(&one[i..]);
    for &(y, b) in &other[k..] {
        out.push((y, Times::ZERO.and(b, times)?));
    }
    Some(())
}

#[cfg(test)]
mod tests {
    use super::super::bits::{Blaster, ByNumbers};
    use super::*;

    // guards: esc-bbb4001bf3cb44518074963ff11af99c
    #[test]
    fn learning_about_a_zero_extension_does_not_label_a_later_sum() {
        let mut made = Made::of_width(1);
        let (byte, wider) = (vec![2, 3], vec![2, 3, FALSE]);
        made.number(&byte, || Of::Read(1, vec![FALSE; 32]));
        let gate = |_: usize| Gate::Other;
        let mut first = Question { made: &made, gate: &gate, known: Known::default() };
        let mark = first.mark();
        first.form(&wider).unwrap();
        let names = |q: &Question<'_>| q.wait.last().unwrap().0.sides.iter().map(|s| s.by).collect::<HashSet<_>>();
        let extension = names(&first);
        first.back_to(mark);
        let known = first.known;

        // The same bits can result from adding disjoint bits with no carries.
        // The old alternatives describe the sign of the short word, the new
        // alternatives describe overflow. They cannot share learned clauses.
        made.number(&wider, || Of::Sum(vec![2, FALSE, FALSE], vec![FALSE, 3, FALSE]));
        let mut second = Question { made: &made, gate: &gate, known };
        second.form(&wider).unwrap();
        assert!(extension.is_disjoint(&names(&second)));
    }

    // guards: esc-4db83d282e144d26bf6393c020adcd9b
    #[test]
    fn a_wide_intermediate_is_left_to_the_bit_solver() {
        let mut made = Made::of_width(1);
        let wide = (2..130).collect::<Bits>();
        made.number(&wide, || Of::Sum(wide.clone(), wide.clone()));
        made.says(200, Says::Under, &wide, &wide);
        assert!(made.numbers.is_empty() && made.says.is_empty());
        let word = wide[..64].to_vec();
        let short = word[..32].to_vec();
        let other = wide[64..96].to_vec();
        made.number(&short, || Of::Sum(word.clone(), other.clone()));
        made.number(&short, || Of::Difference(other.clone(), word.clone()));
        made.number(&short, || Of::Choice(150, other, word.clone()));
        assert!(made.numbers.is_empty());
        made.number(&word, || Of::Low(wide.clone()));
        made.says(201, Says::Same, &word, &vec![FALSE; 64]);
        assert!(matches!(ask(&mut None, &made, &|_| Gate::Other, &[201], FIRST_STEPS), Answer::Open));
    }

    /// Numbers of a few bits, made of one another at random, and what is said of them: small enough that sums overflow all the time.
    struct Random {
        b: Blaster,
        seed: u64,
        numbers: Vec<Bits>,
        said: Vec<Lit>,
    }

    impl Random {
        fn draw(&mut self, of: usize) -> usize {
            self.seed ^= self.seed << 13;
            self.seed ^= self.seed >> 7;
            self.seed ^= self.seed << 17;
            (self.seed >> 11) as usize % of
        }

        fn number(&mut self) -> Bits {
            let k = self.draw(self.numbers.len());
            self.numbers[k].clone()
        }

        fn literal(&mut self) -> Lit {
            let k = self.draw(self.said.len());
            if self.draw(2) == 0 { self.said[k] } else { -self.said[k] }
        }

        fn new(seed: u64) -> Random {
            let mut b = Blaster::new();
            b.keep_numbers(1);
            b.defer();
            let mut r = Random { b, seed: seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1, numbers: Vec::new(), said: Vec::new() };
            let width = 3 + r.draw(3);
            for _ in 0..2 + r.draw(4) {
                let input = r.b.fresh(width);
                r.numbers.push(input);
            }
            let constants = [0, 1, -1, 2, (1 << (width - 1)) - 1, -(1 << (width - 1))];
            for _ in 0..3 {
                let value = constants[r.draw(constants.len())];
                r.numbers.push(r.b.constant(value, width));
            }
            for _ in 0..4 + r.draw(12) {
                let (x, y) = (r.number(), r.number());
                match r.draw(10) {
                    0 | 1 => { let sum = r.b.add(&x, &y); r.numbers.push(sum) }
                    2 | 3 => { let left = r.b.sub(&x, &y); r.numbers.push(left) }
                    4 => { let less = r.b.slt(&x, &y); let least = r.b.ite_bits(less, &x, &y); r.numbers.push(least) }
                    5 => { let less = r.b.sle(&x, &y); let most = r.b.ite_bits(less, &y, &x); r.numbers.push(most) }
                    6 if !r.said.is_empty() => { let first = r.literal(); let one = r.b.ite_bits(first, &x, &y); r.numbers.push(one) }
                    // What an array holds there, as a char that was widened to an int.
                    7 => { let mut unit = r.b.read(1, &x, width - 1); unit.push(FALSE); r.numbers.push(unit) }
                    // What a wider one comes to, which is compared with a third, and its lowest bits.
                    8 => {
                        let (x, y, z) = (r.b.sext(&x, width + 2), r.b.sext(&y, width + 2), r.number());
                        let wide = if r.draw(2) == 0 { r.b.add(&x, &y) } else { r.b.sub(&x, &y) };
                        let least = r.b.sext(&z, width + 2);
                        let less = r.b.slt(&wide, &least);
                        r.said.push(less);
                        let low = r.b.cast(&wide, width);
                        r.numbers.push(low)
                    }
                    _ => { let unit = r.b.read(2, &x, width); r.numbers.push(unit) }
                }
                for _ in 0..2 {
                    let (x, y) = (r.number(), r.number());
                    let lit = match r.draw(6) { 0 | 1 => r.b.slt(&x, &y), 2 => r.b.sle(&x, &y), 3 => r.b.ult(&x, &y), 4 => r.b.eq(&x, &y), _ => r.b.negative(&x) };
                    r.said.push(lit);
                }
                let (p, q, s) = (r.literal(), r.literal(), r.literal());
                let gate = match r.draw(3) { 0 => r.b.and(p, q), 1 => r.b.or(p, q), _ => r.b.ite(p, q, s) };
                r.said.push(gate);
            }
            r
        }

        /// Whether the literals have a model, as the solver says.
        fn solved(&mut self, lits: &[Lit]) -> bool {
            loop {
                if !self.b.solve_with(lits).unwrap() {
                    return false;
                }
                let apart = self.b.disagreeing(lits);
                if apart.is_empty() {
                    return true;
                }
                apart.into_iter().for_each(|(i, k)| self.b.agree(i, k));
            }
        }
    }

    /// Asks about random literals, each question a few more or fewer than the one before, and compares each answer with the solver's.
    /// Gives how many were refuted, how many held, and how many there were.
    fn compared(seeds: std::ops::Range<u64>) -> [u32; 3] {
        let mut count = [0u32; 3];
        for seed in seeds {
            let mut r = Random::new(seed);
            let before = count[0] + count[1];
            let mut lits: Vec<Lit> = Vec::new();
            for _ in 0..24 {
                lits.truncate(lits.len().saturating_sub(r.draw(4)));
                for _ in 0..1 + r.draw(3) {
                    let lit = r.literal();
                    lits.push(lit);
                }
                count[2] += 1;
                match r.b.by_numbers(&lits, FIRST_STEPS) {
                    ByNumbers::Refuted => {
                        count[0] += 1;
                        assert!(!r.solved(&lits), "seed {seed}: refuted and has a model: {lits:?}");
                    }
                    ByNumbers::Holds => {
                        count[1] += 1;
                        assert!(r.solved(&lits), "seed {seed}: holds and has none: {lits:?}");
                    }
                    ByNumbers::Open(_) => {}
                }
            }
            // What is left out is said by what is left.
            let all: Vec<Lit> = (0..12).map(|_| r.literal()).collect();
            let (kept, order) = all.split_at(3);
            let found = r.b.implied_by_numbers(kept, order);
            assert_eq!(r.b.arithmetic_answers, u64::from(count[0] + count[1] - before) + found.len() as u64);
            let left: Vec<Lit> = all.iter().copied().filter(|lit| !found.contains(lit)).collect();
            for &lit in &found {
                assert!(!r.solved(&[&left[..], &[-lit]].concat()), "seed {seed}: {lit} is not said by {left:?}, kept {kept:?} of {order:?}");
            }
        }
        count
    }

    // guards: esc-3c94be2992a14085a1b72607be5cfdff
    /// `RANDOM_NUMBERS=FROM..TO` asks of other systems, and of as many as wanted.
    #[test]
    fn what_the_numbers_say_is_what_the_solver_says() {
        let seeds = std::env::var("RANDOM_NUMBERS").ok().and_then(|seeds| {
            let (from, to) = seeds.split_once("..")?;
            Some(from.parse().ok()?..to.parse().ok()?)
        });
        let [refuted, holds, asked] = compared(seeds.unwrap_or(0..60));
        println!("{refuted} refuted and {holds} held of {asked}");
        assert!(refuted > asked / 4 && holds > asked / 8 && refuted + holds > asked * 19 / 20, "{refuted} refuted and {holds} held of {asked}");
    }
}
