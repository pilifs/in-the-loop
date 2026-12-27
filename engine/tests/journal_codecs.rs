//! Journal encoding and recovery through the public Rust interface.
use itl_engine::journal::{recover, Identity, Journal, Store};
use itl_engine::{At, Event, Rule};
use serde::Deserialize;

const ID: Identity = Identity { stream: "fixture", revision: "review/v1", slots: 1 };

struct Log<'a>(&'a mut Vec<u8>);
impl Store for Log<'_> {
    fn persist(&mut self, frame: &[u8]) -> std::io::Result<()> {
        self.0.extend_from_slice(frame);
        Ok(())
    }
}

// A raw fragment can contain LF even when both codecs agree byte for byte.
#[test]
fn multiline_fragments_cannot_obtain_a_snapshot_pin_or_input_receipt() {
    use serde_json::value::RawValue;

    #[derive(serde::Serialize, Deserialize)]
    #[serde(transparent)]
    struct Raw(Box<RawValue>);
    impl Default for Raw {
        fn default() -> Self {
            Self(RawValue::from_string("{\"x\":\n1}".into()).unwrap())
        }
    }
    impl PartialEq for Raw {
        fn eq(&self, other: &Self) -> bool { self.0.get() == other.0.get() }
    }

    #[derive(serde::Serialize)]
    struct Ignore;
    impl Rule for Ignore {
        type Input = Raw;
        type State = Raw;
        type Effect = ();
        type Decision = ();

        fn transition(&self, _: &mut Raw, _: At, _: &Raw, _: &mut Vec<()>) {}
    }
    let mut bytes = Vec::new();
    let id = Identity { stream: "raw", revision: "test", slots: 1 };
    let writer = Journal::create(Log(&mut bytes), id, Ignore).unwrap();
    let head = writer.head().clone();
    assert!(writer.snapshot(Vec::new()).is_err());
    assert!(writer.commit(0, &[Event { run: 0, input: Raw::default() }]).is_err());
    recover(&bytes[..], id, Ignore, Some(&head)).unwrap();

    // Outcomes are checked by byte comparison on recovery. The same raw
    // fragment on both sides would otherwise look like a valid record.
    #[derive(serde::Serialize)]
    struct Emit(Option<Raw>);
    impl Rule for Emit {
        type Input = u8;
        type State = Option<Raw>;
        type Effect = Raw;
        type Decision = Option<Raw>;

        fn transition(&self, state: &mut Option<Raw>, _: At, n: &u8, effects: &mut Vec<Raw>) -> Option<Raw> {
            match n {
                0 => return Some(Raw::default()),
                1 => effects.push(Raw::default()),
                _ => *state = Some(Raw::default()),
            }
            None
        }
    }
    let mut bytes = Vec::new();
    assert!(Journal::create(Log(&mut bytes), id, Emit(Some(Raw::default()))).is_err());
    assert!(bytes.is_empty());
    for input in 0..3 {
        let mut bytes = Vec::new();
        let writer = Journal::create(Log(&mut bytes), id, Emit(None)).unwrap();
        let head = writer.head().clone();
        assert!(writer.commit(0, &[Event { run: 0, input }]).is_err());
        recover(&bytes[..], id, Emit(None), Some(&head)).unwrap();
    }
}

#[test]
fn journal_inputs_decode_once_on_recovery_and_must_round_trip_on_commit() {
    use std::cell::Cell;
    thread_local! { static READS: Cell<u32> = const { Cell::new(0) }; }

    fn decode<'de, D: serde::Deserializer<'de>>(d: D) -> Result<u32, D::Error> {
        READS.set(READS.get() + 1);
        serde::Deserialize::deserialize(d)
    }

    #[derive(PartialEq, serde::Serialize, serde::Deserialize)]
    struct Value {
        #[serde(deserialize_with = "decode")]
        number: u32,
        #[serde(skip)]
        lost: bool,
    }

    #[derive(serde::Serialize)]
    struct Echo;

    impl Rule for Echo {
        type Input = Value;
        type State = ();
        type Decision = u32;
        type Effect = ();

        fn transition(&self, _: &mut (), _: At, item: &Value, _: &mut Vec<()>) -> u32 {
            item.number
        }
    }

    // The same rule with a reader of its own inputs, which adds SKEW to each number it reads.
    #[derive(serde::Serialize)]
    struct Reads<const SKEW: u32>;

    impl<const SKEW: u32> Rule for Reads<SKEW> {
        type Input = Value;
        type State = ();
        type Decision = u32;
        type Effect = ();

        fn transition(&self, _: &mut (), _: At, item: &Value, _: &mut Vec<()>) -> u32 {
            item.number
        }

        fn read_input(json: &[u8]) -> Option<(Value, usize)> {
            let digits = json.strip_prefix(b"{\"number\":")?;
            let end = digits.iter().position(|b| *b == b'}')?;
            let number: u32 = std::str::from_utf8(&digits[..end]).ok()?.parse().ok()?;
            // A reported length beyond the frame must also fall back.
            if SKEW == u32::MAX { return Some((Value { number, lost: false }, usize::MAX)); }
            Some((Value { number: number.checked_add(SKEW)?, lost: false }, json.len() - digits.len() + end + 1))
        }
    }

    let event = |number, lost| Event { run: 0, input: Value { number, lost } };
    let mut bytes = Vec::new();
    let writer = Journal::create(Log(&mut bytes), ID, Echo).unwrap();
    let (writer, _) = writer.commit(0, &[event(1, false), event(2, false)]).unwrap();
    let cut = writer.committed_bytes() as usize;
    let (writer, tip) = writer.commit(2, &[event(3, false)]).unwrap();
    let err = writer.commit(3, &[event(4, true)]).err().unwrap();
    assert_eq!(err.to_string(), "input does not round trip");
    READS.set(0);
    recover(bytes.as_slice(), ID, Echo, Some(tip.head())).unwrap();
    assert_eq!(READS.get(), 3);

    // A rule that reads its own inputs spares the general decoder every one of them. A reader
    // that gets them wrong changes nothing: its inputs do not encode to the bytes on record,
    // so the general decoder reads those, once each.
    READS.set(0);
    let (_, head) = recover(bytes.as_slice(), ID, Reads::<0>, Some(tip.head())).unwrap();
    assert_eq!((READS.get(), &head), (0, tip.head()));
    let (_, head) = recover(bytes.as_slice(), ID, Reads::<1>, Some(tip.head())).unwrap();
    assert_eq!((READS.get(), &head), (3, tip.head()));

    READS.set(0);
    let (_, head) = recover(bytes.as_slice(), ID, Reads::<{ u32::MAX }>, Some(tip.head())).unwrap();
    assert_eq!((READS.get(), &head), (3, tip.head()));

    // The last frame again with its input spelled `+3`, under a length and a checksum of its
    // own. The reader takes that for a number and the encoder never writes it, so the refusal
    // is the general decoder's, word for word.
    assert_eq!("+3".parse(), Ok(3u32));
    let body = String::from_utf8(bytes[cut + 4..bytes.len() - 64].to_vec()).unwrap().replace(":3}", ":+3}");
    let mut spelled = bytes[..cut].to_vec();
    spelled.extend_from_slice(&(body.len() as u32).to_le_bytes());
    spelled.extend_from_slice(body.as_bytes());
    spelled.extend_from_slice(itl_engine::journal::sha256_hex(body.as_bytes()).as_bytes());
    let general = recover(spelled.as_slice(), ID, Echo, None).err().unwrap().to_string();
    assert!(general.starts_with("expected value"), "{general}");
    assert_eq!(recover(spelled.as_slice(), ID, Reads::<0>, None).err().unwrap().to_string(), general);
}

#[test]
fn a_codec_that_changes_signed_zero_cannot_issue_a_receipt_or_snapshot_pin() {
    fn normalize<'de, D: serde::Deserializer<'de>>(d: D) -> Result<f64, D::Error> {
        let value: f64 = serde::Deserialize::deserialize(d)?;
        Ok(if value == 0. { 0. } else { value })
    }

    #[derive(Default, PartialEq, serde::Serialize, serde::Deserialize)]
    struct Value(#[serde(deserialize_with = "normalize")] f64);

    #[derive(serde::Serialize)]
    struct Negate;
    impl Rule for Negate {
        type State = Value;
        type Input = Value;
        type Decision = ();
        type Effect = ();

        fn transition(&self, state: &mut Value, _: At, input: &Value, _: &mut Vec<()>) {
            state.0 = -input.0;
        }
    }

    let event = |input| Event { run: 0, input: Value(input) };
    let mut bytes = Vec::new();
    let writer = Journal::create(Log(&mut bytes), ID, Negate).unwrap();
    let (writer, _) = writer.commit(0, &[event(0.)]).unwrap();
    assert!(writer.snapshot(Vec::new()).is_err());
    let (writer, tip) = writer.commit(1, &[event(1.)]).unwrap();
    writer.snapshot(Vec::new()).unwrap();
    assert!(writer.commit(2, &[event(2.), event(-0.)]).is_err());
    let (owner, _) = recover(bytes.as_slice(), ID, Negate, Some(tip.head())).unwrap();
    assert_eq!(owner.state(0).unwrap().0, -1.);
}
