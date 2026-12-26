//! JVM comparisons over IEEE 754 interchange bits. The stack carries the raw word until an
//! opcode or a method descriptor supplies its interpretation. Primitive conversions and comparisons use
//! bit-vector circuits. Addition and subtraction over a proved band of normal exponents use a
//! rounded fixed-point circuit. Multiplication on fixed normal exponents rounds the complete
//! significand product. Other arithmetic enumerates exhaustively covered operand tuples.

use super::{unsupported, ArithOp, Bits, Blaster, Engine, Kind, Lit, Model, Narrow, Path, Step, Stop, Val, FALSE, TRUE};
use crate::interp::Value;

mod binade;
mod product;

fn fraction_width(bits: &Bits) -> usize {
    match bits.len() {
        32 => 23,
        64 => 52,
        _ => unreachable!("a JVM floating-point word"),
    }
}

fn nan(b: &mut Blaster, bits: &Bits) -> Lit {
    let split = fraction_width(bits);
    let exponent_ones = b.all(&bits[split..bits.len() - 1]);
    let nonzero_fraction = -b.is_zero(&b.trunc(bits, split));
    b.and(exponent_ones, nonzero_fraction)
}

/// The word with the one encoding of a NaN that `floatToIntBits` and `doubleToLongBits` give.
pub(super) fn canonical(b: &mut Blaster, x: &Bits) -> Bits {
    let is_nan = nan(b, x);
    let one = b.constant(if x.len() == 64 { 0x7ff8_0000_0000_0000 } else { 0x7fc0_0000 }, x.len());
    b.ite_bits(is_nan, &one, x)
}

/// Whether an operation gives a NaN: an operand is one, or the operation is invalid on them (IEEE 754-2019 §7.2, which
/// Java's operators follow). It depends on the operands' classes alone, so it holds or fails for all of a class at once.
fn gives_nan(b: &mut Blaster, op: ArithOp, x: &Bits, y: &Bits) -> Lit {
    let classes = |b: &mut Blaster, word: &Bits| {
        let split = fraction_width(word);
        let (ones, no_fraction) = (b.all(&word[split..word.len() - 1]), b.is_zero(&b.trunc(word, split)));
        (nan(b, word), b.and(ones, no_fraction), b.is_zero(&b.trunc(word, word.len() - 1)))
    };
    let ((x_nan, x_infinite, x_zero), (y_nan, y_infinite, y_zero)) = (classes(b, x), classes(b, y));
    let infinities = b.and(x_infinite, y_infinite);
    let invalid = match op {
        ArithOp::Add | ArithOp::Sub => {
            let signs_differ = b.xor(b.negative(x), b.negative(y));
            b.and(infinities, if op == ArithOp::Add { signs_differ } else { -signs_differ })
        }
        ArithOp::Mul => {
            let (left, right) = (b.and(x_infinite, y_zero), b.and(x_zero, y_infinite));
            b.or(left, right)
        }
        ArithOp::Div => {
            let zeros = b.and(x_zero, y_zero);
            b.or(infinities, zeros)
        }
        ArithOp::Rem => b.or(x_infinite, y_zero),
        _ => unreachable!("a binary floating-point opcode"),
    };
    let operand = b.or(x_nan, y_nan);
    b.or(operand, invalid)
}

/// Signed magnitude order, including -0 before +0. The caller deals with NaNs.
fn ordered_less(b: &mut Blaster, x: &Bits, y: &Bits) -> Lit {
    let (sx, sy) = (b.negative(x), b.negative(y));
    let signs_differ = b.xor(sx, sy);
    let forward = b.ult(x, y);
    let backward = b.ult(y, x);
    let same_sign = b.ite(sx, backward, forward);
    b.ite(signs_differ, sx, same_sign)
}

fn cmp(b: &mut Blaster, x: &Bits, y: &Bits, unordered: i32) -> Bits {
    let x_nan = nan(b, x);
    let y_nan = nan(b, y);
    let either_nan = b.or(x_nan, y_nan);
    let magnitude = x.len() - 1;
    let x_zero = b.is_zero(&b.trunc(x, magnitude));
    let y_zero = b.is_zero(&b.trunc(y, magnitude));
    let both_zero = b.and(x_zero, y_zero);
    let same_bits = b.eq(x, y);
    let equal = b.or(both_zero, same_bits);
    let less = ordered_less(b, x, y);
    let sign = b.ite_bits(less, &b.constant(-1, 32), &b.constant(1, 32));
    let ordered = b.ite_bits(equal, &b.constant(0, 32), &sign);
    b.ite_bits(either_nan, &b.constant(i64::from(unordered), 32), &ordered)
}

pub(super) fn models_static(owner: &str, name: &str, descriptor: &str) -> bool {
    matches!((owner, name, descriptor),
        ("java/lang/Double", "isNaN" | "isFinite" | "isInfinite", "(D)Z")
        | ("java/lang/Float", "parseFloat", "(Ljava/lang/String;)F")
        | ("java/lang/Double", "parseDouble", "(Ljava/lang/String;)D")
        | ("java/lang/Float", "isNaN" | "isFinite" | "isInfinite", "(F)Z")
        | ("java/lang/Double", "doubleToRawLongBits" | "doubleToLongBits", "(D)J")
        | ("java/lang/Float", "floatToRawIntBits" | "floatToIntBits", "(F)I")
        | ("java/lang/Double", "longBitsToDouble", "(J)D")
        | ("java/lang/Float", "intBitsToFloat", "(I)F")
        | ("java/lang/Math" | "java/lang/StrictMath", "min" | "max", "(DD)D" | "(FF)F")
        | ("java/lang/Math" | "java/lang/StrictMath", "abs", "(D)D" | "(F)F")
        | ("java/lang/Math" | "java/lang/StrictMath", "signum", "(D)D" | "(F)F")
        | ("java/lang/Math", "copySign", "(DD)D" | "(FF)F")
        | ("java/lang/Math" | "java/lang/StrictMath", "sqrt" | "floor" | "ceil" | "rint" | "sin" | "cos", "(D)D")
        | ("java/lang/Math" | "java/lang/StrictMath", "atan2", "(DD)D"))
}

/// What a run that met an [`Engine::unspecified_nan`] names as the choice its counterexample must not depend on.
const NAN_ENCODING: &str = "an unspecified NaN encoding";

impl Engine<'_> {
    /// A NaN whose encoding Java leaves to the platform: either sign and any fraction but zero, the signaling ones
    /// included, since processors differ in which of them are quiet. A proof holds for each encoding, and a failure
    /// counts only on an input that fails for every one ([`Engine::qualify_platform_failure`]).
    fn unspecified_nan(&mut self, width: usize) -> Bits {
        let mut word = self.b.fresh(if width == 64 { 52 } else { 23 });
        let empty = self.b.is_zero(&word);
        word[0] = self.b.or(word[0], empty);
        word.resize(width - 1, TRUE);
        word.push(self.b.var());
        word
    }

    /// `word`, but for the inputs on which `unspecified` holds, where it is a NaN of any encoding.
    fn or_unspecified_nan(&mut self, path: &mut Path, unspecified: Lit, word: Bits) -> Result<Bits, Stop> {
        if unspecified == FALSE { return Ok(word); }
        let mut assumptions = path.cond.clone();
        assumptions.push(unspecified);
        if unspecified != TRUE && !self.solve(&assumptions)? { return Ok(word); }
        path.unbound_platform_value = Some(NAN_ENCODING);
        let any = self.unspecified_nan(word.len());
        Ok(self.b.ite_bits(unspecified, &any, &word))
    }

    /// `word`, but for the inputs on which `unspecified` holds, where the platform may give `other` as well.
    fn either_platform_word(&mut self, path: &mut Path, unspecified: Lit, word: Bits, other: Bits) -> Result<Bits, Stop> {
        if unspecified == FALSE || word == other { return Ok(word); }
        let mut assumptions = path.cond.clone();
        assumptions.push(unspecified);
        if unspecified != TRUE && !self.solve(&assumptions)? { return Ok(word); }
        path.unbound_platform_value = Some(NAN_ENCODING);
        let any = self.b.var();
        let taken = self.b.and(unspecified, any);
        Ok(self.b.ite_bits(taken, &other, &word))
    }

    pub(super) fn floating_cmp(&mut self, path: &mut Path, kind: Kind, unordered: i32) -> Result<Bits, Stop> {
        let (y, x) = if kind == Kind::Double {
            (self.pop_long(path)?, self.pop_long(path)?)
        } else {
            (self.pop_int(path)?, self.pop_int(path)?)
        };
        Ok(cmp(&mut self.b, &x, &y, unordered))
    }

    /// Refuses the operation when an input of the path reaches a case it has no exact model for.
    fn exclude_float_case(&mut self, path: &Path, condition: Lit, why: &str) -> Result<(), Stop> {
        if condition != FALSE {
            let mut assumptions = path.cond.clone();
            assumptions.push(condition);
            if condition == TRUE || self.solve(&assumptions)? { return unsupported(why); }
        }
        Ok(())
    }

    pub(super) fn floating_static(&mut self, path: &mut Path, owner: &str, name: &str, args: &[Val]) -> Step {
        if let [Val::R(text)] = args {
            let Some(text) = text else { return self.throw_class_only(path, "java/lang/NullPointerException") };
            let value = self.constant_units(path, *text)
                .and_then(|u| String::from_utf16(&u).ok())
                .and_then(|s| crate::interp::value::decimal_float(&s, name == "parseDouble"));
            let word = match value {
                Some(Value::Float(x)) => Val::I(self.b.constant(i64::from(x.to_bits()), 32)),
                Some(Value::Double(x)) => Val::J(self.b.constant(x.to_bits() as i64, 64)),
                _ => return unsupported(format!("{}.{name} needs a concrete decimal floating-point literal", owner.replace('/', "."))),
            };
            self.push(path, word);
            self.advance(path);
            return Ok(None);
        }
        let Some(Val::I(x) | Val::J(x)) = args.first() else { return unsupported("a floating-point call without its operand") };
        let x_nan = nan(&mut self.b, x);
        let result = match name {
            "isNaN" => self.b.zext(&vec![x_nan], 32),
            "isInfinite" | "isFinite" => {
                let special = self.b.all(&x[fraction_width(x)..x.len() - 1]);
                let truth = if name == "isFinite" { -special } else { self.b.and(special, -x_nan) };
                self.b.zext(&vec![truth], 32)
            }
            "abs" => {
                let mut bits = x.clone();
                *bits.last_mut().expect("a sign bit") = FALSE;
                self.or_unspecified_nan(path, x_nan, bits)?
            }
            // One with the sign, but for a zero and a NaN, which stay what they are.
            "signum" => {
                let zero = self.b.is_zero(&self.b.trunc(x, x.len() - 1));
                let one = self.b.constant(if x.len() == 64 { 1f64.to_bits() as i64 } else { i64::from(1f32.to_bits()) }, x.len());
                let mut word = self.b.ite_bits(zero, x, &one);
                *word.last_mut().expect("a sign bit") = self.b.negative(x);
                self.or_unspecified_nan(path, x_nan, word)?
            }
            "copySign" => {
                let Some(Val::I(sign) | Val::J(sign)) = args.get(1) else { return unsupported("a sign copied from nothing") };
                let mut word = x.clone();
                *word.last_mut().expect("a sign bit") = self.b.negative(sign);
                let word = self.or_unspecified_nan(path, x_nan, word)?;
                // Of a NaN, the JVM may copy the sign or take it for positive.
                let sign_nan = nan(&mut self.b, sign);
                let mut other = word.clone();
                *other.last_mut().expect("a sign bit") = FALSE;
                self.either_platform_word(path, sign_nan, word, other)?
            }
            "sqrt" | "floor" | "ceil" | "rint" => self.finite_operation(path, name, [x], 64, |b, [x]| {
                // The square root of a negative number is invalid, of the negative zero itself.
                let zero = b.is_zero(&b.trunc(x, 63));
                let below_zero = b.and(b.negative(x), -zero);
                if name == "sqrt" { b.or(x_nan, below_zero) } else { x_nan }
            }, |[raw]| {
                let value = f64::from_bits(raw as u64);
                let result = match name { "floor" => value.floor(), "ceil" => value.ceil(), "rint" => value.round_ties_even(), _ => value.sqrt() };
                result_bits(Value::Double(result))
            })?,
            "doubleToLongBits" | "floatToIntBits" => canonical(&mut self.b, x),
            "doubleToRawLongBits" | "floatToRawIntBits" | "longBitsToDouble" | "intBitsToFloat" => {
                // A processor may quiet a signaling NaN it copies, so that what comes out is some NaN.
                let signaling = self.b.and(x_nan, -x[fraction_width(x) - 1]);
                self.or_unspecified_nan(path, signaling, x.clone())?
            }
            "sin" | "cos" => {
                let function = if name == "sin" { super::trig::Function::Sin } else { super::trig::Function::Cos };
                let mut rounded = false;
                let bits = self.finite_words(path, name, [x], 64, |engine, [raw]| {
                    let key = (function, raw as u64);
                    let pair = match engine.trig_brackets.get(&key) {
                        Some(&cached) => cached,
                        None => {
                            let Some(bracket) = function.bracket(f64::from_bits(key.1)) else {
                                return unsupported(format!("{}.{name}(D)D without a certified rounding bracket at 0x{:016x}", owner.replace('/', "."), key.1));
                            };
                            engine.trig_brackets.insert(key, bracket);
                            bracket
                        }
                    };
                    let lower = engine.b.constant(pair.0 as i64, 64);
                    if pair.0 == pair.1 { return Ok(lower); }
                    rounded = true;
                    let choice = engine.b.var();
                    Ok(engine.b.ite_bits(choice, &lower, &engine.b.constant(pair.1 as i64, 64)))
                })?;
                if rounded { path.unbound_platform_value = Some("a permitted trigonometric rounding"); }
                bits
            }
            "atan2" => {
                // Java fixes the angle exactly on each nonzero axis. Math.atan2 can be a
                // VM intrinsic off the axes, with an implementation-dependent rounding.
                let Some(Val::J(abscissa)) = args.get(1) else { return unsupported("atan2 without the abscissa") };
                let y_zero = self.b.is_zero(&self.b.trunc(x, 63));
                let x_zero = self.b.is_zero(&self.b.trunc(abscissa, 63));
                let one_zero = self.b.xor(x_zero, y_zero);
                let abscissa_nan = nan(&mut self.b, abscissa);
                let either_nan = self.b.or(x_nan, abscissa_nan);
                let outside = self.b.or(-one_zero, either_nan);
                self.exclude_float_case(path, outside, "Math.atan2 outside its exact nonzero-axis cases")?;
                let pi = self.b.constant(std::f64::consts::PI.to_bits() as i64, 64);
                let half_pi = self.b.constant(std::f64::consts::FRAC_PI_2.to_bits() as i64, 64);
                let horizontal = self.b.ite_bits(self.b.negative(abscissa), &pi, &self.b.constant(0, 64));
                let mut bits = self.b.ite_bits(x_zero, &half_pi, &horizontal);
                bits[63] = self.b.negative(x);
                bits
            }
            "max" | "min" => {
                let Some(Val::I(y) | Val::J(y)) = args.get(1) else { return unsupported("floating-point extrema without the second operand") };
                let y_nan = nan(&mut self.b, y);
                let either_nan = self.b.or(x_nan, y_nan);
                let less = ordered_less(&mut self.b, x, y);
                let ordered = if name == "min" { self.b.ite_bits(less, x, y) } else { self.b.ite_bits(less, y, x) };
                if either_nan == FALSE { ordered } else {
                    path.unbound_platform_value = Some(NAN_ENCODING);
                    let word = self.unspecified_nan(x.len());
                    self.b.ite_bits(either_nan, &word, &ordered)
                }
            }
            _ => unreachable!("a classified floating-point intrinsic"),
        };
        self.push(path, if result.len() == 64 { Val::J(result) } else { Val::I(result) });
        self.advance(path);
        Ok(None)
    }
}

/// True when discarding the low `count` significand bits rounds the retained
/// part up under round-to-nearest, ties-to-even. A missing retained bit is zero.
fn round_up(b: &mut Blaster, bits: &Bits, count: usize) -> Lit {
    let sticky = -b.is_zero(&bits[..count - 1].to_vec());
    let odd = bits.get(count).copied().unwrap_or(FALSE);
    let above_or_odd = b.or(sticky, odd);
    b.and(bits[count - 1], above_or_odd)
}

/// Normalize a two's-complement magnitude at its highest one. Accumulate a
/// single rounding decision so a carry from all ones advances the exponent.
fn integral_to_floating(b: &mut Blaster, x: &Bits, width: usize) -> Bits {
    scaled_integer_to_floating(b, x, width, 0)
}

/// Encode an integer times a power of two. The caller guarantees that a
/// nonzero result is normal and finite, including a carry after rounding.
fn scaled_integer_to_floating(b: &mut Blaster, x: &Bits, width: usize, unit_exponent: i64) -> Bits {
    let fraction = if width == 64 { 52 } else { 23 };
    let bias = if width == 64 { 1023 } else { 127 };
    let sign = b.negative(x);
    let minus = b.neg(x);
    let magnitude = b.ite_bits(sign, &minus, x);
    let mut word = b.constant(0, width);
    let mut increment = FALSE;
    for lead in 0..magnitude.len() {
        let mut candidate = b.constant((bias + unit_exponent + lead as i64) << fraction, width);
        let discarded = lead.saturating_sub(fraction);
        candidate[fraction - (lead - discarded)..fraction].copy_from_slice(&magnitude[discarded..lead]);
        let up = if discarded == 0 { FALSE } else { round_up(b, &magnitude, discarded) };
        increment = b.ite(magnitude[lead], up, increment);
        word = b.ite_bits(magnitude[lead], &candidate, &word);
    }
    let mut word = b.add(&word, &b.zext(&vec![increment], width));
    word[width - 1] = sign;
    word
}

/// Narrow binary64 to binary32, retaining the complete guard and sticky
/// region even when the answer is a subnormal or signed zero. NaNs are
/// excluded by the caller because their result payload is platform-dependent.
fn double_to_float(b: &mut Blaster, x: &Bits) -> Bits {
    let exp = x[52..63].to_vec();
    let mut significand = x[..52].to_vec();
    significand.push(TRUE); // used only for normal binary64 inputs
    let mut normal = b.constant(0, 32);
    normal[..23].copy_from_slice(&x[29..52]);
    let biased = b.sub(&exp, &b.constant(1023 - 127, 11));
    normal[23..31].copy_from_slice(&biased[..8]);
    let mut rounded = round_up(b, &significand, 29);
    // At a binary64 exponent of -150 the hidden bit is exactly half the
    // least binary32 subnormal. Below it even the largest fraction rounds to zero.
    let mut tiny = b.constant(0, 32);
    let mut tiny_up = FALSE;
    for power in -150i32..-126 {
        let discard = (52 - power - 149) as usize;
        let retained = significand.len() - discard;
        let mut candidate = b.constant(0, 32);
        candidate[..retained].copy_from_slice(&significand[discard..]);
        let select = b.eq(&exp, &b.constant(i64::from(1023 + power), 11));
        let up = round_up(b, &significand, discard);
        tiny = b.ite_bits(select, &candidate, &tiny);
        tiny_up = b.ite(select, up, tiny_up);
    }
    let subnormal = b.ult(&exp, &b.constant(1023 - 126, 11));
    let base = b.ite_bits(subnormal, &tiny, &normal);
    rounded = b.ite(subnormal, tiny_up, rounded);
    let finite = b.add(&base, &b.zext(&vec![rounded], 32));
    let overflow = b.ult(&b.constant(1023 + 127, 11), &exp);
    let mut word = b.ite_bits(overflow, &b.constant(0x7f80_0000, 32), &finite);
    word[31] = x[63];
    word
}

/// The staged witness search uses numeric bounds, including both encodings of zero.
pub(super) fn in_interval(b: &mut Blaster, word: &Bits, lo: i64, hi: i64) -> Lit {
    let bits = |n: i64| if word.len() == 32 { i64::from((n as f32).to_bits()) } else { (n as f64).to_bits() as i64 };
    let low = b.constant(bits(lo), word.len());
    let high = b.constant(bits(hi), word.len());
    let above = cmp(b, word, &low, -1);
    let below = cmp(b, &high, word, -1);
    b.and(-b.negative(&above), -b.negative(&below))
}

/// JVM f2i/f2l/d2i/d2l. Align the implicit leading one with the sign position, shift
/// toward zero, then apply sign and saturation. NaN always converts to integer zero.
fn float_to_integral(b: &mut Blaster, x: &Bits, width: usize) -> Bits {
    let fraction = fraction_width(x);
    let bias = if fraction == 23 { 127 } else { 1023 };
    let exp = b.zext(&x[fraction..x.len()-1].to_vec(), 32);
    let cutoff = b.constant(bias + width as i64 - 1, 32);
    let shift = b.sub(&cutoff, &exp);
    let mut aligned = b.constant(0, width);
    let copied = fraction.min(width-1);
    aligned[width-1-copied..width-1].copy_from_slice(&x[fraction-copied..fraction]);
    aligned[width-1] = TRUE;
    let magnitude = b.ushr(&aligned, &shift);
    let minus = b.neg(&magnitude);
    let sign = b.negative(x);
    let signed = b.ite_bits(sign, &minus, &magnitude);
    let minimum = b.constant(1i64.wrapping_shl((width-1) as u32), width);
    let maximum = minimum.iter().map(|v| -*v).collect();
    let clamped = b.ite_bits(sign, &minimum, &maximum);
    let fits = b.ult(&exp, &cutoff);
    let integer = b.ite_bits(fits, &signed, &clamped);
    let tiny = b.ult(&exp, &b.constant(bias,32));
    let is_nan = nan(b, x);
    let zero = b.or(tiny, is_nan);
    b.ite_bits(zero, &b.constant(0,width), &integer)
}

/// Exact widening for all non-NaN binary32 inputs, including signed zero,
/// subnormals and infinity. A NaN's binary64 payload is not specified by Java.
fn float_to_double(b: &mut Blaster, x: &Bits) -> Bits {
    let exp = x[23..31].to_vec();
    let wide_exp = b.add(&b.zext(&exp, 11), &b.constant(1023-127,11));
    let mut normal = b.constant(0,64);
    normal[29..52].copy_from_slice(&x[..23]);
    normal[52..63].copy_from_slice(&wide_exp);
    let mut subnormal = b.constant(0,64);
    for lead in 0..23 {
        let mut word = b.constant(((1023-149+lead) as i64) << 52,64);
        word[52-lead..52].copy_from_slice(&x[..lead]);
        subnormal = b.ite_bits(x[lead], &word, &subnormal);
    }
    let zero_exp = b.is_zero(&exp);
    let finite = b.ite_bits(zero_exp, &subnormal, &normal);
    let infinite = b.all(&exp);
    let mut word = b.ite_bits(infinite, &b.constant(0x7ff0_0000_0000_0000,64), &finite);
    word[63] = x[31];
    word
}

fn raw_in_model(b: &mut Blaster, model: &mut Model, word: &Bits) -> i64 {
    let mut raw = 0u64;
    for (bit, &literal) in word.iter().enumerate() {
        raw |= u64::from(b.holds(model, literal)) << bit;
    }
    raw as i64
}

fn value_of(kind: Kind, raw: i64) -> Value {
    match kind {
        Kind::Int => Value::Int(raw as i32),
        Kind::Long => Value::Long(raw),
        Kind::Float => Value::Float(f32::from_bits(raw as u32)),
        Kind::Double => Value::Double(f64::from_bits(raw as u64)),
        Kind::Ref => unreachable!("numeric operand"),
    }
}

fn result_bits(value: Value) -> Option<i64> {
    match value {
        Value::Int(x) => Some(i64::from(x)),
        Value::Long(x) => Some(x),
        Value::Float(x) if !x.is_nan() => Some(i64::from(x.to_bits())),
        Value::Double(x) if !x.is_nan() => Some(x.to_bits() as i64),
        Value::Float(_) | Value::Double(_) => None,
        _ => unreachable!("numeric result"),
    }
}

impl Engine<'_> {
    fn pop_word(&self, path: &mut Path, kind: Kind) -> Result<Bits, Stop> {
        if matches!(kind, Kind::Long | Kind::Double) { self.pop_long(path) } else { self.pop_int(path) }
    }

    /// Compute the operation on every reachable operand tuple and prove their complement
    /// unsatisfiable before using the result. The limit bounds cost and never truncates the domain.
    /// `evaluate` gives nothing for a NaN, whose encoding is the platform's: one case covers every
    /// operand on which `gives_nan` holds, however many there are.
    fn finite_operation<const N: usize>(&mut self, path: &mut Path, operation: &str, operands: [&Bits; N], width: usize,
        gives_nan: impl Fn(&mut Blaster, [&Bits; N]) -> Lit, evaluate: impl Fn([i64; N]) -> Option<i64>) -> Result<Bits, Stop> {
        let mut unspecified = false;
        let bits = self.finite_cases(path, operation, operands, width, |engine, values, tuple| match evaluate(values) {
            Some(value) => Ok((tuple, engine.b.constant(value, width))),
            None => {
                unspecified = true;
                Ok((gives_nan(&mut engine.b, operands), engine.unspecified_nan(width)))
            }
        })?;
        if unspecified { path.unbound_platform_value = Some(NAN_ENCODING); }
        Ok(bits)
    }

    pub(super) fn finite_words<const N: usize>(&mut self, path: &Path, operation: &str, operands: [&Bits; N], width: usize,
        mut evaluate: impl FnMut(&mut Self, [i64; N]) -> Result<Bits, Stop>) -> Result<Bits, Stop> {
        self.finite_cases(path, operation, operands, width, |engine, values, tuple| Ok((tuple, evaluate(engine, values)?)))
    }

    /// Covers every reachable operand tuple. `evaluate` is given one, with the condition that the operands are it, and
    /// gives the value and the condition under which that is the value, which holds of this tuple at least.
    fn finite_cases<const N: usize>(&mut self, path: &Path, operation: &str, operands: [&Bits; N], width: usize,
        mut evaluate: impl FnMut(&mut Self, [i64; N], Lit) -> Result<(Lit, Bits), Stop>) -> Result<Bits, Stop> {
        const MAX_TUPLES: usize = 64;
        if operands.iter().all(|word| self.b.constant_value(word).is_some()) {
            let raw = operands.map(|word| self.b.constant_value(word).expect("constant"));
            return Ok(evaluate(self, raw, TRUE)?.1);
        }
        let mut remaining = path.cond.clone();
        let mut result = self.b.constant(0, width);
        let mut count = 0;
        while self.solve(&remaining)? {
            if count == MAX_TUPLES {
                return unsupported(format!("{operation} with more than {MAX_TUPLES} reachable operand tuples"));
            }
            let mut model = self.b.snapshot();
            let values = operands.map(|word| raw_in_model(&mut self.b, &mut model, word));
            let mut selected = TRUE;
            for (word, value) in operands.iter().zip(values) {
                let equal = self.b.eq(word, &self.b.constant(value, word.len()));
                selected = self.b.and(selected, equal);
            }
            let (covered, value) = evaluate(self, values, selected)?;
            result = if count == 0 { value } else { self.b.ite_bits(covered, &value, &result) };
            remaining.push(-covered);
            count += 1;
        }
        Ok(result)
    }

    pub(super) fn floating_convert(&mut self, path: &mut Path, from: Kind, to: Kind) -> Result<Val, Stop> {
        let x = self.pop_word(path, from)?;
        self.convert_word(path, x, from, to)
    }

    pub(super) fn convert_word(&mut self, path: &mut Path, x: Bits, from: Kind, to: Kind) -> Result<Val, Stop> {
        if matches!(from, Kind::Int | Kind::Long) && matches!(to, Kind::Float | Kind::Double) {
            let wide = to == Kind::Double;
            let bits = integral_to_floating(&mut self.b, &x, if wide { 64 } else { 32 });
            return Ok(if wide { Val::J(bits) } else { Val::I(bits) });
        }
        if from == Kind::Double && to == Kind::Float {
            let (is_nan, narrowed) = (nan(&mut self.b, &x), double_to_float(&mut self.b, &x));
            return Ok(Val::I(self.or_unspecified_nan(path, is_nan, narrowed)?));
        }
        if from == Kind::Float && to == Kind::Double {
            let (is_nan, widened) = (nan(&mut self.b, &x), float_to_double(&mut self.b, &x));
            return Ok(Val::J(self.or_unspecified_nan(path, is_nan, widened)?));
        }
        if matches!(from, Kind::Float | Kind::Double) && matches!(to, Kind::Int | Kind::Long) {
            return Ok(if to == Kind::Long { Val::J(float_to_integral(&mut self.b, &x, 64)) }
                      else { Val::I(float_to_integral(&mut self.b, &x, 32)) });
        }
        let wide = matches!(to, Kind::Long | Kind::Double);
        let is_nan = if matches!(from, Kind::Float | Kind::Double) { nan(&mut self.b, &x) } else { FALSE };
        let result = self.finite_operation(path, &format!("{from:?} to {to:?}"), [&x], if wide { 64 } else { 32 }, |_, _| is_nan, |[raw]| {
            result_bits(crate::interp::convert(value_of(from, raw), Narrow::To(to)))
        })?;
        Ok(if wide { Val::J(result) } else { Val::I(result) })
    }

    pub(super) fn floating_arithmetic(&mut self, path: &mut Path, op: ArithOp, kind: Kind) -> Step {
        let y = self.pop_word(path, kind)?;
        let result = if op == ArithOp::Neg {
            let is_nan = nan(&mut self.b, &y);
            let mut bits = y;
            let sign = bits.last_mut().expect("a floating-point word");
            *sign = -*sign;
            self.or_unspecified_nan(path, is_nan, bits)?
        } else {
            let x = self.pop_word(path, kind)?;
            if matches!(op, ArithOp::Add | ArithOp::Sub) {
                if let Some(word) = self.bounded_binade_sum(path, &x, &y, op == ArithOp::Sub)? {
                    self.push(path, if kind == Kind::Double { Val::J(word) } else { Val::I(word) });
                    self.advance(path);
                    return Ok(None);
                }
            }
            if op == ArithOp::Mul {
                if let Some(word) = self.fixed_exponent_product(path, &x, &y)? {
                    self.push(path, if kind == Kind::Double { Val::J(word) } else { Val::I(word) });
                    self.advance(path);
                    return Ok(None);
                }
            }
            // A normal value divided by two stays exact while its exponent remains normal.
            if op == ArithOp::Div && self.b.constant_value(&y) == Some(if kind == Kind::Float { 0x4000_0000 } else { 0x4000_0000_0000_0000 }) {
                let fraction = fraction_width(&x);
                let exp = x[fraction..x.len()-1].to_vec();
                let small = self.b.ult(&exp, &self.b.constant(2, exp.len()));
                let special = self.b.all(&exp);
                let outside = self.b.or(small, special);
                let mut conditions = path.cond.clone();
                conditions.push(outside);
                if outside == FALSE || (outside != TRUE && !self.solve(&conditions)?) {
                    let lower = self.b.sub(&exp, &self.b.constant(1,exp.len()));
                    let mut half = x;
                    let end = half.len()-1;
                    half[fraction..end].copy_from_slice(&lower);
                    self.push(path, if kind == Kind::Double { Val::J(half) } else { Val::I(half) });
                    self.advance(path);
                    return Ok(None);
                }
            }
            self.finite_operation(path, &format!("{kind:?} {op:?}"), [&x, &y], x.len(), |b, [x, y]| gives_nan(b, op, x, y), |[left, right]| {
                let value = match kind {
                    Kind::Float => Value::Float(crate::interp::ieee_binary(op, f32::from_bits(left as u32), f32::from_bits(right as u32))),
                    Kind::Double => Value::Double(crate::interp::ieee_binary(op, f64::from_bits(left as u64), f64::from_bits(right as u64))),
                    _ => unreachable!("a floating-point opcode"),
                };
                result_bits(value)
            })?
        };
        self.push(path, if kind == Kind::Double { Val::J(result) } else { Val::I(result) });
        self.advance(path);
        Ok(None)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The condition for a NaN against the operation itself, on every pair of a value of each class and sign.
    #[test]
    fn an_operation_gives_a_nan_exactly_where_its_operands_say_so() {
        let values = [0.0, 1.5, f64::MIN_POSITIVE, 5e-324, f64::MAX, f64::INFINITY, f64::NAN, f64::from_bits(0x7ff0_0000_0000_0001)];
        let mut b = Blaster::new();
        for op in [ArithOp::Add, ArithOp::Sub, ArithOp::Mul, ArithOp::Div, ArithOp::Rem] {
            for x in values.iter().flat_map(|&v| [v, -v]) {
                for y in values.iter().flat_map(|&v| [v, -v]) {
                    let (wide, narrow) = (crate::interp::ieee_binary(op, x, y).is_nan(), crate::interp::ieee_binary(op, x as f32, y as f32).is_nan());
                    let words = [(b.constant(x.to_bits() as i64, 64), b.constant(y.to_bits() as i64, 64)),
                                 (b.constant(i64::from((x as f32).to_bits()), 32), b.constant(i64::from((y as f32).to_bits()), 32))];
                    let given = words.map(|(x, y)| gives_nan(&mut b, op, &x, &y));
                    assert_eq!(given, [wide, narrow].map(|n| if n { TRUE } else { FALSE }), "{x:e} {op:?} {y:e}");
                }
            }
        }
    }

    #[test]
    fn conversion_circuits_cover_ties_subnormals_and_both_saturation_limits() {
        let mut b = Blaster::new();
        for lead in 0..32 {
            let center = 1_i32.wrapping_shl(lead);
            for delta in [-129, -3, -2, -1, 0, 1, 2, 3, 129] {
                let n = center.wrapping_add(delta);
                for i in [n, n.wrapping_neg()] {
                    let input = b.constant(i64::from(i), 32);
                    let result = integral_to_floating(&mut b, &input, 32);
                    assert_eq!(b.constant_value(&result).unwrap() as u32, (i as f32).to_bits());
                }
            }
        }
        for lead in [0, 23, 24, 31, 52, 53, 54, 62, 63] {
            let power = 1i64.wrapping_shl(lead);
            for offset in [-3, -1, 0, 1, 2, 3, (1 << 30) + 1] {
                let n = power.wrapping_add(offset);
                for value in [n, n.wrapping_neg()] {
                    let input = b.constant(value, 64);
                    let narrow = integral_to_floating(&mut b, &input, 32);
                    let wide = integral_to_floating(&mut b, &input, 64);
                    assert_eq!(b.constant_value(&narrow).unwrap() as u32, (value as f32).to_bits());
                    assert_eq!(b.constant_value(&wide).unwrap() as u64, (value as f64).to_bits());
                }
            }
        }
        for exp in [0, 1, 872, 873, 874, 895, 896, 897, 1023, 1150, 1151, 2046, 2047] {
            for fraction in [0, 1, (1u64 << 28) - 1, 1 << 28, (1 << 28) + 1, 3 << 28, (1 << 52) - 1] {
                for sign in [0, 1] {
                    let raw = (sign << 63) | (exp << 52) | fraction;
                    let value = f64::from_bits(raw);
                    if value.is_nan() { continue; }
                    let input = b.constant(raw as i64, 64);
                    let result = double_to_float(&mut b, &input);
                    assert_eq!(b.constant_value(&result).unwrap() as u32, (value as f32).to_bits(), "{raw:x}");
                }
            }
        }
        for exponent in [0_u64, 1, 126, 127, 157, 158, 190, 254, 255] {
            for mantissa in [0, 1, 0x3fffff, 0x400000, 0x7fffff] {
                for sign in [0, 1] {
                    let bits = (sign << 31 | exponent << 23 | mantissa) as u32;
                    let value = f32::from_bits(bits);
                    let word = b.constant(i64::from(bits), 32);
                    if !value.is_nan() {
                        let wide = float_to_double(&mut b, &word);
                        assert_eq!(b.constant_value(&wide).unwrap() as u64, f64::from(value).to_bits());
                    }
                    let int = float_to_integral(&mut b, &word, 32);
                    let long = float_to_integral(&mut b, &word, 64);
                    assert_eq!(b.constant_value(&int).unwrap() as i32, value as i32);
                    assert_eq!(b.constant_value(&long).unwrap(), value as i64);
                }
            }
        }
        for exponent in [0_u64, 1, 1022, 1023, 1053, 1054, 1085, 1086, 2046, 2047] {
            for mantissa in [0, 1, (1_u64 << 51), (1_u64 << 52) - 1] {
                for sign in [0, 1] {
                    let bits = sign << 63 | exponent << 52 | mantissa;
                    let value = f64::from_bits(bits);
                    let word = b.constant(bits as i64, 64);
                    let int = float_to_integral(&mut b, &word, 32);
                    let long = float_to_integral(&mut b, &word, 64);
                    assert_eq!(b.constant_value(&int).unwrap() as i32, value as i32);
                    assert_eq!(b.constant_value(&long).unwrap(), value as i64);
                }
            }
        }
    }
}
