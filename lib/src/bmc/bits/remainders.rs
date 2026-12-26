//! What one word leaves by several constants.
//!
//! `n % 77` and `n % 143` are two numbers to a solver, and the circuits that take `n` apart for them have little in common. What the
//! two say of each other is little as well: divided by 11, both leave the same. That holds of any two divisors and their greatest
//! common divisor ([`Blaster::give_common`]), and it is all there is to say. Numbers that agree so in pairs are what some number
//! leaves, by the Chinese remainder theorem, so that a proof about remainders needs none of the large circuits.
//!
//! Where the solver says that there is an `n`, it has chosen the remainders apart from it. The theorem also says which numbers go
//! with them, and the nearest one is tried before a circuit is built ([`Blaster::mended`]).

use super::trials::can_be;
use super::*;

/// How many of its last bits a word keeps where it is moved to go with its remainders. A condition may ask for some of them, as what
/// a power of two leaves, or for a number in a range, which the nearest of them all is the most likely to be in.
const KEPT: [u32; 6] = [0, 1, 2, 4, 8, 16];

/// The numbers that leave `c` by `m` and `r` by `d`: those that leave one number, by the least common multiple. `None` where there
/// are none.
fn both((c, m): (i128, i128), (r, d): (i128, i128)) -> Option<(i128, i128)> {
    // Euclid's algorithm, with `x * m` the greatest common divisor by `d`.
    let (mut g, mut rest, mut x, mut next) = (m, d, 1, 0);
    while rest != 0 {
        let times = g / rest;
        (g, rest) = (rest, g - times * rest);
        (x, next) = (next, x - times * next);
    }
    let by = d / g;
    let common = m.checked_mul(by)?;
    let steps = ((r - c) / g).rem_euclid(by) * x.rem_euclid(by) % by;
    ((r - c) % g == 0).then_some((c + m * steps, common))
}

impl Blaster {
    /// The size of the constant that a division is by, where that is no power of two.
    fn divisor(&self, i: usize) -> Option<i128> {
        let l = &self.lazy[i];
        let by = i128::from(self.constant_value(&l.b)?).abs();
        (l.op == Op::DivRem && by & (by - 1) != 0).then_some(by)
    }

    /// Ties the division `i` to the others of the same word that the solver holds: by the greatest common divisor of any two, both
    /// remainders leave the same.
    pub(super) fn give_common(&mut self, i: usize) {
        let Some(by) = self.divisor(i) else { return };
        let held = self.divided.entry(self.lazy[i].a.clone()).or_default();
        let before = held.clone();
        held.push(i);
        let mut common: Vec<(i128, i128, usize)> = before.into_iter().filter_map(|j| {
            let other = self.divisor(j)?;
            Some((gcd(by, other), other, j))
        }).filter(|(g, ..)| g & (g - 1) != 0).collect();
        // The others are tied to each other, so a divisor of one that is taken says nothing more.
        common.sort_unstable_by_key(|&(g, other, _)| (-g, other));
        let mut taken: Vec<i128> = Vec::new();
        for (g, _, j) in common {
            if taken.iter().any(|of| of % g == 0) {
                continue;
            }
            taken.push(g);
            let [one, same] = [i, j].map(|of| {
                let left = self.lazy[of].r.clone();
                let g = self.constant(g as i64, left.len());
                self.sdivrem_built(&left, &g).1
            });
            self.same(&one, &same);
        }
    }

    /// Says that two words are the same.
    pub(super) fn same(&mut self, one: &Bits, other: &Bits) {
        for (&x, &y) in one.iter().zip(other) {
            self.fact(&[-x, y]);
            self.fact(&[x, -y]);
        }
    }

    /// Whether the last model becomes a real one where each input that is divided by constants has a number that leaves what the
    /// solver chose. That is the last model then.
    pub(in super::super) fn mended(&mut self, assumptions: &[Lit], among: &[usize]) -> bool {
        let mut words: Vec<Bits> = among.iter().filter(|&&i| self.divisor(i).is_some()).map(|&i| self.lazy[i].a.clone()).collect();
        words.sort_unstable();
        words.dedup();
        words.retain(|a| self.is_input(a));
        let snapshot = self.snapshot();
        KEPT.iter().any(|&kept| {
            let to: Vec<(Bits, i64)> = words.iter().filter_map(|a| Some((a.clone(), self.beside(a, among, kept)?))).collect();
            if to.is_empty() {
                return false;
            }
            let mut model = self.moved(&snapshot, &to);
            let real = assumptions.iter().all(|&l| self.holds(&mut model, l));
            if real {
                self.point = Some(std::cell::RefCell::new(model));
                (self.at_hand, self.together) = (None, None);
                self.mended += 1;
            }
            real
        })
    }

    /// The nearest number to an input's in the last model that has its sign and its last bits and leaves what the solver chose by
    /// each constant.
    fn beside(&mut self, a: &Bits, among: &[usize], kept: u32) -> Option<i64> {
        let was = i128::from(self.eval(a));
        let (sign, (low, high)) = (if was < 0 { -1 } else { 1 }, self.sums.limits(a));
        let most = if was < 0 { -low } else { high };
        let mut left = among.iter().filter(|&&i| self.lazy[i].a == *a).filter_map(|&i| {
            // A product of the same word leaves nothing.
            let by = self.divisor(i)?;
            Some((i128::from(self.eval(&self.lazy[i].r)).abs(), by))
        });
        let (c, m) = left.try_fold((was.abs() % (1 << kept), 1 << kept), both)?;
        let near = c + (was.abs() - c + m / 2).div_euclid(m) * m;
        let to = [Some(near), near.checked_sub(m), near.checked_add(m)].into_iter().flatten().find(|to| (0..=most).contains(to))?;
        Some((sign * to) as i64).filter(|&to| can_be(a, to))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Two remainders, by every two divisors up to 40, against the numbers counted one by one.
    // guards: esc-abb7a48720324fb3951a1155f7e3d2e8
    #[test]
    fn two_remainders_are_one_by_the_common_multiple() {
        // The first two divisors have a common multiple that fits, the third takes it past i128.
        let large = i128::from(i64::MAX);
        let pair = both((0, large), (0, large - 1)).unwrap();
        assert_eq!(both(pair, (1, 5)), None);
        for (m, d) in (1..=40).flat_map(|m| (1..=40).map(move |d| (m, d))) {
            let common = m * d / gcd(m, d);
            for (c, r) in [(0, 0), (m - 1, d / 2), (m / 3, d - 1), (m / 2, 0)] {
                let counted = (0..common).find(|n| n % m == c && n % d == r);
                assert_eq!(both((c, m), (r, d)), counted.map(|n| (n, common)), "{c} by {m} and {r} by {d}");
            }
        }
    }

    /// What a word leaves by some constants, as the solver has it with no circuit of a division, against every number up to their
    /// common multiple. There is one where it says so, and it names it.
    #[test]
    fn what_a_word_leaves_by_several_constants_is_decided_without_their_circuits() {
        let mut state = 7u64;
        let mut below = |n: i64| {
            state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            ((state >> 33) % n as u64) as i64
        };
        let (mut some, mut none) = (0, 0);
        for divisors in [vec![77, 143], vec![6, 10, 15], vec![9, 12, 30], vec![-12, 3, 6, 9], vec![21, 35, 15, 14], vec![100, 400, 7], vec![5, 7, 11], vec![1000, 60, 24]] {
            let common = divisors.iter().fold(1, |all, &d| all / gcd(all, d.into()) * i128::from(d).abs()) as i64;
            for width in [32, 64] {
                let mut b = Blaster::new();
                let n = b.fresh(width);
                let left: Vec<Bits> = divisors.iter().map(|&d| b.sdivrem_lazy(&n, &b.constant(d, width)).1).collect();
                for round in 0..24 {
                    // What one number leaves, with one remainder moved every other time.
                    let (sign, number, moved) = (if below(2) == 0 { 1 } else { -1 }, below(common), below(divisors.len() as i64) as usize);
                    let by = divisors[moved].abs();
                    let wanted: Vec<i64> = divisors.iter().enumerate().map(|(k, &d)| {
                        let r = number % d;
                        sign * if k == moved && round % 2 == 1 { (r + 1 + below(by - 1)) % by } else { r }
                    }).collect();
                    let there = (0..common).any(|m| divisors.iter().zip(&wanted).all(|(&d, &r)| m % d == r.abs()));
                    // The sign is asked for as well, since zero has none.
                    let mut asked: Vec<Lit> = left.iter().zip(&wanted).map(|(left, &r)| b.eq(left, &b.constant(r, width))).collect();
                    asked.push(if sign < 0 { b.negative(&n) } else { -b.negative(&n) });
                    let answer = b.solve_with(&asked);
                    assert_eq!(answer, Some(there), "{wanted:?} by {divisors:?}");
                    if there {
                        let among = b.operations_under(&asked);
                        assert!(b.wrong_operation(&among).is_none() || b.mended(&asked, &among), "{wanted:?} by {divisors:?}");
                        let n = b.eval(&n);
                        assert!(divisors.iter().zip(&wanted).all(|(&d, &r)| n % d == r), "{n} leaves other than {wanted:?} by {divisors:?}");
                    }
                    *if there { &mut some } else { &mut none } += 1;
                }
                assert_eq!(b.divisions().1, 0);
            }
        }
        assert!(some > 100 && none > 100, "{some} and {none}");
    }

    /// An input is moved to a number that it can be, and that the other conditions leave it.
    #[test]
    fn a_number_that_is_moved_keeps_to_its_conditions() {
        let mut b = Blaster::new();
        let n = b.fresh(32);
        let [_, second] = [77, 143].map(|d| b.sdivrem_lazy(&n, &b.constant(d, 32)).1);
        let (large, small) = (b.constant(1_000_000, 32), b.constant(1_002_000, 32));
        let (first, five) = (b.sdivrem_lazy(&n, &b.constant(77, 32)).1, b.constant(5, 32));
        // A product of the same number has a circuit of its own as well.
        let times = b.fresh(32);
        let product = b.mul_lazy(&n, &times);
        let asked = [b.eq(&first, &b.constant(16, 32)), b.eq(&second, &five), b.slt(&large, &n), b.slt(&n, &small), n[0], b.is_zero(&times), b.is_zero(&product)];
        assert_eq!(b.solve_with(&asked), Some(true));
        let among = b.operations_under(&asked);
        assert!(b.wrong_operation(&among).is_none() || b.mended(&asked, &among));
        assert_eq!((b.eval(&n) % 77, b.eval(&n) % 143, b.eval(&n) % 2), (16, 5, 1));
        // No number up to a thousand leaves both, and the theorem has none to offer.
        let few = [asked[0], asked[1], b.slt(&n, &b.constant(700, 32)), -b.negative(&n), -n[0]];
        while b.solve_with(&few) == Some(true) {
            let among = b.operations_under(&few);
            assert!(!b.mended(&few, &among));
            b.refine_operation(b.wrong_operation(&among).expect("no such number"));
        }
    }
}
