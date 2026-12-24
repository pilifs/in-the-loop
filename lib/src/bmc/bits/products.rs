//! What is known of a product before its circuit is built, and mostly without it.
//!
//! - **Whether it fits.** `Math.multiplyExact` of two longs was a multiplier of 128 bits. The leading bits of the two
//!   factors tell most of it and the 64-bit product the rest ([`Blaster::mul_exact`]). A constant factor leaves a range.
//! - **How large it is.** The leading bits of a product that fits are the sum of the factors', give or take one
//!   ([`Blaster::size_facts`]). A solver follows a chain of products by them, `k^63` for one, where it would have to
//!   search through the circuits.
//! - **What it is divided by.** `x * y / y` is `x` exactly where the product did not wrap, which is how much Java code
//!   looks for an overflow, the JDK's own among it ([`Blaster::undone_by`]).
//! - **What half of it is.** `a * b` over ints is the low half of the product as longs ([`Blaster::give_half`]).
//!
//! Each is a clause that every real product satisfies, so none can hide a counterexample. A model that gets a product
//! wrong under them has its circuit built, as before ([`Lazy`]). The tests compare them with multiplication itself on
//! every input of small widths.

use super::{is_const, own, Bits, Blaster, Lit, Op, FALSE, TRUE};

impl Blaster {
    /// `a * b` at the width of both, and whether the exact product does not fit in it.
    ///
    /// A constant factor leaves a range the other one has to be in. The product of two ints is judged as a long, which
    /// is the word the program may have computed itself. For longs see [`Blaster::judged_by_leading_bits`]. No circuit
    /// is wider than 64 bits.
    pub fn mul_exact(&mut self, a: &Bits, b: &Bits) -> (Bits, Lit) {
        let width = a.len();
        for (x, c) in [(a, self.constant_value(b)), (b, self.constant_value(a))] {
            let Some(c) = c.map(i128::from) else { continue };
            let (min, max) = (-(1i128 << (width - 1)), (1i128 << (width - 1)) - 1);
            let mut outside = FALSE;
            if c != 0 {
                let floor = |n: i128, d: i128| if d > 0 { n.div_euclid(d) } else { (-n).div_euclid(-d) };
                let (from, to) = if c > 0 { (min, max) } else { (max, min) };
                let (least, greatest) = (-floor(-from, c), floor(to, c));
                if least > min {
                    let least = self.constant(least as i64, width);
                    outside = self.slt(x, &least);
                }
                if greatest < max {
                    let greatest = self.constant(greatest as i64, width);
                    let above = self.slt(&greatest, x);
                    outside = self.or(outside, above);
                }
            }
            return (self.mul(a, b), outside);
        }
        if 2 * width > 64 {
            return self.judged_by_leading_bits(a, b);
        }
        let (x, y) = (self.sext(a, 2 * width), self.sext(b, 2 * width));
        let wide = self.mul_lazy(&x, &y);
        let product = self.trunc(&wide, width);
        let overflow = if self.words {
            let back = self.sext(&product, 2 * width);
            -self.eq(&wide, &back)
        } else {
            self.sizes(&wide)[width - 1]
        };
        (product, overflow)
    }

    /// Factors of at least `2^i` and `2^j` in size, with `i + j` no less than the width less one, have a product that is
    /// too large whatever their other bits are. Where no two bits say so, the exact product is at most two to the width
    /// in size, and what the width keeps of it shows the rest: it is zero, or its sign is not the one of the factors.
    /// That word is the product any other multiplication of the two is ([`Blaster::mul_lazy`]).
    fn judged_by_leading_bits(&mut self, a: &Bits, b: &Bits) -> (Bits, Lit) {
        let width = a.len();
        let product = self.mul_lazy(a, b);
        let (of_a, of_b) = (self.sizes(a), self.sizes(b));
        let mut far = FALSE;
        for i in 1..width - 1 {
            let both = self.and(of_a[i], of_b[width - 1 - i]);
            far = self.or(far, both);
        }
        let sign = self.xor(self.negative(a), self.negative(b));
        let turned = self.xor(sign, self.negative(&product));
        let none = self.is_zero(&product);
        let wrong = self.or(turned, none);
        let (zero, zero_too) = (self.is_zero(a), self.is_zero(b));
        let wrong = self.all(&[-zero, -zero_too, wrong]);
        let overflow = self.or(far, wrong);
        let key = if a <= b { (a.clone(), b.clone()) } else { (b.clone(), a.clone()) };
        if let Some(&i) = self.products.get(&key).filter(|_| !is_const(overflow)) {
            let known = self.lazy[i].fits.is_some();
            self.lazy[i].fits.get_or_insert(-overflow);
            if self.lazy[i].facts && !known {
                self.encoding(|s| s.give_size_facts(i));
            }
        }
        (product, overflow)
    }

    /// For each place but the sign's, whether the word is at least two to it in size. A negative one is taken as its
    /// complement, one less than it is in size, so that the least one has no more bits than the greatest.
    fn sizes(&mut self, x: &Bits) -> Vec<Lit> {
        let sign = self.negative(x);
        let mut any = FALSE;
        let mut sizes: Vec<Lit> = x[..x.len() - 1].iter().rev().map(|&bit| {
            let set = self.xor(bit, sign);
            any = self.or(any, set);
            any
        }).collect();
        sizes.reverse();
        sizes
    }

    /// Whether `x` is at least `-2^places` and less than `2^places`.
    pub(in super::super) fn within(&mut self, x: &Bits, places: usize) -> Lit {
        self.sizes(x).get(places).map_or(TRUE, |&more| -more)
    }

    /// What the product `p` of `a` and `b` is by their leading bits alone, each as a clause: it fits for factors that
    /// small, and where it fits it is at least `2^(i+j)` for factors of at least `2^i` and `2^j`, smaller for smaller
    /// ones, and of their sign or zero. Two negative factors can reach the power itself.
    fn size_facts(&mut self, a: &Bits, b: &Bits, p: &Bits, fits: Lit) -> Vec<Vec<Lit>> {
        let top = a.len() - 1;
        let (of_a, of_b, of_p) = (self.sizes(a), self.sizes(b), self.sizes(p));
        let negative = self.and(self.negative(a), self.negative(b));
        let at = |sizes: &[Lit], i: usize| sizes.get(i).copied().unwrap_or(FALSE);
        let mut facts = Vec::new();
        for i in 0..=top {
            facts.push(vec![at(&of_a, i), at(&of_b, top - i), negative, fits]);
            if i < top {
                facts.push(vec![of_a[i], of_b[top - 1 - i], fits]);
            }
        }
        for i in 0..own(a) {
            for j in (0..own(b)).take_while(|j| i + j < top) {
                let (a, b) = (at(&of_a, i), at(&of_b, j));
                facts.push(vec![-fits, -a, -b, of_p[i + j]]);
                facts.push(vec![-fits, a, b, negative, -of_p[i + j]]);
                facts.push(vec![-fits, a, b, -at(&of_p, i + j + 1)]);
            }
        }
        let sign = self.xor(self.negative(a), self.negative(b));
        let turned = self.xor(sign, self.negative(p));
        let none = self.is_zero(p);
        facts.push(vec![-fits, -turned, none]);
        facts.retain(|fact| !fact.contains(&TRUE));
        facts.iter_mut().for_each(|fact| fact.retain(|&l| l != FALSE));
        facts
    }

    /// Gives the solver [`Blaster::size_facts`] of product `i`, where its size matters: a caller asked whether it fits,
    /// or its factors are too narrow for it not to.
    pub(super) fn give_size_facts(&mut self, i: usize) {
        let l = &self.lazy[i];
        let Some(fits) = l.fits else { return };
        let (a, b, p) = (l.a.clone(), l.b.clone(), l.q.clone());
        for fact in self.size_facts(&a, &b, &p, fits) {
            self.clause(&fact);
        }
    }

    /// Notes product `i` of `key` beside the one of the same two ints at the other width.
    pub(super) fn pair_with_its_half(&mut self, key: &(Bits, Bits), i: usize) {
        let (a, b) = key;
        let other = match a.len() {
            32 => self.halves.get(key).copied(),
            64 => {
                let (a, b) = (a[..32].to_vec(), b[..32].to_vec());
                let low = if a <= b { (a, b) } else { (b, a) };
                let half = self.products.get(&low).copied();
                self.halves.insert(low, i);
                half
            }
            _ => None,
        };
        if let Some(j) = other {
            (self.lazy[i].half, self.lazy[j].half) = (Some(j), Some(i));
        }
    }

    /// The low half of a product is the product of the low halves. Said once the solver has both.
    pub(super) fn give_half(&mut self, i: usize) {
        let Some(j) = self.lazy[i].half.filter(|&j| self.lazy[j].facts) else { return };
        let pairs: Vec<(Lit, Lit)> = self.lazy[i].q.iter().copied().zip(self.lazy[j].q.iter().copied()).collect();
        for (one, other) in pairs {
            self.clause(&[-one, other]);
            self.clause(&[one, -other]);
        }
    }

    /// For the division of a product by one of its factors: the other factor, and whether the quotient is that one. It
    /// is where the product did not wrap, and nowhere else but for `MIN_VALUE / -1`, which wraps back.
    pub(super) fn undone_by(&mut self, a: &Bits, b: &Bits) -> Option<(Bits, Lit)> {
        let product = self.lazy.iter().find(|l| l.op == Op::Mul && l.q == *a)?;
        let factor = if product.b == *b { product.a.clone() } else if product.a == *b { product.b.clone() } else { return None };
        let (_, overflow) = self.mul_exact(&factor, b);
        let width = a.len();
        let minimum: Bits = (0..width).map(|i| if i + 1 == width { TRUE } else { FALSE }).collect();
        let minus_one = self.constant(-1, width);
        let (least, back) = (self.eq(&factor, &minimum), self.eq(b, &minus_one));
        let wrapped_back = self.and(least, back);
        Some((factor, self.or(-overflow, wrapped_back)))
    }

    pub(super) fn give_undone_facts(&mut self, i: usize) {
        let Some((factor, undone)) = self.lazy[i].undone.clone() else { return };
        let (b, q, r) = (self.lazy[i].b.clone(), self.lazy[i].q.clone(), self.lazy[i].r.clone());
        let zero = self.is_zero(&b);
        let (same, exact) = (self.eq(&q, &factor), self.is_zero(&r));
        self.clause(&[zero, -undone, same]);
        self.clause(&[zero, undone, -same]);
        self.clause(&[zero, -undone, exact]);
    }

    /// `a * a` in half the rows of a product. Two different bits meet twice, so they count once and one place higher,
    /// in the row of the lower one. A row's bits above its own are a signed number.
    pub(super) fn square_built(&mut self, a: &Bits) -> Bits {
        let (width, own) = (a.len(), own(a));
        let mut acc = vec![FALSE];
        for i in (0..own).take_while(|i| 2 * i < width).filter(|&i| a[i] != FALSE) {
            // a[i] * (4^i + 2^(2i+2) * (a >> i+1)), of which the sign's own row has the first alone.
            let sized = (own + i + 2).min(width);
            let mut row = vec![FALSE; 2 * i];
            row.extend([a[i], FALSE]);
            for j in i + 1..=(sized - 1).saturating_sub(i + 1) {
                row.push(if i + 1 == own { FALSE } else { self.and(a[i], a[j.min(own - 1)]) });
            }
            row.truncate(sized);
            let so_far = self.sext(&acc, sized);
            acc = self.add_carry(&so_far, &row, FALSE).0;
        }
        self.sext(&acc, width)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Shift and add at the full width, with nothing left out.
    fn plain(b: &mut Blaster, x: &Bits, y: &Bits) -> Bits {
        let mut sum = vec![FALSE; x.len()];
        for (i, &bit) in y.iter().enumerate() {
            let row: Bits = (0..x.len()).map(|k| if k < i { FALSE } else { b.and(x[k - i], bit) }).collect();
            sum = b.add_carry(&sum, &row, FALSE).0;
        }
        sum
    }

    /// The product as twice the width has it, and whether it fits the width.
    fn defined(b: &mut Blaster, x: &Bits, y: &Bits) -> (Bits, Lit) {
        let twice = 2 * x.len();
        let wide = plain(b, &b.sext(x, twice), &b.sext(y, twice));
        let product = b.trunc(&wide, x.len());
        let fits = b.eq_built(&wide, &b.sext(&product, twice));
        (product, fits)
    }

    fn build_all(b: &mut Blaster) {
        for i in b.every_operation() {
            b.refine_operation(i);
        }
    }

    /// No input makes `holds` false.
    fn always(b: &mut Blaster, holds: Lit, what: &str) {
        assert_eq!(b.solve_with(&[-holds]), Some(false), "{what}");
    }

    /// The words of a width that have each number of bits of their own, by their sign or with zeros above.
    fn words(b: &mut Blaster, width: usize) -> Vec<(String, Bits)> {
        (1..=width).flat_map(|own| [(own, true), (own, false)]).map(|(own, signed)| {
            let x = b.fresh(own);
            (format!("{own} bits, signed {signed}"), if signed { b.sext(&x, width) } else { b.zext(&x, width) })
        }).collect()
    }

    #[test]
    fn a_product_and_a_square_are_shift_and_add_whatever_their_circuits_leave_out() {
        for width in [5, 6] {
            let mut b = Blaster::new();
            let words = words(&mut b, width);
            for (of_x, x) in &words {
                let (square, whole) = (b.square_built(x), plain(&mut b, x, x));
                let same = b.eq_built(&square, &whole);
                always(&mut b, same, of_x);
                for (of_y, y) in &words {
                    let (product, whole) = (b.mul_built(x, y), plain(&mut b, x, y));
                    let same = b.eq_built(&product, &whole);
                    always(&mut b, same, &format!("{of_x} by {of_y}"));
                }
            }
        }
    }

    /// The quotient times the divisor and a remainder smaller than it, for operands of every number of bits of their own.
    /// Zero as the divisor gives what a solver of terms gives.
    #[test]
    fn a_division_is_its_definition_whatever_its_circuit_leaves_out() {
        let width = 5;
        let mut b = Blaster::new();
        let words = words(&mut b, width);
        for (of_x, x) in &words {
            for (of_y, y) in &words {
                let (q, r) = b.udivrem_built(x, y);
                let twice = 2 * width;
                let (long_q, long_y) = (b.zext(&q, twice), b.zext(y, twice));
                let back = plain(&mut b, &long_q, &long_y);
                let sum = b.add_carry(&back, &b.zext(&r, twice), FALSE).0;
                let (whole, small) = (b.eq_built(&sum, &b.zext(x, twice)), b.ult(&r, y));
                let divided = b.and(whole, small);
                let (ones, all) = (b.constant(-1, width), b.eq_built(&r, x));
                let every = b.eq_built(&q, &ones);
                let by_zero = b.and(every, all);
                let zero = b.is_zero(y);
                let holds = b.ite(zero, by_zero, divided);
                always(&mut b, holds, &format!("{of_x} by {of_y}"));
            }
        }
        let (x, y) = (b.fresh(4), b.fresh(4));
        let (q, r) = b.sdivrem(&x, &y);
        for (n, d) in (-8..8i64).flat_map(|n| (-8..8i64).filter(|&d| d != 0).map(move |d| (n, d))) {
            let at = [b.eq(&x, &b.constant(n, 4)), b.eq(&y, &b.constant(d, 4))];
            assert_eq!(b.solve_with(&at), Some(true));
            let wrapped = if n / d == 8 { -8 } else { n / d };
            assert_eq!((b.eval(&q), b.eval(&r)), (wrapped, n % d), "{n} by {d}");
        }
    }

    #[test]
    fn a_product_does_not_fit_where_twice_the_width_says_so() {
        for width in 2..=6 {
            let mut b = Blaster::new();
            let (x, y) = (b.fresh(width), b.fresh(width));
            let (whole, fits) = defined(&mut b, &x, &y);
            let answers = [b.judged_by_leading_bits(&x, &y), b.mul_exact(&x, &y)];
            build_all(&mut b);
            for (product, overflow) in answers {
                let same = b.eq_built(&product, &whole);
                let agree = b.xor(overflow, fits);
                let holds = b.and(same, agree);
                always(&mut b, holds, &format!("{width} bits"));
            }
            for c in -(1i64 << (width - 1))..1 << (width - 1) {
                let factor = b.constant(c, width);
                let (whole, fits) = defined(&mut b, &x, &factor);
                for (product, overflow) in [b.mul_exact(&x, &factor), b.mul_exact(&factor, &x)] {
                    let same = b.eq_built(&product, &whole);
                    let agree = b.xor(overflow, fits);
                    let holds = b.and(same, agree);
                    always(&mut b, holds, &format!("{width} bits by {c}"));
                }
            }
        }
    }

    /// Each clause alone holds of every product. Of the bounds from below, the ones for a size one place higher do not.
    #[test]
    fn what_the_leading_bits_say_holds_of_every_product() {
        for width in 3..=5 {
            let mut b = Blaster::new();
            let (x, y) = (b.fresh(width), b.fresh(width));
            let (product, fits) = defined(&mut b, &x, &y);
            for fact in b.size_facts(&x, &y, &product, fits) {
                let against: Vec<Lit> = fact.iter().map(|&l| -l).collect();
                assert_eq!(b.solve_with(&against), Some(false), "{width} bits: {fact:?}");
            }
            let (of_x, of_y, of_product) = (b.sizes(&x), b.sizes(&y), b.sizes(&product));
            assert_eq!(b.solve_with(&[fits, of_x[0], of_y[0], of_product[0]]), Some(true));
            assert_eq!(b.solve_with(&[fits, of_x[0], of_y[0], -of_product[1]]), Some(true), "one place too high");
        }
        let mut b = Blaster::new();
        let (x, y) = (b.fresh(3), b.fresh(3));
        let (x, y) = (b.sext(&x, 6), b.sext(&y, 6));
        let product = plain(&mut b, &x, &y);
        for fact in b.size_facts(&x, &y, &product, TRUE) {
            let against: Vec<Lit> = fact.iter().map(|&l| -l).collect();
            assert_eq!(b.solve_with(&against), Some(false), "a product that always fits: {fact:?}");
        }
    }

    /// Everything said of a product, of the division that undoes it and of its half, with the circuits: each pair of
    /// factors still has its real values, so nothing said is false of any.
    #[test]
    fn nothing_said_of_an_operation_is_false_of_a_real_one() {
        let mut b = Blaster::new();
        let (x, y) = (b.fresh(4), b.fresh(4));
        let product = b.mul_lazy(&x, &y);
        let (q, r) = b.sdivrem_lazy(&product, &y);
        assert!(b.lazy.last().unwrap().undone.is_some(), "a division of a product by its factor");
        build_all(&mut b);
        for (m, n) in (-8..8i64).flat_map(|m| (-8..8i64).filter(|&n| n != 0).map(move |n| (m, n))) {
            let at = [b.eq(&x, &b.constant(m, 4)), b.eq(&y, &b.constant(n, 4))];
            assert_eq!(b.solve_with(&at), Some(true), "{m} by {n}");
            let wrapped = (m * n + 8).rem_euclid(16) - 8;
            let back = if wrapped / n == 8 { -8 } else { wrapped / n };
            assert_eq!((b.eval(&product), b.eval(&q), b.eval(&r)), (wrapped, back, wrapped % n), "{m} by {n}");
        }
        let mut b = Blaster::new();
        let (x, y) = (b.fresh(32), b.fresh(32));
        let (int, long) = (b.mul_lazy(&x, &y), b.mul_lazy(&b.sext(&x, 64), &b.sext(&y, 64)));
        let half = b.eq_built(&int, &b.trunc(&long, 32));
        always(&mut b, half, "the low half of the long product, no circuit built");
        assert_eq!(b.multiplications(), (2, 0));
    }

    /// `k^63` of no `k` from four on fits a long, and the solver sees it without a circuit. `k^62` of two does.
    #[test]
    fn a_chain_of_products_is_followed_by_their_sizes() {
        let mut b = Blaster::new();
        let k = b.fresh(64);
        let (mut power, mut result, mut fits) = (k.clone(), k.clone(), Vec::new());
        for step in 0..5 {
            let (square, overflow) = b.mul_exact(&power, &power);
            fits.push(-overflow);
            power = square;
            if step == 4 {
                // k^31 and k^32
                break;
            }
            let (product, overflow) = b.mul_exact(&result, &power);
            fits.push(-overflow);
            result = product;
        }
        let (_, overflow) = b.mul_exact(&result, &power);
        let three = b.constant(3, 64);
        let mut asked = fits.clone();
        asked.extend([-overflow, b.slt(&three, &k)]);
        assert_eq!(b.solve_with(&asked), Some(false));
        assert_eq!(b.multiplications().1, 0);
        // Two passes everywhere but at the last product.
        let two = b.constant(2, 64);
        build_all(&mut b);
        fits.push(b.eq(&k, &two));
        assert_eq!(b.solve_with(&fits), Some(true));
        assert_eq!((b.eval(&result), b.eval(&power)), (1 << 31, 1 << 32));
        fits.push(-overflow);
        assert_eq!(b.solve_with(&fits), Some(false));
    }
}
