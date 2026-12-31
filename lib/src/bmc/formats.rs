//! `String.format` of a constant pattern: that it gives a new String, where nothing can make it throw.
//!
//! An exception's message is often made this way, and a claim about the method seldom reads it. The text depends on the JVM's
//! locale, so it is not computed: whatever reads it is refused by name ([`FORMATTED`]). What follows from the pattern and
//! the classes of the arguments is that the call returns. That needs each conversion to be one of the plain ones, with an
//! argument that is null or of a class it takes ([`asked_by`]); any other call stays the JDK's. `lib/tests/conformance.rs`
//! asks a JVM for every pattern of a grid.

use super::*;

/// What a String that `String.format` made says where something reads it.
// Both briefs wrote this rule. The merged checker keeps this one, and the text names what each of their tests looks for.
pub(crate) const FORMATTED: &str = "the text that String.format makes, a String whose text depends on the default locale of the JVM";

const CHARACTER: &str = "java/lang/Character";

/// What a conversion of a pattern takes besides null.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Takes {
    Whole,
    Real,
    Unit,
    Text,
    Anything,
}

impl Takes {
    /// Whether an object of this class is turned into text by the JDK alone, and never refused. The classes that are named are
    /// final, so that one known by its class is of no other.
    pub fn fits(self, class: &str) -> bool {
        let whole = matches!(class, "java/lang/Byte" | "java/lang/Short" | "java/lang/Integer" | "java/lang/Long");
        let real = matches!(class, "java/lang/Float" | "java/lang/Double");
        match self {
            Takes::Whole => whole,
            Takes::Real => real,
            Takes::Unit => class == CHARACTER,
            Takes::Text => whole || real || matches!(class, STRING | CHARACTER | "java/lang/Boolean"),
            Takes::Anything => true,
        }
    }
}

/// What a pattern of `String.format` asks for: which argument each conversion takes, and as what. `None` where a conversion is
/// not one of the plain ones or the text may be empty. Another conversion can throw or call a method that the argument's class
/// has, and an empty text can be the literal `""`.
pub fn asked_by(pattern: &str) -> Option<Vec<(usize, Takes)>> {
    let digits = |s: &str| s.bytes().take_while(u8::is_ascii_digit).count();
    let (mut asked, mut next, mut rest, mut some) = (Vec::new(), 0, pattern, false);
    while let Some(at) = rest.find('%') {
        some |= at > 0;
        let mut own = &rest[at + 1..];
        let n = digits(own);
        let index = match own[n..].strip_prefix('$') {
            Some(more) if n > 0 && !own.starts_with('0') => {
                let index = own[..n].parse::<usize>().ok()? - 1;
                own = more;
                Some(index)
            }
            _ => None,
        };
        let flag = own.chars().next().filter(|c| ",-0".contains(*c));
        own = &own[usize::from(flag.is_some())..];
        let n = digits(own);
        let width = &own[..n];
        own = &own[n..];
        let precision = own.strip_prefix('.').map(|more| &more[..digits(more)]);
        own = &own[precision.map_or(0, |n| n.len() + 1)..];
        if width.starts_with('0') || width.len() > 3 || precision.is_some_and(|n| !(1..=2).contains(&n.len())) {
            return None;
        }
        let conversion = own.chars().next()?;
        rest = &own[conversion.len_utf8()..];
        // A flag that fills a field needs its width, and the one that groups digits is for decimal numbers.
        let bare = flag.is_none() && width.is_empty() && precision.is_none();
        let filled = flag.is_none() || flag != Some(',') && !width.is_empty();
        let spaced = filled && flag != Some('0');
        let takes = match conversion {
            '%' | 'n' if bare && index.is_none() => {
                some = true;
                continue;
            }
            'd' if precision.is_none() && (filled || flag == Some(',')) => Takes::Whole,
            'x' | 'X' if precision.is_none() && filled => Takes::Whole,
            'f' if filled || flag == Some(',') => Takes::Real,
            'c' if precision.is_none() && spaced => Takes::Unit,
            'b' if precision.is_none() && spaced => Takes::Anything,
            's' if spaced => Takes::Text,
            _ => return None,
        };
        // A null is the text "null", cut to the precision.
        some |= takes != Takes::Text && precision.is_none_or(|n| !n.trim_start_matches('0').is_empty());
        asked.push((index.unwrap_or(next), takes));
        next += usize::from(index.is_none());
    }
    (some || !rest.is_empty()).then_some(asked)
}

impl Engine<'_> {
    /// `String.format` where it can only return: a new String whose text nothing may read. `None` where the call stays the
    /// JDK's. A contract for it has been applied before.
    pub(super) fn format_string(&mut self, path: &mut Path, member: &crate::classfile::MemberRef, args: &[Val]) -> Option<Step> {
        if self.gap_mode != GapMode::Strict || (member.owner.as_str(), member.name.as_str()) != (STRING, "format") {
            return None;
        }
        // Any Locale will do, and so will none.
        let (Val::R(Some(pattern)), Val::R(Some(given))) = (match (member.descriptor.as_str(), args) {
            ("(Ljava/lang/String;[Ljava/lang/Object;)Ljava/lang/String;", [pattern, given]) => (pattern, given),
            ("(Ljava/util/Locale;Ljava/lang/String;[Ljava/lang/Object;)Ljava/lang/String;", [_, pattern, given]) => (pattern, given),
            _ => return None,
        }) else { return None };
        let asked = asked_by(&String::from_utf16(&self.constant_units(path, *pattern)?).ok()?)?;
        let given = path.objects[*given].as_array()?;
        let count = usize::try_from(self.b.constant_value(&given.length)?).ok()?;
        let fits = |(index, takes): &(usize, Takes)| {
            let options = given.refs.get(*index).filter(|_| *index < count).and_then(Val::options);
            options.is_some_and(|options| options.iter().all(|(_, o)| o.is_none_or(|o| takes.fits(&path.objects[o].class))))
        };
        if !asked.iter().all(fits) {
            return None;
        }
        // A provider on the class path may be asked for a number's symbols.
        for service in ["java.text.spi.DecimalFormatSymbolsProvider", "java.text.spi.NumberFormatProvider"] {
            if !self.cp.resources(&format!("META-INF/services/{service}")).ok()?.is_empty() {
                return None;
            }
        }
        let made = self.alloc(path, STRING);
        path.objects[made].limit = Some(FORMATTED.into());
        self.push(path, Val::R(Some(made)));
        self.advance(path);
        Some(Ok(None))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_pattern_asks_for_an_argument_with_each_plain_conversion() {
        let asked = |pattern: &str| asked_by(pattern);
        assert_eq!(asked("overflow: gcd(%d, %d) is 2^31"), Some(vec![(0, Takes::Whole), (1, Takes::Whole)]));
        assert_eq!(asked("%2$s %d%n%,5.1f %% %-7b%c"), Some(vec![(1, Takes::Text), (0, Takes::Whole), (1, Takes::Real), (2, Takes::Anything), (3, Takes::Unit)]));
        assert_eq!(asked("no conversion"), Some(vec![]));
        assert_eq!(asked("%05d%X"), Some(vec![(0, Takes::Whole), (1, Takes::Whole)]));
        assert_eq!(asked("%.0f%%"), Some(vec![(0, Takes::Real)]));
        // Any of these throws for some argument of the right class, or gives an empty text.
        for pattern in ["", "%s", "%s%.1s", "%.0f", "%.00f", "%", "%5", "%0$d x", "%01$d x", "%-d", "%0d", "%-05d", "%05s", "%.2d", "%,x", "%,s x", "%5%", "%5n", "%1$n", "%.f", "%q", "%D", "% d"] {
            assert_eq!(asked(pattern), None, "{pattern}");
        }
        assert!(Takes::Whole.fits("java/lang/Long") && !Takes::Whole.fits("java/lang/Character") && !Takes::Whole.fits("java/math/BigInteger"));
        assert!(Takes::Text.fits("java/lang/Boolean") && !Takes::Text.fits("java/lang/Object") && Takes::Anything.fits("java/lang/Object"));
        assert!(Takes::Real.fits("java/lang/Double") && !Takes::Real.fits("java/lang/Integer") && !Takes::Unit.fits("java/lang/Integer"));
    }
}
