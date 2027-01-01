//! Select the observations and two nested values without materializing
//! (or trusting) an unselected reading. Compare against the known input.
use itl_engine::canonical::select;
use std::hint::black_box;
use std::time::Instant;

fn main() {
    let mut input = String::from(r#"{"event":{"readings":["#);
    let start = input.len() - 1;
    for n in 0..131072 {
        if n != 0 {
            input.push(',');
        }
        use std::fmt::Write;
        write!(input, r#"{{"id":{n},"reading":1.25,"sensors":["a","b"],"status":"checked"}}"#)
            .unwrap();
    }
    let end = input.len() + 1;
    input.push_str(r#"],"revision":"v1"},"sequence":7}"#);
    let mut elapsed = Vec::new();
    for _ in 0..12 {
        let start_time = Instant::now();
        let [Some(rows), Some(version), Some(sequence)] = select(
            black_box(input.as_bytes()),
            [&["event", "readings"], &["event", "revision"], &["sequence"]],
        ).unwrap() else { panic!("missing observations") };
        elapsed.push(start_time.elapsed());
        assert_eq!(rows.span(), (start, end));
        assert_eq!(version.bytes, br#""v1""#);
        assert_eq!(sequence.bytes, b"7");
    }
    elapsed[1..].sort_unstable();
    println!("{} bytes, 131072 readings, median {:?}", input.len(), elapsed[6]);
    input.replace_range(end - 2..end - 1, " ");
    assert!(select(input.as_bytes(), [&["sequence"]]).is_err());
}
