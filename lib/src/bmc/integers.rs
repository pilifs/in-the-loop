//! The JDK's static methods over ints, longs and booleans that the checker computes as circuits: the exact and floor
//! arithmetic of `Math`, the comparisons and bit counts of the wrappers, and the logic of `Boolean`.
//!
//! One table names each by owner, name and descriptor. The gap scan asks it whether a call is reproduced exactly
//! ([`super::gaps::jdk_static_call`]), and the engine runs what it finds there, so the two agree on every overload.
//! A method that is not in the table is a gap by its name, whatever another overload of it is.

use super::{Bits, Blaster, Lit, FALSE, TRUE};

/// What a method of the table computes. An operand's width comes from the descriptor, so one variant serves the int
/// and the long overload.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Method {
    AddExact, SubtractExact, MultiplyExact, NegateExact, IncrementExact, DecrementExact, ToIntExact, AbsExact,
    Abs, Max, Min, Sum, FloorDiv, FloorMod, Compare, Signum, ToUnsignedLong,
    RotateLeft, RotateRight, HighestOneBit, LeadingZeros, TrailingZeros,
    And, Or, Xor,
}

use Method::*;

type Row = (&'static str, &'static str, Method);

const MATH: &[Row] = &[
    ("addExact", "(II)I", AddExact), ("addExact", "(JJ)J", AddExact),
    ("subtractExact", "(II)I", SubtractExact), ("subtractExact", "(JJ)J", SubtractExact),
    ("multiplyExact", "(II)I", MultiplyExact), ("multiplyExact", "(JJ)J", MultiplyExact), ("multiplyExact", "(JI)J", MultiplyExact),
    ("negateExact", "(I)I", NegateExact), ("negateExact", "(J)J", NegateExact),
    ("incrementExact", "(I)I", IncrementExact), ("incrementExact", "(J)J", IncrementExact),
    ("decrementExact", "(I)I", DecrementExact), ("decrementExact", "(J)J", DecrementExact),
    ("toIntExact", "(J)I", ToIntExact),
    ("absExact", "(I)I", AbsExact), ("absExact", "(J)J", AbsExact),
    ("abs", "(I)I", Abs), ("abs", "(J)J", Abs),
    ("max", "(II)I", Max), ("max", "(JJ)J", Max), ("min", "(II)I", Min), ("min", "(JJ)J", Min),
    ("floorDiv", "(II)I", FloorDiv), ("floorDiv", "(JJ)J", FloorDiv), ("floorDiv", "(JI)J", FloorDiv),
    ("floorMod", "(II)I", FloorMod), ("floorMod", "(JJ)J", FloorMod), ("floorMod", "(JI)I", FloorMod),
];

const INTEGER: &[Row] = &[
    ("max", "(II)I", Max), ("min", "(II)I", Min), ("sum", "(II)I", Sum),
    ("compare", "(II)I", Compare), ("signum", "(I)I", Signum), ("toUnsignedLong", "(I)J", ToUnsignedLong),
    ("numberOfLeadingZeros", "(I)I", LeadingZeros), ("numberOfTrailingZeros", "(I)I", TrailingZeros),
    ("highestOneBit", "(I)I", HighestOneBit), ("rotateLeft", "(II)I", RotateLeft), ("rotateRight", "(II)I", RotateRight),
];

const LONG: &[Row] = &[
    ("max", "(JJ)J", Max), ("min", "(JJ)J", Min), ("sum", "(JJ)J", Sum),
    ("compare", "(JJ)I", Compare), ("signum", "(J)I", Signum),
    ("numberOfLeadingZeros", "(J)I", LeadingZeros), ("numberOfTrailingZeros", "(J)I", TrailingZeros),
    ("highestOneBit", "(J)J", HighestOneBit), ("rotateLeft", "(JI)J", RotateLeft), ("rotateRight", "(JI)J", RotateRight),
];

const BOOLEAN: &[Row] = &[("logicalAnd", "(ZZ)Z", And), ("logicalOr", "(ZZ)Z", Or), ("logicalXor", "(ZZ)Z", Xor)];

/// Each owner with its methods.
const TABLE: &[(&str, &[Row])] = &[
    ("java/lang/Math", MATH), ("java/lang/StrictMath", MATH), ("java/lang/Integer", INTEGER), ("java/lang/Long", LONG),
    ("java/lang/Boolean", BOOLEAN),
];

/// The method the engine computes for the static call `owner.name(descriptor)`, or `None` for a call it does not.
pub(super) fn method(owner: &str, name: &str, descriptor: &str) -> Option<Method> {
    let rows = TABLE.iter().find(|(o, _)| *o == owner)?.1;
    rows.iter().find(|(n, d, _)| *n == name && *d == descriptor).map(|&(_, _, m)| m)
}

impl Method {
    /// The value on the operands, and the condition under which the method throws `ArithmeticException` instead
    /// ([`FALSE`] for one that never does).
    pub(super) fn circuit(self, b: &mut Blaster, a: &[Bits], narrow: bool) -> (Bits, Lit) {
        let width = a[0].len();
        let minimum = b.constant(if width == 64 { i64::MIN } else { i64::from(i32::MIN) }, width);
        let maximum = b.constant(if width == 64 { i64::MAX } else { i64::from(i32::MAX) }, width);
        match self {
            AddExact => {
                let r = b.add(&a[0], &a[1]);
                // Overflow if the operands agree in sign and the result does not.
                let same = -b.xor(b.negative(&a[0]), b.negative(&a[1]));
                let differs = b.xor(b.negative(&a[0]), b.negative(&r));
                let o = b.and(same, differs);
                (r, o)
            }
            SubtractExact => {
                let r = b.sub(&a[0], &a[1]);
                let differ = b.xor(b.negative(&a[0]), b.negative(&a[1]));
                let changed = b.xor(b.negative(&a[0]), b.negative(&r));
                let o = b.and(differ, changed);
                (r, o)
            }
            MultiplyExact => {
                // (JI)J widens the int.
                let y = b.sext(&a[1], width);
                b.mul_exact(&a[0], &y)
            }
            NegateExact => (b.neg(&a[0]), b.eq(&a[0], &minimum)),
            IncrementExact | DecrementExact => {
                let one = b.constant(1, width);
                let (r, limit) = if self == IncrementExact { (b.add(&a[0], &one), maximum) } else { (b.sub(&a[0], &one), minimum) };
                (r, b.eq(&a[0], &limit))
            }
            ToIntExact => {
                let r = b.trunc(&a[0], 32);
                let back = b.sext(&r, 64);
                (r, -b.eq(&a[0], &back))
            }
            AbsExact | Abs => {
                let r = b.abs(&a[0]);
                (r, if self == AbsExact { b.eq(&a[0], &minimum) } else { FALSE })
            }
            Max | Min => {
                // Zero is no more than a count of zeros, whatever that is.
                let [first, second] = [&a[0], &a[1]].map(|x| b.limits(x));
                let lt = if first.1 <= second.0 { TRUE } else if second.1 <= first.0 { FALSE } else { b.slt(&a[0], &a[1]) };
                let (x, y) = if self == Max { (&a[1], &a[0]) } else { (&a[0], &a[1]) };
                (b.ite_bits(lt, x, y), FALSE)
            }
            Sum => (b.add(&a[0], &a[1]), FALSE),
            FloorDiv | FloorMod => {
                // floorDiv(x, y) = x / y, less one when the signs differ and the division is inexact;
                // floorMod(x, y) = x - floorDiv(x, y) * y. A second operand narrower than the first is widened.
                let y = if a[1].len() == width { a[1].clone() } else { b.sext(&a[1], width) };
                let zero = b.is_zero(&y);
                let (q, r) = b.sdivrem_lazy(&a[0], &y);
                let inexact = -b.is_zero(&r);
                let differ = b.xor(b.negative(&a[0]), b.negative(&y));
                let less = b.and(inexact, differ);
                // As sums, so that what is computed from either is one too.
                let one = b.zext(&vec![less], width);
                let value = if self == FloorDiv {
                    b.sub(&q, &one)
                } else {
                    let back = if b.constant_value(&y).is_some() { b.mul(&one, &y) } else { b.ite_bits(less, &y, &b.constant(0, width)) };
                    let fm = b.add(&r, &back);
                    if narrow { b.trunc(&fm, 32) } else { fm }
                };
                (value, zero)
            }
            Compare => {
                let (lt, eq) = (b.slt(&a[0], &a[1]), b.eq(&a[0], &a[1]));
                (sign(b, lt, eq), FALSE)
            }
            Signum => {
                let zero = b.constant(0, width);
                let (lt, eq) = (b.slt(&a[0], &zero), b.eq(&a[0], &zero));
                (sign(b, lt, eq), FALSE)
            }
            ToUnsignedLong => (b.zext(&a[0], 64), FALSE),
            RotateLeft | RotateRight => {
                let negative = b.neg(&a[1]);
                let (left, right) = if self == RotateLeft { (&a[1], &negative) } else { (&negative, &a[1]) };
                let upper = b.shl(&a[0], left);
                let lower = b.ushr(&a[0], right);
                (b.or_bits(&upper, &lower), FALSE)
            }
            HighestOneBit => {
                let mut result = a[0].clone();
                let mut above = FALSE;
                for bit in result.iter_mut().rev() {
                    let original = *bit;
                    *bit = b.and(original, -above);
                    above = b.or(above, original);
                }
                (result, FALSE)
            }
            LeadingZeros => (first_one(b, a[0].iter().rev()), FALSE),
            TrailingZeros => (first_one(b, a[0].iter()), FALSE),
            And => (b.and_bits(&a[0], &a[1]), FALSE),
            Or => (b.or_bits(&a[0], &a[1]), FALSE),
            Xor => (b.xor_bits(&a[0], &a[1]), FALSE),
        }
    }
}

/// -1, 0 or 1 as an int.
fn sign(b: &mut Blaster, less: Lit, equal: Lit) -> Bits {
    let tail = b.ite_bits(equal, &b.constant(0, 32), &b.constant(1, 32));
    b.ite_bits(less, &b.constant(-1, 32), &tail)
}

/// How many bits come before the first one, in the order given, and how many there are when none is one: a priority
/// encoder. Each bit, from the last to the first, overrides the count the bits after it gave.
fn first_one<'a>(b: &mut Blaster, bits: impl DoubleEndedIterator<Item = &'a Lit> + ExactSizeIterator) -> Bits {
    let mut count = b.constant(bits.len() as i64, 32);
    for (i, &bit) in bits.enumerate().rev() {
        let here = b.constant(i as i64, 32);
        count = b.ite_bits(bit, &here, &count);
    }
    count
}

#[cfg(test)]
mod tests {
    use super::super::gaps::{jdk_static_call, GapKind, JdkCall};
    use super::*;
    use crate::classfile::{MethodDescriptor, Type};
    use crate::classpath::ClassPath;
    use crate::interp::{natives, Machine, Value};

    fn rows() -> impl Iterator<Item = (&'static str, &'static str, &'static str, Method)> {
        TABLE.iter().flat_map(|(owner, rows)| rows.iter().map(move |(name, descriptor, m)| (*owner, *name, *descriptor, *m)))
    }

    /// The operands that arithmetic goes wrong at: around zero and both limits, mixed patterns and, for the one operand
    /// of a method, every bit alone. `tests/arithmetic.rs` takes more, and the JVM's answers.
    fn operands(ty: &Type, alone: bool) -> Vec<i64> {
        let mut all = vec![0, 1, -1, 2, -7, 1000, 0x5555_5555, -0x7654_3210];
        match ty {
            Type::Boolean => return vec![0, 1],
            Type::Int => {
                all.extend((0..32).filter(|_| alone).map(|i| i64::from(1i32 << i)));
                all.extend([i32::MIN, i32::MIN + 1, i32::MAX].map(i64::from));
            }
            _ => {
                all.extend((0..64).filter(|_| alone).map(|i| 1i64 << i));
                all.extend([i64::MIN, i64::MIN + 1, i64::MAX, i64::from(i32::MIN), i64::from(i32::MAX) + 1]);
            }
        }
        all
    }

    fn width(ty: &Type) -> usize { if *ty == Type::Long { 64 } else { 32 } }

    /// The interpreter's answer, `None` where it throws.
    fn interpreted(m: &mut Machine, owner: &str, name: &str, descriptor: &str, types: &[Type], values: &[i64]) -> Option<i64> {
        let args = types.iter().zip(values).map(|(t, &v)| if *t == Type::Long { Value::Long(v) } else { Value::Int(v as i32) }).collect();
        match natives::invoke_static_jdk(m, owner, name, descriptor, args) {
            Ok(Some(Value::Int(v))) => Some(i64::from(v)),
            Ok(Some(Value::Long(v))) => Some(v),
            Err(crate::interp::Fault::Throw(_)) => None,
            other => panic!("{owner}.{name}{descriptor} on {values:?}: {other:?}"),
        }
    }

    /// The smaller of two numbers is one of them where their limits say so, whichever comes first.
    #[test]
    fn a_minimum_is_known_by_the_limits() {
        let mut b = Blaster::new();
        let few = b.fresh(3);
        let few = b.zext(&few, 32);
        for (n, known) in [(0, Some(false)), (-1, Some(false)), (7, Some(true)), (9, Some(true)), (3, None)] {
            let n = b.constant(n, 32);
            for args in [[few.clone(), n.clone()], [n.clone(), few.clone()]] {
                let [least, most] = [Min, Max].map(|method| method.circuit(&mut b, &args, true).0);
                match known {
                    Some(true) => assert_eq!((&least, &most), (&few, &n)),
                    Some(false) => assert_eq!((&least, &most), (&n, &few)),
                    None => assert!(![&few, &n].contains(&&least) && ![&few, &n].contains(&&most)),
                }
            }
        }
    }

    /// Every row is exact to the gap scan and gives the interpreter's value, or throws where it throws.
    #[test]
    fn classification_circuit_and_interpreter_agree_on_every_row() {
        let cp = ClassPath::new();
        let mut m = Machine::new(&cp);
        let mut b = Blaster::new();
        for (owner, name, descriptor, method) in rows() {
            assert_eq!(jdk_static_call(owner, name, descriptor), JdkCall::Exact, "{owner}.{name}{descriptor}");
            let d = MethodDescriptor::parse(descriptor).unwrap();
            let first = operands(&d.params[0], d.params.len() == 1);
            let second = d.params.get(1).map_or(vec![0], |t| operands(t, false));
            for &x in &first {
                for &y in &second {
                    let values = &[x, y][..d.params.len()];
                    let a: Vec<Bits> = d.params.iter().zip(values).map(|(t, &v)| b.constant(v, width(t))).collect();
                    let (value, throws) = method.circuit(&mut b, &a, d.ret != Type::Long);
                    let circuit = if b.constant_value(&vec![throws]).is_some_and(|t| t != 0) { None } else { b.constant_value(&value) };
                    let jdk = interpreted(&mut m, owner, name, descriptor, &d.params, values);
                    assert_eq!(circuit, jdk, "{owner}.{name}{descriptor} on {values:?}");
                    if circuit.is_some() { assert_eq!(value.len(), width(&d.ret), "{owner}.{name}{descriptor}"); }
                }
            }
        }
    }

    /// Every row names a static method the JDK image has, with a body or as a native.
    #[test]
    fn every_row_is_a_static_method_of_the_jdk() {
        let cp = ClassPath::new().with_default_jdk();
        for (owner, name, descriptor, _) in rows() {
            let Ok(Some(loaded)) = cp.load(owner) else { return };
            assert!(loaded.class.method(name, descriptor).is_some_and(|m| m.is_static()), "{owner}.{name}{descriptor}");
        }
    }

    /// Another overload, another owner or another method of the same class takes nothing from a row beside it.
    #[test]
    fn a_neighbour_of_a_row_is_no_row() {
        for (owner, name, descriptor) in [
            ("java/lang/Integer", "numberOfTrailingZeros", "(J)I"), ("java/lang/Long", "numberOfTrailingZeros", "(I)I"),
            ("java/lang/Short", "compare", "(SS)I"), ("java/lang/Integer", "bitCount", "(I)I"), ("java/lang/Math", "floorDiv", "(IJ)J"),
        ] {
            assert_eq!(method(owner, name, descriptor), None, "{owner}.{name}{descriptor}");
            assert_eq!(jdk_static_call(owner, name, descriptor), JdkCall::Gap(GapKind::JdkStaticMethod), "{owner}.{name}{descriptor}");
        }
    }

    /// The count for every value of the width, not only the operands above: no input separates the encoder from the
    /// definition. A one at the count, none below it, and the width for zero.
    #[test]
    fn the_trailing_count_is_its_definition_on_every_input() {
        for width in [32usize, 64] {
            let mut b = Blaster::new();
            let x = b.fresh(width);
            let (n, throws) = TrailingZeros.circuit(&mut b, std::slice::from_ref(&x), true);
            assert_eq!(throws, FALSE);
            let wide = b.zext(&n, width);
            let one = b.constant(1, width);
            // For zero the shift is by the width, masked to none, so the definition is asked of nonzero values alone.
            let lowest = b.shl(&one, &wide);
            let below = b.sub(&lowest, &one);
            let (at, under) = (b.and_bits(&x, &lowest), b.and_bits(&x, &below));
            let (there, none) = (-b.is_zero(&at), b.is_zero(&under));
            let small = b.ult(&n, &b.constant(width as i64, 32));
            let position = b.all(&[there, none, small]);
            let zero = b.is_zero(&x);
            let full = b.eq(&n, &b.constant(width as i64, 32));
            let holds = b.ite(zero, full, position);
            assert_eq!(b.solve_with(&[-holds]), Some(false), "{width}");
            // The same query finds the smallest mistakes: zero counted as one less, and the sign bit missed.
            let short = b.eq(&n, &b.constant(width as i64 - 1, 32));
            let mistaken = b.ite(zero, short, position);
            assert_eq!(b.solve_with(&[-mistaken]), Some(true));
            assert_eq!(b.eval(&x), 0);
            assert_eq!(b.solve_with(&[position, short]), Some(true));
            assert_eq!(b.eval(&x), if width == 64 { i64::MIN } else { i64::from(i32::MIN) });
        }
    }
}
