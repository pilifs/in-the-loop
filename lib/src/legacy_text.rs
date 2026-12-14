//! Literal ASCII operations for the checked Temurin 8 bootstrap classes.
//! A miss returns the input object. A hit produces a fresh String even
//! when replacement leaves equal text. No regex or charset lookup is inferred.
#[derive(Debug, PartialEq)]
pub(crate) enum Text {
    Same,
    New(String),
}

pub(crate) fn replace(source: &str, target: &str, replacement: &str) -> Option<Text> {
    if target.is_empty() || !source.is_ascii() || !target.is_ascii() || !replacement.is_ascii() {
        return None;
    }
    if !source.contains(target) { return Some(Text::Same); }
    Some(Text::New(source.replace(target, replacement)))
}

pub(crate) fn form_method(owner: &str, name: &str, descriptor: &str) -> bool {
    descriptor == "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;"
        && matches!((owner, name), ("java/net/URLEncoder", "encode") | ("java/net/URLDecoder", "decode"))
}

/// Only complete ASCII escapes in a named UTF-8 form. In particular, no
/// guessing the replacement length for malformed or truncated UTF-8 here.
pub(crate) fn form(source: &str, charset: &str, encode: bool) -> Option<Text> {
    if !source.is_ascii() || !charset.eq_ignore_ascii_case("UTF-8") { return None; }
    let mut out = String::with_capacity(source.len());
    let mut chars = source.chars();
    while let Some(c) = chars.next() {
        match (encode, c) {
            (true, ' ') => out.push('+'),
            (true, c) if !c.is_ascii_alphanumeric() && !"-_.*".contains(c) => {
                const HEX: &[u8; 16] = b"0123456789ABCDEF";
                out.push('%');
                out.push(HEX[c as usize >> 4] as char);
                out.push(HEX[c as usize & 15] as char);
            }
            (false, '+') => out.push(' '),
            (false, '%') => {
                let byte = chars.next()?.to_digit(16)? * 16 + chars.next()?.to_digit(16)?;
                if byte >= 128 { return None; }
                out.push(byte as u8 as char);
            }
            _ => out.push(c),
        }
    }
    Some(if source == out { Text::Same } else { Text::New(out) })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exact_form_and_literal_operations_preserve_aliases_and_decline_unknown_inputs() {
        use Text::*;
        assert_eq!(replace("~01~1", "~1", "/"), Some(New("~01/".into())));
        assert_eq!(replace("aaa", "aa", "$"), Some(New("$a".into())));
        assert_eq!(replace("abc", "b", "b"), Some(New("abc".into())));
        assert_eq!(replace("abc", "d", "b"), Some(Same));
        assert_eq!(replace("abc", "", "b"), None);
        assert_eq!(form("a b+c~/", "UTF-8", true), Some(New("a+b%2Bc%7E%2F".into())));
        assert_eq!(form("a+b%2bc%7E%2f", "utf-8", false), Some(New("a b+c~/".into())));
        assert_eq!(form("azAZ09-_.*", "UTF-8", true), Some(Same));
        for s in ["%", "%1", "%xx", "%80", "%C3%A9", "£"] {
            assert_eq!(form(s, "UTF-8", false), None);
        }
        assert_eq!(form("text", "unknown", true), None);
        for c in 0..128u8 {
            let text = (c as char).to_string();
            let Some(New(escaped)) = form(&text, "UTF-8", true) else {
                assert!(c.is_ascii_alphanumeric() || b"-_.*".contains(&c));
                continue;
            };
            assert_eq!(form(&escaped, "UTF-8", false), Some(New(text)));
        }
    }
}
