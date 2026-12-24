//! `java.lang.String` beyond its first six methods, and `java.lang.StringBuilder`, on content.
//!
//! A String the engine holds the content of is a length and a cell per code unit ([`super::Obj::content`]); the
//! methods here are formulas over those, as the first six are (`length`, `isEmpty`, `charAt`, `equals`,
//! `hashCode`, `startsWith`, in [`super::Engine::string_method`]): no path is split for what a method computes,
//! only for what it throws. Each is the JDK's method by its Javadoc and its source (JDK 25), sampled against a JVM
//! by the values corpus (`values::OPERATIONS`).
//!
//! - `substring(int)`, `substring(int, int)`: `StringIndexOutOfBoundsException` for a begin below zero, an end
//!   beyond the length or before the begin; the units between. The JDK returns the String itself for its whole
//!   range and the literal `""` for an empty one, and so does this: the new String is those objects where the
//!   range is ([`super::Obj::same`]), which `==` sees and nothing else does.
//! - `indexOf(int)`, `indexOf(int, int)`: the first index at or after the start (below zero is zero) whose unit is
//!   the character, or whose two units are the surrogate pair of a supplementary one; `-1` for none, and for a
//!   value that is no code point.
//! - `lastIndexOf(int)` and `lastIndexOf(int,int)`: the last match at or below the inclusive starting index.
//! - `indexOf(String)`, `indexOf(String, int)`: `NullPointerException` for null; the first index at or after the
//!   start (held to the length) where the other's units all are; the start itself for the empty String.
//! - `endsWith(String)`: `NullPointerException` for null; the other's units at the end.
//! - `replace(CharSequence, CharSequence)` on the qualified JDKs when both arguments are concrete Strings
//!   and the target is one UTF-16 unit. Bounded receiver contents may be symbolic. Reference comparisons see
//!   the original on a miss, a fresh nonempty change and the canonical empty String on complete deletion.
//! - `toLowerCase()` and `toLowerCase(Locale)`: of a String whose units are all ASCII, each of `A` to `Z` lowered,
//!   and the String itself when none is. Under a Turkish or an Azeri locale `I` is lowered to U+0131, the dotless
//!   i, and under every other, Lithuanian included, an ASCII String is lowered alike ([`super::locale`]). The
//!   locale is the one given, or the default the path set last (`Locale.setDefault`); where the path set none it is
//!   the JVM's own, which the run assumes is none of Turkish, Azeri and Lithuanian and says so
//!   ([`LOCALE_ASSUMPTION`]). A String with a unit outside ASCII is lowered by Unicode's tables, its context (a
//!   final sigma) and the locale's rules, which the engine has not: there the call is the gap it was, as it is
//!   under a Locale the engine knows nothing of.
//! - `compareToIgnoreCase(String)`, on a String or through `String.CASE_INSENSITIVE_ORDER`: the first pair of units that
//!   differ in more than the case of A to Z, each as a small letter, else the lengths. A unit from U+0080 on may be another
//!   case of a unit below it (the Kelvin sign), so where two units differ, one of them is that wide and no earlier pair
//!   decides, the call stays the JDK's.
//!
//! For ASCII units, `Character.isLetter(char)` recognizes the 52 letters and `isLetterOrDigit(char)` also recognizes
//! the ten decimal digits. Other units need the JDK's Unicode tables.
//!
//! A `StringBuilder` is an object with a content of its own, which its methods change: `StringBuilder()`,
//! `StringBuilder(int)` of a constant capacity from 0 to [`MOST_BUILDER_CONTENT`] (empty; another capacity is the
//! JDK call), `StringBuilder(String)` (`NullPointerException` for null), `length()`, `charAt(int)`
//! (`StringIndexOutOfBoundsException` outside the length), `append(String)` (the four units `null` for null),
//! `append(Object)` (including the result of an exact application object's `toString()` callback, or an
//! exception's modeled text from [`super::throwables`]),
//! `appendCodePoint(int)` (one BMP code unit or a surrogate pair, with an invalid int throwing before any write),
//! `append(char)`, `append(int)` (the int's decimal digits, [`super::bytes`]; each the builder itself returned, its
//! content at most [`MOST_BUILDER_CONTENT`] units, past which the run ends with no verdict), `indexOf(String)`,
//! `indexOf(String, int)`, `substring(int, int)` (the literal `""` for an empty range, else a new String), `delete(int, int)` (the
//! end held to the length; `StringIndexOutOfBoundsException` for a start below zero or beyond the end; the builder
//! itself returned) and `toString()` (the literal `""` when empty, else a new String). Any other method of a
//! builder is the JDK call it was, a gap: after it the engine holds the builder's content no longer, whatever the
//! gap's assumption or contract says the call did, and a later modelled call on that builder that reads its content
//! out is refused by name; an `append` or a `charAt` on it is the JDK call again, a gap as it was before the engine
//! modelled it. A contract given for a modelled call stands in place of the model ([`gaps::modelled_jdk_call`]).

use super::*;

/// The builder's class.
pub const BUILDER: &str = "java/lang/StringBuilder";

const CHARACTER: &str = "java/lang/Character";

/// The most code units a builder the engine holds the content of has a cell for.
pub const MOST_BUILDER_CONTENT: usize = 1024;
pub(crate) const TRIM_IDENTITY: &str = "the identity of a changed String.trim result with the same contents as another String";

/// What a run that lowered a String's case under the JVM's own default locale took for granted about it: a run
/// that set the default itself before it lowered anything assumes nothing ([`super::locale`]).
pub const LOCALE_ASSUMPTION: &str = "the default locale's language is not Turkish, Azeri or Lithuanian (tr, az, lt): String.toLowerCase() reads Locale.getDefault(), and only those three change how an ASCII letter is lowered";

/// The class of `String.CASE_INSENSITIVE_ORDER`.
pub const IGNORING_CASE: &str = "java/lang/String$CaseInsensitiveComparator";

/// Whether the engine models `String.name(descriptor)` here.
pub fn models(name: &str, descriptor: &str) -> bool {
    if (name, descriptor) == ("compareToIgnoreCase", "(Ljava/lang/String;)I") { return true; }
    if name == "compareTo" && matches!(descriptor, "(Ljava/lang/String;)I" | "(Ljava/lang/Object;)I") { return true; }
    if matches!((name, descriptor), ("startsWith", "(Ljava/lang/String;I)Z") | ("equalsIgnoreCase", "(Ljava/lang/String;)Z")) { return true; }
    matches!(
        (name, descriptor),
        ("intern" | "trim", "()Ljava/lang/String;") | ("isBlank", "()Z") | ("toCharArray", "()[C") | ("codePointAt", "(I)I") | ("getChars", "(II[CI)V") | ("concat", "(Ljava/lang/String;)Ljava/lang/String;") | ("substring", "(I)Ljava/lang/String;" | "(II)Ljava/lang/String;") | ("indexOf", "(I)I" | "(II)I" | "(Ljava/lang/String;)I" | "(Ljava/lang/String;I)I") | ("lastIndexOf", "(I)I" | "(II)I") | ("endsWith", "(Ljava/lang/String;)Z") | ("toLowerCase", "()Ljava/lang/String;")
    )
}

/// Character operations on a symbolic unit or code point.
pub fn models_static(owner: &str, name: &str, descriptor: &str) -> bool {
    owner == CHARACTER && matches!((name, descriptor), ("isLetter" | "isLetterOrDigit" | "isWhitespace", "(C)Z") | ("toChars", "(I)[C"))
}

/// Whether the engine unconditionally models `StringBuilder.name(descriptor)` for static gap scanning.
pub fn models_builder(owner: &str, name: &str, descriptor: &str) -> bool {
    owner == BUILDER
        && matches!(
            (name, descriptor),
            ("<init>", "()V" | "(I)V" | "(Ljava/lang/String;)V") | ("length", "()I") | ("charAt", "(I)C") | ("setCharAt", "(IC)V") | ("setLength", "(I)V")
                | ("append", "(Ljava/lang/String;)Ljava/lang/StringBuilder;" | "(Ljava/lang/Object;)Ljava/lang/StringBuilder;" | "([CII)Ljava/lang/StringBuilder;" | "(Ljava/lang/CharSequence;II)Ljava/lang/StringBuilder;" | "(C)Ljava/lang/StringBuilder;" | "(I)Ljava/lang/StringBuilder;" | "(J)Ljava/lang/StringBuilder;")
                | ("appendCodePoint", "(I)Ljava/lang/StringBuilder;") | ("indexOf", "(Ljava/lang/String;)I" | "(Ljava/lang/String;I)I") | ("substring", "(II)Ljava/lang/String;") | ("delete", "(II)Ljava/lang/StringBuilder;") | ("toString", "()Ljava/lang/String;")
        )
}

/// Whether `Engine::builder_method` dispatches `name(descriptor)` on an actual `StringBuilder` receiver,
/// including `Appendable` / `AbstractStringBuilder` bridge signatures and runtime-qualified `CharSequence` /
/// `StringBuffer` arguments.
fn builder_dispatches(name: &str, descriptor: &str) -> bool {
    models_builder(BUILDER, name, descriptor)
        || matches!(
            (name, descriptor),
            ("append", "(Ljava/lang/String;)Ljava/lang/AbstractStringBuilder;"
                | "(Ljava/lang/CharSequence;)Ljava/lang/StringBuilder;" | "(Ljava/lang/CharSequence;)Ljava/lang/AbstractStringBuilder;" | "(Ljava/lang/CharSequence;)Ljava/lang/Appendable;"
                | "(Ljava/lang/StringBuffer;)Ljava/lang/StringBuilder;" | "(Ljava/lang/StringBuffer;)Ljava/lang/AbstractStringBuilder;"
                | "(Ljava/lang/Object;)Ljava/lang/AbstractStringBuilder;"
                | "([CII)Ljava/lang/AbstractStringBuilder;"
                | "(Ljava/lang/CharSequence;II)Ljava/lang/AbstractStringBuilder;" | "(Ljava/lang/CharSequence;II)Ljava/lang/Appendable;"
                | "(C)Ljava/lang/AbstractStringBuilder;" | "(C)Ljava/lang/Appendable;"
                | "(I)Ljava/lang/AbstractStringBuilder;"
                | "(J)Ljava/lang/AbstractStringBuilder;")
                | ("appendCodePoint", "(I)Ljava/lang/AbstractStringBuilder;")
                | ("subSequence", "(II)Ljava/lang/CharSequence;")
                | ("delete", "(II)Ljava/lang/AbstractStringBuilder;")
        )
}

impl Engine<'_> {
    pub(super) fn application_string_callback(&self, path: &Path, o: usize) -> bool {
        let object = &path.objects[o];
        self.gap_mode == GapMode::Strict && !object.assumed && self.cp.is_application(&object.class)
            && self.cp.checker_method(&object.class, "toString", "()Ljava/lang/String;")
                .is_some_and(|(cf, m)| self.cp.checker_runs(&cf.name) && m.code.is_some())
    }

    fn held_text(&self, path: &Path, index: usize) -> Option<String> {
        let o = &path.objects[index];
        if o.unknown || o.assumed || o.class != STRING { return None; }
        String::from_utf16(&self.constant_units(path, index)?).ok()
    }

    fn legacy_result(&mut self, path: &mut Path, original: usize, result: crate::legacy_text::Text) -> Step {
        let object = match result {
            crate::legacy_text::Text::Same => original,
            crate::legacy_text::Text::New(text) if text.len() <= MAX_STRING_CONTENT =>
                self.string(path, &text.encode_utf16().collect::<Vec<_>>()),
            _ => return unsupported("legacy String result exceeds the checker's text bound"),
        };
        self.push(path, Val::R(Some(object)));
        self.advance(path);
        Ok(None)
    }

    pub(super) fn form_text(&mut self, path: &mut Path, args: &[Val], encode: bool) -> Option<Step> {
        let [Val::R(Some(source)), Val::R(Some(charset))] = args else { return None };
        let text = crate::legacy_text::form(&self.held_text(path, *source)?, &self.held_text(path, *charset)?, encode)?;
        Some(self.legacy_result(path, *source, text))
    }

    /// Single-unit literal targets cannot overlap. Walk the bounded UTF-16 units
    /// backwards. Each live match prefixes the replacement to the suffix built so far.
    /// Non-String CharSequences may run arbitrary toString callbacks and keep their gap.
    pub(super) fn replace_string_unit(&mut self, path: &mut Path, o: usize, args: &[Val]) -> Option<Step> {
        let [Val::R(Some(target)), Val::R(Some(replacement))] = args else { return None };
        if self.cp.legacy_text() {
            let text = crate::legacy_text::replace(&self.held_text(path, o)?, &self.held_text(path, *target)?,
                &self.held_text(path, *replacement)?)?;
            return Some(self.legacy_result(path, o, text));
        }
        if path.objects[*target].class != STRING || path.objects[*replacement].class != STRING { return None; }
        let target = self.constant_units(path, *target)?;
        let [target] = target.as_slice() else { return None };
        let replacement = self.constant_units(path, *replacement)?;
        let source = path.objects[o].content()?.clone();
        if !self.cp.string_unit_replacement() { return None; }
        if replacement == [*target] {
            self.push(path, Val::R(Some(o)));
            self.advance(path);
            return Some(Ok(None));
        }
        let width = replacement.len().max(1);
        if source.cells.len().saturating_mul(width) > MAX_STRING_CONTENT {
            return Some(unsupported(format!("String.replace may exceed {MAX_STRING_CONTENT} UTF-16 code units")));
        }
        let needle = self.b.constant(i64::from(*target), 16);
        let replacement: Vec<Bits> = replacement.iter().map(|u| self.b.constant(i64::from(*u), 16)).collect();
        let zero = self.b.constant(0, 16);
        let delta = self.b.constant(replacement.len() as i64 - 1, 32);
        let mut length = source.length.clone();
        let mut changed = FALSE;
        let mut suffix = Vec::new();
        for (i, unit) in source.cells.iter().enumerate().rev() {
            let live = self.b.ult(&self.b.constant(i as i64, 32), &source.length);
            let equal = self.b.eq(unit, &needle);
            let hit = self.b.and(live, equal);
            if hit == FALSE {
                suffix.insert(0, unit.clone());
                continue;
            }
            changed = self.b.or(changed, hit);
            let longer = self.b.add(&length, &delta);
            length = self.b.ite_bits(hit, &longer, &length);
            if hit == TRUE {
                suffix.splice(..0, replacement.iter().cloned());
            } else {
                suffix = (0..suffix.len()+width).map(|j| {
                    let keep = if j == 0 { unit } else { suffix.get(j-1).unwrap_or(&zero) };
                    let replace = if j < replacement.len() { &replacement[j] } else { suffix.get(j-replacement.len()).unwrap_or(&zero) };
                    self.b.ite_bits(hit, replace, keep)
                }).collect();
            }
        }
        let result = if changed == FALSE { o } else {
            let mut same = vec![(-changed, o)];
            if replacement.is_empty() {
                let empty = self.b.is_zero(&length);
                let deleted_all = self.b.and(changed, empty);
                if deleted_all != FALSE { same.push((deleted_all, self.empty_literal(path))); }
            }
            self.new_string(path, length, suffix, same)
        };
        self.push(path, Val::R(Some(result)));
        self.advance(path);
        Some(Ok(None))
    }

    /// The unit of `s` at the index `at`: a choice among its cells, zero for an index it has no cell for.
    pub(super) fn unit_at(&mut self, s: &Array, at: &Bits) -> Bits {
        if let Some(index) = self.b.constant_value(at) {
            return usize::try_from(index).ok().and_then(|i| s.cells.get(i)).cloned()
                .unwrap_or_else(|| self.b.constant(0, 16));
        }
        let selected = self.b.select_cell(&s.cells, at, 16);
        let held = self.b.ult(at, &self.b.constant(s.cells.len() as i64, 32));
        self.b.ite_bits(held, &selected, &self.b.constant(0, 16))
    }

    fn matches_units_at(&mut self, text: &Array, needle: &Array, offset: &Bits, fits: Lit) -> Lit {
        if fits == FALSE { return FALSE; }
        let mut agree = fits;
        for (i, unit) in needle.cells.iter().enumerate() {
            let k = self.b.constant(i as i64, 32);
            let active = self.b.slt(&k, &needle.length);
            let at = self.b.add(offset, &k);
            let actual = self.unit_at(text, &at);
            let same = self.b.eq(&actual, unit);
            let matched = self.b.or(-active, same);
            agree = self.b.and(agree, matched);
        }
        agree
    }

    /// A new String of `length` units, `cells`, which is the object `o` under each guard of `same`.
    pub(super) fn new_string(&mut self, path: &mut Path, length: Bits, cells: Vec<Bits>, same: Vec<(Lit, usize)>) -> usize {
        path.objects.push(Obj { array: Some(Array { element: Type::Char, length, cells, refs: Vec::new() }), same: same.into_iter().filter(|(g, _)| *g != FALSE).collect(), ..Obj::new(STRING) });
        path.objects.len() - 1
    }

    /// The units of `s` followed by those of `t`: the unit at `i` is `s`'s own below its length, and `t`'s at
    /// `i - length` from there.
    pub(super) fn joined(&mut self, s: &Array, t: &Array) -> Array {
        let length = self.b.add(&s.length, &t.length);
        // Align the right operand once. The displacement can equal capacity
        // only when the right operand is empty.
        let zero = self.b.constant(0, 16);
        let mut cells = t.cells.clone();
        cells.resize(cells.len() + s.cells.len(), zero.clone());
        let mut cells = self.b.shift_cells(&cells, &s.length, false, &zero);
        for (i, (cell, left)) in cells.iter_mut().zip(&s.cells).enumerate() {
            let own = self.b.ult(&self.b.constant(i as i64, 32), &s.length);
            *cell = self.b.ite_bits(own, left, cell);
        }
        Array { element: Type::Char, length, cells, refs: Vec::new() }
    }

    /// The literal `""`, which the JDK returns for an empty range.
    fn empty_literal(&mut self, path: &mut Path) -> usize {
        self.literal(path, Literal::Str(Vec::new()), STRING)
    }

    /// The units of `s` from `begin` to `end`, as a String: the JDK's `newString` of a checked range, which is the
    /// literal `""` when the range is empty; `itself` is the String the range is taken of, returned for its whole
    /// range, and absent for a builder's.
    pub(super) fn range(&mut self, path: &mut Path, s: &Array, begin: &Bits, end: &Bits, itself: Option<usize>) -> Val {
        self.range_result(path, s, begin, end, itself, true)
    }

    fn range_result(&mut self, path: &mut Path, s: &Array, begin: &Bits, end: &Bits, itself: Option<usize>, canonical_empty: bool) -> Val {
        let zero = self.b.constant(0, 32);
        let whole = match itself {
            Some(_) => {
                let from_start = self.b.eq(begin, &zero);
                let to_end = self.b.eq(end, &s.length);
                self.b.and(from_start, to_end)
            }
            None => FALSE,
        };
        if whole == TRUE {
            return Val::R(itself);
        }
        let none = self.b.eq(begin, end);
        let empty = self.b.and(-whole, none);
        let slice = self.sliced_units(s, begin, end);
        let mut same = Vec::new();
        if let Some(o) = itself {
            same.push((whole, o));
        }
        if canonical_empty && empty != FALSE {
            let literal = self.empty_literal(path);
            same.push((empty, literal));
        }
        let made = self.new_string(path, slice.length, slice.cells, same);
        if !canonical_empty { path.objects[made].limit = Some(TRIM_IDENTITY.into()); }
        Val::R(Some(made))
    }

    pub(super) fn sliced_units(&mut self, s: &Array, begin: &Bits, end: &Bits) -> Array {
        // A begin that is a constant leaves the cells after it; any other, every cell.
        let skipped = self.b.constant_value(begin).and_then(|b| usize::try_from(b).ok()).unwrap_or(0).min(s.cells.len());
        let most = match self.b.constant_value(end).and_then(|e| usize::try_from(e).ok()) {
            Some(e) => e.min(s.cells.len()).saturating_sub(skipped),
            None => s.cells.len() - skipped,
        };
        let mut cells = self.b.shift_cells(&s.cells, begin, true, &self.b.constant(0, 16));
        cells.truncate(most);
        let length = self.b.sub(end, begin);
        Array { element: Type::Char, length, cells, refs: Vec::new() }
    }

    /// Whether `begin..end` is no range of a sequence of `length` units: the JDK's `checkBoundsBeginEnd`.
    pub(super) fn bad_range(&mut self, begin: &Bits, end: &Bits, length: &Bits) -> Lit {
        let zero = self.b.constant(0, 32);
        let below = self.b.slt(begin, &zero);
        let crossed = self.b.slt(end, begin);
        let beyond = self.b.slt(length, end);
        let either = self.b.or(below, crossed);
        self.b.or(either, beyond)
    }

    /// The first index of `s` at or after `from` where the code point `ch` is: its unit, or the surrogate pair of
    /// a supplementary one; `-1` where there is none (`String.indexOf(int, int)`).
    fn index_of_unit(&mut self, s: &Array, ch: &Bits, from: &Bits) -> Bits {
        self.unit_hit(s, ch, from, false)
    }

    /// UTF-16 code units for a valid Java code point. An isolated surrogate in the BMP is one unit.
    fn code_point_units(&mut self, ch: &Bits) -> (Lit, Array) {
        let bmp_limit = self.b.constant(0x1_0000, 32);
        let limit = self.b.constant(0x11_0000, 32);
        let is_bmp = self.b.ult(ch, &bmp_limit);
        let below_limit = self.b.ult(ch, &limit);
        let unit = self.b.trunc(ch, 16);
        let one = self.b.constant(1, 32);
        if is_bmp == TRUE {
            return (below_limit, Array { element: Type::Char, length: one, cells: vec![unit], refs: Vec::new() });
        }
        let offset = self.b.sub(ch, &bmp_limit);
        let ten = self.b.constant(10, 32);
        let top = self.b.ushr(&offset, &ten);
        let high_base = self.b.constant(0xD800, 32);
        let high = self.b.add(&top, &high_base);
        let high = self.b.trunc(&high, 16);
        let mask = self.b.constant(0x3ff, 32);
        let bottom = self.b.and_bits(&offset, &mask);
        let low_base = self.b.constant(0xDC00, 32);
        let low = self.b.add(&bottom, &low_base);
        let low = self.b.trunc(&low, 16);
        let two = self.b.constant(2, 32);
        let length = self.b.ite_bits(is_bmp, &one, &two);
        let first = self.b.ite_bits(is_bmp, &unit, &high);
        (below_limit, Array { element: Type::Char, length, cells: vec![first, low], refs: Vec::new() })
    }

    fn unit_hit(&mut self, s: &Array, ch: &Bits, from: &Bits, last: bool) -> Bits {
        let (valid, encoded) = self.code_point_units(ch);
        let one_unit = self.b.constant(1, 32);
        let is_bmp = self.b.eq(&encoded.length, &one_unit);
        let is_supplementary = self.b.and(valid, -is_bmp);
        let mut result = self.b.constant(-1, 32);
        // Each hit overrides the ones met before it, so the order of the indices is which hit wins.
        let order: Vec<usize> = if last { (0..s.cells.len()).collect() } else { (0..s.cells.len()).rev().collect() };
        for i in order {
            let here = self.b.constant(i as i64, 32);
            let inside = self.b.slt(&here, &s.length);
            let in_range = if last { self.b.sle(&here, from) } else { self.b.sle(from, &here) };
            let one = self.b.eq(&s.cells[i], &encoded.cells[0]);
            let one = self.b.and(is_bmp, one);
            let pair = match s.cells.get(i + 1).zip(encoded.cells.get(1)) {
                Some((next, low)) => {
                    let second = self.b.constant(i as i64 + 1, 32);
                    let has_second = self.b.slt(&second, &s.length);
                    let first_is = self.b.eq(&s.cells[i], &encoded.cells[0]);
                    let second_is = self.b.eq(next, low);
                    self.b.all(&[is_supplementary, has_second, first_is, second_is])
                }
                None => FALSE,
            };
            let found = self.b.or(one, pair);
            let hit = self.b.all(&[inside, in_range, found]);
            result = self.b.ite_bits(hit, &here, &result);
        }
        result
    }

    /// The first index of `s` at or after `from` (held to `0..=length`) where the units of `t` all are; `-1` where
    /// there is none (`String.indexOf(String, int)`: the empty String is found at the start index).
    fn index_of_string(&mut self, s: &Array, t: &Array, from: &Bits) -> Bits {
        let zero = self.b.constant(0, 32);
        let negative = self.b.slt(from, &zero);
        let start = self.b.ite_bits(negative, &zero, from);
        let beyond = self.b.slt(&s.length, &start);
        let start = self.b.ite_bits(beyond, &s.length, &start);
        let mut result = self.b.constant(-1, 32);
        for i in (0..=s.cells.len()).rev() {
            let here = self.b.constant(i as i64, 32);
            let end = self.b.add(&here, &t.length);
            let fits = self.b.sle(&end, &s.length);
            let after = self.b.sle(&start, &here);
            let mut agree = vec![fits, after];
            for (k, unit) in t.cells.iter().enumerate() {
                let index = self.b.constant(k as i64, 32);
                let inside = self.b.slt(&index, &t.length);
                let same = match s.cells.get(i + k) {
                    Some(cell) => self.b.eq(cell, unit),
                    None => FALSE,
                };
                agree.push(self.b.or(-inside, same));
            }
            let hit = self.b.all(&agree);
            result = self.b.ite_bits(hit, &here, &result);
        }
        result
    }

    /// Whether the unit is an ASCII upper-case letter, and the unit with such a letter lowered: one formula for
    /// `String.toLowerCase()` and for a comparison that ignores ASCII case ([`regex`]).
    pub(super) fn lowered_ascii(&mut self, unit: &Bits) -> (Lit, Bits) {
        let (upper_a, upper_z) = (self.b.constant(i64::from(b'A'), 16), self.b.constant(i64::from(b'Z'), 16));
        let below = self.b.ult(unit, &upper_a);
        let above = self.b.ult(&upper_z, unit);
        let is_upper = self.b.and(-below, -above);
        let case_bit = self.b.constant(0x20, 16);
        let lowered = self.b.or_bits(unit, &case_bit);
        (is_upper, self.b.ite_bits(is_upper, &lowered, unit))
    }

    /// Both char overloads have stable ASCII categories. Keep the original method's gap on every non-ASCII path.
    fn ascii_whitespace(&mut self, unit: &Bits) -> Lit {
        let mut interval = |low, high| {
            let below = self.b.ult(unit, &self.b.constant(low, 16));
            let above = self.b.ult(&self.b.constant(high, 16), unit);
            self.b.and(-below, -above)
        };
        let controls = interval(9, 13);
        let separators = interval(28, 32);
        self.b.or(controls, separators)
    }

    /// Whether two units below 256 are one letter in two cases, or in one: the same but for bit 5, which is the case of
    /// A to Z and of the accented letters from 0xC0 to 0xDE, the multiplication sign apart.
    fn latin1_letters_agree(&mut self, left: &Bits, right: &Bits) -> Lit {
        let upper = |unit: &Bits| {
            let mut unit = unit.clone();
            unit[5] = FALSE;
            unit
        };
        let (left, right) = (upper(left), upper(right));
        let mut within = |low: i64, high: i64| {
            let below = self.b.ult(&left, &self.b.constant(low, 16));
            let above = self.b.ult(&self.b.constant(high, 16), &left);
            self.b.and(-below, -above)
        };
        let (ascii, accented, sign) = (within(0x41, 0x5A), within(0xC0, 0xDE), within(0xD7, 0xD7));
        let accented = self.b.and(accented, -sign);
        let letter = self.b.or(ascii, accented);
        let same = self.b.eq(&left, &right);
        self.b.and(letter, same)
    }

    pub(super) fn ascii_character_class(&mut self, path: &mut Path, name: &str, args: &[Val]) -> Step {
        let [Val::I(c)] = args else { return unsupported(format!("Character.{name} with arguments {args:?}")) };
        let unit = self.b.trunc(c, 16);
        if name == "isWhitespace" {
            let matches = self.ascii_whitespace(&unit);
            let ascii = self.b.ult(&unit, &self.b.constant(128, 16));
            return self.branch_gap_or(path, -ascii, (GapKind::JdkStaticMethod, CHARACTER, name, "(C)Z"),
                                      move |engine, path| engine.push_truth(path, matches));
        }
        let lowered = self.lowered_ascii(&unit).1;
        let (a, z, limit) = (self.b.constant(i64::from(b'a'), 16), self.b.constant(i64::from(b'z'), 16), self.b.constant(128, 16));
        let below = self.b.ult(&lowered, &a);
        let above = self.b.ult(&z, &lowered);
        let letter = self.b.and(-below, -above);
        let matches = if name == "isLetterOrDigit" {
            let zero = self.b.constant(i64::from(b'0'), 16);
            let nine = self.b.constant(i64::from(b'9'), 16);
            let below_zero = self.b.ult(&unit, &zero);
            let above_nine = self.b.ult(&nine, &unit);
            let digit = self.b.and(-below_zero, -above_nine);
            self.b.or(letter, digit)
        } else {
            letter
        };
        let ascii = self.b.ult(&unit, &limit);
        self.branch_gap_or(path, -ascii, (GapKind::JdkStaticMethod, CHARACTER, name, "(C)Z"), move |engine, path| engine.push_truth(path, matches))
    }

    pub(super) fn to_chars(&mut self, path: &mut Path, ch: &Bits) -> Step {
        let (valid, units) = self.code_point_units(ch);
        self.branch_throw_or(path, -valid, "java/lang/IllegalArgumentException", move |engine, path| {
            let array = engine.alloc(path, "[C");
            path.objects[array].array = Some(units);
            engine.push(path, Val::R(Some(array)));
            engine.advance(path);
        })
    }

    /// Pushes a truth value as the int the JVM holds it as.
    pub(super) fn push_truth(&mut self, path: &mut Path, truth: Lit) {
        let (one, zero) = (self.b.constant(1, 32), self.b.constant(0, 32));
        let value = self.b.ite_bits(truth, &one, &zero);
        self.push(path, Val::I(value));
        self.advance(path);
    }

    /// The content of the String argument `r`, a `NullPointerException` thrown where it is null: `Err` carries the
    /// step that ends the call (the exception, or a String with no content, whose call stays the JDK's).
    pub(super) fn string_argument(&mut self, path: &mut Path, r: Option<usize>, gap: (&str, &str, &str)) -> Result<Array, Step> {
        let Some(p) = r else { return Err(self.raise(path, "java/lang/NullPointerException")) };
        if let Err(stop) = self.resolve_separator(path, p) { return Err(Err(stop)); }
        match path.objects[p].content().cloned() {
            Some(t) => Ok(t),
            None => match path.objects[p].limit.clone() {
                Some(why) => Err(unsupported(why)),
                None => Err(Ok(self.meet(path, GapKind::JdkPrimitiveMethod, gap.0, gap.1, gap.2))),
            },
        }
    }

    /// A fresh String constructed from a char array snapshots its units, including
    /// isolated surrogates. Later writes to the array cannot change the String.
    pub(super) fn initialize_string(&mut self, path: &mut Path, object: usize, source: Option<usize>, descriptor: &str) -> Step {
        let Some(a) = source else { return self.raise(path, "java/lang/NullPointerException") };
        self.keeps(path, Some(object), "initializes a pre-existing String")?;
        let chars = if descriptor == "([C)V" {
            if self.there_before(path, a) { self.reads(path, || "String(char[]) reads an array that existed before the call".into())?; }
            path.objects[a].as_array().filter(|a| a.element == Type::Char)
        } else {
            path.objects[a].content()
        };
        let Some(chars) = chars.cloned() else { return unsupported("String constructor needs known UTF-16 code units"); };
        path.objects[object].array = Some(chars);
        self.advance(path);
        Ok(None)
    }

    /// Both range constructors copy their array. In the byte form each UTF-16 unit
    /// combines the low eight bits of the high-byte argument and of the source cell.
    pub(super) fn initialize_string_range(&mut self, path: &mut Path, object: usize, source: Option<usize>,
                                          offset: &Bits, count: &Bits, high: Option<&Bits>) -> Step {
        let Some(source) = source else {
            let descriptor = if high.is_some() { "([BIII)V" } else { "([CII)V" };
            if let Some((class, method)) = self.cp.string_range_constructor(STRING, descriptor) {
                let mut args = vec![Val::R(Some(object)), Val::R(None)];
                args.extend(high.cloned().map(Val::I));
                args.extend([Val::I(offset.clone()), Val::I(count.clone())]);
                return self.enter_method(path, STRING, class, method, args);
            }
            let invalid = self.any(&[self.b.negative(offset), self.b.negative(count)]);
            let mut assumptions = path.cond.clone();
            assumptions.push(invalid);
            if self.solve(&assumptions)? {
                return unsupported("String range exception order needs the selected JDK constructor");
            }
            return self.raise(path, "java/lang/NullPointerException");
        };
        self.keeps(path, Some(object), "initializes a pre-existing String")?;
        if self.there_before(path, source) {
            self.reads(path, || "String range constructor reads an array that existed before the call".into())?;
        }
        let element = if high.is_some() { Type::Byte } else { Type::Char };
        let Some(mut chars) = path.objects[source].as_array().filter(|a| a.element == element).cloned() else {
            return unsupported("String range constructor needs a known source array");
        };
        if let Some(high) = high {
            for unit in &mut chars.cells {
                unit.truncate(8);
                unit.extend_from_slice(&high[..8]);
            }
        }
        // Subtraction preserves the JDK bound even if offset + count would overflow a Java int.
        let last_start = self.b.sub(&chars.length, count);
        let past_end = self.b.slt(&last_start, offset);
        let invalid = self.any(&[self.b.negative(offset), self.b.negative(count), past_end]);
        self.branch_throw_or(path, invalid, "java/lang/StringIndexOutOfBoundsException", |engine, path| {
            let start = engine.b.constant_value(offset).and_then(|n| usize::try_from(n).ok());
            let room = chars.cells.len().saturating_sub(start.unwrap_or(0));
            let limit = engine.b.constant_value(count).and_then(|n| usize::try_from(n).ok()).unwrap_or(room).min(room);
            let cells = if let Some(start) = start {
                chars.cells.into_iter().skip(start).take(limit).collect()
            } else {
                (0..limit).map(|i| {
                    let index = engine.b.add(offset, &engine.b.constant(i as i64, 32));
                    engine.unit_at(&chars, &index)
                }).collect()
            };
            path.objects[object].array = Some(Array { element: Type::Char, length: count.clone(), cells, refs: Vec::new() });
            engine.advance(path);
        })
    }

    /// String.concat itself runs from the image, so it supplies both its null check and
    /// its return of the receiver for an empty suffix. Its binary helper makes a fresh
    /// String from the two immutable UTF-16 inputs.
    pub(super) fn concat_strings(&mut self, path: &mut Path, m: &crate::classfile::MemberRef, args: &[Val]) -> Option<Step> {
        if !matches!((m.name.as_str(), m.descriptor.as_str()),
            ("simpleConcat", "(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/String;")
            | ("doConcat", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;")) { return None; }
        let [Val::R(Some(left)), Val::R(Some(right))] = args else { return None };
        let a = path.objects[*left].content()?.clone();
        let b = path.objects[*right].content()?.clone();
        if a.cells.len().saturating_add(b.cells.len()) > MAX_STRING_CONTENT {
            return Some(unsupported("String.concat exceeds the checker's UTF-16 content bound"));
        }
        let joined = self.joined(&a, &b);
        let result = self.new_string(path, joined.length, joined.cells, Vec::new());
        self.push(path, Val::R(Some(result)));
        self.advance(path);
        Some(Ok(None))
    }

    /// `one.compareToIgnoreCase(two)`: the first pair of units that differ in more than case says by how much, each as a
    /// small letter, and where none does the lengths. That is the JDK's rule for units below 128. A wider unit may have a
    /// case among the others, and stays the JDK's to say where no pair before it tells the two apart.
    pub(super) fn compare_ignoring_case(&mut self, path: &mut Path, one: Option<usize>, two: Option<usize>) -> Step {
        const GAP: (&str, &str, &str) = (STRING, "compareToIgnoreCase", "(Ljava/lang/String;)I");
        for of in [one, two].into_iter().flatten().filter(|of| path.objects[*of].class != STRING).collect::<Vec<_>>() {
            if path.objects[of].assumed { return self.of_unknown_class(path, of, "a String comparison bridge cast"); }
            return self.raise(path, "java/lang/ClassCastException");
        }
        let left = match self.string_argument(path, one, GAP) { Ok(content) => content, Err(step) => return step };
        let right = match self.string_argument(path, two, GAP) { Ok(content) => content, Err(step) => return step };
        let mut result = self.b.sub(&left.length, &right.length);
        let mut unknown = FALSE;
        for (i, (x, y)) in left.cells.iter().zip(&right.cells).enumerate().rev() {
            let index = self.b.constant(i as i64, 32);
            let within = [&left.length, &right.length].map(|length| self.b.ult(&index, length));
            let live = self.b.and(within[0], within[1]);
            let narrow = [x, y].map(|unit| self.b.ult(unit, &self.b.constant(128, 16)));
            let narrow = self.b.and(narrow[0], narrow[1]);
            let small = [x, y].map(|unit| self.small_letter(unit));
            let same = self.b.eq(&small[0], &small[1]);
            let told = self.b.and(narrow, -same);
            let told = self.b.and(live, told);
            let by = self.b.sub(&self.b.zext(&small[0], 32), &self.b.zext(&small[1], 32));
            result = self.b.ite_bits(told, &by, &result);
            let equal = self.b.eq(x, y);
            let wide = self.b.and(-narrow, -equal);
            let wide = self.b.and(live, wide);
            let open = self.b.or(wide, unknown);
            unknown = self.b.and(-told, open);
        }
        self.branch_gap_or(path, unknown, (GapKind::JdkPrimitiveMethod, GAP.0, GAP.1, GAP.2), move |engine, path| {
            engine.push(path, Val::I(result));
            engine.advance(path);
        })
    }

    /// A unit with a capital letter of A to Z made the small one.
    fn small_letter(&mut self, unit: &Bits) -> Bits {
        let below = self.b.ult(unit, &self.b.constant(0x41, 16));
        let above = self.b.ult(&self.b.constant(0x5A, 16), unit);
        let mut small = unit.clone();
        let capital = self.b.and(-below, -above);
        small[5] = self.b.or(capital, unit[5]);
        small
    }

    /// The String methods of this module on the String `o` of content `s`: see the module's notes.
    pub(super) fn string_method_on_content(&mut self, path: &mut Path, o: usize, s: &Array, name: &str, descriptor: &str, args: &[Val]) -> Step {
        match (name, descriptor, args) {
            ("compareTo", "(Ljava/lang/String;)I" | "(Ljava/lang/Object;)I", [Val::R(other)]) => {
                if let Some(id) = other {
                    if path.objects[*id].class != STRING {
                        if path.objects[*id].assumed { return self.of_unknown_class(path, *id, "a String comparison bridge cast"); }
                        return self.raise(path, "java/lang/ClassCastException");
                    }
                }
                let rhs = match self.string_argument(path, *other, (STRING, name, descriptor)) {
                    Ok(content) => content, Err(step) => return step,
                };
                // An earlier unequal live pair takes precedence over later pairs and the length difference.
                let mut result = self.b.sub(&s.length, &rhs.length);
                for (i, (left, right)) in s.cells.iter().zip(&rhs.cells).enumerate().rev() {
                    let index = self.b.constant(i as i64, 32);
                    let in_left = self.b.ult(&index, &s.length);
                    let in_right = self.b.ult(&index, &rhs.length);
                    let live = self.b.and(in_left, in_right);
                    let different = -self.b.eq(left, right);
                    let first = self.b.and(live, different);
                    let difference = self.b.sub(&self.b.zext(left, 32), &self.b.zext(right, 32));
                    result = self.b.ite_bits(first, &difference, &result);
                }
                self.push(path, Val::I(result));
                self.advance(path);
                Ok(None)
            }
            ("compareToIgnoreCase", "(Ljava/lang/String;)I", [Val::R(other)]) => self.compare_ignoring_case(path, Some(o), *other),
            ("equalsIgnoreCase", "(Ljava/lang/String;)Z", [Val::R(None)]) => {
                self.push_truth(path, FALSE);
                Ok(None)
            }
            // Of two units below 256 the JDK's own rule: they are the same, or the same letter but for the bit of its
            // case. A wider unit may have a case among the others (the Kelvin sign and k), and stays the JDK's to say,
            // where no pair before or after it already tells the two apart.
            ("equalsIgnoreCase", "(Ljava/lang/String;)Z", [Val::R(other)]) => {
                let rhs = match self.string_argument(path, *other, (STRING, name, descriptor)) {
                    Ok(content) => content, Err(step) => return step,
                };
                let mut agree = self.b.eq(&s.length, &rhs.length);
                let mut wide = FALSE;
                for (i, (left, right)) in s.cells.iter().zip(&rhs.cells).enumerate() {
                    let live = self.b.ult(&self.b.constant(i as i64, 32), &s.length);
                    let same = self.b.eq(left, right);
                    let narrow = [left, right].map(|unit| self.b.ult(unit, &self.b.constant(256, 16)));
                    let narrow = self.b.and(narrow[0], narrow[1]);
                    let folded = self.latin1_letters_agree(left, right);
                    let pair = self.b.or(same, folded);
                    let told = self.b.and(narrow, -pair);
                    let differs = self.b.and(live, told);
                    agree = self.b.and(agree, -differs);
                    let unknown = self.b.and(-narrow, -same);
                    let unknown = self.b.and(live, unknown);
                    wide = self.b.or(wide, unknown);
                }
                let unknown = self.b.and(agree, wide);
                self.branch_gap_or(path, unknown, (GapKind::JdkPrimitiveMethod, STRING, name, descriptor),
                                   move |engine, path| engine.push_truth(path, agree))
            }
            ("isBlank", "()Z", []) => {
                let mut non_ascii = FALSE;
                let mut non_white = FALSE;
                for (index, unit) in s.cells.iter().enumerate() {
                    let live = self.b.ult(&self.b.constant(index as i64, 32), &s.length);
                    let ascii = self.b.ult(unit, &self.b.constant(128, 16));
                    let outside = self.b.and(live, -ascii);
                    non_ascii = self.b.or(non_ascii, outside);
                    let white = self.ascii_whitespace(unit);
                    let not_white = self.b.and(live, -white);
                    non_white = self.b.or(non_white, not_white);
                }
                self.branch_gap_or(path, non_ascii, (GapKind::JdkPrimitiveMethod, STRING, name, descriptor),
                                   move |engine, path| engine.push_truth(path, -non_white))
            }
            ("trim", "()Ljava/lang/String;", []) => {
                let mut begin = s.length.clone();
                let mut end = s.length.clone();
                let mut seen = FALSE;
                for (i, unit) in s.cells.iter().enumerate() {
                    let index = self.b.constant(i as i64, 32);
                    let live = self.b.ult(&index, &s.length);
                    let above_space = self.b.ult(&self.b.constant(0x20, 16), unit);
                    let keep = self.b.and(live, above_space);
                    let first = self.b.and(keep, -seen);
                    begin = self.b.ite_bits(first, &index, &begin);
                    end = self.b.ite_bits(keep, &self.b.constant(i as i64 + 1, 32), &end);
                    seen = self.b.or(seen, keep);
                }
                let result = self.range_result(path, s, &begin, &end, Some(o), false);
                self.push(path, result);
                self.advance(path);
                Ok(None)
            }
            ("codePointAt", "(I)I", [Val::I(index)]) => {
                let first = self.unit_at(s, index);
                let next = self.b.add(index, &self.b.constant(1, 32));
                let second = self.unit_at(s, &next);
                let mask = self.b.constant(0xfc00, 16);
                let high_bits = self.b.and_bits(&first, &mask);
                let low_bits = self.b.and_bits(&second, &mask);
                let high = self.b.eq(&high_bits, &self.b.constant(0xd800, 16));
                let low = self.b.eq(&low_bits, &self.b.constant(0xdc00, 16));
                let has_second = self.b.ult(&next, &s.length);
                let pair = self.b.all(&[high, low, has_second]);
                // The two ten-bit payloads form the low twenty bits before adding U+10000.
                let payload = [second[..10].to_vec(), first[..10].to_vec(), vec![FALSE; 12]].concat();
                let supplementary = self.b.add(&payload, &self.b.constant(0x10000, 32));
                let first = self.b.extend_cell(&Type::Char, &first);
                let value = self.b.ite_bits(pair, &supplementary, &first);
                let valid = self.b.ult(index, &s.length);
                self.branch_throw(path, -valid, "java/lang/StringIndexOutOfBoundsException", Val::I(value))
            }
            ("toCharArray", "()[C", []) => {
                let copy = self.alloc(path, "[C");
                path.objects[copy].array = Some(s.clone());
                self.push(path, Val::R(Some(copy)));
                self.advance(path);
                Ok(None)
            }
            ("getChars", "(II[CI)V", [Val::I(begin), Val::I(end), Val::R(destination), Val::I(offset)]) => {
                // Validate before writing any cells. An invalid range needs its own
                // image-specific exception class, message and null-check order.
                let invalid = [self.b.negative(begin), self.b.slt(end, begin), self.b.slt(&s.length, end)];
                let mut outside = path.cond.clone();
                outside.push(self.any(&invalid));
                if self.solve(&outside)? { return unsupported("String.getChars source range is not proven valid"); }
                let Some(dst) = *destination else { return self.raise(path, "java/lang/NullPointerException") };
                let Some(mut dest) = path.objects[dst].as_array().filter(|a| a.element == Type::Char).cloned() else {
                    return unsupported("String.getChars needs a known char array");
                };
                let count = self.b.sub(end, begin);
                let room = self.b.sub(&dest.length, &count);
                let invalid = [self.b.negative(offset), self.b.slt(&room, offset)];
                outside.pop();
                outside.push(self.any(&invalid));
                if self.solve(&outside)? { return unsupported("String.getChars destination range is not proven valid"); }
                if self.b.constant_value(&count) != Some(0) {
                    self.keeps(path, Some(dst), "String.getChars writes a char array")?;
                    if let (Some(start), Some(n), Some(at)) = (self.b.constant_value(begin), self.b.constant_value(&count), self.b.constant_value(offset)) {
                        let (start, n, at) = (start as usize, n as usize, at as usize);
                        dest.cells[at..at + n].clone_from_slice(&s.cells[start..start + n]);
                    } else {
                        // From a known offset the text reaches as many cells as it has units, however long the array is
                        // (a reader's buffer of thousands of chars that a short text is read into).
                        let reach = self.b.constant_value(offset).and_then(|at| usize::try_from(at).ok()).map_or(0..usize::MAX, |at| at..at.saturating_add(s.cells.len()));
                        for (i, cell) in dest.cells.iter_mut().enumerate().take(reach.end).skip(reach.start) {
                            let relative = self.b.sub(&self.b.constant(i as i64, 32), offset);
                            let inside = self.b.ult(&relative, &count);
                            let index = self.b.add(begin, &relative);
                            let unit = self.unit_at(s, &index);
                            *cell = self.b.ite_bits(inside, &unit, cell);
                        }
                    }
                    path.objects[dst].array = Some(dest);
                }
                self.advance(path);
                Ok(None)
            }
            ("concat", "(Ljava/lang/String;)Ljava/lang/String;", [other]) => {
                if self.cp.library_image_method(STRING, name, descriptor).is_none() { return unsupported("no selected JDK bytecode for String.concat"); }
                self.call(path, STRING, name, descriptor, vec![Val::R(Some(o)), other.clone()])
            }
            ("substring", "(I)Ljava/lang/String;", [Val::I(begin)]) => {
                let length = s.length.clone();
                let bad = self.bad_range(begin, &length, &length);
                let value = self.range(path, s, begin, &length, Some(o));
                self.branch_throw(path, bad, "java/lang/StringIndexOutOfBoundsException", value)
            }
            ("substring", _, [Val::I(begin), Val::I(end)]) => {
                let bad = self.bad_range(begin, end, &s.length);
                let value = self.range(path, s, begin, end, Some(o));
                self.branch_throw(path, bad, "java/lang/StringIndexOutOfBoundsException", value)
            }
            ("indexOf", "(I)I", [Val::I(ch)]) => {
                let zero = self.b.constant(0, 32);
                let at = self.index_of_unit(s, ch, &zero);
                self.push(path, Val::I(at));
                self.advance(path);
                Ok(None)
            }
            ("lastIndexOf", _, [Val::I(ch), tail @ ..]) => {
                let from = match tail { [] => &s.length, [Val::I(from)] => from, _ => unreachable!("descriptor checked") };
                let at = self.unit_hit(s, ch, from, true);
                self.push(path, Val::I(at));
                self.advance(path);
                Ok(None)
            }
            ("indexOf", "(II)I", [Val::I(ch), Val::I(from)]) => {
                let at = self.index_of_unit(s, ch, from);
                self.push(path, Val::I(at));
                self.advance(path);
                Ok(None)
            }
            ("indexOf", _, [Val::R(other), rest @ ..]) => {
                let t = match self.string_argument(path, *other, (STRING, name, descriptor)) {
                    Ok(t) => t,
                    Err(step) => return step,
                };
                let from = match rest {
                    [Val::I(from)] => from.clone(),
                    _ => self.b.constant(0, 32),
                };
                let at = self.index_of_string(s, &t, &from);
                self.push(path, Val::I(at));
                self.advance(path);
                Ok(None)
            }
            ("startsWith", "(Ljava/lang/String;I)Z", [Val::R(None), Val::I(offset)]) => {
                let negative = self.b.negative(offset);
                if negative != FALSE && !self.cp.prefix_checks_negative_first() {
                    return unsupported("String.startsWith(null, offset) requires the selected JDK's negative-offset branch");
                }
                self.branch_throw(path, -negative, "java/lang/NullPointerException", Val::I(self.b.constant(0,32)))
            }
            ("startsWith", "(Ljava/lang/String;I)Z", [Val::R(other), Val::I(offset)]) => {
                let t = match self.string_argument(path, *other, (STRING, name, descriptor)) {
                    Ok(t) => t, Err(step) => return step,
                };
                let last = self.b.sub(&s.length, &t.length);
                let fits = self.b.sle(offset, &last);
                let fits = self.b.and(-self.b.negative(offset), fits);
                let truth = self.matches_units_at(s, &t, offset, fits);
                self.push_truth(path, truth);
                Ok(None)
            }
            ("endsWith", _, [Val::R(other)]) => {
                let t = match self.string_argument(path, *other, (STRING, name, descriptor)) {
                    Ok(t) => t,
                    Err(step) => return step,
                };
                let fits = self.b.sle(&t.length, &s.length);
                let offset = self.b.sub(&s.length, &t.length);
                let truth = self.matches_units_at(s, &t, &offset, fits);
                self.push_truth(path, truth);
                Ok(None)
            }
            ("toLowerCase", _, [] | [Val::R(_)]) => {
                // The locale's one fact that matters to an ASCII String ([`locale`]): the default the path set, or
                // the argument's. A locale the engine knows nothing of leaves the call the JDK's.
                let dotless = match args {
                    [Val::R(None)] => return self.raise(path, "java/lang/NullPointerException"),
                    [Val::R(Some(given))] => self.argument_dotless(path, *given),
                    _ => {
                        self.reads(path, || "reads the default locale (toLowerCase())".into())?;
                        self.default_dotless(path)
                    }
                };
                let Some(dotless) = dotless else {
                    return match self.meet(path, GapKind::JdkReferenceMethod, STRING, name, descriptor) {
                        Some(end) => Ok(Some(end)),
                        None => {
                            let r = self.alloc(path, STRING);
                            self.push(path, Val::R(Some(r)));
                            self.advance(path);
                            Ok(None)
                        }
                    };
                };
                let (capital_i, dotless_i) = (self.b.constant(i64::from(b'I'), 16), self.b.constant(0x131, 16));
                let ascii_limit = self.b.constant(128, 16);
                let mut outside = Vec::new();
                let mut changes = Vec::new();
                let mut cells = Vec::with_capacity(s.cells.len());
                for (i, cell) in s.cells.iter().enumerate() {
                    let here = self.b.constant(i as i64, 32);
                    let inside = self.b.slt(&here, &s.length);
                    let ascii = self.b.ult(cell, &ascii_limit);
                    outside.push(self.b.and(inside, -ascii));
                    let (is_upper, lowered) = self.lowered_ascii(cell);
                    changes.push(self.b.and(inside, is_upper));
                    // Turkish and Azeri lower `I` to the dotless i; every other ASCII letter as any locale does.
                    let is_i = self.b.eq(cell, &capital_i);
                    let to_dotless = self.b.and(dotless, is_i);
                    cells.push(self.b.ite_bits(to_dotless, &dotless_i, &lowered));
                }
                let beyond_ascii = self.any(&outside);
                let changed = self.any(&changes);
                let (owner, name, descriptor) = (STRING, name.to_string(), descriptor.to_string());
                let length = s.length.clone();
                let original = s.clone();
                self.branch_gap_or(path, beyond_ascii, (GapKind::JdkReferenceMethod, owner, &name, &descriptor), move |engine, path| {
                    let value = if changed == FALSE {
                        o
                    } else {
                        // The new String remembers the units it is the lower case of ([`regex::Regex::Lowered`]).
                        let lowered = engine.new_string(path, length, cells, vec![(-changed, o)]);
                        // Its units are the original's with the ASCII capitals lowered only where no locale lowers
                        // `I` otherwise.
                        if dotless == FALSE {
                            path.objects[lowered].regex = Some(Rc::new(regex::Regex::lowered(&original)));
                        }
                        lowered
                    };
                    engine.push(path, Val::R(Some(value)));
                    engine.advance(path);
                })
            }
            _ => unsupported(format!("String.{name}{descriptor} with arguments {args:?}")),
        }
    }

    /// Extract UTF-16 code units from a `CharSequence` (`null`, `String`, `StringBuilder`, or `StringBuffer`)
    /// without invoking unmodeled user callbacks; returns `None` when the argument stays a JDK call / gap.
    pub(super) fn char_sequence_units(&mut self, path: &mut Path, arg: Option<usize>, call: (&str, &str, &str)) -> Option<Result<Array, Step>> {
        match arg {
            None => Some(Ok(Array {
                element: Type::Char,
                length: self.b.constant(4, 32),
                cells: "null".encode_utf16().map(|u| self.b.constant(i64::from(u), 16)).collect(),
                refs: Vec::new(),
            })),
            Some(id) if path.objects[id].class == STRING => Some(self.string_argument(path, Some(id), call)),
            Some(id) if path.objects[id].class == BUILDER && !path.objects[id].assumed && !path.objects[id].unknown => {
                if path.objects[id].given {
                    if let Err(stop) = self.reads(path, || format!("reads a StringBuilder argument ({})", call.1)) {
                        return Some(Err(Err(stop)));
                    }
                }
                let arr = path.objects[id].array.clone()?;
                Some(Ok(arr))
            }
            Some(id) if path.objects[id].class == "java/lang/StringBuffer" => self.string_buffer_units(path, id),
            Some(_) => None,
        }
    }

    /// A `StringBuilder`'s constructor or method on the builder `o`: see the module's notes. `None` for a call
    /// the module doesn't model, which stays the JDK call it was.
    pub(super) fn builder_method(&mut self, path: &mut Path, o: usize, special: bool, owner: &str, name: &str, descriptor: &str, args: &[Val]) -> Option<Step> {
        if path.objects[o].class != BUILDER || (special && owner != BUILDER) || !self.cp.is_subtype(BUILDER, owner) || !builder_dispatches(name, descriptor) {
            return None;
        }
        if !matches!(name, "length" | "charAt" | "indexOf" | "substring" | "subSequence" | "toString") {
            if let Err(stop) = self.keeps(path, Some(o), "changes a StringBuilder made before it was called") {
                return Some(Err(stop));
            }
        }
        // A builder is no String: a caller can change one it holds (a final static field's, a lambda's captured
        // one) before it calls, so a lemma reads none that was there before the call ([`Engine::reads`]).
        if path.objects[o].given {
            if let Err(stop) = self.reads(path, || format!("reads a StringBuilder that was there before the call ({name})")) {
                return Some(Err(stop));
            }
        }
        let empty = |engine: &mut Self| Array { element: Type::Char, length: engine.b.constant(0, 32), cells: Vec::new(), refs: Vec::new() };
        if name == "<init>" {
            let content = match args {
                [] => empty(self),
                // A capacity is no content: of a constant from 0 to [`MOST_BUILDER_CONTENT`] the builder is empty. A
                // negative one throws and a huge one may run out of memory, which the engine leaves to the JDK.
                [Val::I(capacity)] => match self.b.constant_value(capacity) {
                    Some(c) if (0..=MOST_BUILDER_CONTENT as i64).contains(&(c as i32 as i64)) => empty(self),
                    _ => return None,
                },
                [Val::R(from)] => match self.string_argument(path, *from, (BUILDER, name, descriptor)) {
                    Ok(t) => t,
                    Err(step) => return Some(step),
                },
                _ => return Some(unsupported(format!("StringBuilder.{name}{descriptor} with arguments {args:?}"))),
            };
            path.objects[o].array = Some(content);
            self.advance(path);
            return Some(Ok(None));
        }
        // A builder made or changed by a call the module doesn't model (a gap, or a contract's call) has no content.
        // An `append` or a `charAt` there is the JDK call it is, a gap as any call of a builder with no model; a
        // method that reads the content out (`toString`, `length`, …) is refused by name, as it would give the
        // content the engine no longer holds.
        let Some(s) = path.objects[o].array.clone() else {
            if matches!(name, "append" | "appendCodePoint" | "charAt") {
                return None;
            }
            return Some(unsupported(format!("StringBuilder.{name} on a builder made or changed by a call the engine does not model")));
        };
        if name == "append" && descriptor.starts_with("(Ljava/lang/CharSequence;II)") {
            let [Val::R(from), Val::I(begin), Val::I(end)] = args else { return None };
            let text = match self.char_sequence_units(path, *from, (BUILDER, name, descriptor))? {
                Ok(t) => t,
                Err(step) => return Some(step),
            };
            let invalid = self.bad_range(begin, end, &text.length);
            if invalid == TRUE { return Some(self.raise(path,"java/lang/IndexOutOfBoundsException")); }
            let slice = self.sliced_units(&text,begin,end);
            if s.cells.len() + slice.cells.len() > MOST_BUILDER_CONTENT { return Some(unsupported("StringBuilder append slice exceeds the content bound")); }
            return Some(self.branch_throw_or(path, invalid, "java/lang/IndexOutOfBoundsException", move |engine, p| {
                p.objects[o].array = Some(engine.joined(&s,&slice));
                engine.push(p,Val::R(Some(o)));
                engine.advance(p);
            }));
        }
        if name == "append" && descriptor.starts_with("([CII)") {
            let [Val::R(Some(chars)), Val::I(start), Val::I(count)] = args else { return None };
            let array = path.objects[*chars].as_array()?;
            let start = usize::try_from(self.b.constant_value(start)?).ok()?;
            let count = usize::try_from(self.b.constant_value(count)?).ok()?;
            let end = start.checked_add(count)?;
            if array.element != Type::Char || end > usize::try_from(self.b.constant_value(&array.length)?).ok()?
                || s.cells.len().checked_add(count)? > MOST_BUILDER_CONTENT { return None; }
            if self.there_before(path, *chars) {
                if let Err(e) = self.reads(path, || "reads a character array slice".into()) { return Some(Err(e)); }
            }
            let slice = Array { element: Type::Char, length: self.b.constant(count as i64, 32),
                cells: array.cells.get(start..end)?.to_vec(), refs: vec![] };
            path.objects[o].array = Some(self.joined(&s, &slice));
            self.push(path, Val::R(Some(o)));
            self.advance(path);
            return Some(Ok(None));
        }
        Some(match (name, args) {
            ("length", []) => {
                self.push(path, Val::I(s.length));
                self.advance(path);
                Ok(None)
            }
            ("charAt", [Val::I(index)]) => {
                // An int compared unsigned: a negative index is out of bounds too (`Preconditions.checkIndex`).
                let inside = self.b.ult(index, &s.length);
                let unit = self.unit_at(&s, index);
                let value = self.b.zext(&unit, 32);
                self.branch_throw(path, -inside, "java/lang/StringIndexOutOfBoundsException", Val::I(value))
            }
            ("setCharAt", [Val::I(index), Val::I(ch)]) => {
                let inside = self.b.ult(index, &s.length);
                let unit = self.b.trunc(ch, 16);
                self.branch_throw_or(path, -inside, "java/lang/StringIndexOutOfBoundsException", |engine, path| {
                    let buffer = path.objects[o].array.as_mut().expect("the builder's content");
                    for (i, cell) in buffer.cells.iter_mut().enumerate() {
                        let at = engine.b.constant(i as i64, 32);
                        let selected = engine.b.eq(index, &at);
                        *cell = engine.b.ite_bits(selected, &unit, cell);
                    }
                    engine.advance(path);
                })
            }
            ("setLength", [Val::I(length)]) => {
                let room = if let Some(n) = self.b.constant_value(length) {
                    if n < 0 { return Some(self.raise(path, "java/lang/StringIndexOutOfBoundsException")); }
                    if n > MOST_BUILDER_CONTENT as i64 { return Some(unsupported("StringBuilder.setLength exceeds the bounded content")); }
                    n as usize
                } else {
                    let mut room = None;
                    for limit in [(self.max_array_length as usize).min(MOST_BUILDER_CONTENT), MOST_BUILDER_CONTENT] {
                        let mut beyond = path.cond.clone();
                        beyond.push(self.b.slt(&self.b.constant(limit as i64, 32), length));
                        match self.solve(&beyond) {
                            Ok(false) => { room = Some(limit); break; }
                            Ok(true) => {}
                            Err(stop) => return Some(Err(stop)),
                        }
                    }
                    let Some(room) = room else { return Some(unsupported("StringBuilder.setLength exceeds the bounded content")) };
                    room
                };
                let negative = self.b.negative(length);
                self.branch_throw_or(path, negative, "java/lang/StringIndexOutOfBoundsException", |engine, side| {
                    let zero = engine.b.constant(0, 16);
                    let mut cells = Vec::with_capacity(room);
                    for i in 0..room {
                        let cell = if let Some(old) = s.cells.get(i) {
                            let kept = engine.b.ult(&engine.b.constant(i as i64, 32), &s.length);
                            engine.b.ite_bits(kept, old, &zero)
                        } else { zero.clone() };
                        cells.push(cell);
                    }
                    side.objects[o].array = Some(Array { element: Type::Char, length: length.clone(), cells, refs: Vec::new() });
                    engine.advance(side);
                })
            }
            ("appendCodePoint", [Val::I(ch)]) => {
                let (valid, units) = self.code_point_units(ch);
                if valid != FALSE && s.cells.len() + units.cells.len() > MOST_BUILDER_CONTENT {
                    return Some(unsupported(format!("a StringBuilder of more than {MOST_BUILDER_CONTENT} code units")));
                }
                self.branch_throw_or(path, -valid, "java/lang/IllegalArgumentException", move |engine, path| {
                    path.objects[o].array = Some(engine.joined(&s, &units));
                    engine.push(path, Val::R(Some(o)));
                    engine.advance(path);
                })
            }
            ("append", [appended]) => {
                if descriptor.starts_with("(Ljava/lang/Object;)") {
                    if let Val::R(Some(arg)) = appended {
                        if self.application_string_callback(path, *arg)
                            || (!path.objects[*arg].assumed && !path.objects[*arg].unknown
                                && (path.objects[*arg].class == BUILDER
                                    || (self.cp.state_image_class(&path.objects[*arg].class).is_some()
                                        && self.cp.checker_method(&path.objects[*arg].class, "toString", "()Ljava/lang/String;")
                                            .is_some_and(|(cf, m)| self.cp.checker_runs(&cf.name) && m.code.is_some()))))
                        {
                            let (cf, method) = self.cp.builder_append_object()?;
                            return Some(self.enter_method(path, BUILDER, cf, method, vec![Val::R(Some(o)), appended.clone()]));
                        }
                    }
                }
                // What is appended: a String's units (`null` for null), a CharSequence/builder/buffer, a char, or an int's decimal digits.
                let t = match appended {
                    Val::R(None) => Array { element: Type::Char, length: self.b.constant(4, 32), cells: "null".encode_utf16().map(|u| self.b.constant(i64::from(u), 16)).collect(), refs: Vec::new() },
                    Val::R(Some(r)) if descriptor.starts_with("(Ljava/lang/Object;)")
                        && path.objects[*r].class == "java/lang/Character" => {
                        let Some(Val::I(unit)) = path.objects[*r].fields.get("value") else { return None; };
                        Array { element: Type::Char, length: self.b.constant(1, 32), cells: vec![self.b.trunc(unit, 16)], refs: Vec::new() }
                    }
                    // These final wrappers render their initialized signed value in decimal.
                    Val::R(Some(r)) if descriptor.starts_with("(Ljava/lang/Object;)") && matches!(
                        path.objects[*r].class.as_str(), "java/lang/Byte" | "java/lang/Short" | "java/lang/Integer" | "java/lang/Long") => {
                        let Some(Val::I(word) | Val::J(word)) = path.objects[*r].fields.get("value") else { return None; };
                        let (length, cells) = self.decimal(word);
                        Array { element: Type::Char, length, cells, refs: Vec::new() }
                    }
                    // `append(Object)` appends `String.valueOf(obj)`: a String's own units, an exception's
                    // `toString()` where the engine has it ([`super::throwables`]), and the JDK call otherwise.
                    Val::R(Some(other)) if descriptor.starts_with("(Ljava/lang/Object;)") && path.objects[*other].class != STRING => match self.throwable_text(path, *other)? {
                        Ok(super::throwables::Text::Name(units)) => Array { element: Type::Char, length: self.b.constant(units.len() as i64, 32), cells: units.iter().map(|u| self.b.constant(i64::from(*u), 16)).collect(), refs: Vec::new() },
                        Ok(super::throwables::Text::Joined(t)) => t,
                        Err(step) => return Some(step),
                    },
                    Val::R(other) if descriptor.starts_with("(Ljava/lang/CharSequence;)") || descriptor.starts_with("(Ljava/lang/StringBuffer;)") => {
                        match self.char_sequence_units(path, *other, (BUILDER, name, descriptor))? {
                            Ok(t) => t,
                            Err(step) => return Some(step),
                        }
                    }
                    Val::R(other) => match self.string_argument(path, *other, (BUILDER, name, descriptor)) {
                        Ok(t) => t,
                        Err(step) => return Some(step),
                    },
                    Val::I(value) if descriptor.starts_with("(C)") => Array { element: Type::Char, length: self.b.constant(1, 32), cells: vec![self.b.trunc(value, 16)], refs: Vec::new() },
                    Val::I(value) | Val::J(value) => {
                        let (length, cells) = self.decimal(value);
                        Array { element: Type::Char, length, cells, refs: Vec::new() }
                    }
                    _ => return Some(unsupported(format!("StringBuilder.{name}{descriptor} with arguments {args:?}"))),
                };
                if s.cells.len() + t.cells.len() > MOST_BUILDER_CONTENT {
                    return Some(unsupported(format!("a StringBuilder of more than {MOST_BUILDER_CONTENT} code units")));
                }
                path.objects[o].array = Some(self.joined(&s, &t));
                self.push(path, Val::R(Some(o)));
                self.advance(path);
                Ok(None)
            }
            ("indexOf", [Val::R(other), rest @ ..]) => {
                let t = match self.string_argument(path, *other, (BUILDER, name, descriptor)) {
                    Ok(t) => t,
                    Err(step) => return Some(step),
                };
                let from = match rest {
                    [Val::I(from)] => from.clone(),
                    _ => self.b.constant(0, 32),
                };
                let at = self.index_of_string(&s, &t, &from);
                self.push(path, Val::I(at));
                self.advance(path);
                Ok(None)
            }
            ("substring" | "subSequence", [Val::I(begin), Val::I(end)]) => {
                let bad = self.bad_range(begin, end, &s.length);
                let value = self.range(path, &s, begin, end, None);
                self.branch_throw(path, bad, "java/lang/StringIndexOutOfBoundsException", value)
            }
            ("delete", [Val::I(start), Val::I(end)]) => {
                // The end is held to the length; then the range is checked, and the units after it move down.
                let beyond = self.b.slt(&s.length, end);
                let end = self.b.ite_bits(beyond, &s.length, end);
                let zero = self.b.constant(0, 32);
                let below = self.b.slt(start, &zero);
                let crossed = self.b.slt(&end, start);
                let bad = self.b.or(below, crossed);
                let removed = self.b.sub(&end, start);
                let length = self.b.sub(&s.length, &removed);
                let mut cells = Vec::with_capacity(s.cells.len());
                for (i, cell) in s.cells.iter().enumerate() {
                    let here = self.b.constant(i as i64, 32);
                    let before = self.b.slt(&here, start);
                    let at = self.b.add(&here, &removed);
                    let moved = self.unit_at(&s, &at);
                    cells.push(self.b.ite_bits(before, cell, &moved));
                }
                self.branch_throw_or(path, bad, "java/lang/StringIndexOutOfBoundsException", move |engine, path| {
                    path.objects[o].array = Some(Array { element: Type::Char, length, cells, refs: Vec::new() });
                    engine.push(path, Val::R(Some(o)));
                    engine.advance(path);
                })
            }
            ("toString", []) => {
                let zero = self.b.constant(0, 32);
                let value = self.range(path, &s, &zero, &s.length.clone(), None);
                self.push(path, value);
                self.advance(path);
                Ok(None)
            }
            _ => unsupported(format!("StringBuilder.{name}{descriptor} with arguments {args:?}")),
        })
    }
}
